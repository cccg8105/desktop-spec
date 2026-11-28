import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parent.parent
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.commands.bootstrap_cmd import run_bootstrap
from desktop_spec.commands.check_cmd import run_check
from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.sync_index_cmd import run_sync_index


class TestBrownfieldDX(unittest.TestCase):
    def test_bootstrap_inventories_legacy_docs_inside_docs_and_ignores_canonical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "legacy-docs-app"
            (repo / "docs" / "adr").mkdir(parents=True)
            (repo / "src").mkdir(parents=True)
            (repo / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")

            # Documentacion legada previa dentro y fuera de docs/
            (repo / "README.md").write_text("# Root Legacy README\n", encoding="utf-8")
            (repo / "docs" / "architecture.md").write_text("# Legacy Architecture\n", encoding="utf-8")
            (repo / "docs" / "adr" / "001.md").write_text("# ADR 001\n", encoding="utf-8")
            (repo / "docs" / "legacy-manual.rst").write_text("Manual\n======\n", encoding="utf-8")
            (repo / "docs" / "README.md").write_text(
                "<!-- SYNC:CUSTOM:START -->\nFramework managed\n<!-- SYNC:CUSTOM:END -->\n",
                encoding="utf-8",
            )
            (repo / "docs" / "CHANGELOG.md").write_text("# Old User Changelog\n", encoding="utf-8")

            run_init(repo, ecosystem="pyside6", harness="antigravity")
            report_path = run_bootstrap(repo)
            report_txt = report_path.read_text(encoding="utf-8")

            self.assertIn("`README.md`", report_txt)
            self.assertIn("`docs/architecture.md`", report_txt)
            self.assertIn("`docs/adr/001.md`", report_txt)
            self.assertIn("`docs/legacy-manual.rst`", report_txt)
            self.assertIn("`docs/CHANGELOG.md`", report_txt)

            # Archivos canonicos gestionados por desktop-spec deben ser ignorados como doc legada
            self.assertNotIn("`docs/README.md`", report_txt)
            self.assertNotIn("`docs/technical/tech-stack.md` --", report_txt)
            self.assertNotIn("`docs/functional/index.md` --", report_txt)
            self.assertNotIn("`docs/design/tokens-and-themes.md` --", report_txt)
            self.assertNotIn("`docs/backlog/pending.md` --", report_txt)

    def test_bootstrap_flat_monolith_keeps_core_and_reports_candidate_groupings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "flat-monolith-app"
            (repo / "src").mkdir(parents=True)
            (repo / "pyproject.toml").write_text(
                '[project]\nname = "flat-monolith"\nversion = "0.3.0"\ndependencies = ["PySide6>=6.7"]\n',
                encoding="utf-8",
            )
            (repo / "main_window.py").write_text("class MainWindow: pass\n", encoding="utf-8")
            (repo / "settings_dialog.py").write_text("class SettingsDialog: pass\n", encoding="utf-8")
            (repo / "src" / "export_service.rs").write_text("pub fn export_data() {}\n", encoding="utf-8")
            (repo / "src" / "export_helper.py").write_text("def format_csv(): pass\n", encoding="utf-8")

            run_init(repo, harness="antigravity")
            report_path = run_bootstrap(repo)
            report_txt = report_path.read_text(encoding="utf-8")

            # Mantiene core como modulo base en reporte y config.yaml
            self.assertIn("- **Modulos Detectados:** `core`", report_txt)
            cfg_txt = (repo / ".spec" / "config.yaml").read_text(encoding="utf-8")
            self.assertIn("modules:\n  - core", cfg_txt)

            # Incluye inventario y agrupaciones candidatas para monolito plano
            self.assertIn("Monolito Plano y Agrupaciones Candidatas", report_txt)
            self.assertIn("`main_window.py`", report_txt)
            self.assertIn("`settings_dialog.py`", report_txt)
            self.assertIn("`src/export_service.rs`", report_txt)
            self.assertIn("`export`:", report_txt)
            self.assertIn("`settings`:", report_txt)

    def test_sync_includes_core_only_when_bootstrap_report_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "sync-core-rule"
            repo.mkdir()
            run_init(repo, ecosystem="pyside6", harness="antigravity")

            # 1. Sin .spec/bootstrap-report.md (greenfield), core queda excluido de PENDING_MODULES
            run_sync_index(repo)
            func_idx = (repo / "docs" / "functional" / "index.md").read_text(encoding="utf-8")
            self.assertNotIn("| `core` | Pendiente As-Is", func_idx)
            self.assertIn("Sin modulos legados pendientes de levantamiento", func_idx)

            # 2. Con .spec/bootstrap-report.md (brownfield sin UF/UC de core), core se conserva
            (repo / "main_window.py").write_text("class MainWindow: pass\n", encoding="utf-8")
            (repo / "settings_dialog.py").write_text("class SettingsDialog: pass\n", encoding="utf-8")
            run_bootstrap(repo)
            func_idx_after_boot = (repo / "docs" / "functional" / "index.md").read_text(encoding="utf-8")
            self.assertIn("| `core` | Pendiente As-Is", func_idx_after_boot)

            # 3. Una vez documentado core en UF-CORE-001, desaparece de PENDING_MODULES
            uf_file = repo / "docs" / "functional" / "user-flows" / "UF-CORE-001-start.md"
            uf_file.write_text(
                "---\n"
                "id: UF-CORE-001\n"
                "title: Inicio\n"
                "module: core\n"
                "actor: Usuario\n"
                "window_target: MainWindow\n"
                "entry_trigger: Arranque\n"
                "status: Activo\n"
                "fsm_required: false\n"
                "invokes_use_case: N/A\n"
                "---\n\n# UF-CORE-001\n",
                encoding="utf-8",
            )
            run_sync_index(repo)
            func_idx_documented = (repo / "docs" / "functional" / "index.md").read_text(encoding="utf-8")
            self.assertNotIn("| `core` | Pendiente As-Is", func_idx_documented)

    def test_check_baseline_workflow_and_warn_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "baseline-app"
            (repo / "src" / "Views").mkdir(parents=True)
            run_init(repo, ecosystem="avalonia", harness="antigravity")

            # Deuda preexistente: color hex quemado y un enlace roto
            main_view = repo / "src" / "Views" / "MainView.axaml"
            main_view.write_text('<Border Background="#FF5733" />\n', encoding="utf-8")
            tech_arch = repo / "docs" / "technical" / "modular-architecture.md"
            tech_arch.write_text(
                tech_arch.read_text(encoding="utf-8") + "\n[Doc faltante](./no-existe.md)\n",
                encoding="utf-8",
            )

            # Modo estricto falla inicialmente
            self.assertFalse(run_check(repo, strict_tokens=True))

            # save_baseline=True guarda .spec/check-baseline.json y retorna True
            buf_save = io.StringIO()
            with redirect_stdout(buf_save):
                saved_ok = run_check(repo, strict_tokens=True, save_baseline=True)
            self.assertTrue(saved_ok)
            self.assertIn("Baseline guardado en .spec/check-baseline.json", buf_save.getvalue())

            baseline_file = repo / ".spec" / "check-baseline.json"
            self.assertTrue(baseline_file.is_file())
            payload = json.loads(baseline_file.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("schema_version"), 1)
            self.assertGreaterEqual(len(payload.get("errors", [])), 2)
            # Claves normalizadas no deben filtrar ruta absoluta del tempdir
            for entry in payload["errors"]:
                self.assertNotIn(str(repo.resolve()), entry)

            # Con la misma deuda preexistente, run_check pasa (True) y reporta [BASELINED]
            buf_pass = io.StringIO()
            with redirect_stdout(buf_pass):
                pass_ok = run_check(repo, strict_tokens=True)
            self.assertTrue(pass_ok)
            self.assertIn("[BASELINED]", buf_pass.getvalue())

            # use_baseline=False vuelve al modo estricto y falla (False)
            self.assertFalse(run_check(repo, strict_tokens=True, use_baseline=False))

            # warn_only=True retorna True aunque existan errores sin baseline aplicado
            buf_warn = io.StringIO()
            with redirect_stdout(buf_warn):
                warn_ok = run_check(repo, strict_tokens=True, warn_only=True, use_baseline=False)
            self.assertTrue(warn_ok)
            self.assertIn("[WARN-ONLY]", buf_warn.getvalue())

            # Al introducir un error nuevo, run_check con baseline debe fallar (False)
            secondary_view = repo / "src" / "Views" / "SettingsView.axaml"
            secondary_view.write_text('<Border Background="#123456" />\n', encoding="utf-8")
            self.assertFalse(run_check(repo, strict_tokens=True))

            # Incluso con un error nuevo, warn_only=True retorna True
            self.assertTrue(run_check(repo, strict_tokens=True, warn_only=True))

            # --save-baseline combinado con --staged no persiste errores transitorios de staging
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "add", "src/Views/SettingsView.axaml"], cwd=repo, check=True, capture_output=True)
            self.assertTrue(run_check(repo, check_staged=True, strict_tokens=True, save_baseline=True))
            saved_payload = json.loads((repo / ".spec" / "check-baseline.json").read_text(encoding="utf-8"))
            self.assertFalse(
                any("staged" in err.lower() or "commit fantasma" in err.lower() for err in saved_payload["errors"])
            )


if __name__ == "__main__":
    unittest.main()
