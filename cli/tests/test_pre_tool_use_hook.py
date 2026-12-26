from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
CLI_DIR = ROOT_DIR / "cli"
CLI_MAIN = CLI_DIR / "main.py"
GUARD_SCRIPT = ROOT_DIR / "templates" / ".agents" / "hooks" / "spec_backlog_guard.py"

if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.commands.check_cmd import evaluate_guard_path
from desktop_spec.commands.update_cmd import run_update


def _write_config(root: Path, hook_mode: str = "deny") -> None:
    cfg_path = root / ".spec" / "config.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        f"""framework: desktop-spec
version: "1.2.0"
project_name: "hook-test-app"

hooks:
  pre_tool_use_mode: {hook_mode}
""",
        encoding="utf-8",
    )


def _write_pending(root: Path, content: str) -> None:
    pending_path = root / "docs" / "backlog" / "pending.md"
    pending_path.parent.mkdir(parents=True, exist_ok=True)
    pending_path.write_text(content, encoding="utf-8")


def _make_req_block(
    req_id: str = "REQ-DESK-CORE-001",
    target_version: str = "v0.2.0",
    artifact: str = "src/Modules/Core/Service.cs",
    action: str = "MODIFY",
) -> str:
    ver_line = (
        f"- **Versión Objetivo:** `{target_version}`"
        if target_version != ""
        else "- **Versión Objetivo:** "
    )
    return f"""# Backlog Pendiente

## Milestone {target_version or 'v0.2.0'}

### [{req_id}] Servicio principal
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Alcance (Scope):** `domain-only`
{ver_line}
- **Flujos UX (`UF-*`):** `N/A`
- **Casos de Uso (`UC-*`):** `docs/functional/use-cases/UC-CORE-001.md`
- **Referencias Técnicas:** `docs/technical/modular-architecture.md`
- **Módulos Afectados:** `core`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `{artifact}` [{action}]

#### Criterios de Aceptación:
- [ ] Compila y pasa pruebas.
"""


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    snap: dict[str, bytes] = {}
    for item in sorted(root.rglob("*")):
        if item.is_file():
            snap[item.relative_to(root).as_posix()] = item.read_bytes()
    return snap


class TestPreToolUseHook(unittest.TestCase):
    """Pruebas unitarias y E2E para la compuerta PreToolUse de backlog."""

    def test_non_source_files_are_allowed_without_backlog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            for rel in (
                "docs/backlog/pending.md",
                "docs/functional/use-cases/UC-CORE-001.md",
                ".agents/hooks.json",
                ".agents/hooks/spec_backlog_guard.py",
                "README.md",
            ):
                res = evaluate_guard_path(root, rel)
                self.assertEqual(res, {"decision": "allow"}, msg=f"Debio permitir {rel}")

    def test_source_file_outside_project_root_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            root = Path(tmp)
            _write_config(root, "deny")
            outside = Path(other) / "Outside.cs"
            res = evaluate_guard_path(root, str(outside))
            self.assertEqual(res, {"decision": "allow"})

    def test_source_file_with_no_active_req_is_denied_with_req_new_guidance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            _write_pending(
                root,
                """# Backlog Pendiente

```markdown
### [REQ-DESK-EXAMPLE-001] Ejemplo comentado
- **Versión Objetivo:** `v0.2.0`
- `src/Modules/Core/Service.cs` [MODIFY]
```
""",
            )
            res = evaluate_guard_path(root, "src/Modules/Core/Service.cs")
            self.assertEqual(res["decision"], "deny")
            self.assertIn("req:new", res["reason"])
            self.assertIn("REQ-DESK-*", res["reason"])
            self.assertNotIn("--title", res["reason"])

    def test_source_file_not_listed_in_active_req_boundaries_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            _write_pending(
                root,
                _make_req_block(
                    req_id="REQ-DESK-CORE-007",
                    target_version="v0.3.0",
                    artifact="src/Modules/Core/Other.cs",
                ),
            )
            res = evaluate_guard_path(root, r"src\Modules\Core\Unlisted.cs")
            self.assertEqual(res["decision"], "deny")
            self.assertIn("REQ-DESK-CORE-007", res["reason"])
            self.assertIn("Fronteras y Artefactos", res["reason"])
            self.assertIn("src/Modules/Core/Unlisted.cs", res["reason"])

    def test_matching_req_with_missing_or_invalid_target_version_is_denied(self) -> None:
        for bad_version in ("", "TBD", "vX.Y.Z"):
            with self.subTest(bad_version=bad_version):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _write_config(root, "deny")
                    _write_pending(
                        root,
                        _make_req_block(
                            req_id="REQ-DESK-CORE-009",
                            target_version=bad_version,
                            artifact="src/Modules/Core/Service.cs",
                        ),
                    )
                    res = evaluate_guard_path(root, "src/Modules/Core/Service.cs")
                    self.assertEqual(res["decision"], "deny")
                    self.assertIn("REQ-DESK-CORE-009", res["reason"])
                    self.assertIn("SemVer", res["reason"])

    def test_matching_req_with_valid_semver_version_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            _write_pending(
                root,
                _make_req_block(
                    req_id="REQ-DESK-CORE-001",
                    target_version="v0.2.0",
                    artifact="src/Modules/Core/Service.cs",
                ),
            )
            res = evaluate_guard_path(root, "src/Modules/Core/Service.cs")
            self.assertEqual(res, {"decision": "allow"})

    def test_hook_mode_config_ask_off_and_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "ask")
            _write_pending(root, "# Backlog Pendiente\n")

            res_ask = evaluate_guard_path(root, "src/App.cs")
            self.assertEqual(res_ask["decision"], "ask")
            self.assertIn("reason", res_ask)

            res_override_deny = evaluate_guard_path(root, "src/App.cs", hook_mode="deny")
            self.assertEqual(res_override_deny["decision"], "deny")

            res_override_off = evaluate_guard_path(root, "src/App.cs", hook_mode="off")
            self.assertEqual(res_override_off, {"decision": "allow"})

            _write_config(root, "off")
            res_off = evaluate_guard_path(root, "src/App.cs")
            self.assertEqual(res_off, {"decision": "allow"})

            res_override_ask = evaluate_guard_path(root, "src/App.cs", hook_mode="ask")
            self.assertEqual(res_override_ask["decision"], "ask")

    def test_cli_guard_path_flag_and_hook_mode_override_subprocess(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            _write_pending(root, "# Backlog Pendiente\n")

            env = os.environ.copy()
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CLI_MAIN),
                    "check",
                    "--guard-path",
                    "src/Main.py",
                    "--hook-mode",
                    "ask",
                    "--dir",
                    str(root),
                ],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["decision"], "ask")
            self.assertIn("reason", payload)

    def test_guard_script_e2e_deny_allow_and_fail_open_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            _write_pending(root, "# Backlog Pendiente\n")

            # Bridge local cli/main.py pointing to the repo's desktop_spec package
            bridge = root / "cli" / "main.py"
            bridge.parent.mkdir(parents=True, exist_ok=True)
            bridge.write_text(
                f"import sys\n"
                f"sys.path.insert(0, {str(CLI_DIR)!r})\n"
                f"from desktop_spec.__main__ import main\n"
                f"main()\n",
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            env["PATH"] = ""

            # 1. Invalid JSON -> fail-open allow, exit 0
            bad_proc = subprocess.run(
                [sys.executable, "-B", str(GUARD_SCRIPT)],
                input="{not-valid-json",
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(bad_proc.returncode, 0)
            self.assertEqual(json.loads(bad_proc.stdout), {"decision": "allow"})

            # 2. Source file without active REQ -> deny with reason, exit 0
            deny_event = {
                "cwd": str(root),
                "workspacePaths": [str(root)],
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": str(root / "src" / "Modules" / "Core" / "Service.cs")},
                },
            }
            deny_proc = subprocess.run(
                [sys.executable, "-B", str(GUARD_SCRIPT)],
                input=json.dumps(deny_event),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(deny_proc.returncode, 0, msg=deny_proc.stderr)
            deny_out = json.loads(deny_proc.stdout)
            self.assertEqual(set(deny_out.keys()), {"decision", "reason"})
            self.assertEqual(deny_out["decision"], "deny")
            self.assertIn("req:new", deny_out["reason"])

            # 3. Add valid REQ with SemVer version -> allow without reason, exit 0
            _write_pending(
                root,
                _make_req_block(
                    req_id="REQ-DESK-CORE-001",
                    target_version="v0.2.0",
                    artifact="src/Modules/Core/Service.cs",
                ),
            )
            allow_proc = subprocess.run(
                [sys.executable, "-B", str(GUARD_SCRIPT)],
                input=json.dumps(deny_event),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(allow_proc.returncode, 0, msg=allow_proc.stderr)
            self.assertEqual(json.loads(allow_proc.stdout), {"decision": "allow"})

    def test_update_hooks_json_merge_preserves_user_hooks_and_enabled_false(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            (root / "docs" / "backlog").mkdir(parents=True, exist_ok=True)
            hooks_file = root / ".agents" / "hooks.json"
            hooks_file.parent.mkdir(parents=True, exist_ok=True)
            initial_hooks = {
                "my-custom-hook": {
                    "PostToolUse": [
                        {
                            "matcher": "run_command",
                            "hooks": [{"type": "command", "command": "echo ok"}],
                        }
                    ]
                },
                "desktop-spec-backlog-guard": {
                    "enabled": False,
                    "PreToolUse": [],
                },
            }
            hooks_file.write_text(json.dumps(initial_hooks, indent=2), encoding="utf-8")

            # Dry-run must make zero disk changes
            before_snap = _snapshot_tree(root)
            run_update(root, harness="antigravity", dry_run=True)
            after_snap = _snapshot_tree(root)
            self.assertEqual(before_snap, after_snap)

            # Real update merges managed key preserving foreign hook & enabled: false
            run_update(root, harness="antigravity", dry_run=False)
            merged = json.loads(hooks_file.read_text(encoding="utf-8"))
            self.assertIn("my-custom-hook", merged)
            self.assertEqual(merged["my-custom-hook"], initial_hooks["my-custom-hook"])
            self.assertIn("desktop-spec-backlog-guard", merged)
            self.assertIs(merged["desktop-spec-backlog-guard"].get("enabled"), False)
            self.assertIn("PreToolUse", merged["desktop-spec-backlog-guard"])
            self.assertTrue((root / ".agents" / "hooks" / "spec_backlog_guard.py").is_file())

    def test_update_hooks_json_invalid_json_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "deny")
            (root / "docs" / "backlog").mkdir(parents=True, exist_ok=True)
            hooks_file = root / ".agents" / "hooks.json"
            hooks_file.parent.mkdir(parents=True, exist_ok=True)
            broken = "{ invalid json !!"
            hooks_file.write_text(broken, encoding="utf-8")

            run_update(root, harness="antigravity", dry_run=False)
            self.assertEqual(hooks_file.read_text(encoding="utf-8"), broken)


if __name__ == "__main__":
    unittest.main()
