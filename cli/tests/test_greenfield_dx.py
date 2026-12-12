import contextlib
import io
import json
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
from desktop_spec.commands.update_cmd import run_update


class TestGreenfieldDX(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="dspec_w8a_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_cli_parser_exposes_wave8_flags(self) -> None:
        parser = build_parser()

        upd_default = parser.parse_args(["update", "--refresh-stack"])
        self.assertTrue(upd_default.register_scaffold)
        upd_no_reg = parser.parse_args(["update", "--refresh-stack", "--no-register-scaffold"])
        self.assertFalse(upd_no_reg.register_scaffold)

        req_default = parser.parse_args(["req:new", "Abrir proyecto"])
        self.assertFalse(req_default.scaffold_specs)
        req_scaf = parser.parse_args(["req:new", "Abrir proyecto", "--scaffold-specs"])
        self.assertTrue(req_scaf.scaffold_specs)

        chk_default = parser.parse_args(["check"])
        self.assertFalse(chk_default.warn_only)
        self.assertFalse(chk_default.save_baseline)
        self.assertTrue(chk_default.use_baseline)

        chk_flags = parser.parse_args(
            ["check", "--warn-only", "--save-baseline", "--no-baseline"]
        )
        self.assertTrue(chk_flags.warn_only)
        self.assertTrue(chk_flags.save_baseline)
        self.assertFalse(chk_flags.use_baseline)

        env = dict(os.environ)
        env["PYTHONPATH"] = str(CLI_DIR)
        for subcmd, expected_flag in (
            ("update", "--no-register-scaffold"),
            ("req:new", "--scaffold-specs"),
            ("check", "--warn-only"),
            ("check", "--save-baseline"),
            ("check", "--no-baseline"),
        ):
            proc = subprocess.run(
                [sys.executable, "-m", "desktop_spec", subcmd, "--help"],
                cwd=str(CLI_DIR.parent),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )
            self.assertIn(expected_flag, proc.stdout)

    def test_init_empty_creates_provisional_marker_and_emits_3step_guide(self) -> None:
        repo = self.tmp_dir / "empty-app"
        repo.mkdir()

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run_init(target_dir=repo, harness="antigravity")
        output = buf.getvalue()

        marker = repo / ".spec" / ".initial-profile.json"
        self.assertTrue(marker.is_file())
        payload = json.loads(marker.read_text(encoding="utf-8"))
        self.assertEqual(payload["state"], "empty")
        self.assertTrue(payload["provisional"])
        self.assertEqual(payload["ecosystem"], "avalonia")

        self.assertIn("provisional 'avalonia'", output)
        self.assertIn("update --refresh-stack", output)
        self.assertIn("req:new --scaffold-specs", output)

        # El sidecar .spec/.initial-profile.json no debe romper run_check
        self.assertTrue(run_check(repo))

    def test_init_with_explicit_ecosystem_has_no_provisional_marker(self) -> None:
        repo = self.tmp_dir / "explicit-eco-app"
        repo.mkdir()

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run_init(target_dir=repo, ecosystem="rust-native", harness="antigravity")
        output = buf.getvalue()

        marker = repo / ".spec" / ".initial-profile.json"
        if marker.exists():
            payload = json.loads(marker.read_text(encoding="utf-8"))
            self.assertFalse(payload.get("provisional"))
        self.assertNotIn("provisional 'avalonia'", output)
        cfg_txt = (repo / ".spec" / "config.yaml").read_text(encoding="utf-8")
        self.assertIn('name: "rust-native"', cfg_txt)

    def test_update_refresh_stack_rehydrates_docs_registers_scaffold_and_passes_staged(self) -> None:
        repo = self.tmp_dir / "rust-greenfield"
        repo.mkdir()

        run_init(target_dir=repo, harness="antigravity")
        subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo), check=True)

        # Simular scaffold posterior con cargo init + slint
        (repo / "Cargo.toml").write_text(
            '[package]\nname = "rust_greenfield"\nversion = "0.1.0"\n\n[dependencies]\nslint = "1.8"\n',
            encoding="utf-8",
        )
        src_dir = repo / "src"
        src_dir.mkdir(parents=True, exist_ok=True)
        (src_dir / "main.rs").write_text("fn main() {}\n", encoding="utf-8")

        # dry-run no debe escribir ni borrar marcador provisional
        self.assertTrue(run_update(repo, harness="antigravity", refresh_stack=True, dry_run=True))
        self.assertTrue((repo / ".spec" / ".initial-profile.json").is_file())
        self.assertIn(
            'name: "avalonia"',
            (repo / ".spec" / "config.yaml").read_text(encoding="utf-8"),
        )

        # Ejecucion real
        self.assertTrue(run_update(repo, harness="antigravity", refresh_stack=True))
        self.assertFalse((repo / ".spec" / ".initial-profile.json").exists())

        cfg_txt = (repo / ".spec" / "config.yaml").read_text(encoding="utf-8")
        self.assertIn('name: "rust-native"', cfg_txt)
        self.assertIn('manifest_file: "Cargo.toml"', cfg_txt)

        for rel_doc in (
            "docs/technical/tech-stack.md",
            "docs/technical/modular-architecture.md",
            "docs/technical/windowing-and-os-contracts.md",
            "docs/technical/index.md",
            "docs/backlog/pending.md",
            "docs/backlog/changelog.md",
            "docs/backlog/versioning-strategy.md",
        ):
            txt = (repo / rel_doc).read_text(encoding="utf-8")
            self.assertNotIn("Avalonia UI", txt, msg=f"Residual Avalonia UI en {rel_doc}")
            self.assertNotIn("Avalonia.Headless", txt, msg=f"Residual Avalonia.Headless en {rel_doc}")
            self.assertNotIn("App.csproj", txt, msg=f"Residual App.csproj en {rel_doc}")
            self.assertNotIn("app.csproj", txt, msg=f"Residual app.csproj en {rel_doc}")
            self.assertNotIn("xUnit", txt, msg=f"Residual xUnit en {rel_doc}")
            self.assertNotIn("`avalonia`", txt, msg=f"Residual `avalonia` en {rel_doc}")
            self.assertNotIn("src/Views", txt, msg=f"Residual src/Views en {rel_doc}")

        # tokens-and-themes.md conserva su seccion de mapeo XAML de referencia
        tokens_txt = (repo / "docs" / "design" / "tokens-and-themes.md").read_text(encoding="utf-8")
        self.assertIn("XAML `ResourceDictionary`", tokens_txt)

        pending_txt = (repo / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertIn("### [REQ-DESK-CORE-001]", pending_txt)
        self.assertIn("`packaging-infra`", pending_txt)
        self.assertIn("`Cargo.toml` [NEW]", pending_txt)
        self.assertIn("`src/main.rs` [NEW]", pending_txt)

        # Hacer git add de todo el scaffold y verificar que --staged pasa sin falsos positivos
        subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
        self.assertTrue(run_check(repo, check_staged=True))

    def test_update_refresh_stack_no_register_scaffold_skips_req(self) -> None:
        repo = self.tmp_dir / "electron-no-reg"
        repo.mkdir()

        run_init(target_dir=repo, harness="antigravity")

        (repo / "package.json").write_text(
            json.dumps(
                {
                    "name": "electron-no-reg",
                    "version": "0.2.0",
                    "dependencies": {"electron": "^32.0.0"},
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        main_dir = repo / "src" / "main"
        main_dir.mkdir(parents=True, exist_ok=True)
        (main_dir / "index.ts").write_text("console.log('ready');\n", encoding="utf-8")

        ok = run_update(
            repo,
            harness="antigravity",
            refresh_stack=True,
            register_scaffold=False,
        )
        self.assertTrue(ok)
        self.assertFalse((repo / ".spec" / ".initial-profile.json").exists())
        self.assertIn(
            'name: "electron"',
            (repo / ".spec" / "config.yaml").read_text(encoding="utf-8"),
        )
        pending_txt = (repo / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertNotIn("### [REQ-DESK-CORE-001]", pending_txt)

    def test_new_req_scaffold_specs_creates_valid_drafts_and_never_overwrites(self) -> None:
        repo = self.tmp_dir / "scaffold-specs-app"
        repo.mkdir()
        (repo / "Cargo.toml").write_text(
            '[package]\nname = "scaffold_specs_app"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )
        run_init(target_dir=repo, harness="antigravity")

        req_id = run_new_req(
            project_root=repo,
            title="Gestionar proyectos recientes",
            module="core",
            scope="full-module",
            scaffold_specs=True,
            with_change_spec=True,
        )
        self.assertEqual(req_id, "REQ-DESK-CORE-001")

        uf_path = repo / "docs" / "functional" / "user-flows" / "UF-CORE-001-gestionar-proyectos-recientes.md"
        uc_path = repo / "docs" / "functional" / "use-cases" / "UC-CORE-001-gestionar-proyectos-recientes.md"
        self.assertTrue(uf_path.is_file())
        self.assertTrue(uc_path.is_file())

        uf_txt = uf_path.read_text(encoding="utf-8")
        uc_txt = uc_path.read_text(encoding="utf-8")
        self.assertIn("id: UF-CORE-001", uf_txt)
        self.assertIn("requirement: REQ-DESK-CORE-001", uf_txt)
        self.assertIn("status: Borrador", uf_txt)
        self.assertIn('invokes_use_case: "UC-CORE-001"', uf_txt)
        self.assertNotIn("[MODULO]", uf_txt)
        self.assertNotIn("YYYY-MM-DD", uf_txt)

        self.assertIn("id: UC-CORE-001", uc_txt)
        self.assertIn("requirement: REQ-DESK-CORE-001", uc_txt)
        self.assertIn("status: Borrador", uc_txt)
        self.assertNotIn("[MODULO]", uc_txt)
        self.assertNotIn("YYYY-MM-DD", uc_txt)

        # Debe pasar desktop-spec check completo sin errores
        self.assertTrue(run_check(repo))

        # No debe sobrescribir archivos UF/UC existentes
        custom_uf = repo / "docs" / "functional" / "user-flows" / "UF-CORE-002-custom-flow.md"
        custom_uf_content = """---
id: UF-CORE-002
title: Flujo personalizado existente
module: core
actor: Operador Local
window_target: MainWindow
entry_trigger: Atajo personalizado
status: Activo
invokes_use_case: UC-CORE-002
accessibility:
  focus_management: Foco en panel custom
  os_accessibility_roles: Role custom nativo
  keyboard_navigation: Tab y Enter en panel custom
---

# UF-CORE-002: Flujo personalizado existente

<!-- CUSTOM_SENTINEL_PRESERVED -->

- **Modulo:** `core`
- **Actor Principal:** `Operador Local`
- **Ventana / Vista Destino:** `MainWindow`
- **Disparador de Entrada:** `Atajo personalizado`
- **Caso de Uso Delegado:** `UC-CORE-002`

```mermaid
flowchart LR
    A[Inicio] --> B[Fin]
```

## 4. Matriz de Estados de Interfaz

| Estado | Disparador | Feedback |
| :--- | :--- | :--- |
| `Ready` | Inicio | Panel custom activo |

## 6. Accesibilidad Nativa
- **Foco Inicial:** Foco en panel custom
- **Roles de Accesibilidad:** Role custom nativo
- **Navegacion por Teclado:** Tab y Enter en panel custom
"""
        custom_uf.write_text(custom_uf_content, encoding="utf-8")

        req_id2 = run_new_req(
            project_root=repo,
            title="Flujo personalizado existente",
            module="core",
            scope="full-module",
            uf_ref="docs/functional/user-flows/UF-CORE-002-custom-flow.md",
            scaffold_specs=True,
            with_change_spec=True,
        )
        self.assertEqual(req_id2, "REQ-DESK-CORE-002")
        self.assertEqual(custom_uf.read_text(encoding="utf-8"), custom_uf_content)
        self.assertTrue(
            (repo / "docs" / "functional" / "use-cases" / "UC-CORE-002-flujo-personalizado-existente.md").is_file()
        )
        self.assertTrue(run_check(repo))

    def test_brownfield_without_initial_marker_does_not_inject_core_001(self) -> None:
        repo = self.tmp_dir / "brownfield-no-marker"
        repo.mkdir(parents=True)
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "legacy"\nversion = "0.4.0"\ndependencies = ["PySide6"]\n',
            encoding="utf-8",
        )
        (repo / "src").mkdir()
        (repo / "src" / "main_window.py").write_text("print('legacy')\n", encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()):
            run_init(target_dir=repo, harness="antigravity")

        self.assertFalse((repo / ".spec" / ".initial-profile.json").exists())

        with contextlib.redirect_stdout(io.StringIO()):
            ok = run_update(target_dir=repo, refresh_stack=True)
        self.assertTrue(ok)

        pending_txt = (repo / "docs" / "backlog" / "pending.md").read_text(encoding="utf-8")
        self.assertNotIn("REQ-DESK-CORE-001", pending_txt)


if __name__ == "__main__":
    unittest.main()
