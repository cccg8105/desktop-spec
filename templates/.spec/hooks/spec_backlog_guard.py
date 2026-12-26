#!/usr/bin/env python3
"""Hook PreToolUse agnostico al harness para validar compuerta de backlog desktop-spec."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

if hasattr(sys.stdin, "reconfigure"):
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PATH_ARG_KEYS = ("Path", "TargetFile", "file_path", "path", "target_file")
VALID_DECISIONS = ("allow", "deny", "ask")
VALID_FORMATS = ("antigravity", "claude", "cursor", "grok")


def _write_json_stdout(payload: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _emit(fmt: str, decision: str = "allow", reason: Optional[str] = None) -> int:
    eff_fmt = fmt if fmt in VALID_FORMATS else "antigravity"
    eff_decision = decision if decision in VALID_DECISIONS else "allow"
    clean_reason = reason.strip() if isinstance(reason, str) and reason.strip() else ""

    if eff_fmt == "claude":
        if eff_decision == "allow":
            _write_json_stdout({})
        else:
            _write_json_stdout(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": eff_decision,
                        "permissionDecisionReason": clean_reason,
                    }
                }
            )
        return 0

    if eff_fmt == "cursor":
        if eff_decision == "allow":
            _write_json_stdout({"permission": "allow"})
        else:
            _write_json_stdout(
                {
                    "permission": eff_decision,
                    "user_message": clean_reason,
                    "agent_message": clean_reason,
                }
            )
        return 0

    if eff_fmt == "grok":
        if eff_decision == "allow":
            _write_json_stdout({"decision": "allow"})
            return 0
        if eff_decision == "deny":
            if clean_reason:
                sys.stderr.write(clean_reason + "\n")
                sys.stderr.flush()
            return 2
        payload_grok: Dict[str, str] = {"decision": "ask"}
        if clean_reason:
            payload_grok["reason"] = clean_reason
        _write_json_stdout(payload_grok)
        return 0

    # Default: antigravity
    payload_agy: Dict[str, str] = {"decision": eff_decision}
    if eff_decision != "allow" and clean_reason:
        payload_agy["reason"] = clean_reason
    _write_json_stdout(payload_agy)
    return 0


def _extract_target_path(event: Dict[str, Any]) -> Optional[str]:
    arg_sources = []
    tool_call = event.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict):
            arg_sources.append(args)
    tool_input = event.get("tool_input")
    if isinstance(tool_input, dict):
        arg_sources.append(tool_input)

    for args in arg_sources:
        for key in PATH_ARG_KEYS:
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return None


def _find_project_root(event: Dict[str, Any]) -> Optional[Path]:
    candidates = []
    cwd_val = event.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        candidates.append(Path(cwd_val.strip()))
    ws_paths = event.get("workspacePaths")
    if isinstance(ws_paths, list) and ws_paths and isinstance(ws_paths[0], str):
        first_ws = ws_paths[0].strip()
        if first_ws:
            candidates.append(Path(first_ws))
    claude_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    if isinstance(claude_dir, str) and claude_dir.strip():
        candidates.append(Path(claude_dir.strip()))

    for start in candidates:
        try:
            current = start.resolve()
        except OSError:
            continue
        for directory in (current, *current.parents):
            if (directory / ".spec" / "config.yaml").is_file() or (
                directory / "docs" / "backlog" / "pending.md"
            ).is_file():
                return directory
    return None


def _resolve_cli_command(project_root: Path) -> Optional[list[str]]:
    for bin_name in ("desktop-spec", "dspec"):
        found = shutil.which(bin_name)
        if found:
            return [found]
    local_main = project_root / "cli" / "main.py"
    if local_main.is_file():
        return [sys.executable, "-B", str(local_main)]
    return None


def _parse_format(argv: list[str]) -> str:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="antigravity")
    try:
        ns, _ = parser.parse_known_args(argv)
        return str(ns.fmt)
    except SystemExit:
        return "antigravity"


def main(argv: Optional[list[str]] = None) -> int:
    fmt = _parse_format(sys.argv[1:] if argv is None else argv)
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            return _emit(fmt, "allow")
        event = json.loads(raw_input)
        if not isinstance(event, dict):
            return _emit(fmt, "allow")

        target_path = _extract_target_path(event)
        if not target_path:
            return _emit(fmt, "allow")

        project_root = _find_project_root(event)
        if not project_root:
            return _emit(fmt, "allow")

        cli_cmd = _resolve_cli_command(project_root)
        if not cli_cmd:
            return _emit(fmt, "allow")

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        proc = subprocess.run(
            [*cli_cmd, "check", "--guard-path", target_path, "--dir", str(project_root)],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=8,
            check=False,
        )
        if proc.returncode != 0:
            return _emit(fmt, "allow")

        stdout_text = (proc.stdout or "").strip()
        if not stdout_text:
            return _emit(fmt, "allow")

        parsed = json.loads(stdout_text)
        if not isinstance(parsed, dict):
            return _emit(fmt, "allow")

        decision = str(parsed.get("decision") or "allow").strip().lower()
        if decision not in VALID_DECISIONS:
            return _emit(fmt, "allow")

        reason = parsed.get("reason")
        return _emit(fmt, decision, reason if isinstance(reason, str) else None)
    except Exception:
        return _emit(fmt, "allow")


if __name__ == "__main__":
    raise SystemExit(main())
