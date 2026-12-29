import datetime
import json
import re
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from desktop_spec import __version__
from desktop_spec.commands.bootstrap_cmd import _update_tech_stack_sync
from desktop_spec.commands.sync_index_cmd import run_sync_index
from desktop_spec.common import (
    HARNESS_NAMES,
    HARNESS_QUESTION_STRATEGIES,
    build_doc_context,
    read_config_settings,
    render_placeholders,
)
from desktop_spec.detector.ecosystem_detector import (
    build_profile_context,
    detect_desktop_ecosystem,
    get_ecosystem_profile,
)
from desktop_spec.detector.version_extractor import compute_next_milestone, extract_version
from desktop_spec.validator.schema_validator import locate_framework_asset

HARNESS_DETECTION_PATHS: Dict[str, List[Path]] = {
    "antigravity": [
        Path(".agents/rules/desktop-spec.md"),
        Path(".agents/skills/desktop-spec"),
        Path(".gemini/rules/desktop-spec.md"),
        Path(".gemini/skills/desktop-spec"),
    ],
    "cursor": [
        Path(".cursor/rules/desktop-spec.mdc"),
        Path(".cursor/commands/desk-plan.md"),
        Path(".cursor/skills/desktop-spec"),
    ],
    "claude": [
        Path(".claude/commands/desk-plan.md"),
        Path(".claude/skills/desktop-spec"),
    ],
    "windsurf": [
        Path(".windsurf/workflows/desk-plan.md"),
        Path(".windsurf/skills/desktop-spec"),
    ],
    "grok": [
        Path(".grok/hooks/desktop-spec-backlog-guard.json"),
    ],
}


def detect_installed_harnesses(target_dir: Path) -> List[str]:
    """Detecta que harnesses ya tienen configuracion desktop-spec en el repo."""
    detected: List[str] = []
    for h_name in HARNESS_NAMES:
        paths = HARNESS_DETECTION_PATHS[h_name]
        if any((target_dir / p).exists() for p in paths):
            detected.append(h_name)
            continue
        if h_name == "claude" and (target_dir / "CLAUDE.md").exists():
            txt = (target_dir / "CLAUDE.md").read_text(encoding="utf-8", errors="ignore")
            if "DESKTOP-SPEC:START" in txt or "desktop-spec" in txt:
                detected.append(h_name)
        elif h_name == "windsurf" and (target_dir / ".windsurfrules").exists():
            txt = (target_dir / ".windsurfrules").read_text(encoding="utf-8", errors="ignore")
            if "DESKTOP-SPEC:START" in txt or "desktop-spec" in txt:
                detected.append(h_name)
    return detected


def update_managed_markdown(dest_path: Path, template_path: Path, dry_run: bool = False) -> str:
    """Inserta o actualiza <!-- DESKTOP-SPEC:START/END --> preservando BACKEND-SPEC, FRONTEND-SPEC y reglas propias."""
    template_content = template_path.read_text(encoding="utf-8")
    tmpl_match = re.search(
        r"<!-- DESKTOP-SPEC:START -->(.*?)<!-- DESKTOP-SPEC:END -->",
        template_content,
        re.DOTALL,
    )
    new_block = tmpl_match.group(1).strip() if tmpl_match else template_content.strip()
    full_managed = f"<!-- DESKTOP-SPEC:START -->\n{new_block}\n<!-- DESKTOP-SPEC:END -->"

    if not dest_path.exists():
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(template_content, encoding="utf-8")
        return "CREATED"

    dest_content = dest_path.read_text(encoding="utf-8")
    dest_match = re.search(
        r"<!-- DESKTOP-SPEC:START -->.*?<!-- DESKTOP-SPEC:END -->",
        dest_content,
        re.DOTALL,
    )
    if dest_match:
        updated = (
            dest_content[: dest_match.start()]
            + full_managed
            + dest_content[dest_match.end() :]
        )
        if not dry_run:
            dest_path.write_text(updated, encoding="utf-8")
        return "UPDATED_BLOCK"

    fm_match = re.match(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", dest_content, re.DOTALL)
    if fm_match:
        rest = dest_content[fm_match.end() :].strip()
        updated = f"{dest_content[: fm_match.end()]}\n{full_managed}\n\n{rest}\n"
    elif "BACKEND-SPEC:START" in dest_content or "FRONTEND-SPEC:START" in dest_content:
        updated = f"{dest_content.rstrip()}\n\n{full_managed}\n"
    else:
        updated = f"{full_managed}\n\n<!-- Custom Project Rules -->\n{dest_content.strip()}\n"

    if not dry_run:
        dest_path.write_text(updated, encoding="utf-8")
    return "MERGED_PRESERVING_USER_CONTENT"


def merge_graphifyignore(dest_path: Path, template_path: Path, dry_run: bool = False) -> int:
    """Agrega exclusiones faltantes a .graphifyignore sin sobrescribir reglas propias."""
    if not dest_path.exists():
        if not dry_run:
            dest_path.write_text(template_path.read_text(encoding="utf-8"), encoding="utf-8")
        return -1

    existing_lines = dest_path.read_text(encoding="utf-8").splitlines()
    existing_set = {
        ln.strip() for ln in existing_lines if ln.strip() and not ln.strip().startswith("#")
    }

    added: List[str] = []
    for ln in template_path.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and s not in existing_set:
            added.append(ln)
            existing_set.add(s)

    if added and not dry_run:
        new_txt = (
            dest_path.read_text(encoding="utf-8").rstrip()
            + "\n\n# desktop-spec additions\n"
            + "\n".join(added)
            + "\n"
        )
        dest_path.write_text(new_txt, encoding="utf-8")
    return len(added)


def update_pre_commit_hook(target_dir: Path, hook_src: Path, dry_run: bool = False) -> str:
    """Instala o actualiza el bloque # DESKTOP-SPEC:START/END en .git/hooks/pre-commit."""
    git_dir = target_dir / ".git"
    if not git_dir.exists() or not git_dir.is_dir():
        return "NO_GIT"

    hooks_dir = git_dir / "hooks"
    hook_dest = hooks_dir / "pre-commit"
    hook_src_content = hook_src.read_text(encoding="utf-8")

    tmpl_match = re.search(
        r"# DESKTOP-SPEC:START(.*?)# DESKTOP-SPEC:END", hook_src_content, re.DOTALL
    )
    managed_block = tmpl_match.group(1).strip() if tmpl_match else hook_src_content.strip()
    full_managed = f"# DESKTOP-SPEC:START\n{managed_block}\n# DESKTOP-SPEC:END"

    if not hook_dest.exists():
        if not dry_run:
            hooks_dir.mkdir(parents=True, exist_ok=True)
            hook_dest.write_text(hook_src_content, encoding="utf-8")
            try:
                hook_dest.chmod(
                    hook_dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
                )
            except Exception:
                pass
        return "CREATED"

    current_dest = hook_dest.read_text(encoding="utf-8", errors="ignore")
    if "# DESKTOP-SPEC:START" in current_dest and "# DESKTOP-SPEC:END" in current_dest:
        dest_match = re.search(
            r"# DESKTOP-SPEC:START.*?# DESKTOP-SPEC:END", current_dest, re.DOTALL
        )
        updated = (
            current_dest[: dest_match.start()]
            + full_managed
            + current_dest[dest_match.end() :]
        )
        if not dry_run:
            hook_dest.write_text(updated, encoding="utf-8")
        return "UPDATED_BLOCK"

    exit_match = re.search(r"(?m)^\s*exit\s+0\s*$", current_dest)
    if exit_match:
        updated = (
            current_dest[: exit_match.start()]
            + f"\n{full_managed}\n\n"
            + current_dest[exit_match.start() :]
        )
    else:
        updated = current_dest.rstrip() + f"\n\n{full_managed}\n"

    if not dry_run:
        hook_dest.write_text(updated, encoding="utf-8")
        try:
            hook_dest.chmod(
                hook_dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
            )
        except Exception:
            pass
    return "INJECTED_INTO_EXISTING"


def update_github_ci_workflow(
    target_dir: Path,
    templates_root: Path,
    ci: Optional[str] = None,
    force: bool = False,
    dry_run: bool = False,
) -> str:
    """Instala o actualiza el workflow gestionado .github/workflows/desktop-spec-check.yml."""
    if ci == "none":
        return "SKIPPED"

    src_wf = templates_root / ".github" / "workflows" / "desktop-spec-check.yml"
    if not src_wf.exists():
        return "MISSING_TEMPLATE"

    rendered = src_wf.read_text(encoding="utf-8").replace("{{FRAMEWORK_VERSION}}", __version__)
    dest_wf = target_dir / ".github" / "workflows" / "desktop-spec-check.yml"

    if not dest_wf.exists():
        if ci != "github":
            return "NOT_INSTALLED"
        if not dry_run:
            dest_wf.parent.mkdir(parents=True, exist_ok=True)
            dest_wf.write_text(rendered, encoding="utf-8")
        return "CREATED"

    existing = dest_wf.read_text(encoding="utf-8", errors="ignore")
    if "# DESKTOP-SPEC-CI-MANAGED" in existing or force:
        if not dry_run:
            dest_wf.write_text(rendered, encoding="utf-8")
        return "UPDATED"

    return "SKIPPED_CUSTOM"


def install_harness_skills(
    target_dir: Path,
    templates_root: Path,
    harness: str,
    dry_run: bool = False,
) -> List[str]:
    """Instala skills por harness resolviendo triggers y estrategias de entrevista."""
    installed_items: List[str] = []
    skills_src = templates_root / ".spec" / "skills"
    if not skills_src.exists():
        return installed_items

    interview_trigger = "/grill-me" if harness == "antigravity" else "/desk-grill"
    ctx = {
        "HARNESS_INTERVIEW_TRIGGER": interview_trigger,
        "HARNESS_QUESTION_STRATEGY": HARNESS_QUESTION_STRATEGIES.get(
            harness,
            "Formula de 2 a 4 decisiones ordenadas con opcion recomendada primero",
        ),
    }

    dest_map = {
        "antigravity": target_dir / ".agents" / "skills",
        "cursor": target_dir / ".cursor" / "skills",
        "claude": target_dir / ".claude" / "skills",
        "windsurf": target_dir / ".windsurf" / "skills",
    }
    skills_by_harness = {
        "antigravity": ANTIGRAVITY_MANAGED_SKILLS,
        "claude": (
            "desktop-spec",
            "desktop-spec-bootstrap",
            "desktop-testing",
            "desktop-release",
            "desk-grill",
        ),
        "cursor": (
            "desktop-spec",
            "desktop-spec-bootstrap",
            "desktop-testing",
            "desktop-release",
            "desk-grill",
        ),
        "windsurf": (
            "desktop-spec",
            "desktop-spec-bootstrap",
            "desktop-testing",
            "desktop-release",
            "desk-grill",
        ),
    }

    skills_dest = dest_map.get(harness)
    if not skills_dest:
        return installed_items

    for sk in skills_by_harness.get(harness, ()):
        src_file = skills_src / sk / "SKILL.md"
        if not src_file.exists():
            continue
        dest_file = skills_dest / sk / "SKILL.md"
        if not dry_run:
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_text(
                render_placeholders(src_file.read_text(encoding="utf-8"), ctx),
                encoding="utf-8",
            )
        installed_items.append(dest_file.relative_to(target_dir).as_posix())

    return installed_items


ANTIGRAVITY_MANAGED_SKILLS: Tuple[str, ...] = (
    "desktop-spec",
    "desktop-spec-bootstrap",
    "desktop-testing",
    "desktop-release",
)


ANTIGRAVITY_MANAGED_HOOK_KEY = "desktop-spec-backlog-guard"
GUARD_SCRIPT_NAME = "spec_backlog_guard.py"
STOP_SCRIPT_NAME = "spec_stop_check.py"


def _copy_guard_script(dest_path: Path, src_path: Path, dry_run: bool = False) -> None:
    if dry_run:
        return
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_path, dest_path)
    try:
        dest_path.chmod(
            dest_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        )
    except Exception:
        pass


def _install_shared_hook_script(
    target_dir: Path, templates_root: Path, script_name: str, dry_run: bool = False
) -> Optional[str]:
    script_src = templates_root / ".spec" / "hooks" / script_name
    if not script_src.is_file():
        return None
    script_dest = target_dir / ".spec" / "hooks" / script_name
    _copy_guard_script(script_dest, script_src, dry_run=dry_run)
    return f".spec/hooks/{script_name}"


def _install_shared_guard_script(
    target_dir: Path, templates_root: Path, dry_run: bool = False
) -> Optional[str]:
    return _install_shared_hook_script(
        target_dir, templates_root, GUARD_SCRIPT_NAME, dry_run=dry_run
    )


def _install_shared_stop_script(
    target_dir: Path, templates_root: Path, dry_run: bool = False
) -> Optional[str]:
    return _install_shared_hook_script(
        target_dir, templates_root, STOP_SCRIPT_NAME, dry_run=dry_run
    )


def _is_claude_managed_hook_entry(entry: Any, script_name: str = GUARD_SCRIPT_NAME) -> bool:
    if not isinstance(entry, dict):
        return False
    nested = entry.get("hooks")
    if not isinstance(nested, list):
        return False
    for hook in nested:
        if isinstance(hook, dict) and script_name in str(hook.get("command", "")):
            return True
    return False


def _merge_claude_hook_event(
    hooks_section: Dict[str, Any],
    event_name: str,
    managed_entries: List[Any],
    script_name: str,
) -> Optional[bool]:
    """Fusiona entradas gestionadas para un evento Claude Code. Retorna True si actualizo, False si agrego, None si JSON invalido."""
    if not managed_entries:
        return True
    existing_list = hooks_section.get(event_name)
    if existing_list is None:
        existing_list = []
    elif not isinstance(existing_list, list):
        return None

    new_list: List[Any] = []
    replaced = False
    for entry in existing_list:
        if _is_claude_managed_hook_entry(entry, script_name):
            if not replaced:
                new_list.extend(managed_entries)
                replaced = True
        else:
            new_list.append(entry)

    if not replaced:
        new_list.extend(managed_entries)

    hooks_section[event_name] = new_list
    return replaced


def update_claude_hooks_json(
    dest_path: Path, template_path: Path, dry_run: bool = False
) -> str:
    """Fusiona los hooks PreToolUse y Stop de desktop-spec en .claude/settings.json preservando claves ajenas."""
    template_data = json.loads(template_path.read_text(encoding="utf-8"))
    tmpl_hooks = template_data.get("hooks", {})
    pre_entries = list(tmpl_hooks.get("PreToolUse") or [])
    stop_entries = list(tmpl_hooks.get("Stop") or [])

    if not dest_path.exists():
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(
                json.dumps(template_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return "CREATED"

    try:
        existing = json.loads(dest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return "SKIPPED_INVALID_JSON"

    if not isinstance(existing, dict):
        return "SKIPPED_INVALID_JSON"

    hooks_section = existing.get("hooks")
    if hooks_section is None:
        hooks_section = {}
        existing["hooks"] = hooks_section
    elif not isinstance(hooks_section, dict):
        return "SKIPPED_INVALID_JSON"

    pre_res = _merge_claude_hook_event(hooks_section, "PreToolUse", pre_entries, GUARD_SCRIPT_NAME)
    stop_res = _merge_claude_hook_event(hooks_section, "Stop", stop_entries, STOP_SCRIPT_NAME)
    if pre_res is None or stop_res is None:
        return "SKIPPED_INVALID_JSON"

    status = "UPDATED_ENTRY" if (pre_res and stop_res) else "MERGED_PRESERVING_USER_HOOKS"
    if not dry_run:
        dest_path.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return status


def _is_cursor_managed_hook_entry(entry: Any, script_name: str = GUARD_SCRIPT_NAME) -> bool:
    return isinstance(entry, dict) and script_name in str(entry.get("command", ""))


def _merge_cursor_hook_event(
    hooks_section: Dict[str, Any],
    event_name: str,
    managed_entries: List[Any],
    script_name: str,
) -> Optional[bool]:
    """Fusiona entradas gestionadas para un evento Cursor. Retorna True si actualizo, False si agrego, None si JSON invalido."""
    if not managed_entries:
        return True
    existing_list = hooks_section.get(event_name)
    if existing_list is None:
        existing_list = []
    elif not isinstance(existing_list, list):
        return None

    new_list: List[Any] = []
    replaced = False
    for entry in existing_list:
        if _is_cursor_managed_hook_entry(entry, script_name):
            if not replaced:
                new_list.extend(managed_entries)
                replaced = True
        else:
            new_list.append(entry)

    if not replaced:
        new_list.extend(managed_entries)

    hooks_section[event_name] = new_list
    return replaced


def update_cursor_hooks_json(
    dest_path: Path, template_path: Path, dry_run: bool = False
) -> str:
    """Fusiona los hooks preToolUse y stop de desktop-spec en .cursor/hooks.json preservando hooks ajenos."""
    template_data = json.loads(template_path.read_text(encoding="utf-8"))
    tmpl_hooks = template_data.get("hooks", {})
    pre_entries = list(tmpl_hooks.get("preToolUse") or [])
    stop_entries = list(tmpl_hooks.get("stop") or [])

    if not dest_path.exists():
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(
                json.dumps(template_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return "CREATED"

    try:
        existing = json.loads(dest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return "SKIPPED_INVALID_JSON"

    if not isinstance(existing, dict):
        return "SKIPPED_INVALID_JSON"

    if "version" not in existing:
        existing["version"] = template_data.get("version", 1)

    hooks_section = existing.get("hooks")
    if hooks_section is None:
        hooks_section = {}
        existing["hooks"] = hooks_section
    elif not isinstance(hooks_section, dict):
        return "SKIPPED_INVALID_JSON"

    pre_res = _merge_cursor_hook_event(hooks_section, "preToolUse", pre_entries, GUARD_SCRIPT_NAME)
    stop_res = _merge_cursor_hook_event(hooks_section, "stop", stop_entries, STOP_SCRIPT_NAME)
    if pre_res is None or stop_res is None:
        return "SKIPPED_INVALID_JSON"

    status = "UPDATED_ENTRY" if (pre_res and stop_res) else "MERGED_PRESERVING_USER_HOOKS"
    if not dry_run:
        dest_path.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return status


def install_grok_hooks_json(
    dest_path: Path, template_path: Path, dry_run: bool = False
) -> str:
    """Escribe o actualiza el archivo dedicado de hook PreToolUse para Grok Build."""
    existed = dest_path.exists()
    content = template_path.read_text(encoding="utf-8")
    if not dry_run:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_text(content, encoding="utf-8")
    return "UPDATED" if existed else "CREATED"


def update_antigravity_hooks_json(
    dest_path: Path, template_path: Path, dry_run: bool = False
) -> str:
    """Fusiona la clave gestionada de desktop-spec en .agents/hooks.json sin perder hooks propios."""
    template_data = json.loads(template_path.read_text(encoding="utf-8"))
    managed_entry = template_data[ANTIGRAVITY_MANAGED_HOOK_KEY]

    if not dest_path.exists():
        if not dry_run:
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            dest_path.write_text(
                json.dumps(template_data, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        return "CREATED"

    try:
        existing = json.loads(dest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return "SKIPPED_INVALID_JSON"

    if not isinstance(existing, dict):
        return "SKIPPED_INVALID_JSON"

    new_entry = dict(managed_entry)
    had_key = ANTIGRAVITY_MANAGED_HOOK_KEY in existing
    if had_key:
        prev_entry = existing.get(ANTIGRAVITY_MANAGED_HOOK_KEY)
        if isinstance(prev_entry, dict) and isinstance(prev_entry.get("enabled"), bool):
            new_entry["enabled"] = prev_entry["enabled"]
        status = "UPDATED_KEY"
    else:
        status = "MERGED_PRESERVING_USER_HOOKS"

    existing[ANTIGRAVITY_MANAGED_HOOK_KEY] = new_entry
    if not dry_run:
        dest_path.write_text(
            json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return status


def migrate_legacy_antigravity_paths(
    target_dir: Path,
    managed_skills: Tuple[str, ...] = ANTIGRAVITY_MANAGED_SKILLS,
    dry_run: bool = False,
) -> List[str]:
    """Migra la regla legacy .gemini/rules/desktop-spec.md a .agents/ y limpia solo artefactos gestionados."""
    logs: List[str] = []
    prefix = "[DRY-RUN] " if dry_run else ""

    legacy_root = target_dir / ".gemini"
    legacy_rules_dir = legacy_root / "rules"
    legacy_skills_dir = legacy_root / "skills"
    legacy_rule = legacy_rules_dir / "desktop-spec.md"
    new_rule = target_dir / ".agents" / "rules" / "desktop-spec.md"

    planned_removed = set()

    if legacy_rule.exists():
        if not new_rule.exists():
            if not dry_run:
                new_rule.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(legacy_rule, new_rule)
            logs.append(
                f"{prefix}Migracion legacy: .gemini/rules/desktop-spec.md -> .agents/rules/desktop-spec.md"
            )
        if dry_run:
            planned_removed.add(legacy_rule.resolve())
            logs.append(
                f"{prefix}Eliminar regla legacy gestionada: .gemini/rules/desktop-spec.md"
            )
        else:
            legacy_rule.unlink()
            logs.append("Regla legacy gestionada eliminada: .gemini/rules/desktop-spec.md")

    for sk in managed_skills:
        legacy_skill_dir = legacy_skills_dir / sk
        if not legacy_skill_dir.exists() and not legacy_skill_dir.is_symlink():
            continue
        rel_skill = legacy_skill_dir.relative_to(target_dir).as_posix()
        if dry_run:
            planned_removed.add(legacy_skill_dir.resolve())
            logs.append(f"{prefix}Eliminar skill legacy gestionada: {rel_skill}")
        else:
            if legacy_skill_dir.is_dir() and not legacy_skill_dir.is_symlink():
                shutil.rmtree(legacy_skill_dir)
            else:
                legacy_skill_dir.unlink()
            logs.append(f"Skill legacy gestionada eliminada: {rel_skill}")

    for dir_path in (legacy_rules_dir, legacy_skills_dir, legacy_root):
        if not dir_path.is_dir():
            continue
        rel_dir = dir_path.relative_to(target_dir).as_posix()
        if dry_run:
            entries = list(dir_path.iterdir())
            if all(e.resolve() in planned_removed for e in entries) and (
                len(entries) == 0 or any(e.resolve() in planned_removed for e in entries)
            ):
                planned_removed.add(dir_path.resolve())
                if entries:
                    logs.append(f"{prefix}Eliminar directorio legacy vacio: {rel_dir}")
        else:
            if not any(dir_path.iterdir()):
                dir_path.rmdir()
                logs.append(f"Directorio legacy vacio eliminado: {rel_dir}")

    return logs


def install_or_update_harness(
    target_dir: Path,
    templates_root: Path,
    harnesses_root: Path,
    h_name: str,
    dry_run: bool,
) -> List[str]:
    """Instala o actualiza reglas, comandos/workflows y skills de un harness."""
    logs: List[str] = []

    rule_specs: Dict[str, Tuple[Path, Path]] = {
        "antigravity": (
            harnesses_root / "antigravity" / "rules" / "desktop-spec.md",
            target_dir / ".agents" / "rules" / "desktop-spec.md",
        ),
        "cursor": (
            harnesses_root / "cursor" / "rules" / "desktop-spec.mdc",
            target_dir / ".cursor" / "rules" / "desktop-spec.mdc",
        ),
        "claude": (
            harnesses_root / "claude" / "CLAUDE.md",
            target_dir / "CLAUDE.md",
        ),
        "windsurf": (
            harnesses_root / "windsurf" / ".windsurfrules",
            target_dir / ".windsurfrules",
        ),
    }

    if h_name in rule_specs:
        src_rule, dest_rule = rule_specs[h_name]
        if src_rule.exists():
            if h_name == "antigravity":
                legacy_rule = target_dir / ".gemini" / "rules" / "desktop-spec.md"
                if legacy_rule.is_file() and not dest_rule.exists() and not dry_run:
                    dest_rule.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(legacy_rule, dest_rule)
                    logs.append(
                        "Migracion legacy (preservando contenido propio): "
                        ".gemini/rules/desktop-spec.md -> .agents/rules/desktop-spec.md"
                    )
            status = update_managed_markdown(dest_rule, src_rule, dry_run=dry_run)
            logs.append(f"Regla {h_name} ({dest_rule.relative_to(target_dir).as_posix()}): {status}")

    cmd_dirs = {
        "cursor": (templates_root / ".cursor" / "commands", target_dir / ".cursor" / "commands"),
        "claude": (templates_root / ".claude" / "commands", target_dir / ".claude" / "commands"),
        "windsurf": (templates_root / ".windsurf" / "workflows", target_dir / ".windsurf" / "workflows"),
    }
    if h_name in cmd_dirs:
        src_cmd_dir, dest_cmd_dir = cmd_dirs[h_name]
        if src_cmd_dir.exists():
            if not dry_run:
                dest_cmd_dir.mkdir(parents=True, exist_ok=True)
            for f in sorted(src_cmd_dir.glob("*.md")):
                dest_cmd = dest_cmd_dir / f.name
                if not dry_run:
                    shutil.copy2(f, dest_cmd)
                logs.append(f"Comando {h_name}: {dest_cmd.relative_to(target_dir).as_posix()}")

    skills = install_harness_skills(target_dir, templates_root, h_name, dry_run=dry_run)
    if skills:
        logs.append(f"Skills {h_name}: {', '.join(skills)}")

    if h_name == "antigravity":
        guard_src = templates_root / ".agents" / "hooks" / GUARD_SCRIPT_NAME
        if guard_src.is_file():
            guard_dest = target_dir / ".agents" / "hooks" / GUARD_SCRIPT_NAME
            _copy_guard_script(guard_dest, guard_src, dry_run=dry_run)
            logs.append(f"Hook script antigravity: .agents/hooks/{GUARD_SCRIPT_NAME}")

        stop_src = templates_root / ".agents" / "hooks" / STOP_SCRIPT_NAME
        if stop_src.is_file():
            stop_dest = target_dir / ".agents" / "hooks" / STOP_SCRIPT_NAME
            _copy_guard_script(stop_dest, stop_src, dry_run=dry_run)
            logs.append(f"Hook script antigravity: .agents/hooks/{STOP_SCRIPT_NAME}")

        hooks_cfg_src = harnesses_root / "antigravity" / "hooks.json"
        if hooks_cfg_src.is_file():
            hooks_cfg_dest = target_dir / ".agents" / "hooks.json"
            merge_status = update_antigravity_hooks_json(
                hooks_cfg_dest, hooks_cfg_src, dry_run=dry_run
            )
            if merge_status == "SKIPPED_INVALID_JSON":
                logs.append(
                    "[WARN] Hook config antigravity (.agents/hooks.json): "
                    "JSON invalido existente (conservado sin sobrescribir)"
                )
            else:
                logs.append(
                    f"Hook config antigravity (.agents/hooks.json): {merge_status}"
                )

        logs.extend(
            migrate_legacy_antigravity_paths(
                target_dir,
                ANTIGRAVITY_MANAGED_SKILLS,
                dry_run=dry_run,
            )
        )
    elif h_name == "claude":
        shared_rel = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)
        if shared_rel:
            logs.append(f"Hook script compartido ({h_name}): {shared_rel}")
        stop_rel = _install_shared_stop_script(target_dir, templates_root, dry_run=dry_run)
        if stop_rel:
            logs.append(f"Hook script compartido ({h_name}): {stop_rel}")
        hooks_cfg_src = harnesses_root / "claude" / "settings.hooks.json"
        if hooks_cfg_src.is_file():
            hooks_cfg_dest = target_dir / ".claude" / "settings.json"
            merge_status = update_claude_hooks_json(
                hooks_cfg_dest, hooks_cfg_src, dry_run=dry_run
            )
            if merge_status == "SKIPPED_INVALID_JSON":
                logs.append(
                    "[WARN] Hook config claude (.claude/settings.json): "
                    "JSON invalido existente (conservado sin sobrescribir)"
                )
            else:
                logs.append(
                    f"Hook config claude (.claude/settings.json): {merge_status}"
                )
    elif h_name == "cursor":
        shared_rel = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)
        if shared_rel:
            logs.append(f"Hook script compartido ({h_name}): {shared_rel}")
        stop_rel = _install_shared_stop_script(target_dir, templates_root, dry_run=dry_run)
        if stop_rel:
            logs.append(f"Hook script compartido ({h_name}): {stop_rel}")
        hooks_cfg_src = harnesses_root / "cursor" / "hooks.json"
        if hooks_cfg_src.is_file():
            hooks_cfg_dest = target_dir / ".cursor" / "hooks.json"
            merge_status = update_cursor_hooks_json(
                hooks_cfg_dest, hooks_cfg_src, dry_run=dry_run
            )
            if merge_status == "SKIPPED_INVALID_JSON":
                logs.append(
                    "[WARN] Hook config cursor (.cursor/hooks.json): "
                    "JSON invalido existente (conservado sin sobrescribir)"
                )
            else:
                logs.append(
                    f"Hook config cursor (.cursor/hooks.json): {merge_status}"
                )
    elif h_name == "grok":
        shared_rel = _install_shared_guard_script(target_dir, templates_root, dry_run=dry_run)
        if shared_rel:
            logs.append(f"Hook script compartido ({h_name}): {shared_rel}")
        stop_rel = _install_shared_stop_script(target_dir, templates_root, dry_run=dry_run)
        if stop_rel:
            logs.append(f"Hook script compartido ({h_name}): {stop_rel}")
        hooks_cfg_src = harnesses_root / "grok" / "hooks.json"
        if hooks_cfg_src.is_file():
            hooks_cfg_dest = target_dir / ".grok" / "hooks" / "desktop-spec-backlog-guard.json"
            install_status = install_grok_hooks_json(
                hooks_cfg_dest, hooks_cfg_src, dry_run=dry_run
            )
            logs.append(
                f"Hook config grok (.grok/hooks/desktop-spec-backlog-guard.json): {install_status}"
            )
    return logs


def _ensure_missing_docs_non_destructive(
    target_dir: Path, templates_root: Path, dry_run: bool, harness: str = "all"
) -> List[str]:
    created: List[str] = []
    cfg = read_config_settings(target_dir)
    profile = build_profile_context(target_dir, ecosystem_key=cfg["ecosystem"])
    ctx = build_doc_context(
        project_name=target_dir.name,
        profile=profile,
        current_version=cfg["current_version"],
        milestone_version=cfg["current_milestone"],
        versioning=cfg["versioning_scheme"],
        today_iso=datetime.date.today().isoformat(),
        harness=harness,
    )

    clean_docs = templates_root / ".spec" / "docs"
    for comp in ("functional", "design", "technical", "backlog"):
        src_comp = clean_docs / comp
        dest_comp = target_dir / "docs" / comp
        if not src_comp.exists():
            continue
        for src_md in sorted(src_comp.rglob("*.md")):
            dest_md = dest_comp / src_md.relative_to(src_comp)
            if not dest_md.exists():
                created.append(dest_md.relative_to(target_dir).as_posix())
                if not dry_run:
                    dest_md.parent.mkdir(parents=True, exist_ok=True)
                    dest_md.write_text(
                        render_placeholders(src_md.read_text(encoding="utf-8"), ctx),
                        encoding="utf-8",
                    )
    return created


def _update_indented_yaml_block(raw: str, section: str, values: Dict[str, str]) -> str:
    block_pat = re.compile(
        rf"(^{re.escape(section)}:\s*\r?\n)((?:[ \t]+[^\r\n]*\r?\n?)*)",
        re.MULTILINE,
    )
    m = block_pat.search(raw)
    if not m:
        return raw
    block_body = m.group(2)
    for k, v in values.items():
        key_pat = re.compile(
            rf"^([ \t]+{re.escape(k)}:\s*)([\"']?[^\"'\r\n#]+[\"']?)([ \t]*(?:#.*)?)$",
            re.MULTILINE,
        )
        block_body = key_pat.sub(
            lambda km, val=v: f'{km.group(1)}"{val}"{km.group(3)}',
            block_body,
            count=1,
        )
    return raw[: m.start(2)] + block_body + raw[m.end(2) :]


_SCAFFOLD_SKIP_DIRS = {
    ".git",
    ".spec",
    "docs",
    "node_modules",
    "target",
    "bin",
    "obj",
    "build",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".gradle",
    ".mvn",
    ".agents",
    ".gemini",
    ".cursor",
    ".claude",
    ".windsurf",
    ".grok",
    ".githooks",
    "graphify-out",
    ".idea",
    ".vs",
    ".vscode",
}

_KNOWN_MANIFEST_FILES = {
    "cargo.toml",
    "tauri.conf.json",
    "package.json",
    "pyproject.toml",
    "setup.cfg",
    "build.gradle.kts",
    "build.gradle",
    "pom.xml",
    "cmakelists.txt",
    "wails.json",
    "go.mod",
    "pubspec.yaml",
    "package.swift",
    "version",
}

_STARTER_DOC_REL_PATHS = (
    "docs/technical/tech-stack.md",
    "docs/technical/modular-architecture.md",
    "docs/technical/windowing-and-os-contracts.md",
    "docs/technical/local-persistence.md",
    "docs/technical/packaging-and-release.md",
    "docs/technical/index.md",
    "docs/design/tokens-and-themes.md",
    "docs/backlog/pending.md",
    "docs/backlog/changelog.md",
    "docs/backlog/versioning-strategy.md",
    "docs/backlog/audit-proposals.md",
)


def _read_initial_profile(target_dir: Path) -> Optional[Dict[str, Any]]:
    marker = target_dir / ".spec" / ".initial-profile.json"
    if not marker.is_file():
        return None
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None


def _discover_scaffold_artifacts(
    target_dir: Path, profile: Dict[str, str]
) -> Tuple[List[str], List[str]]:
    """Descubre manifiestos y archivos fuente reales del scaffold excluyendo directorios internos."""
    try:
        from desktop_spec.commands.check_cmd import _is_source_code_path
    except Exception:
        def _is_source_code_path(rel_posix: str) -> bool:
            return not rel_posix.startswith(("docs/", ".spec/", "tests/", "test/"))

    manifests: List[str] = []
    sources: List[str] = []
    modules: List[str] = ["core"]
    modules_dir = str(profile.get("modules_dir", "")).replace("\\", "/").strip("/")
    mod_prefix = f"{modules_dir}/" if modules_dir else ""

    for item in sorted(target_dir.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(target_dir)
        if any(part in _SCAFFOLD_SKIP_DIRS for part in rel.parts):
            continue
        rel_posix = rel.as_posix()
        low_name = item.name.lower()

        is_manifest = (
            low_name in _KNOWN_MANIFEST_FILES
            or low_name.endswith((".csproj", ".sln"))
        )
        is_src = _is_source_code_path(rel_posix)

        if is_manifest and rel_posix not in manifests:
            manifests.append(rel_posix)
        if is_src and rel_posix not in sources and rel_posix not in manifests:
            sources.append(rel_posix)
            if mod_prefix and rel_posix.startswith(mod_prefix):
                parts = rel_posix[len(mod_prefix) :].split("/")
                if len(parts) >= 2 and parts[0] and parts[0] not in modules:
                    modules.append(parts[0])

    combined = manifests + [s for s in sources if s not in manifests]
    return combined[:50], modules


def _rehydrate_starter_docs(
    target_dir: Path,
    prev_ecosystem: str,
    profile: Dict[str, str],
    dry_run: bool = False,
) -> List[str]:
    """Limpia menciones residuales del perfil starter provisional en los documentos base."""
    try:
        prev_profile = get_ecosystem_profile(prev_ecosystem)
    except ValueError:
        prev_profile = get_ecosystem_profile("avalonia")

    replacements: List[Tuple[str, str]] = []
    field_pairs = [
        (prev_profile["runtime_label"], profile["runtime_label"]),
        (prev_profile["ui_test_runner"], profile["ui_test_runner"]),
        (prev_profile["ui_toolkit"], profile["ui_toolkit"]),
        (prev_profile["unit_test_runner"], profile["unit_test_runner"]),
        (prev_profile["embedded_db"], profile["embedded_db"]),
        ("tests/{module}/{slug}Tests.cs", profile["test_pattern"]),
        (prev_profile["test_pattern"], profile["test_pattern"]),
        (prev_profile["ui_dir"], profile["ui_dir"]),
        (prev_profile["modules_dir"], profile["modules_dir"]),
        (prev_profile["manifest"], profile["manifest"]),
    ]
    if prev_profile["family"] == "dotnet":
        field_pairs.append(("App.csproj", profile["manifest"]))

    for old_val, new_val in field_pairs:
        if old_val and new_val and old_val != new_val:
            replacements.append((old_val, new_val))

    for key in ("ecosystem", "family", "language", "src_dir"):
        old_val = prev_profile[key]
        new_val = profile[key]
        if old_val and new_val and old_val != new_val:
            replacements.append((f"`{old_val}`", f"`{new_val}`"))

    # Ordenar de mayor a menor longitud para evitar sustituciones parciales
    replacements.sort(key=lambda pair: len(pair[0]), reverse=True)

    updated_files: List[str] = []
    for rel_path in _STARTER_DOC_REL_PATHS:
        doc_path = target_dir / rel_path
        if not doc_path.is_file():
            continue
        original = doc_path.read_text(encoding="utf-8")
        updated = original

        if rel_path == "docs/technical/tech-stack.md":
            updated = re.sub(
                r'^(ecosystem:\s*)["\']?[^"\'\r\n]+["\']?',
                lambda m: f'{m.group(1)}"{profile["ecosystem"]}"',
                updated,
                count=1,
                flags=re.MULTILINE,
            )

        for old_str, new_str in replacements:
            updated = updated.replace(old_str, new_str)

        if updated != original:
            updated_files.append(rel_path)
            if not dry_run:
                doc_path.write_text(updated, encoding="utf-8")

    return updated_files


def _register_initial_scaffold_req(
    target_dir: Path,
    profile: Dict[str, str],
    target_version: str,
    came_from_initial_profile: bool,
    dry_run: bool = False,
) -> bool:
    """Registra REQ-DESK-CORE-001 (packaging-infra) para el scaffold inicial si aun no hay REQs."""
    pending_file = target_dir / "docs" / "backlog" / "pending.md"
    if not pending_file.is_file():
        return False

    pending_txt = pending_file.read_text(encoding="utf-8")
    pending_stripped = re.sub(r"```.*?```", "", pending_txt, flags=re.DOTALL)
    has_any_req = bool(re.search(r"###\s*\[REQ-DESK-[^\]]+\]", pending_stripped))

    changelog_file = target_dir / "docs" / "backlog" / "changelog.md"
    changelog_stripped = ""
    if changelog_file.is_file():
        changelog_stripped = re.sub(
            r"```.*?```", "", changelog_file.read_text(encoding="utf-8"), flags=re.DOTALL
        )
    has_core_001 = "REQ-DESK-CORE-001" in pending_stripped or "REQ-DESK-CORE-001" in changelog_stripped

    if has_any_req or has_core_001:
        return False
    if not came_from_initial_profile:
        return False

    artifacts, modules = _discover_scaffold_artifacts(target_dir, profile)
    if not artifacts:
        return False

    v_match = re.search(r"##\s+Milestone\s+([^\s\n]+)", pending_txt)
    effective_milestone = v_match.group(1).strip() if v_match else target_version
    mod_spans = ", ".join(f"`{m}`" for m in modules)
    artifact_lines = "\n".join(f"  - `{art}` [NEW]" for art in artifacts)

    req_block = f"""
### [REQ-DESK-CORE-001] Scaffold inicial de aplicacion ({profile['runtime_label']})
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Alcance (Scope):** `packaging-infra`
- **Versión Objetivo:** `{effective_milestone}`
- **Flujos UX (`UF-*`):** `N/A (packaging-infra)`
- **Casos de Uso (`UC-*`):** `N/A (packaging-infra)`
- **Referencias Técnicas:** `docs/technical/tech-stack.md`, `docs/technical/packaging-and-release.md`
- **Módulos Afectados:** {mod_spans}
- **Tokens Consumidos:** `color-surface`, `color-primary`, `color-text-main`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
{artifact_lines}
- **Restricciones:**
  - Alcance limitado al scaffold inicial, manifiesto y configuracion base del stack; sin logica de negocio ni flujos `UF-*`/`UC-*` fuera de fronteras.

#### Criterios de Aceptación:
- [ ] Scaffold inicial de `{profile['runtime_label']}` compila y arranca correctamente alineado con `.spec/config.yaml` y `docs/technical/tech-stack.md`.
"""

    if not dry_run:
        empty_marker_re = re.compile(
            r"\n?\*\(Sin requerimientos pendientes[^\r\n]*\)\*\s*",
            re.MULTILINE,
        )
        if empty_marker_re.search(pending_txt):
            updated_pending = empty_marker_re.sub("\n" + req_block, pending_txt, count=1)
        else:
            updated_pending = pending_txt.rstrip() + "\n" + req_block
        pending_file.write_text(updated_pending, encoding="utf-8")

    return True


def _refresh_detected_stack(
    target_dir: Path, dry_run: bool = False, register_scaffold: bool = True
) -> str:
    """Re-detecta manifiesto/stack real y sincroniza .spec/config.yaml y tech-stack.md."""
    initial_profile = _read_initial_profile(target_dir)
    cfg = read_config_settings(target_dir)
    detection = detect_desktop_ecosystem(target_dir)
    is_real_stack = detection.get("project_state") != "empty"

    prev_ecosystem = str((initial_profile or {}).get("ecosystem") or cfg["ecosystem"])
    was_provisional = bool((initial_profile or {}).get("provisional")) or (
        prev_ecosystem == "avalonia"
        and not any(
            not any(part in _SCAFFOLD_SKIP_DIRS for part in p.relative_to(target_dir).parts)
            for p in target_dir.rglob("*.csproj")
        )
    )

    if is_real_stack:
        profile = detection.get("detected") or build_profile_context(target_dir)
    else:
        profile = build_profile_context(target_dir, ecosystem_key=cfg["ecosystem"])

    ver_file = target_dir / profile["version_file"]
    detected_ver = (
        extract_version(ver_file, profile["format"]) if ver_file.is_file() else None
    )
    effective_ver = detected_ver or cfg["current_version"]
    next_ms = cfg["current_milestone"]
    if detected_ver and cfg["current_version"] == "0.1.0" and detected_ver != "0.1.0":
        next_ms = compute_next_milestone(detected_ver, cfg["versioning_scheme"])

    if not dry_run:
        cfg_path = target_dir / ".spec" / "config.yaml"
        if cfg_path.exists():
            raw = cfg_path.read_text(encoding="utf-8")
            raw = _update_indented_yaml_block(
                raw,
                "ecosystem",
                {
                    "name": profile["ecosystem"],
                    "family": profile["family"],
                    "ui_toolkit": profile["ui_toolkit"],
                    "language": profile["language"],
                    "embedded_db": profile["embedded_db"],
                    "unit_test_runner": profile["unit_test_runner"],
                    "ui_test_runner": profile["ui_test_runner"],
                    "manifest_file": profile["manifest"],
                    "src_dir": profile["src_dir"],
                    "ui_dir": profile["ui_dir"],
                    "modules_dir": profile["modules_dir"],
                    "test_pattern": profile["test_pattern"],
                },
            )
            raw = _update_indented_yaml_block(
                raw,
                "version_file",
                {
                    "path": profile["version_file"],
                    "format": profile["format"],
                    "field": profile["field"],
                },
            )
            if detected_ver and cfg["current_version"] == "0.1.0" and detected_ver != "0.1.0":
                raw = re.sub(
                    r'^current_version:\s*["\']?[^"\'\r\n]+["\']?',
                    f'current_version: "{detected_ver}"',
                    raw,
                    count=1,
                    flags=re.MULTILINE,
                )
                raw = re.sub(
                    r'^current_milestone:\s*["\']?[^"\'\r\n]+["\']?',
                    f'current_milestone: "{next_ms}"',
                    raw,
                    count=1,
                    flags=re.MULTILINE,
                )
            cfg_path.write_text(raw, encoding="utf-8")

        _update_tech_stack_sync(target_dir / "docs", profile, effective_ver)

    if is_real_stack and profile["ecosystem"] != prev_ecosystem and (
        was_provisional or initial_profile is not None or prev_ecosystem == "avalonia"
    ):
        rehydrated = _rehydrate_starter_docs(
            target_dir, prev_ecosystem, profile, dry_run=dry_run
        )
        if rehydrated:
            mode_prefix = "[DRY-RUN] " if dry_run else ""
            print(
                f"[OK] {mode_prefix}Menciones starter actualizadas al stack real en: "
                f"{', '.join(rehydrated)}"
            )

    if is_real_stack and initial_profile is not None and not dry_run:
        marker = target_dir / ".spec" / ".initial-profile.json"
        if marker.exists():
            marker.unlink()
            print("[OK] Marcador provisional eliminado: .spec/.initial-profile.json")

    if register_scaffold and is_real_stack:
        registered = _register_initial_scaffold_req(
            target_dir,
            profile,
            next_ms,
            came_from_initial_profile=(initial_profile is not None),
            dry_run=dry_run,
        )
        if registered:
            mode_prefix = "[DRY-RUN] " if dry_run else ""
            print(
                f"[OK] {mode_prefix}Requerimiento inicial registrado en docs/backlog/pending.md: "
                "REQ-DESK-CORE-001 (packaging-infra)"
            )

    return (
        f"{profile['runtime_label']} "
        f"({profile['ecosystem']} / {profile['language']} / {profile['ui_toolkit']} / v{effective_ver})"
    )


def run_update(
    target_dir: Path,
    harness: Optional[str] = None,
    dry_run: bool = False,
    refresh_stack: bool = False,
    ci: Optional[str] = None,
    register_scaffold: bool = True,
) -> bool:
    """Actualiza plantillas, skills, reglas gestionadas y hook pre-commit sin tocar docs/ existentes."""
    target_dir = Path(target_dir).resolve()
    spec_dir = target_dir / ".spec"
    docs_dir = target_dir / "docs"

    if not spec_dir.exists() or not docs_dir.exists():
        print("[ERROR] El proyecto no tiene .spec/ y docs/. Ejecuta 'desktop-spec init' primero.")
        return False

    templates_root = locate_framework_asset("templates")
    harnesses_root = locate_framework_asset("harnesses")
    if not templates_root or not harnesses_root:
        print("[ERROR] No se localizaron los activos base de desktop-spec (templates/ y harnesses/).")
        return False

    mode_label = "[DRY-RUN] " if dry_run else ""
    print(f"\n[INFO] {mode_label}Actualizando desktop-spec en: {target_dir}")

    if refresh_stack:
        stack_summary = _refresh_detected_stack(
            target_dir, dry_run=dry_run, register_scaffold=register_scaffold
        )
        print(f"[OK] {mode_label}Stack sincronizado en .spec/config.yaml y tech-stack.md: {stack_summary}")

    # 1. Blueprints .spec/templates/
    bp_src = templates_root / ".spec" / "templates"
    bp_dest = spec_dir / "templates"
    updated_bps = 0
    if bp_src.exists():
        if not dry_run:
            bp_dest.mkdir(parents=True, exist_ok=True)
        for bp in sorted(bp_src.glob("*.md")):
            updated_bps += 1
            if not dry_run:
                shutil.copy2(bp, bp_dest / bp.name)
    print(f"[OK] {mode_label}Blueprints actualizados en .spec/templates/: {updated_bps}")

    # 2. Harnesses objetivo y docs faltantes no destructivos
    if harness == "all":
        target_harnesses = list(HARNESS_NAMES)
    elif harness in HARNESS_NAMES:
        target_harnesses = [harness]
    else:
        target_harnesses = detect_installed_harnesses(target_dir) or ["antigravity"]

    effective_harness = target_harnesses[0] if len(target_harnesses) == 1 else "all"
    created_docs = _ensure_missing_docs_non_destructive(
        target_dir, templates_root, dry_run=dry_run, harness=effective_harness
    )
    if created_docs:
        print(f"[OK] {mode_label}Documentos base faltantes creados: {', '.join(created_docs)}")

    # 3. Harnesses
    for h in target_harnesses:
        for line in install_or_update_harness(target_dir, templates_root, harnesses_root, h, dry_run=dry_run):
            if line.startswith("[WARN]"):
                print(f"{mode_label}{line}")
            else:
                prefix = "" if line.startswith("[DRY-RUN]") else mode_label
                print(f"[OK] {prefix}{line}")

    # 4. .graphifyignore
    gi_src = templates_root / ".graphifyignore"
    if gi_src.exists():
        gi_added = merge_graphifyignore(target_dir / ".graphifyignore", gi_src, dry_run=dry_run)
        if gi_added == -1:
            print(f"[OK] {mode_label}.graphifyignore creado")
        elif gi_added > 0:
            print(f"[OK] {mode_label}.graphifyignore ampliado con {gi_added} exclusiones nuevas")

    # 5. Pre-commit hook
    hook_src = templates_root / ".githooks" / "pre-commit"
    if hook_src.exists():
        hook_res = update_pre_commit_hook(target_dir, hook_src, dry_run=dry_run)
        if hook_res != "NO_GIT":
            print(f"[OK] {mode_label}.git/hooks/pre-commit: {hook_res}")

    # 5b. Guardrail CI GitHub Actions opt-in
    ci_res = update_github_ci_workflow(
        target_dir, templates_root, ci=ci, force=False, dry_run=dry_run
    )
    if ci_res in ("CREATED", "UPDATED"):
        print(f"[OK] {mode_label}.github/workflows/desktop-spec-check.yml: {ci_res}")
    elif ci_res == "SKIPPED_CUSTOM":
        print(
            f"[INFO] {mode_label}.github/workflows/desktop-spec-check.yml personalizado detectado "
            "(conservado sin sobrescribir)"
        )

    # 6. Sincronizar e inspeccionar
    if not dry_run:
        from desktop_spec.commands.check_cmd import run_check

        run_sync_index(target_dir)
        return run_check(target_dir)

    print("[INFO] Simulacion --dry-run finalizada sin escribir archivos.")
    return True
