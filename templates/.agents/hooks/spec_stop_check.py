#!/usr/bin/env python3
"""Hook Stop agnostico al harness para validar desktop-spec check al cierre de turno."""

from __future__ import annotations

import json
import os
import re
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

VALID_FORMATS = ("antigravity", "claude", "cursor", "grok")
FALSE_VALUES = ("false", "off", "no", "0")
MAX_SUMMARY_CHARS = 1200


def _write_json_stdout(payload: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _emit_allow() -> int:
    _write_json_stdout({})
    return 0


def _emit_fail(fmt: str, summary: str) -> int:
    eff_fmt = fmt if fmt in VALID_FORMATS else "antigravity"
    clean_summary = summary.strip() if isinstance(summary, str) else ""
    if not clean_summary:
        clean_summary = "desktop-spec check failed. Run dspec check to inspect errors."

    if eff_fmt == "claude":
        _write_json_stdout({"decision": "block", "reason": clean_summary})
        return 0

    if eff_fmt == "cursor":
        _write_json_stdout({"followup_message": clean_summary})
        return 0

    if eff_fmt == "grok":
        sys.stderr.write(clean_summary + "\n")
        sys.stderr.flush()
        return 2

    # Default: antigravity
    _write_json_stdout({"decision": "continue", "reason": clean_summary})
    return 0


def _parse_format(argv: list[str]) -> str:
    """Parsea --format de forma segura sin salir nunca con codigo 2."""
    fmt = "antigravity"
    idx = 0
    while idx < len(argv):
        arg = argv[idx]
        if arg == "--format" and idx + 1 < len(argv):
            candidate = argv[idx + 1].strip().lower()
            if candidate in VALID_FORMATS:
                fmt = candidate
            idx += 2
            continue
        if arg.startswith("--format="):
            candidate = arg.split("=", 1)[1].strip().lower()
            if candidate in VALID_FORMATS:
                fmt = candidate
        idx += 1
    return fmt


def _safe_loop_count(value: Any) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if value is None or value == "":
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _should_skip_anti_loop(fmt: str, event: Dict[str, Any]) -> bool:
    if fmt == "antigravity":
        if event.get("continuationActive") is True:
            return True
        if event.get("terminationReason") not in (None, "", "NO_TOOL_CALL"):
            return True
        return False

    if fmt in ("claude", "grok"):
        if event.get("stop_hook_active") is True:
            return True
        if event.get("continuationActive") is True:
            return True
        return False

    if fmt == "cursor":
        status_val = str(event.get("status") or "").strip().lower()
        if status_val in ("aborted", "error"):
            return True
        if _safe_loop_count(event.get("loop_count")) >= 1:
            return True
        if event.get("stop_hook_active") is True:
            return True
        return False

    return False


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
    try:
        candidates.append(Path(os.getcwd()))
    except OSError:
        pass

    for start in candidates:
        try:
            current = start.resolve()
        except OSError:
            continue
        for directory in (current, *current.parents):
            if (directory / ".spec" / "config.yaml").is_file():
                return directory
    return None


def _clean_yaml_scalar(raw: str) -> str:
    val = raw.strip()
    if not val:
        return ""
    if val[0] in ('"', "'"):
        quote = val[0]
        end_idx = 1
        while end_idx < len(val):
            if val[end_idx] == quote and val[end_idx - 1] != "\\":
                return val[1:end_idx].strip()
            end_idx += 1
        return val[1:].strip()
    return re.split(r"\s+#", val, maxsplit=1)[0].strip()


def _read_stop_check_enabled(project_root: Path) -> bool:
    cfg = project_root / ".spec" / "config.yaml"
    if not cfg.is_file():
        return False
    try:
        raw = cfg.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False

    in_hooks = False
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            kv = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", stripped)
            if kv and kv.group(1) == "hooks" and kv.group(2).strip() == "":
                in_hooks = True
            else:
                in_hooks = False
            continue
        if in_hooks:
            sub_kv = re.match(r"^stop_check_enabled\s*:\s*(.*)$", stripped)
            if sub_kv:
                val = _clean_yaml_scalar(sub_kv.group(1)).lower()
                if val in FALSE_VALUES:
                    return False
                return True
    return True


def _resolve_cli_command(project_root: Path) -> Optional[list[str]]:
    for bin_name in ("desktop-spec", "dspec"):
        found = shutil.which(bin_name)
        if found:
            return [found]
    local_main = project_root / "cli" / "main.py"
    if local_main.is_file():
        return [sys.executable, "-B", str(local_main)]
    return None


def _build_compact_summary(stdout_text: str, stderr_text: str, returncode: int) -> str:
    parts = [p.strip() for p in (stdout_text, stderr_text) if isinstance(p, str) and p.strip()]
    combined = "\n".join(parts)
    if not combined:
        return f"desktop-spec check failed (exit {returncode})."
    tail = combined[-MAX_SUMMARY_CHARS:]
    if len(combined) > MAX_SUMMARY_CHARS:
        tail = "..." + tail
    return (
        f"desktop-spec check failed (exit {returncode}). "
        f"Corrige los errores antes de finalizar:\n{tail}"
    )


def main(argv: Optional[list[str]] = None) -> int:
    fmt = _parse_format(sys.argv[1:] if argv is None else argv)
    try:
        raw_input = sys.stdin.read()
        if not raw_input or not raw_input.strip():
            return _emit_allow()
        event = json.loads(raw_input)
        if not isinstance(event, dict):
            return _emit_allow()

        if _should_skip_anti_loop(fmt, event):
            return _emit_allow()

        project_root = _find_project_root(event)
        if not project_root:
            return _emit_allow()

        if not _read_stop_check_enabled(project_root):
            return _emit_allow()

        cli_cmd = _resolve_cli_command(project_root)
        if not cli_cmd:
            return _emit_allow()

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        proc = subprocess.run(
            [*cli_cmd, "check", "--dir", str(project_root)],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=12,
            check=False,
        )
        if proc.returncode == 0:
            return _emit_allow()

        summary = _build_compact_summary(proc.stdout or "", proc.stderr or "", proc.returncode)
        return _emit_fail(fmt, summary)
    except Exception:
        return _emit_allow()


if __name__ == "__main__":
    raise SystemExit(main())
