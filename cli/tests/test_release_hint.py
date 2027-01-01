import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.new_req_cmd import run_new_req
from desktop_spec.commands.resolve_cmd import run_resolve


class TestReleaseHint(unittest.TestCase):
    """Pruebas de [RELEASE-HINT] al resolver requerimientos de un milestone."""

    def test_intermediate_item_emits_info_without_release_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hint-intermediate"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")
                req1 = run_new_req(
                    project_root=root,
                    title="Primer requerimiento v0.2.0",
                    module="core",
                    impact="MINOR",
                    priority="P1",
                    target_version="v0.2.0",
                )
                req2 = run_new_req(
                    project_root=root,
                    title="Segundo requerimiento v0.2.0",
                    module="billing",
                    impact="PATCH",
                    priority="P2",
                    target_version="v0.2.0",
                    per_file=True,
                )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = run_resolve(project_root=root, req_id=str(req1), auto_bump=False)

            out = buf.getvalue()
            self.assertTrue(ok)
            self.assertNotIn("[RELEASE-HINT]", out)
            self.assertIn(
                "[INFO] Quedan 1 requerimiento(s) activo(s) en v0.2.0 antes del corte de release.",
                out,
            )
            self.assertIsNotNone(req2)

    def test_final_item_in_milestone_emits_release_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hint-final"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")
                req_target = run_new_req(
                    project_root=root,
                    title="Unico requerimiento v0.2.0",
                    module="core",
                    impact="MINOR",
                    priority="P1",
                    target_version="v0.2.0",
                )
                run_new_req(
                    project_root=root,
                    title="Requerimiento futuro v0.3.0",
                    module="core",
                    impact="MINOR",
                    priority="P2",
                    target_version="v0.3.0",
                )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = run_resolve(project_root=root, req_id=str(req_target), auto_bump=False)

            out = buf.getvalue()
            self.assertTrue(ok)
            self.assertIn("[RELEASE-HINT] Hito v0.2.0 listo para corte de release.", out)
            self.assertIn('git tag -a v0.2.0 -m "Release v0.2.0"', out)
            self.assertIn("git push origin main --follow-tags", out)
            self.assertIn("gh release create v0.2.0 --generate-notes", out)

    def test_bump_flag_emits_release_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "hint-bump"
            with contextlib.redirect_stdout(io.StringIO()):
                run_init(target_dir=root, ecosystem="pyside6", mode="greenfield")
                req1 = run_new_req(
                    project_root=root,
                    title="Requerimiento con bump",
                    module="core",
                    impact="MINOR",
                    priority="P1",
                    target_version="v0.2.0",
                )
                run_new_req(
                    project_root=root,
                    title="Otro requerimiento mismo hito",
                    module="core",
                    impact="PATCH",
                    priority="P2",
                    target_version="v0.2.0",
                )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = run_resolve(project_root=root, req_id=str(req1), auto_bump=True)

            out = buf.getvalue()
            self.assertTrue(ok)
            self.assertIn("[RELEASE-HINT] Hito v0.2.0 listo para corte de release.", out)
            self.assertNotIn("[INFO] Quedan", out)


if __name__ == "__main__":
    unittest.main()
