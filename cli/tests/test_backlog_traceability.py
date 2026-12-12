import contextlib
import io
import re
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
from desktop_spec.commands.sync_index_cmd import run_sync_index


def _write_minimal_uc(
    project_root: Path,
    rel_path: str,
    uc_id: str,
    title: str,
    status: str = "Activo",
) -> Path:
    target = project_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    content = f"""---
id: {uc_id}
title: "{title}"
module: "core"
actor: "Operador Local"
status: {status}
trigger: "Accion del usuario"
---

# {uc_id}: {title}

- **Modulo:** `core`
- **Actor Principal:** `Operador Local`
- **Disparador (Trigger):** `Accion del usuario`

```mermaid
sequenceDiagram
    Operador->>CoreService: ejecutar()
```

### Inputs Requeridos:
| Nombre | Tipo | Obligatorio | Validacion |
| :--- | :--- | :--- | :--- |
| `input_id` | `string` | Si | No vacio |

### Output Esperado:
| Nombre | Tipo | Descripcion |
| :--- | :--- | :--- |
| `ok` | `bool` | Resultado |
"""
    target.write_text(content, encoding="utf-8")
    return target


def _write_minimal_uf(
    project_root: Path,
    rel_path: str,
    uf_id: str,
    title: str,
    invokes_uc: str = "N/A",
    status: str = "Activo",
) -> Path:
    target = project_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    content = f"""---
id: {uf_id}
title: "{title}"
module: "core"
actor: "Operador Local"
window_target: "MainWindow"
entry_trigger: "Menu Archivo -> Accion"
status: {status}
invokes_use_case: "{invokes_uc}"
accessibility:
  focus_management: "Foco inicial en campo principal"
  os_accessibility_roles: "Button, TextBox"
  keyboard_navigation: "Tab y Enter"
---

# {uf_id}: {title}

- **Modulo:** `core`
- **Actor Principal:** `Operador Local`
- **Ventana Destino:** `MainWindow`
- **Disparador de Entrada:** `Menu Archivo -> Accion`
- **Caso de Uso Delegado:** `{invokes_uc}`

```mermaid
flowchart TD
    A[Inicio] --> B[Fin]
```

## 4. Matriz de Estados de Interfaz
| Estado | Disparador | Feedback Visual | Recuperacion |
| :--- | :--- | :--- | :--- |
| Idle | Carga inicial | Lista lista | N/A |
"""
    target.write_text(content, encoding="utf-8")
    return target


class TestBacklogTraceability(unittest.TestCase):
    def test_cli_parser_supports_strict_backlog(self) -> None:
        parser = build_parser()
        args_default = parser.parse_args(["check"])
        self.assertFalse(args_default.strict_backlog)
        args_strict = parser.parse_args(["check", "--strict-backlog"])
        self.assertTrue(args_strict.strict_backlog)

    def test_new_req_groups_under_milestones_and_cleans_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            run_init(repo, ecosystem="pyside6", mode="greenfield")

            pending_file = repo / "docs" / "backlog" / "pending.md"
            pending_file.write_text(
                "# Backlog Pendiente\n\n## Milestone v0.2.0\n\n"
                "*(Sin requerimientos pendientes en este milestone.)*\n",
                encoding="utf-8",
            )

            req_1 = run_new_req(
                repo,
                title="Primer requerimiento v020",
                module="core",
                priority="P2",
                impact="PATCH",
                target_version="v0.2.0",
                per_file=False,
            )
            req_2 = run_new_req(
                repo,
                title="Requerimiento v030",
                module="core",
                priority="P1",
                impact="PATCH",
                target_version="0.3.0",
                per_file=False,
            )
            req_3 = run_new_req(
                repo,
                title="Segundo requerimiento v020",
                module="core",
                priority="P1",
                impact="PATCH",
                target_version="v0.2.0",
                per_file=False,
            )

            self.assertIsNotNone(req_1)
            self.assertIsNotNone(req_2)
            self.assertIsNotNone(req_3)

            pending_text = pending_file.read_text(encoding="utf-8")
            self.assertNotIn("*(Sin requerimientos pendientes", pending_text)
            self.assertIn("## Milestone v0.2.0", pending_text)
            self.assertIn("## Milestone v0.3.0", pending_text)

            pos_m2 = pending_text.index("## Milestone v0.2.0")
            pos_m3 = pending_text.index("## Milestone v0.3.0")
            pos_r1 = pending_text.index(f"### [{req_1}]")
            pos_r3 = pending_text.index(f"### [{req_3}]")
            pos_r2 = pending_text.index(f"### [{req_2}]")

            self.assertTrue(pos_m2 < pos_r1 < pos_r3 < pos_m3 < pos_r2)

    def test_sync_index_includes_version_column_and_sorts_deterministically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            run_init(repo, ecosystem="pyside6", mode="greenfield")

            r_v10_p1 = run_new_req(
                repo,
                title="Feature v0.10.0 P1",
                module="core",
                priority="P1",
                impact="PATCH",
                target_version="v0.10.0",
                per_file=False,
            )
            r_v2_p3 = run_new_req(
                repo,
                title="Feature v0.2.0 P3",
                module="core",
                priority="P3",
                impact="PATCH",
                target_version="v0.2.0",
                per_file=False,
            )
            r_v2_p1 = run_new_req(
                repo,
                title="Feature v0.2.0 P1",
                module="core",
                priority="P1",
                impact="PATCH",
                target_version="v0.2.0",
                per_file=False,
            )
            r_v3_p2 = run_new_req(
                repo,
                title="Feature v0.3.0 P2",
                module="core",
                priority="P2",
                impact="PATCH",
                target_version="v0.3.0",
                per_file=False,
            )

            run_sync_index(repo)
            index_text = (repo / "docs" / "backlog" / "index.md").read_text(encoding="utf-8")
            self.assertIn(
                "| ID Requerimiento | Titulo | Version | Impacto | Prioridad | Estado | Ref. Funcional | Ref. Tecnica |",
                index_text,
            )

            rows = [
                line
                for line in index_text.splitlines()
                if line.startswith("| [`REQ-")
            ]
            self.assertEqual(len(rows), 4)
            ordered_ids = [re.search(r"REQ-[A-Z0-9-]+", row).group(0) for row in rows]
            self.assertEqual(ordered_ids, [r_v2_p1, r_v2_p3, r_v3_p2, r_v10_p1])
            self.assertIn("`v0.2.0`", rows[0])
            self.assertIn("`v0.10.0`", rows[3])

    def test_check_detects_orphan_uf_uc_ignores_brownfield_and_accepts_all_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            run_init(repo, ecosystem="pyside6", mode="greenfield")

            # 1. Orphan active UC and UF -> warning by default, error with strict_backlog=True
            uc_orphan = "docs/functional/use-cases/UC-CORE-001-orphan.md"
            uf_orphan = "docs/functional/user-flows/UF-CORE-001-orphan.md"
            _write_minimal_uc(repo, uc_orphan, "UC-CORE-001", "Caso huerfano de prueba")
            _write_minimal_uf(
                repo, uf_orphan, "UF-CORE-001", "Flujo huerfano de prueba", invokes_uc="UC-CORE-001"
            )

            # 2. As-Is (Brownfield) UC/UF -> must be ignored even without REQ
            _write_minimal_uc(
                repo,
                "docs/functional/use-cases/UC-LEGACY-001-asis.md",
                "UC-LEGACY-001",
                "Caso legado As-Is",
                status="As-Is (Brownfield)",
            )
            _write_minimal_uf(
                repo,
                "docs/functional/user-flows/UF-LEGACY-001-asis.md",
                "UF-LEGACY-001",
                "Flujo legado As-Is",
                invokes_uc="UC-LEGACY-001",
                status="As-Is (Brownfield)",
            )

            # 3. Covered via pending.md
            uc_pending = "docs/functional/use-cases/UC-CORE-002-pending.md"
            _write_minimal_uc(repo, uc_pending, "UC-CORE-002", "Caso cubierto en pending")
            run_new_req(
                repo,
                title="Cubrir UC en pending",
                module="core",
                scope="domain-only",
                uc_ref=uc_pending,
                target_version="v0.2.0",
                per_file=False,
                with_change_spec=True,
            )

            # 4. Covered via items/*.md
            uf_items = "docs/functional/user-flows/UF-CORE-003-items.md"
            _write_minimal_uf(repo, uf_items, "UF-CORE-003", "Flujo cubierto en items")
            run_new_req(
                repo,
                title="Cubrir UF en items",
                module="core",
                scope="ui-only",
                uf_ref=uf_items,
                target_version="v0.2.0",
                per_file=True,
                with_change_spec=True,
            )

            # 5. Covered via changelog.md (and fenced code blocks in changelog must be ignored)
            uc_changelog = "docs/functional/use-cases/UC-CORE-004-changelog.md"
            _write_minimal_uc(repo, uc_changelog, "UC-CORE-004", "Caso cubierto en changelog")
            changelog_file = repo / "docs" / "backlog" / "changelog.md"
            changelog_file.write_text(
                "# Changelog\n\n"
                "```markdown\n"
                f"- **Casos de Uso (`UC-*`):** `{uc_orphan}`\n"
                f"- **Flujos UX (`UF-*`):** `{uf_orphan}`\n"
                "```\n\n"
                "## Release v0.1.0\n\n"
                "### [REQ-DESK-CORE-099] Archivado\n"
                f"- **Casos de Uso (`UC-*`):** `{uc_changelog}`\n",
                encoding="utf-8",
            )

            run_sync_index(repo)

            buf_warn = io.StringIO()
            with contextlib.redirect_stdout(buf_warn):
                ok_default = run_check(repo, strict_backlog=False)
            out_warn = buf_warn.getvalue()
            self.assertTrue(ok_default)
            self.assertIn("UC-CORE-001", out_warn)
            self.assertIn("UF-CORE-001", out_warn)
            self.assertIn("dspec req:new", out_warn)
            self.assertIn("--version v0.2.0", out_warn)
            self.assertNotIn("UC-LEGACY-001", out_warn)
            self.assertNotIn("UF-LEGACY-001", out_warn)
            self.assertNotIn("UC-CORE-002", out_warn)
            self.assertNotIn("UF-CORE-003", out_warn)
            self.assertNotIn("UC-CORE-004", out_warn)

            buf_err = io.StringIO()
            with contextlib.redirect_stdout(buf_err):
                ok_strict = run_check(repo, strict_backlog=True)
            out_strict = buf_err.getvalue()
            self.assertFalse(ok_strict)
            self.assertIn("UC-CORE-001", out_strict)
            self.assertIn("UF-CORE-001", out_strict)
            self.assertIn("--version v0.2.0", out_strict)
            self.assertNotIn("UC-LEGACY-001", out_strict)
            self.assertNotIn("UC-CORE-002", out_strict)
            self.assertNotIn("UF-CORE-003", out_strict)
            self.assertNotIn("UC-CORE-004", out_strict)


if __name__ == "__main__":
    unittest.main()
