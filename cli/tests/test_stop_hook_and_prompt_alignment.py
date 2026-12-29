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
SHARED_STOP_SCRIPT = ROOT_DIR / "templates" / ".spec" / "hooks" / "spec_stop_check.py"
AGY_STOP_SCRIPT = ROOT_DIR / "templates" / ".agents" / "hooks" / "spec_stop_check.py"

if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))

from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.update_cmd import run_update
from desktop_spec.common import read_config_settings

ALIGNED_PROMPT_FILES = (
    "agent-prompts/AGENTS.md",
    "agent-prompts/commands/04_execute_requirement.md",
    "templates/.spec/skills/desktop-spec/SKILL.md",
    "harnesses/antigravity/rules/desktop-spec.md",
    "harnesses/claude/CLAUDE.md",
    "harnesses/cursor/rules/desktop-spec.mdc",
    "harnesses/windsurf/.windsurfrules",
    "templates/.claude/commands/desk-resolve.md",
    "templates/.windsurf/workflows/desk-execute.md",
)

REQUIRED_ALIGNMENT_MARKERS = (
    "sync",
    "check",
    "[x]",
    "Pre-Resolve",
    "resolve",
    "/code-review",
    "graphify update",
    "graphify-out/",
)


def _write_config(root: Path, stop_enabled: str = "true") -> None:
    cfg = root / ".spec" / "config.yaml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        f"""framework: desktop-spec
version: "1.2.0"
project_name: "stop-hook-test"

hooks:
  pre_tool_use_mode: deny
  stop_check_enabled: {stop_enabled}
""",
        encoding="utf-8",
    )


def _install_fake_cli_bridge(root: Path, exit_code: int, message: str = "") -> None:
    bridge = root / "cli" / "main.py"
    bridge.parent.mkdir(parents=True, exist_ok=True)
    bridge.write_text(
        "import sys\n"
        f"msg = {message!r}\n"
        "if msg:\n"
        "    sys.stdout.write(msg + '\\n')\n"
        f"raise SystemExit({exit_code})\n",
        encoding="utf-8",
    )


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    snap: dict[str, bytes] = {}
    for item in sorted(root.rglob("*")):
        if item.is_file():
            snap[item.relative_to(root).as_posix()] = item.read_bytes()
    return snap


def _build_base_event(fmt: str, root: Path) -> dict:
    if fmt == "antigravity":
        return {
            "cwd": str(root),
            "workspacePaths": [str(root)],
            "terminationReason": "NO_TOOL_CALL",
            "continuationActive": False,
        }
    if fmt in ("claude", "grok"):
        return {
            "cwd": str(root),
            "stop_hook_active": False,
            "continuationActive": False,
        }
    return {
        "cwd": str(root),
        "status": "completed",
        "loop_count": 0,
        "stop_hook_active": False,
    }


class TestStopHookAndPromptAlignment(unittest.TestCase):
    """Pruebas del hook Stop multi-harness, merges JSON y alineacion del flujo de 12 pasos."""

    def test_stop_hook_scripts_are_byte_identical_and_lf_only(self) -> None:
        self.assertTrue(SHARED_STOP_SCRIPT.is_file())
        self.assertTrue(AGY_STOP_SCRIPT.is_file())
        shared_bytes = SHARED_STOP_SCRIPT.read_bytes()
        agy_bytes = AGY_STOP_SCRIPT.read_bytes()
        self.assertEqual(shared_bytes, agy_bytes)
        self.assertNotIn(b"\r\n", shared_bytes)

    def test_read_config_settings_parses_stop_check_enabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_config(root, "true")
            self.assertIs(read_config_settings(root)["hooks"]["stop_check_enabled"], True)

            _write_config(root, "false")
            self.assertIs(read_config_settings(root)["hooks"]["stop_check_enabled"], False)

            _write_config(root, "off")
            self.assertIs(read_config_settings(root)["hooks"]["stop_check_enabled"], False)

    def test_stop_hook_e2e_all_formats_clean_fail_disabled_invalid_and_unknown_flags(self) -> None:
        formats = ("antigravity", "claude", "cursor", "grok")
        for fmt in formats:
            with self.subTest(fmt=fmt):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _write_config(root, "true")
                    _install_fake_cli_bridge(root, 0, "[OK] check limpio")

                    env = os.environ.copy()
                    env["PYTHONDONTWRITEBYTECODE"] = "1"
                    env["PATH"] = ""
                    cmd = [sys.executable, "-B", str(SHARED_STOP_SCRIPT), "--format", fmt]

                    # 1. Clean project -> {} exit 0
                    ok_proc = subprocess.run(
                        cmd,
                        input=json.dumps(_build_base_event(fmt, root)),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    self.assertEqual(ok_proc.returncode, 0, msg=ok_proc.stderr)
                    self.assertEqual(json.loads(ok_proc.stdout), {})

                    # 2. Broken spec -> harness-specific response
                    _install_fake_cli_bridge(root, 1, "[ERROR] Frontmatter invalido en UC-CORE-001.md")
                    fail_proc = subprocess.run(
                        cmd,
                        input=json.dumps(_build_base_event(fmt, root)),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    if fmt == "grok":
                        self.assertEqual(fail_proc.returncode, 2)
                        self.assertEqual(fail_proc.stdout.strip(), "")
                        self.assertIn("UC-CORE-001.md", fail_proc.stderr)
                    elif fmt == "claude":
                        self.assertEqual(fail_proc.returncode, 0)
                        payload = json.loads(fail_proc.stdout)
                        self.assertEqual(payload["decision"], "block")
                        self.assertIn("UC-CORE-001.md", payload["reason"])
                    elif fmt == "cursor":
                        self.assertEqual(fail_proc.returncode, 0)
                        payload = json.loads(fail_proc.stdout)
                        self.assertIn("followup_message", payload)
                        self.assertIn("UC-CORE-001.md", payload["followup_message"])
                    else:
                        self.assertEqual(fail_proc.returncode, 0)
                        payload = json.loads(fail_proc.stdout)
                        self.assertEqual(payload["decision"], "continue")
                        self.assertIn("UC-CORE-001.md", payload["reason"])

                    # 3. stop_check_enabled: false -> {} exit 0
                    _write_config(root, "false")
                    off_proc = subprocess.run(
                        cmd,
                        input=json.dumps(_build_base_event(fmt, root)),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    self.assertEqual(off_proc.returncode, 0)
                    self.assertEqual(json.loads(off_proc.stdout), {})

                    # 4. Invalid JSON -> fail-open {} exit 0
                    _write_config(root, "true")
                    bad_json_proc = subprocess.run(
                        cmd,
                        input="{not-valid-json",
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    self.assertEqual(bad_json_proc.returncode, 0)
                    self.assertEqual(json.loads(bad_json_proc.stdout), {})

                    # 5. Unknown flags / invalid --format -> never exit 2
                    unknown_proc = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            str(SHARED_STOP_SCRIPT),
                            "--format",
                            "unknown-harness",
                            "--unexpected-flag",
                            "123",
                        ],
                        input="",
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    self.assertEqual(unknown_proc.returncode, 0)
                    self.assertEqual(json.loads(unknown_proc.stdout), {})

    def test_stop_hook_anti_loop_guards(self) -> None:
        cases = (
            ("antigravity", {"continuationActive": True, "terminationReason": "NO_TOOL_CALL"}),
            ("antigravity", {"continuationActive": False, "terminationReason": "USER_CANCELED"}),
            ("claude", {"stop_hook_active": True}),
            ("claude", {"continuationActive": True}),
            ("grok", {"stop_hook_active": True}),
            ("grok", {"continuationActive": True}),
            ("cursor", {"status": "aborted", "loop_count": 0}),
            ("cursor", {"status": "error", "loop_count": 0}),
            ("cursor", {"status": "completed", "loop_count": 1}),
            ("cursor", {"status": "completed", "loop_count": "2"}),
            ("cursor", {"status": "completed", "stop_hook_active": True}),
        )
        for fmt, override in cases:
            with self.subTest(fmt=fmt, override=override):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _write_config(root, "true")
                    _install_fake_cli_bridge(root, 1, "[ERROR] must not trigger")

                    event = _build_base_event(fmt, root)
                    event.update(override)

                    env = os.environ.copy()
                    env["PYTHONDONTWRITEBYTECODE"] = "1"
                    env["PATH"] = ""
                    proc = subprocess.run(
                        [sys.executable, "-B", str(SHARED_STOP_SCRIPT), "--format", fmt],
                        input=json.dumps(event),
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        env=env,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    self.assertEqual(json.loads(proc.stdout), {})

    def test_safe_merge_all_four_harnesses_includes_stop_hook_and_preserves_foreign(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Antigravity
            agy_root = Path(tmp) / "agy"
            _write_config(agy_root, "true")
            (agy_root / "docs" / "backlog").mkdir(parents=True, exist_ok=True)
            agy_hooks = agy_root / ".agents" / "hooks.json"
            agy_hooks.parent.mkdir(parents=True, exist_ok=True)
            agy_foreign = {"foreign-hook": {"PostToolUse": []}}
            agy_hooks.write_text(json.dumps(agy_foreign, indent=2), encoding="utf-8")

            snap = _snapshot_tree(agy_root)
            run_update(agy_root, harness="antigravity", dry_run=True)
            self.assertEqual(snap, _snapshot_tree(agy_root))

            run_update(agy_root, harness="antigravity", dry_run=False)
            agy_data = json.loads(agy_hooks.read_text(encoding="utf-8"))
            self.assertIn("foreign-hook", agy_data)
            self.assertIn("PreToolUse", agy_data["desktop-spec-backlog-guard"])
            self.assertIn("Stop", agy_data["desktop-spec-backlog-guard"])
            self.assertIn(
                "spec_stop_check.py --format antigravity",
                agy_data["desktop-spec-backlog-guard"]["Stop"][0]["command"],
            )
            self.assertTrue((agy_root / ".agents" / "hooks" / "spec_stop_check.py").is_file())

            # Claude Code
            claude_root = Path(tmp) / "claude"
            _write_config(claude_root, "true")
            (claude_root / "docs" / "backlog").mkdir(parents=True, exist_ok=True)
            claude_settings = claude_root / ".claude" / "settings.json"
            claude_settings.parent.mkdir(parents=True, exist_ok=True)
            claude_initial = {
                "permissions": {"allow": ["Read"]},
                "env": {"DEBUG": "1"},
                "mcpServers": {"ctx": {"command": "node"}},
                "hooks": {
                    "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo pre"}]}],
                    "Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "echo stop"}]}],
                },
            }
            claude_settings.write_text(json.dumps(claude_initial, indent=2), encoding="utf-8")

            snap = _snapshot_tree(claude_root)
            run_update(claude_root, harness="claude", dry_run=True)
            self.assertEqual(snap, _snapshot_tree(claude_root))

            run_update(claude_root, harness="claude", dry_run=False)
            claude_data = json.loads(claude_settings.read_text(encoding="utf-8"))
            self.assertEqual(claude_data["permissions"], claude_initial["permissions"])
            self.assertEqual(claude_data["env"], claude_initial["env"])
            self.assertEqual(claude_data["mcpServers"], claude_initial["mcpServers"])
            self.assertEqual(len(claude_data["hooks"]["PreToolUse"]), 2)
            self.assertEqual(len(claude_data["hooks"]["Stop"]), 2)
            self.assertIn(
                "spec_stop_check.py --format claude",
                claude_data["hooks"]["Stop"][1]["hooks"][0]["command"],
            )
            self.assertTrue((claude_root / ".spec" / "hooks" / "spec_stop_check.py").is_file())

            # Idempotent re-run
            run_update(claude_root, harness="claude", dry_run=False)
            claude_again = json.loads(claude_settings.read_text(encoding="utf-8"))
            self.assertEqual(len(claude_again["hooks"]["PreToolUse"]), 2)
            self.assertEqual(len(claude_again["hooks"]["Stop"]), 2)

            # Cursor
            cursor_root = Path(tmp) / "cursor"
            _write_config(cursor_root, "true")
            (cursor_root / "docs" / "backlog").mkdir(parents=True, exist_ok=True)
            cursor_hooks = cursor_root / ".cursor" / "hooks.json"
            cursor_hooks.parent.mkdir(parents=True, exist_ok=True)
            cursor_initial = {
                "hooks": {
                    "preToolUse": [{"matcher": "Shell", "command": "echo pre", "timeout": 5}],
                    "stop": [{"command": "echo stop", "timeout": 5}],
                }
            }
            cursor_hooks.write_text(json.dumps(cursor_initial, indent=2), encoding="utf-8")

            snap = _snapshot_tree(cursor_root)
            run_update(cursor_root, harness="cursor", dry_run=True)
            self.assertEqual(snap, _snapshot_tree(cursor_root))

            run_update(cursor_root, harness="cursor", dry_run=False)
            cursor_data = json.loads(cursor_hooks.read_text(encoding="utf-8"))
            self.assertEqual(cursor_data.get("version"), 1)
            self.assertEqual(len(cursor_data["hooks"]["preToolUse"]), 2)
            self.assertEqual(len(cursor_data["hooks"]["stop"]), 2)
            self.assertIn(
                "spec_stop_check.py --format cursor",
                cursor_data["hooks"]["stop"][1]["command"],
            )
            self.assertTrue((cursor_root / ".spec" / "hooks" / "spec_stop_check.py").is_file())

            # Idempotent re-run
            run_update(cursor_root, harness="cursor", dry_run=False)
            cursor_again = json.loads(cursor_hooks.read_text(encoding="utf-8"))
            self.assertEqual(len(cursor_again["hooks"]["preToolUse"]), 2)
            self.assertEqual(len(cursor_again["hooks"]["stop"]), 2)

            # Grok Build
            grok_root = Path(tmp) / "grok"
            grok_root.mkdir()
            run_init(grok_root, harness="grok", versioning="semver")
            grok_hooks = grok_root / ".grok" / "hooks" / "desktop-spec-backlog-guard.json"
            grok_data = json.loads(grok_hooks.read_text(encoding="utf-8"))
            self.assertIn("PreToolUse", grok_data["hooks"])
            self.assertIn("Stop", grok_data["hooks"])
            self.assertIn(
                "spec_stop_check.py --format grok",
                grok_data["hooks"]["Stop"][0]["hooks"][0]["command"],
            )
            self.assertTrue((grok_root / ".spec" / "hooks" / "spec_stop_check.py").is_file())

    def test_prompts_skills_harnesses_and_commands_aligned_anti_doc_drift(self) -> None:
        missing: list[tuple[str, str]] = []
        for rel_path in ALIGNED_PROMPT_FILES:
            full_path = ROOT_DIR / rel_path
            self.assertTrue(full_path.is_file(), msg=f"Falta archivo esperado: {rel_path}")
            content = full_path.read_text(encoding="utf-8")
            for marker in REQUIRED_ALIGNMENT_MARKERS:
                if marker not in content:
                    missing.append((rel_path, marker))

        self.assertEqual(
            missing,
            [],
            msg=f"Faltan marcadores obligatorios del flujo de 12 pasos: {missing}",
        )

        # Verificar orden corregido 3 -> 4 (pending.md antes de Spec-First) en Antigravity y Cursor
        for rel_path in (
            "harnesses/antigravity/rules/desktop-spec.md",
            "harnesses/cursor/rules/desktop-spec.mdc",
        ):
            text = (ROOT_DIR / rel_path).read_text(encoding="utf-8")
            idx_req = text.find("`3.` Registrar `REQ-DESK-*`")
            idx_test = text.find("`4.` Pruebas *Spec-First*")
            self.assertNotEqual(idx_req, -1, msg=f"No se encontro paso 3 en {rel_path}")
            self.assertNotEqual(idx_test, -1, msg=f"No se encontro paso 4 en {rel_path}")
            self.assertLess(
                idx_req,
                idx_test,
                msg=f"Orden invertido en {rel_path}: paso 3 debe preceder a paso 4",
            )


if __name__ == "__main__":
    unittest.main()
