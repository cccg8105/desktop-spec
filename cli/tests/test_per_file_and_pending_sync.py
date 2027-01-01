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
from desktop_spec.commands.resolve_cmd import run_resolve
from desktop_spec.commands.sync_index_cmd import run_sync_index


class TestPerFileAndPendingSync(unittest.TestCase):
    """Pruebas de --per-file / --multi-file, bloque SYNC:ITEMS en pending.md, resolve y check."""

    def test_cli_parser_supports_multi_file_alias_for_per_file(self) -> None:
        parser = build_parser()
        args_per = parser.parse_args(["req:new", "Titulo A", "--per-file"])
        args_multi = parser.parse_args(["req:new", "Titulo B", "--multi-file"])
        self.assertTrue(args_per.per_file)
        self.assertTrue(args_multi.per_file)

    def test_sync_items_groups_by_semver_milestone_calculates_max_impact_and_preserves_inline(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "sync-app"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")

            pending_file = root / "docs" / "backlog" / "pending.md"
            initial_pending = pending_file.read_text(encoding="utf-8")
            self.assertIn("<!-- SYNC:ITEMS:START -->", initial_pending)
            self.assertIn("<!-- SYNC:ITEMS:END -->", initial_pending)

            with contextlib.redirect_stdout(io.StringIO()):
                req_inline_p1 = run_new_req(
                    project_root=root,
                    title="Inline patch fix",
                    module="core",
                    impact="PATCH",
                    priority="P1",
                    target_version="v0.3.0",
                    per_file=False,
                )
                req_item_minor = run_new_req(
                    project_root=root,
                    title="Per file minor feature",
                    module="billing",
                    impact="MINOR",
                    priority="P2",
                    target_version="v0.2.0",
                    per_file=True,
                )
                req_item_major = run_new_req(
                    project_root=root,
                    title="Per file major breaking",
                    module="storage",
                    impact="MAJOR",
                    priority="P1",
                    target_version="v0.3.0",
                    per_file=True,
                )
                run_sync_index(project_root=root)

            self.assertIsNotNone(req_inline_p1)
            self.assertIsNotNone(req_item_minor)
            self.assertIsNotNone(req_item_major)

            # Verificar creacion fisica en items/ y preservacion inline fuera de SYNC:ITEMS
            self.assertTrue((root / "docs" / "backlog" / "items" / f"{req_item_minor}.md").is_file())
            self.assertTrue((root / "docs" / "backlog" / "items" / f"{req_item_major}.md").is_file())

            pending_text = pending_file.read_text(encoding="utf-8")
            sync_match = re.search(
                r"<!--\s*SYNC:ITEMS:START\s*-->(.*?)<!--\s*SYNC:ITEMS:END\s*-->",
                pending_text,
                re.DOTALL,
            )
            self.assertIsNotNone(sync_match)
            sync_body = sync_match.group(1)
            outside_sync = pending_text[: sync_match.start()] + pending_text[sync_match.end() :]

            # Inline block debe permanecer fuera de SYNC:ITEMS
            self.assertIn(f"### [{req_inline_p1}]", outside_sync)
            self.assertNotIn(f"### [{req_item_minor}]", outside_sync)

            # Orden SemVer ascendente: v0.2.0 antes que v0.3.0
            pos_020 = sync_body.find("## Milestone v0.2.0")
            pos_030 = sync_body.find("## Milestone v0.3.0")
            self.assertNotEqual(pos_020, -1)
            self.assertNotEqual(pos_030, -1)
            self.assertLess(pos_020, pos_030)

            # Impacto maximo agregado por milestone (v0.2.0 -> MINOR, v0.3.0 -> MAJOR)
            self.assertIn("## Milestone v0.2.0 (Impacto Maximo: `MINOR`)", sync_body)
            self.assertIn("## Milestone v0.3.0 (Impacto Maximo: `MAJOR`)", sync_body)

            # Enlaces relativos hacia items/REQ-DESK-*.md e impactos individuales
            self.assertIn(f"[{req_item_minor}](items/{req_item_minor}.md)", sync_body)
            self.assertIn(f"[{req_item_major}](items/{req_item_major}.md)", sync_body)
            self.assertIn("Impacto: `PATCH`", sync_body)
            self.assertIn("Impacto: `MINOR`", sync_body)
            self.assertIn("Impacto: `MAJOR`", sync_body)

    def test_resolve_updates_sync_items_in_pending_md_from_items_and_inline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "resolve-sync-app"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")
                req_item = run_new_req(
                    project_root=root,
                    title="Item to resolve",
                    module="core",
                    impact="PATCH",
                    target_version="v0.2.0",
                    per_file=True,
                )
                req_inline = run_new_req(
                    project_root=root,
                    title="Inline to resolve",
                    module="core",
                    impact="PATCH",
                    target_version="v0.2.0",
                    per_file=False,
                )
                run_sync_index(project_root=root)

            pending_file = root / "docs" / "backlog" / "pending.md"
            self.assertIn(f"[{req_item}](items/{req_item}.md)", pending_file.read_text(encoding="utf-8"))

            with contextlib.redirect_stdout(io.StringIO()):
                ok1 = run_resolve(project_root=root, req_id=req_item)
            self.assertTrue(ok1)

            after_first = pending_file.read_text(encoding="utf-8")
            self.assertNotIn(req_item, after_first)
            self.assertIn(req_inline, after_first)

            with contextlib.redirect_stdout(io.StringIO()):
                ok2 = run_resolve(project_root=root, req_id=req_inline)
            self.assertTrue(ok2)

            after_second = pending_file.read_text(encoding="utf-8")
            self.assertNotIn(req_inline, after_second)
            self.assertIn("_Sin requerimientos pendientes en el backlog._", after_second)

    def test_check_detects_out_of_sync_items_warn_and_strict_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "check-sync-app"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")
                req_item = run_new_req(
                    project_root=root,
                    title="Out of sync item",
                    module="core",
                    impact="PATCH",
                    target_version="v0.2.0",
                    per_file=True,
                )

            # Simular desincronizacion limpiando manualmente SYNC:ITEMS en pending.md
            pending_file = root / "docs" / "backlog" / "pending.md"
            pending_text = pending_file.read_text(encoding="utf-8")
            desynced = re.sub(
                r"<!--\s*SYNC:ITEMS:START\s*-->.*?<!--\s*SYNC:ITEMS:END\s*-->",
                "<!-- SYNC:ITEMS:START -->\n_Desincronizado_\n<!-- SYNC:ITEMS:END -->",
                pending_text,
                flags=re.DOTALL,
            )
            pending_file.write_text(desynced, encoding="utf-8")

            # Por defecto: [WARN] pero exit ok=True
            buf_warn = io.StringIO()
            with contextlib.redirect_stdout(buf_warn):
                ok_default = run_check(project_root=root, strict_backlog=False)
            self.assertTrue(ok_default)
            self.assertIn(req_item, buf_warn.getvalue())
            self.assertIn("SYNC:ITEMS", buf_warn.getvalue())

            # Con --strict-backlog: [ERROR] y ok=False
            buf_strict = io.StringIO()
            with contextlib.redirect_stdout(buf_strict):
                ok_strict = run_check(project_root=root, strict_backlog=True)
            self.assertFalse(ok_strict)
            self.assertIn(req_item, buf_strict.getvalue())

            # Tras dspec sync vuelve a pasar en strict_backlog=True
            with contextlib.redirect_stdout(io.StringIO()):
                run_sync_index(project_root=root)
                ok_fixed = run_check(project_root=root, strict_backlog=True)
            self.assertTrue(ok_fixed)


if __name__ == "__main__":
    unittest.main()
