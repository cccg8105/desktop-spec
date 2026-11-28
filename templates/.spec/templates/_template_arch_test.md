# Plantilla Spec-First: Pruebas de Arquitectura y Fronteras Modulares

> **Proposito:** Estandarizar las pruebas automatizadas que verifican las fronteras del monolito modular, el aislamiento entre UI y persistencia local, y la regla de fachada publica definida en `docs/technical/modular-architecture.md`.
> Toda prueba debe incluir trazabilidad explicita con `@spec` y `@req`, ejecutarse en aislamiento sin red ni servicios externos y fallar si un modulo accede a subrutas privadas (`internal`, `infra`, `persistence`, `repository`) de otro modulo o si la UI importa drivers de base de datos embebida.

---

## 1. C# (.NET 8+ / `NetArchTest.Rules` + `xUnit`)

```csharp
using NetArchTest.Rules;
using Xunit;

namespace App.Tests.Architecture;

/// <summary>
/// @spec modular-architecture
/// @req REQ-ARCH-BOUNDARIES-001
/// </summary>
public sealed class ModularBoundaryTests
{
    [Fact]
    public void UiLayer_ShouldNotDependOnEmbeddedSqliteOrInternalModuleTypes()
    {
        var assembly = typeof(App.Views.MainWindow).Assembly;

        var result = Types.InAssembly(assembly)
            .That()
            .ResideInNamespace("App.Views")
            .ShouldNot()
            .HaveDependencyOnAny(
                "Microsoft.Data.Sqlite",
                "App.Modules.Notes.Internal",
                "App.Modules.Notes.Persistence"
            )
            .GetResult();

        Assert.True(result.IsSuccessful, "La capa UI no debe depender de SQLite ni de tipos internos de modulos.");
    }

    [Fact]
    public void DomainUseCases_ShouldNotDependOnUiToolkits()
    {
        var assembly = typeof(App.Modules.Notes.INotesModule).Assembly;

        var result = Types.InAssembly(assembly)
            .That()
            .ResideInNamespaceStartingWith("App.Modules")
            .ShouldNot()
            .HaveDependencyOnAny("Avalonia.Controls", "System.Windows")
            .GetResult();

        Assert.True(result.IsSuccessful, "Los modulos de dominio no deben importar toolkits de UI.");
    }
}
```

---

## 2. Python (`import-linter` / contrato `forbidden` y `layers`)

```ini
# pyproject.toml o .importlinter
# @spec modular-architecture
# @req REQ-ARCH-BOUNDARIES-001

[importlinter]
root_package = app

[importlinter:contract:ui_never_imports_sqlite_or_internal]
name = La capa UI no importa sqlite3 ni submodulos internos
type = forbidden
source_modules =
    app.ui
forbidden_modules =
    sqlite3
    app.modules.tasks.internal
    app.modules.tasks.repository

[importlinter:contract:layered_monolith]
name = Capas estrictas UI -> Fachada -> Aplicacion -> Infraestructura
type = layers
layers =
    app.ui
    app.modules.tasks.facade
    app.modules.tasks.use_cases
    app.modules.tasks.persistence
```

---

## 3. Kotlin (JVM / `ArchUnit` + `JUnit 5`)

```kotlin
package app.tests.architecture

import com.tngtech.archunit.core.importer.ClassFileImporter
import com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses
import org.junit.jupiter.api.Test

/**
 * @spec modular-architecture
 * @req REQ-ARCH-BOUNDARIES-001
 */
class ModularBoundaryArchTest {

    private val importedClasses = ClassFileImporter().importPackages("app")

    @Test
    fun `ui layer must not access internal module packages or sqlite`() {
        val rule = noClasses()
            .that().resideInAPackage("..ui..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..internal..", "..persistence..", "org.sqlite..")

        rule.check(importedClasses)
    }

    @Test
    fun `billing module must not depend on internal packages of catalog module`() {
        val rule = noClasses()
            .that().resideInAPackage("..modules.billing..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..modules.catalog.internal..", "..modules.catalog.repository..")

        rule.check(importedClasses)
    }
}
```

---

## 4. Rust (Test estructural de dependencias sobre `crate::modules`)

```rust
// @spec modular-architecture
// @req REQ-ARCH-BOUNDARIES-001
#[cfg(test)]
mod architecture_tests {
    use std::fs;
    use std::path::Path;

    #[test]
    fn ui_and_cross_module_imports_respect_public_facades() {
        let ui_dir = Path::new("src/views");
        if ui_dir.exists() {
            for entry in fs::read_dir(ui_dir).expect("leer src/views") {
                let path = entry.expect("entrada valida").path();
                if path.extension().and_then(|e| e.to_str()) == Some("rs") {
                    let content = fs::read_to_string(&path).expect("leer archivo UI");
                    assert!(
                        !content.contains("use rusqlite::"),
                        "La vista {:?} no debe importar rusqlite directamente",
                        path
                    );
                    assert!(
                        !content.contains("::internal::") && !content.contains("::persistence::"),
                        "La vista {:?} no debe acceder a subrutas privadas de crate::modules",
                        path
                    );
                }
            }
        }

        let billing_use_case = Path::new("src/modules/billing/use_case.rs");
        if billing_use_case.exists() {
            let content = fs::read_to_string(billing_use_case).expect("leer modulo billing");
            assert!(
                !content.contains("crate::modules::catalog::internal"),
                "billing solo puede consumir la fachada publica de catalog"
            );
        }
    }
}
```

---

## 5. TypeScript / Electron / Tauri (`dependency-cruiser` + test en `src/modules`)

```javascript
// .dependency-cruiser.cjs
// @spec modular-architecture
// @req REQ-ARCH-BOUNDARIES-001
module.exports = {
  forbidden: [
    {
      name: "no-ui-to-sqlite-or-internal",
      severity: "error",
      from: { path: "^src/views/" },
      to: { path: "(better-sqlite3|^src/modules/[^/]+/(internal|infra|persistence|repository)/)" },
    },
    {
      name: "no-cross-module-private-imports",
      severity: "error",
      from: { path: "^src/modules/([^/]+)/" },
      to: {
        path: "^src/modules/(?!$1/)[^/]+/(internal|infra|persistence|repository)/",
      },
    },
  ],
};
```

```typescript
// tests/architecture/moduleBoundaries.test.ts
// @spec modular-architecture
// @req REQ-ARCH-BOUNDARIES-001
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("Fronteras de src/modules", () => {
  it("impide que orders importe subrutas privadas de catalog", () => {
    const content = readFileSync("src/modules/orders/createOrder.ts", "utf8");
    expect(content).not.toMatch(/modules\/catalog\/(internal|infra|persistence|repository)/);
  });
});
```
