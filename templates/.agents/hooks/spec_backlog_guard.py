#!/usr/bin/env python3
"""Hook PreToolUse agnostico al harness para validar compuerta de backlog desktop-spec."""

from __future__ import annotations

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

PATH_ARG_KEYS = ("Path", "TargetFile", "file_path", "path", "target_file")
VALID_DECISIONS = ("allow", "deny", "ask")


def _emit(decision: str = "allow", reason: Optional[str] = None) -> int:
    payload: Dict[str, str] = {"decision": decision if decision in VALID_DECISIONS else "allow"}
    if payload["decision"] != "allow" and reason and reason.strip():
        payload["reason"] = reason.strip()
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return 0


def _extract_target_path(event: Dict[str, Any]) -> Optional[str]:
    tool_call = event.get("toolCall")
    if not isinstance(tool_call, dict):
        return None
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return None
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


def main() -> int:
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            return _emit("allow")
        event = json.loads(raw_input)
        if not isinstance(event, dict):
            return _emit("allow")

        target_path = _extract_target_path(event)
        if not target_path:
            return _emit("allow")

        project_root = _find_project_root(event)
        if not project_root:
            return _emit("allow")

        cli_cmd = _resolve_cli_command(project_root)
        if not cli_cmd:
            return _emit("allow")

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
            return _emit("allow")

        stdout_text = (proc.stdout or "").strip()
        if not stdout_text:
            return _emit("allow")

        parsed = json.loads(stdout_text)
        if not isinstance(parsed, dict):
            return _emit("allow")

        decision = str(parsed.get("decision") or "allow").strip().lower()
        if decision not in VALID_DECISIONS:
            return _emit("allow")

        reason = parsed.get("reason")
        return _emit(decision, reason if isinstance(reason, str) else None)
    except Exception:
        return _emit("allow")


if __name__ == "__main__":
    raise SystemExit(main())
