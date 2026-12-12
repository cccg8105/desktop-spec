import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.__main__ import build_parser
from desktop_spec.commands.check_cmd import run_check
from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.new_req_cmd import run_new_req
from desktop_spec.commands.resolve_cmd import run_resolve
from desktop_spec.validator.schema_validator import (
    extract_requirement_data,
    load_json_schema,
    validate_against_schema,
)


def _write_uc(project_root: Path, uc_id: str = "UC-CORE-001", slug: str = "export") -> Path:
    uc_path = project_root / "docs" / "functional" / "use-cases" / f"{uc_id}-{slug}.md"
    uc_path.parent.mkdir(parents=True, exist_ok=True)
    uc_path.write_text(
        f"""---
id: {uc_id}
title: Exportar catalogo local
module: core
actor: Operador Local
status: Activo
trigger: Comando Exportar
ocl_applied: true
---

# {uc_id}: Exportar catalogo local

- **Modulo:** `core`
- **Actor Principal:** `Operador Local`
- **Disparador (Trigger):** `Comando Exportar`

```mermaid
flowchart TD
    A[Inicio] --> B[Fin]
```

### Inputs Requeridos:
| Campo | Tipo | Obligatorio | Validaciones |
| :--- | :--- | :--- | :--- |
| `targetPath` | `string` | Si | No vacio |

### Output Esperado:
| Campo | Tipo | Descripcion |
| :--- | :--- | :--- |
| `ok` | `bool` | Resultado |
""",
        encoding="utf-8",
    )
    return uc_path


def _write_uf(
    project_root: Path,
    uf_id: str = "UF-CORE-001",
    slug: str = "export",
    invokes_uc: str = "UC-CORE-001",
) -> Path:
    uf_path = project_root / "docs" / "functional" / "user-flows" / f"{uf_id}-{slug}.md"
    uf_path.parent.mkdir(parents=True, exist_ok=True)
    uf_path.write_text(
        f"""---
id: {uf_id}
title: Flujo de exportacion
module: core
actor: Operador Local
window_target: MainWindow
entry_trigger: Menu Archivo -> Exportar
status: Activo
invokes_use_case: {invokes_uc}
accessibility:
  focus_management: Foco en boton Exportar
  os_accessibility_roles: Button
  keyboard_navigation: Tab y Enter
---

# {uf_id}: Flujo de exportacion

- **Modulo:** `core`
- **Actor Principal:** `Operador Local`
- **Ventana / Vista Destino:** `MainWindow`
- **Disparador de Entrada:** `Menu Archivo -> Exportar`
- **Caso de Uso Delegado:** `{invokes_uc}`

```mermaid
flowchart TD
    A[Idle] --> B[Exportando]
```

## 4. Matriz de Estados de Interfaz
| Estado | Disparador | Feedback |
| :--- | :--- | :--- |
| `Idle` | Inicio | Listo |

## 6. Accesibilidad Nativa
- **Foco Inicial:** Foco en boton Exportar
- **Roles de Accesibilidad:** Button
- **Navegacion por Teclado:** Tab y Enter
""",
        encoding="utf-8",
    )
    return uf_path


class TestChangeSpecAndLivingDocs(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="dspec_3layer_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_cli_parser_exposes_with_change_spec_flag(self) -> None:
        parser = build_parser()
        default_args = parser.parse_args(["req:new", "Nueva capacidad"])
        self.assertFalse(default_args.with_change_spec)

        flagged_args = parser.parse_args(["req:new", "Nueva capacidad", "--with-change-spec"])
        self.assertTrue(flagged_args.with_change_spec)

        env = dict(os.environ)
        env["PYTHONPATH"] = str(CLI_DIR)
        proc = subprocess.run(
            [sys.executable, "-m", "desktop_spec", "req:new", "--help"],
            cwd=str(CLI_DIR.parent),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        self.assertIn("--with-change-spec", proc.stdout)

    def test_extract_requirement_data_parses_and_omits_change_spec(self) -> None:
        schema = load_json_schema("requirement.schema.json")
        self.assertIsNotNone(schema)

        with_cs = """
### [REQ-DESK-CORE-001] Con detalle de cambio
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Alcance (Scope):** `domain-only`
- **Versión Objetivo:** `v0.2.0`
- **Flujos UX (`UF-*`):** `N/A (domain-only)`
- **Casos de Uso (`UC-*`):** `docs/functional/use-cases/UC-CORE-001-export.md`
- **Referencias Técnicas:** `docs/technical/modular-architecture.md`
- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`
- **Módulos Afectados:** `core`
#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `src/Modules/core/Export.cs` [NEW]
- **Restricciones:**
  - Ninguna
#### Criterios de Aceptación:
- [ ] Listo
"""
        parsed_cs = extract_requirement_data(with_cs)
        self.assertEqual(
            parsed_cs["references"]["change_spec"],
            "docs/backlog/changes/REQ-DESK-CORE-001.md",
        )
        self.assertEqual(validate_against_schema(parsed_cs, schema), [])

        na_cs = with_cs.replace(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`",
            "- **Detalle de Cambio:** N/A (PATCH)",
        )
        self.assertEqual(extract_requirement_data(na_cs)["references"]["change_spec"], "")

        empty_cs = with_cs.replace(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`",
            "- **Detalle de Cambio:** ``",
        )
        self.assertEqual(extract_requirement_data(empty_cs)["references"]["change_spec"], "")

        missing_cs = with_cs.replace(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`\n",
            "",
        )
        self.assertEqual(extract_requirement_data(missing_cs)["references"]["change_spec"], "")

    def test_with_change_spec_creates_file_and_never_overwrites_existing(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")
        uc = _write_uc(self.tmp_dir, "UC-CORE-001", "export")
        uf = _write_uf(self.tmp_dir, "UF-CORE-001", "export", "UC-CORE-001")

        req_id = run_new_req(
            project_root=self.tmp_dir,
            title="Exportar catalogo CSV",
            module="core",
            impact="MINOR",
            scope="full-module",
            uf_ref=uf.relative_to(self.tmp_dir).as_posix(),
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=True,
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")

        cs_path = self.tmp_dir / "docs" / "backlog" / "changes" / "REQ-DESK-CORE-001.md"
        self.assertTrue(cs_path.is_file())
        cs_txt = cs_path.read_text(encoding="utf-8")
        self.assertIn("id: CHG-REQ-DESK-CORE-001", cs_txt)
        self.assertIn("requirement: REQ-DESK-CORE-001", cs_txt)
        self.assertIn('impact_type: "MINOR"', cs_txt)
        self.assertIn("Exportar catalogo CSV", cs_txt)
        self.assertNotIn("[MODULO]", cs_txt)
        self.assertNotIn("YYYY-MM-DD", cs_txt)
        self.assertNotIn("[Titulo del Requerimiento]", cs_txt)

        pending_txt = (self.tmp_dir / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertIn(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`",
            pending_txt,
        )
        self.assertTrue(run_check(self.tmp_dir))

        # Pre-crear archivo para REQ-DESK-CORE-002 y verificar no sobrescritura
        preexisting = self.tmp_dir / "docs" / "backlog" / "changes" / "REQ-DESK-CORE-002.md"
        sentinel = "# Detalle personalizado existente\n\n<!-- SENTINEL_KEEP -->\n"
        preexisting.write_text(sentinel, encoding="utf-8")

        req_id2 = run_new_req(
            project_root=self.tmp_dir,
            title="Segundo cambio sin sobrescribir",
            module="core",
            impact="MINOR",
            scope="full-module",
            uf_ref=uf.relative_to(self.tmp_dir).as_posix(),
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=True,
        )
        self.assertEqual(req_id2, "REQ-DESK-CORE-002")
        self.assertEqual(preexisting.read_text(encoding="utf-8"), sentinel)

    def test_patch_preserves_explicit_uc_uf_and_passes_without_change_spec(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="pyside6", harness="antigravity")
        uc = _write_uc(self.tmp_dir, "UC-CORE-001", "export")
        uf = _write_uf(self.tmp_dir, "UF-CORE-001", "export", "UC-CORE-001")

        req_id = run_new_req(
            project_root=self.tmp_dir,
            title="Corregir validacion borde en exportacion",
            module="core",
            impact="PATCH",
            uf_ref=uf.relative_to(self.tmp_dir).as_posix(),
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")

        pending_txt = (self.tmp_dir / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertIn(uf.relative_to(self.tmp_dir).as_posix(), pending_txt)
        self.assertIn(uc.relative_to(self.tmp_dir).as_posix(), pending_txt)
        self.assertNotIn("Detalle de Cambio", pending_txt)
        self.assertTrue(run_check(self.tmp_dir))

    def test_strict_change_spec_validation_and_packaging_infra_exemption(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")
        uc = _write_uc(self.tmp_dir, "UC-CORE-001", "export")
        uf = _write_uf(self.tmp_dir, "UF-CORE-001", "export", "UC-CORE-001")

        # 1. MINOR sin Detalle de Cambio -> error estricto
        req_minor = run_new_req(
            project_root=self.tmp_dir,
            title="Minor sin detalle",
            module="core",
            impact="MINOR",
            scope="full-module",
            uf_ref=uf.relative_to(self.tmp_dir).as_posix(),
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=False,
        )
        self.assertEqual(req_minor, "REQ-DESK-CORE-001")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok_minor = run_check(self.tmp_dir)
        self.assertFalse(ok_minor)
        self.assertIn("exige declarar 'Detalle de Cambio'", buf.getvalue())
        self.assertTrue(run_resolve(self.tmp_dir, "REQ-DESK-CORE-001"))

        # 2. MAJOR sin Detalle de Cambio -> error estricto
        req_major = run_new_req(
            project_root=self.tmp_dir,
            title="Major sin detalle",
            module="core",
            impact="MAJOR",
            scope="domain-only",
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=False,
        )
        self.assertEqual(req_major, "REQ-DESK-CORE-002")
        buf_maj = io.StringIO()
        with contextlib.redirect_stdout(buf_maj):
            ok_major = run_check(self.tmp_dir)
        self.assertFalse(ok_major)
        self.assertIn("exige declarar 'Detalle de Cambio'", buf_maj.getvalue())
        self.assertTrue(run_resolve(self.tmp_dir, "REQ-DESK-CORE-002"))

        # 3. packaging-infra MINOR sin Detalle de Cambio -> exento, pasa check
        req_pkg = run_new_req(
            project_root=self.tmp_dir,
            title="Configurar workflow CI de release",
            module="core",
            impact="MINOR",
            scope="packaging-infra",
            with_change_spec=False,
        )
        self.assertEqual(req_pkg, "REQ-DESK-CORE-003")
        self.assertTrue(run_check(self.tmp_dir))

    def test_change_spec_physical_existence_and_markdown_links(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")
        uc = _write_uc(self.tmp_dir, "UC-CORE-001", "export")

        req_id = run_new_req(
            project_root=self.tmp_dir,
            title="Validar enlaces en change spec",
            module="core",
            impact="MINOR",
            scope="domain-only",
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=True,
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")
        cs_path = self.tmp_dir / "docs" / "backlog" / "changes" / "REQ-DESK-CORE-001.md"

        # Enlace roto dentro del change_spec -> debe fallar run_check
        orig_cs = cs_path.read_text(encoding="utf-8")
        cs_path.write_text(
            orig_cs + "\nVer [documento inexistente](./no-existe.md).\n",
            encoding="utf-8",
        )
        buf_link = io.StringIO()
        with contextlib.redirect_stdout(buf_link):
            ok_link = run_check(self.tmp_dir)
        self.assertFalse(ok_link)
        self.assertIn("Enlace roto en 'REQ-DESK-CORE-001.md'", buf_link.getvalue())

        # Archivo change_spec borrado de disco -> debe fallar run_check
        cs_path.unlink()
        buf_missing = io.StringIO()
        with contextlib.redirect_stdout(buf_missing):
            ok_missing = run_check(self.tmp_dir)
        self.assertFalse(ok_missing)
        self.assertIn("no existe en disco", buf_missing.getvalue())

    def test_resolve_emits_functional_and_technical_pre_resolve_and_preserves_change_spec(self) -> None:
        run_init(target_dir=self.tmp_dir, ecosystem="avalonia", harness="antigravity")
        uc = _write_uc(self.tmp_dir, "UC-CORE-001", "export")
        uf = _write_uf(self.tmp_dir, "UF-CORE-001", "export", "UC-CORE-001")

        req_id = run_new_req(
            project_root=self.tmp_dir,
            title="Cierre completo 3 capas",
            module="core",
            impact="MINOR",
            scope="full-module",
            uf_ref=uf.relative_to(self.tmp_dir).as_posix(),
            uc_ref=uc.relative_to(self.tmp_dir).as_posix(),
            with_change_spec=True,
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = run_resolve(self.tmp_dir, "REQ-DESK-CORE-001")
        self.assertTrue(ok)
        out = buf.getvalue()

        self.assertIn(
            "Checklist Pre-Resolve (Documentos Vivos Funcionales a confirmar/enriquecer):",
            out,
        )
        self.assertIn("UF-CORE-001-export.md", out)
        self.assertIn("UC-CORE-001-export.md", out)
        self.assertIn(
            "Checklist Pre-Resolve (Referencias Tecnicas a confirmar/actualizar):",
            out,
        )
        self.assertIn("modular-architecture.md", out)

        changelog_txt = (self.tmp_dir / "docs" / "backlog" / "changelog.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "- **Detalle de Cambio:** `docs/backlog/changes/REQ-DESK-CORE-001.md`",
            changelog_txt,
        )


if __name__ == "__main__":
    unittest.main()
