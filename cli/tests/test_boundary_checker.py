import shutil
import sys
import tempfile
import unittest
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.validator.boundary_checker import (
    check_functional_boundaries,
    check_module_import_boundaries,
    run_boundary_checks,
)
from desktop_spec.validator.schema_validator import parse_yaml_frontmatter


REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES_DIR = REPO_ROOT / "examples"


class TestBoundaryChecker(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="dspec-boundary-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _write(self, rel_path: str, content: str) -> Path:
        target = self.tmp_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    # ------------------------------------------------------------------
    # 1. UF-* boundary tests
    # ------------------------------------------------------------------
    def test_uf_clean_flow_passes(self) -> None:
        self._write(
            "docs/functional/user-flows/notes/UF-NOTES-001.md",
            """---
id: UF-NOTES-001
title: Flujo de creacion de nota
---
# UF-NOTES-001
El usuario presiona Guardar y la vista invoca NotesFacade.
""",
        )
        errors = check_functional_boundaries(self.tmp_dir / "docs")
        self.assertEqual(errors, [])

    def test_uf_detects_sql_and_keyring_leaks(self) -> None:
        self._write(
            "docs/functional/user-flows/UF-VAULT-001.md",
            """---
id: UF-VAULT-001
title: Guardar secreto
---
1. Ejecutar `SELECT id, secret FROM vault_items WHERE active = 1`.
2. Guardar token con `keyring.set_password("app", "user", token)`.
3. Abrir `SqliteConnection` y correr `PRAGMA journal_mode=WAL`.
""",
        )
        errors = check_functional_boundaries(self.tmp_dir / "docs")
        self.assertGreaterEqual(len(errors), 3)
        joined = "\n".join(errors)
        self.assertIn("UF-VAULT-001.md:5:", joined)
        self.assertIn("UF-VAULT-001.md:6:", joined)
        self.assertIn("UF-VAULT-001.md:7:", joined)

    # ------------------------------------------------------------------
    # 2. UC-* boundary tests
    # ------------------------------------------------------------------
    def test_uc_clean_domain_passes(self) -> None:
        self._write(
            "docs/functional/use-cases/orders/UC-ORDERS-001.md",
            """---
id: UC-ORDERS-001
title: Crear pedido
trigger: Accion Crear Pedido en MainWindow
---
# UC-ORDERS-001
## Precondiciones
- `MainWindow` inicializada con fachada.
## Reglas de Negocio
- `[BR-01]` El monto total debe ser positivo.
""",
        )
        errors = check_functional_boundaries(self.tmp_dir / "docs")
        self.assertEqual(errors, [])

    def test_uc_detects_ui_widget_leaks(self) -> None:
        self._write(
            "docs/functional/use-cases/UC-NOTES-002.md",
            """---
id: UC-NOTES-002
title: Validar nota
---
## Flujo Principal
1. Mostrar alerta con `MessageBox.Show("Error")` en `MainWindow`.
2. Renderizar `<UserControl Name="Editor"/>` usando `Avalonia.Controls`.
3. En webview llamar `document.getElementById("title")`.
""",
        )
        errors = check_functional_boundaries(self.tmp_dir / "docs")
        self.assertGreaterEqual(len(errors), 5)
        joined = "\n".join(errors)
        self.assertIn("UC-NOTES-002.md:6:", joined)
        self.assertIn("UC-NOTES-002.md:7:", joined)
        self.assertIn("UC-NOTES-002.md:8:", joined)

    # ------------------------------------------------------------------
    # 3. Cross-module imports (allowed_dependencies + encapsulation)
    # ------------------------------------------------------------------
    def test_cross_module_allowed_facade_passes(self) -> None:
        self._write(
            "docs/technical/modular-architecture.md",
            """---
artifact_type: modular-architecture
modules:
  - name: orders
    public_facade: OrdersFacade
    allowed_dependencies: [catalog]
  - name: catalog
    public_facade: CatalogFacade
    allowed_dependencies: []
---
# Modular Architecture
""",
        )
        self._write(
            "src/Modules/orders/create_order.py",
            "from modules.catalog import CatalogFacade\n",
        )
        errors, warnings = check_module_import_boundaries(
            self.tmp_dir,
            self.tmp_dir / "docs",
            {"modules_dir": "src/Modules", "ui_dir": "src/Views"},
        )
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_cross_module_disallowed_dependency_and_private_subpath_fail(self) -> None:
        self._write(
            "docs/technical/modular-architecture.md",
            """---
artifact_type: modular-architecture
modules:
  - name: billing
    public_facade: BillingFacade
    allowed_dependencies: []
  - name: catalog
    public_facade: CatalogFacade
    allowed_dependencies: []
---
# Modular Architecture
""",
        )
        self._write(
            "src/Modules/billing/invoice_service.cs",
            "using App.Modules.Catalog.Internal;\n",
        )
        self._write(
            "src/Modules/billing/sync.py",
            "from modules.catalog.repository import CatalogRepo\n",
        )
        errors, _ = check_module_import_boundaries(
            self.tmp_dir,
            self.tmp_dir / "docs",
            {"modules_dir": "src/Modules", "ui_dir": "src/Views"},
        )
        joined = "\n".join(errors)
        self.assertIn("allowed_dependencies", joined)
        self.assertIn("subruta privada 'internal'", joined)
        self.assertIn("subruta privada 'repository'", joined)

    def test_cross_module_non_facade_symbol_fails(self) -> None:
        self._write(
            "docs/technical/modular-architecture.md",
            """---
artifact_type: modular-architecture
modules:
  - name: orders
    public_facade: OrdersFacade
    allowed_dependencies: [catalog]
  - name: catalog
    public_facade: CatalogFacade
    allowed_dependencies: []
---
""",
        )
        self._write(
            "src/Modules/orders/handler.ts",
            'import { SecretHelper } from "../catalog/secretHelper";\n',
        )
        errors, _ = check_module_import_boundaries(
            self.tmp_dir,
            self.tmp_dir / "docs",
            {"modules_dir": "src/Modules", "ui_dir": "src/Views"},
        )
        self.assertEqual(len(errors), 1)
        self.assertIn("CatalogFacade", errors[0])

    # ------------------------------------------------------------------
    # 4. UI -> SQLite / private module subpath
    # ------------------------------------------------------------------
    def test_ui_direct_sqlite_and_private_import_fail_while_entrypoints_ignored(self) -> None:
        self._write(
            "src/Views/Program.cs",
            "using Microsoft.Data.Sqlite;\n",
        )
        self._write(
            "src/Views/MainWindow.cs",
            "using Microsoft.Data.Sqlite;\nusing App.Modules.Notes.Persistence;\n",
        )
        self._write(
            "src/Views/panel.py",
            "import sqlite3\n",
        )
        self._write(
            "src/Views/panel.rs",
            "use rusqlite::Connection;\n",
        )
        errors, _ = check_module_import_boundaries(
            self.tmp_dir,
            self.tmp_dir / "docs",
            {"modules_dir": "src/Modules", "ui_dir": "src/Views"},
        )
        joined = "\n".join(errors)
        self.assertNotIn("Program.cs", joined)
        self.assertIn("MainWindow.cs:1:", joined)
        self.assertIn("Microsoft.Data.Sqlite", joined)
        self.assertIn("MainWindow.cs:2:", joined)
        self.assertIn("persistence", joined)
        self.assertIn("panel.py:1:", joined)
        self.assertIn("sqlite3", joined)
        self.assertIn("panel.rs:1:", joined)
        self.assertIn("rusqlite", joined)

    # ------------------------------------------------------------------
    # 5. All 4 pilots in examples/* must pass with 0 errors
    # ------------------------------------------------------------------
    def test_all_four_pilots_pass_with_zero_errors(self) -> None:
        pilots = [
            "sample-dotnet-desktop",
            "sample-flutter-desktop",
            "sample-pyside6-desktop",
            "sample-tauri-desktop",
        ]
        for pilot_name in pilots:
            pilot_root = EXAMPLES_DIR / pilot_name
            self.assertTrue(pilot_root.exists(), f"Falta piloto {pilot_name}")
            cfg_path = pilot_root / ".spec" / "config.yaml"
            cfg = {}
            if cfg_path.exists():
                cfg, _, _ = parse_yaml_frontmatter(
                    f"---\n{cfg_path.read_text(encoding='utf-8')}\n---\n"
                )
            errors, warnings = run_boundary_checks(
                pilot_root,
                pilot_root / "docs",
                cfg,
            )
            self.assertEqual(
                errors,
                [],
                f"Piloto {pilot_name} reporto errores de frontera: {errors}",
            )
            self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
