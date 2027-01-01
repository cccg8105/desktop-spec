import datetime
import os
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

from desktop_spec.commands.sync_index_cmd import collect_active_requirements, run_sync_index
from desktop_spec.common import _clean_yaml_scalar, read_config_settings, slugify
from desktop_spec.detector.ecosystem_detector import build_profile_context
from desktop_spec.validator.schema_validator import locate_framework_asset

VALID_SCOPES = ("ui-only", "domain-only", "full-module", "packaging-infra")


def _find_audit_proposal(project_root: Path, audit_id: str) -> Optional[Dict[str, str]]:
    """Busca una propuesta AUDIT-DESK-* en docs/backlog/audit-proposals.md."""
    audit_file = project_root / "docs" / "backlog" / "audit-proposals.md"
    if not audit_file.exists():
        return None
    content = audit_file.read_text(encoding="utf-8")
    clean_id = audit_id.strip("[]")
    pattern = rf"###\s*\[{re.escape(clean_id)}\]\s*([^\n\r]+)(.*?)(?=###\s*\[|\Z)"
    match = re.search(pattern, content, re.DOTALL)
    if not match:
        return None

    title = match.group(1).strip()
    body = match.group(2)

    m_mod = re.search(r"-\s*\*\*(?:Dominio|M[oó]dulo):\*\*\s*`?([a-zA-Z0-9_-]+)`?", body)
    m_imp = re.search(
        r"-\s*\*\*Impacto Estimado:\*\*\s*`?(MAJOR|MINOR|PATCH)`?", body, re.IGNORECASE
    )
    m_sev = re.search(r"-\s*\*\*Severidad Sugerida:\*\*\s*`?(P[123])`?", body, re.IGNORECASE)
    m_evid = re.search(r"-\s*\*\*Evidencia en C[oó]digo:\*\*\s*`?([^`\n\r]+)`?", body)

    return {
        "id": clean_id,
        "title": title,
        "module": m_mod.group(1).strip() if m_mod else "core",
        "impact": m_imp.group(1).strip().upper() if m_imp else "PATCH",
        "priority": m_sev.group(1).strip().upper() if m_sev else "P2",
        "evidence": m_evid.group(1).strip() if m_evid else "",
    }


def _mark_audit_promoted(project_root: Path, audit_id: str, req_id: str) -> bool:
    """Marca una propuesta AUDIT-DESK-* como promovida en audit-proposals.md."""
    audit_file = project_root / "docs" / "backlog" / "audit-proposals.md"
    if not audit_file.exists():
        return False
    content = audit_file.read_text(encoding="utf-8")
    clean_id = audit_id.strip("[]")
    pattern = rf"(###\s*\[{re.escape(clean_id)}\][^\n\r]*\n.*?-\s*\*\*Estado:\*\*\s*)([^\n\r]+)"
    updated, count = re.subn(
        pattern, rf"\1Promovido a {req_id}", content, count=1, flags=re.DOTALL
    )
    if count > 0:
        audit_file.write_text(updated, encoding="utf-8")
        return True
    return False


def _resolve_desktop_artifact(
    cfg: Dict,
    ecosystem: str,
    scope: str,
    module: str,
    slug: str,
    slug_snake: str,
    slug_pascal: str,
) -> str:
    """Calcula la ruta del artefacto principal segun ecosistema, alcance y modulo."""
    ui_dir = str(cfg.get("ui_dir", "src/Views")).rstrip("/")
    modules_dir = str(cfg.get("modules_dir", "src/Modules")).rstrip("/")
    src_ext = str(cfg.get("src_ext", ".cs"))
    mod_lower = module.lower()
    mod_pascal = "".join(p.capitalize() for p in re.split(r"[-_]", mod_lower) if p) or "Core"

    if scope == "packaging-infra":
        return f".github/workflows/{slug}.yml"

    if scope == "ui-only":
        if ecosystem == "avalonia":
            return f"{ui_dir}/{mod_pascal}/{slug_pascal}View.axaml"
        if ecosystem in ("wpf", "winui3", "maui-desktop"):
            return f"{ui_dir}/{mod_pascal}/{slug_pascal}View.xaml"
        if ecosystem in ("pyside6", "pyqt6", "flet"):
            return f"{ui_dir}/{mod_lower}/{slug_snake}_view.py"
        if ecosystem == "compose-desktop":
            return f"{ui_dir}/{mod_lower}/{slug_pascal}Screen.kt"
        if ecosystem == "javafx":
            return f"{ui_dir}/{mod_lower}/{slug_pascal}Controller.java"
        if ecosystem == "rust-native":
            return f"{ui_dir}/{mod_lower}/{slug_snake}.rs"
        if ecosystem == "qt-cpp":
            return f"{ui_dir}/{mod_lower}/{slug_pascal}View.qml"
        if ecosystem in ("tauri", "electron", "wails"):
            return f"{ui_dir}/{mod_lower}/{slug_pascal}.tsx"
        if ecosystem == "flutter-desktop":
            return f"{ui_dir}/{mod_lower}/{slug_snake}_page.dart"
        if ecosystem == "swift-macos":
            return f"{ui_dir}/{mod_pascal}/{slug_pascal}View.swift"
        return f"{ui_dir}/{mod_lower}/{slug_pascal}{src_ext}"

    if ecosystem in ("pyside6", "pyqt6", "flet"):
        return f"{modules_dir}/{mod_lower}/{slug_snake}.py"
    if ecosystem in ("rust-native", "tauri"):
        return f"{modules_dir}/{mod_lower}/{slug_snake}.rs"
    if ecosystem == "electron":
        return f"{modules_dir}/{mod_lower}/{slug_snake}.ts"
    if ecosystem == "wails":
        return f"{modules_dir}/{mod_lower}/{slug_snake}.go"
    if ecosystem == "flutter-desktop":
        return f"{modules_dir}/{mod_lower}/{slug_snake}.dart"
    if ecosystem == "swift-macos":
        return f"{modules_dir}/{mod_pascal}/{slug_pascal}.swift"
    if ecosystem == "qt-cpp":
        return f"{modules_dir}/{mod_lower}/{slug_pascal}.cpp"
    return f"{modules_dir}/{mod_lower}/{slug_pascal}{src_ext}"


def _load_blueprint_template(project_root: Path, filename: str) -> Optional[str]:
    """Carga una plantilla funcional desde .spec/templates/ con fallback a los assets del framework."""
    local_tpl = project_root / ".spec" / "templates" / filename
    if local_tpl.is_file():
        return local_tpl.read_text(encoding="utf-8")
    templates_root = locate_framework_asset("templates")
    if templates_root:
        fw_tpl = templates_root / ".spec" / "templates" / filename
        if fw_tpl.is_file():
            return fw_tpl.read_text(encoding="utf-8")
    return None


def _extract_spec_id(rel_path: str, prefix: str, mod_upper: str, next_num: int) -> str:
    stem = Path(rel_path).stem
    m = re.match(rf"^({re.escape(prefix)}-[A-Z0-9]+-[0-9]+)", stem)
    if m:
        return m.group(1)
    return f"{prefix}-{mod_upper}-{next_num:03d}"


def _resolve_functional_dest(project_root: Path, ref_path: str) -> Optional[Path]:
    clean_rel = ref_path.strip().replace("\\", "/").lstrip("./")
    if not clean_rel.startswith("docs/functional/") or not clean_rel.endswith(".md"):
        return None
    func_root = (project_root / "docs" / "functional").resolve()
    dest = (project_root / clean_rel).resolve()
    try:
        dest.relative_to(func_root)
    except ValueError:
        return None
    return dest


def _scaffold_use_case_spec(
    project_root: Path,
    uc_rel: str,
    uc_id: str,
    req_id: str,
    title: str,
    mod_lower: str,
    mod_pascal: str,
    slug_pascal: str,
    target_version: str,
    today_iso: str,
) -> Optional[str]:
    dest = _resolve_functional_dest(project_root, uc_rel)
    if dest is None:
        return None
    if dest.exists():
        print(f"[INFO] Caso de uso existente conservado sin sobrescribir: {uc_rel}")
        return None

    raw = _load_blueprint_template(project_root, "_template_use_case.md")
    if not raw:
        return None

    safe_title = title.replace('"', "'").strip()
    if len(safe_title) < 5:
        safe_title = f"Caso de uso {safe_title}"
    mod_val = mod_lower if len(mod_lower) >= 2 else f"{mod_lower}_mod"
    ver_label = target_version if target_version.startswith("v") else f"v{target_version}"
    changelog_rel = os.path.relpath(
        project_root / "docs" / "backlog" / "changelog.md", dest.parent
    ).replace("\\", "/")

    content = raw
    content = content.replace("id: UC-[MODULO]-[NUM]", f"id: {uc_id}\nrequirement: {req_id}")
    content = content.replace(
        'title: "[Nombre del Caso de Uso de Dominio]"', f'title: "{safe_title}"'
    )
    content = content.replace('module: "[core | catalog | ledger | sync]"', f'module: "{mod_val}"')
    content = content.replace(
        'actor: "[Operador Local | Worker en Segundo Plano | Modulo Invocador]"',
        'actor: "Operador Local"',
    )
    content = re.sub(r"^status:\s*Activo\s*$", "status: Borrador", content, count=1, flags=re.MULTILINE)
    content = content.replace(
        'trigger: "[Comando de aplicacion o evento interno que inicia el caso de uso]"',
        f'trigger: "Ejecucion de {safe_title}"',
    )
    content = content.replace("UC-[MODULO]-[NUM]", uc_id)
    content = content.replace("[Nombre del Caso de Uso de Dominio]", safe_title)
    content = content.replace("[core | catalog | ledger | sync]", mod_val)
    content = content.replace("[Operador Local | Worker en Segundo Plano | Modulo Invocador]", "Operador Local")
    content = content.replace(
        "[Comando de aplicacion en fachada del modulo o evento interno del Event Bus]",
        f"Ejecucion de {safe_title}",
    )
    content = content.replace("[ESTADO_VALIDO]", "Activo")
    content = content.replace("[Nombre de la Regla Invariante de Operacion]", f"Validacion de {safe_title}")
    content = content.replace("[Invariante Permanente de Entidad]", f"Consistencia de {slug_pascal}")
    content = content.replace("[ModuloService]", f"{mod_pascal}Service")
    content = content.replace("[InputDTO]", f"{slug_pascal}InputDTO")
    content = content.replace("[EntidadDominio]", f"{slug_pascal}Entity")
    content = content.replace("[nombre_tabla]", f"{mod_val}_records")
    content = content.replace("[Modulo].[Entidad]", f"{mod_pascal}.{slug_pascal}")
    content = content.replace("REQ-DESK-[MODULO]-001", req_id)
    content = content.replace("`v0.1.0`", f"`{ver_label}`")
    content = content.replace("YYYY-MM-DD", today_iso)
    content = content.replace("../../backlog/changelog.md", changelog_rel)

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return dest.relative_to(project_root).as_posix()


def _scaffold_user_flow_spec(
    project_root: Path,
    uf_rel: str,
    uf_id: str,
    uc_id_or_na: str,
    req_id: str,
    title: str,
    mod_lower: str,
    target_version: str,
    today_iso: str,
) -> Optional[str]:
    dest = _resolve_functional_dest(project_root, uf_rel)
    if dest is None:
        return None
    if dest.exists():
        print(f"[INFO] Flujo UX existente conservado sin sobrescribir: {uf_rel}")
        return None

    raw = _load_blueprint_template(project_root, "_template_user_flow.md")
    if not raw:
        return None

    safe_title = title.replace('"', "'").strip()
    if len(safe_title) < 5:
        safe_title = f"Flujo {safe_title}"
    mod_val = mod_lower if len(mod_lower) >= 2 else f"{mod_lower}_mod"
    ver_label = target_version if target_version.startswith("v") else f"v{target_version}"
    changelog_rel = os.path.relpath(
        project_root / "docs" / "backlog" / "changelog.md", dest.parent
    ).replace("\\", "/")

    content = raw
    content = content.replace("id: UF-[MODULO]-[NUM]", f"id: {uf_id}\nrequirement: {req_id}")
    content = content.replace(
        'title: "[Nombre del Flujo de Interaccion Nativo]"', f'title: "{safe_title}"'
    )
    content = content.replace(
        'module: "[core | catalog | shell | settings]"', f'module: "{mod_val}"'
    )
    content = content.replace('actor: "[Operador Local | Usuario]"', 'actor: "Operador Local"')
    content = content.replace('window_target: "[MainWindow | EditorDialog]"', 'window_target: "MainWindow"')
    content = content.replace(
        'entry_trigger: "[Menu Archivo -> Accion o atajo Ctrl+N / Cmd+N]"',
        f'entry_trigger: "Accion inicial para {safe_title}"',
    )
    content = re.sub(r"^status:\s*Activo\s*$", "status: Borrador", content, count=1, flags=re.MULTILINE)
    content = content.replace('invokes_use_case: "UC-[MODULO]-[NUM]"', f'invokes_use_case: "{uc_id_or_na}"')
    content = content.replace("UF-[MODULO]-[NUM]", uf_id)
    content = content.replace("UF_[MODULO]_[NUM]", uf_id.replace("-", "_"))
    content = content.replace("UC-[MODULO]-[NUM]", uc_id_or_na)
    content = content.replace("[Nombre del Flujo de Interaccion Nativo]", safe_title)
    content = content.replace("[core | catalog | shell | settings]", mod_val)
    content = content.replace("[Operador Local | Usuario]", "Operador Local")
    content = content.replace("[MainWindow | EditorDialog]", "MainWindow")
    content = content.replace(
        "[Menu Archivo -> Nuevo, boton de barra de herramientas o atajo Ctrl+N / Cmd+N]",
        f"Accion inicial para {safe_title}",
    )
    content = content.replace("REQ-DESK-[MODULO]-001", req_id)
    content = content.replace("`v0.1.0`", f"`{ver_label}`")
    content = content.replace("YYYY-MM-DD", today_iso)
    content = content.replace("../../backlog/changelog.md", changelog_rel)

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return dest.relative_to(project_root).as_posix()


def _scaffold_change_spec(
    project_root: Path,
    req_id: str,
    impact: str,
    title: str,
    today_iso: str,
) -> Tuple[str, bool]:
    """Genera el documento de detalle de cambio en docs/backlog/changes/{req_id}.md sin sobrescribir."""
    rel_path = f"docs/backlog/changes/{req_id}.md"
    dest = project_root / rel_path
    if dest.exists():
        print(f"[INFO] Detalle de cambio existente conservado sin sobrescribir: {rel_path}")
        return rel_path, False

    safe_title = title.replace('"', "'").strip()
    raw = _load_blueprint_template(project_root, "_template_change_spec.md")
    if raw:
        content = raw
        content = content.replace("CHG-REQ-DESK-[MODULO]-[NUM]", f"CHG-{req_id}")
        content = content.replace("REQ-DESK-[MODULO]-[NUM]", req_id)
        content = content.replace('"[MAJOR | MINOR | PATCH]"', f'"{impact.upper()}"')
        content = content.replace("[MAJOR | MINOR | PATCH]", impact.upper())
        content = content.replace("[Titulo del Requerimiento]", safe_title)
        content = content.replace("YYYY-MM-DD", today_iso)
    else:
        content = (
            "---\n"
            f"id: CHG-{req_id}\n"
            f"requirement: {req_id}\n"
            f'impact_type: "{impact.upper()}"\n'
            "status: Borrador\n"
            f"date: {today_iso}\n"
            "---\n\n"
            f"# CHG-{req_id}: {safe_title}\n\n"
            "## 1. Contexto y Objetivo / Diagnostico (/diagnose)\n"
            "- Describir el objetivo del cambio o diagnostico.\n\n"
            "## 2. Impacto en Documentos Vivos (Delta)\n\n"
            "| Documento Vivo | Tipo (`UC`/`UF`/`Design`/`Technical`) | Accion (`Enriquecer`/`Crear`/`Sin impacto`) | Detalle del Delta |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| `N/A` | `Technical` | `Sin impacto` | Pendiente de analisis |\n\n"
            "## 3. Diseno Tactico y Plan Paso a Paso\n"
            "1. Plan de implementacion pendiente.\n\n"
            "## 4. Plan de Pruebas y Riesgos\n"
            "- Plan de pruebas pendiente.\n"
        )

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return rel_path, True


def _is_multi_file_backlog(project_root: Path, cfg: Dict) -> bool:
    """Determina si el backlog usa modo multi-archivo (docs/backlog/items/*.md)."""
    if cfg.get("backlog_mode") == "multi-file":
        return True
    if cfg.get("backlog_mode"):
        return False

    cfg_file = project_root / ".spec" / "config.yaml"
    if not cfg_file.is_file():
        return False
    raw = cfg_file.read_text(encoding="utf-8", errors="ignore")
    in_backlog = False
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            in_backlog = bool(re.match(r"^backlog\s*:\s*$", stripped))
            continue
        if in_backlog:
            m = re.match(r"^mode\s*:\s*(.+)$", stripped)
            if m:
                return _clean_yaml_scalar(m.group(1)).lower() == "multi-file"
    return False


def _mask_sync_items(text: str) -> str:
    """Enmascara el bloque SYNC:ITEMS conservando longitudes exactas para no desviar indices."""
    return re.sub(
        r"<!--\s*SYNC:ITEMS:START\s*-->.*?<!--\s*SYNC:ITEMS:END\s*-->",
        lambda m: " " * len(m.group(0)),
        text,
        flags=re.DOTALL,
    )


def _insert_req_under_milestone(pending_content: str, req_block: str, target_version: str) -> str:
    """Inserta un bloque REQ-DESK-* bajo el encabezado ## Milestone correspondiente."""
    ver_header = target_version if target_version.startswith("v") else f"v{target_version}"
    header_re = re.compile(rf"^##\s+Milestone\s+{re.escape(ver_header)}\b[^\n]*", re.MULTILINE)
    masked_content = _mask_sync_items(pending_content)
    match = header_re.search(masked_content)
    clean_req = req_block.strip()

    if not match:
        sync_m = re.search(r"<!--\s*SYNC:ITEMS:START\s*-->", pending_content)
        if sync_m:
            before_sync = pending_content[: sync_m.start()].rstrip()
            after_sync = pending_content[sync_m.start() :]
            if before_sync.endswith("---"):
                before_sync = before_sync[:-3].rstrip()
            sep_prefix = f"{before_sync}\n\n---\n\n" if before_sync else ""
            return f"{sep_prefix}## Milestone {ver_header}\n\n{clean_req}\n\n---\n\n{after_sync}"
        base = pending_content.rstrip()
        if base:
            return f"{base}\n\n---\n\n## Milestone {ver_header}\n\n{clean_req}\n"
        return f"## Milestone {ver_header}\n\n{clean_req}\n"

    sec_start = match.end()
    next_ms = re.search(r"\n##\s+Milestone\s+", masked_content[sec_start:])
    sec_end = sec_start + next_ms.start() if next_ms else len(pending_content)

    section_body = pending_content[sec_start:sec_end]
    section_body = re.sub(
        r"^[ \t]*\*\(Sin requerimientos pendientes[^\n]*\)\*[ \t]*\r?\n?",
        "",
        section_body,
        flags=re.MULTILINE,
    )

    trailing_sep = ""
    if next_ms:
        sep_match = re.search(r"\n---\s*\Z", section_body)
        if sep_match:
            trailing_sep = "\n\n---"
            section_body = section_body[:sep_match.start()]

    section_body_clean = section_body.strip()
    if section_body_clean:
        new_section = f"\n\n{section_body_clean}\n\n{clean_req}{trailing_sep}"
    else:
        new_section = f"\n\n{clean_req}{trailing_sep}"

    if next_ms:
        return (
            pending_content[:sec_start]
            + new_section
            + "\n"
            + pending_content[sec_end:]
        )
    return pending_content[:sec_start] + new_section + "\n"


def run_new_req(
    project_root: Path,
    title: Optional[str] = None,
    module: str = "core",
    priority: str = "P2",
    impact: str = "MINOR",
    scope: Optional[str] = None,
    target_version: Optional[str] = None,
    uf_ref: Optional[str] = None,
    uc_ref: Optional[str] = None,
    tokens: Optional[str] = None,
    fast_track: bool = False,
    from_audit: Optional[str] = None,
    scaffold_specs: bool = False,
    per_file: Optional[bool] = None,
    with_change_spec: bool = False,
) -> Optional[str]:
    """Registra un requerimiento REQ-DESK-* en pending.md o items/{req_id}.md y sincroniza indices."""
    project_root = Path(project_root).resolve()
    pending_file = project_root / "docs" / "backlog" / "pending.md"
    changelog_file = project_root / "docs" / "backlog" / "changelog.md"

    if not pending_file.exists():
        print("[ERROR] docs/backlog/pending.md no encontrado. Ejecuta 'desktop-spec init' primero.")
        return None

    audit_info: Optional[Dict[str, str]] = None
    if from_audit:
        audit_info = _find_audit_proposal(project_root, from_audit)
        if not audit_info:
            print(f"[ERROR] Propuesta '{from_audit}' no encontrada en docs/backlog/audit-proposals.md.")
            return None
        title = title or audit_info["title"]
        module = audit_info["module"]
        impact = audit_info["impact"]
        priority = priority if priority != "P2" else audit_info["priority"]
        print(f"[INFO] Promoviendo [{audit_info['id']}]: '{title}' ({impact}, {priority})")
    elif not title:
        print("[ERROR] Debes indicar un titulo o usar --from-audit <ID>.")
        return None

    if scope is not None and scope not in VALID_SCOPES:
        print(f"[ERROR] Scope invalido '{scope}'. Valores permitidos: {', '.join(VALID_SCOPES)}")
        return None

    if scope is None:
        if uf_ref and not uc_ref:
            resolved_scope = "ui-only"
        elif uc_ref and not uf_ref:
            resolved_scope = "domain-only"
        else:
            resolved_scope = "full-module"
    else:
        resolved_scope = scope

    pending_content = pending_file.read_text(encoding="utf-8")
    changelog_content = changelog_file.read_text(encoding="utf-8") if changelog_file.exists() else ""

    mod_upper = re.sub(r"[^A-Z0-9]", "", module.upper()) or "CORE"
    mod_lower = re.sub(r"[^a-zA-Z0-9_-]", "", module.lower()) or "core"
    active_blocks = collect_active_requirements(pending_file.parent)
    extra_blocks_text = "\n".join(block for block, item_path in active_blocks if item_path is not None)
    combined = re.sub(
        r"```.*?```",
        "",
        pending_content + "\n" + changelog_content + "\n" + extra_blocks_text,
        flags=re.DOTALL,
    )
    existing_ids = re.findall(rf"REQ-(?:DESK-)?{mod_upper}-(\d+)", combined)
    next_num = max(int(i) for i in existing_ids) + 1 if existing_ids else 1
    req_id = f"REQ-DESK-{mod_upper}-{next_num:03d}"

    cfg = read_config_settings(project_root)
    use_per_file = bool(per_file) if per_file is not None else _is_multi_file_backlog(project_root, cfg)
    profile = build_profile_context(project_root, ecosystem_key=cfg["ecosystem"])

    if not target_version:
        v_match = re.search(r"##\s+Milestone\s+([^\s\n]+)", _mask_sync_items(pending_content))
        target_version = v_match.group(1).strip() if v_match else cfg["current_milestone"]

    is_fast_track = fast_track or (impact.upper() == "PATCH")
    slug = slugify(title)
    slug_snake = slug.replace("-", "_")
    slug_pascal = "".join(p.capitalize() for p in slug.split("-")) or "Feature"

    src_artifact = _resolve_desktop_artifact(
        cfg=cfg,
        ecosystem=profile["ecosystem"],
        scope=resolved_scope,
        module=mod_lower,
        slug=slug,
        slug_snake=slug_snake,
        slug_pascal=slug_pascal,
    )
    test_artifact = (
        str(cfg["test_pattern"])
        .replace("{slug}", slug)
        .replace("{slug_snake}", slug_snake)
        .replace("{slug_pascal}", slug_pascal)
        .replace("{module}", mod_lower)
        .replace("{domain}", mod_lower)
    )

    if audit_info and audit_info.get("evidence"):
        clean_evid = audit_info["evidence"].split(":")[0].strip()
        if (project_root / clean_evid).exists():
            src_artifact = clean_evid

    action_src = "MODIFY" if (project_root / src_artifact).exists() else "NEW"
    token_line = tokens or "color-surface, color-primary, color-text-main"
    token_spans = ", ".join(
        f"`{t.strip('` ')}`" for t in token_line.split(",") if t.strip("` ")
    )

    if is_fast_track:
        resolved_uf = uf_ref or "N/A (PATCH / Fast-Track)"
        resolved_uc = uc_ref or "N/A (PATCH / Fast-Track)"
        tech_refs = "`docs/design/tokens-and-themes.md`, `docs/technical/modular-architecture.md`"
        tipo_label = "Hotfix / Fix (PATCH - Fast-Track)"
        restrictions_block = (
            "  - Carril Fast-Track (`PATCH`): prohibido romper fachadas de modulo, "
            "contratos de ventana, migraciones destructivas o quemar colores hex fuera de tokens."
        )
        criteria_block = (
            "- [ ] Reproducir el defecto mediante test automatizado de regresion en rojo antes del fix.\n"
            "- [ ] Aplicar correccion minima verificando tests unitarios y de UI al 100%."
        )
    else:
        if resolved_scope == "ui-only":
            resolved_uf = uf_ref or f"docs/functional/user-flows/UF-{mod_upper}-{next_num:03d}-{slug}.md"
            resolved_uc = uc_ref or "N/A (ui-only)"
            tech_refs = "`docs/design/tokens-and-themes.md`, `docs/technical/windowing-and-os-contracts.md`"
        elif resolved_scope == "domain-only":
            resolved_uf = uf_ref or "N/A (domain-only)"
            resolved_uc = uc_ref or f"docs/functional/use-cases/UC-{mod_upper}-{next_num:03d}-{slug}.md"
            tech_refs = "`docs/technical/modular-architecture.md`, `docs/technical/local-persistence.md`"
        elif resolved_scope == "packaging-infra":
            resolved_uf = uf_ref or "N/A (packaging-infra)"
            resolved_uc = uc_ref or "N/A (packaging-infra)"
            tech_refs = "`docs/technical/packaging-and-release.md`, `docs/technical/tech-stack.md`"
        else:
            resolved_uf = uf_ref or f"docs/functional/user-flows/UF-{mod_upper}-{next_num:03d}-{slug}.md"
            resolved_uc = uc_ref or f"docs/functional/use-cases/UC-{mod_upper}-{next_num:03d}-{slug}.md"
            tech_refs = (
                "`docs/design/tokens-and-themes.md`, `docs/technical/modular-architecture.md`, "
                "`docs/technical/windowing-and-os-contracts.md`, `docs/technical/local-persistence.md`"
            )

        tipo_label = f"Feature ({impact.upper()})"
        restrictions_block = (
            "  - Respetar fronteras del monolito modular (fachadas publicas), no bloquear el hilo UI, "
            "usar OS Keyring para secretos y consumir semantic design tokens."
        )
        criteria_block = (
            "- [ ] Implementar flujo UX y/o caso de uso segun alcance respetando invariantes OCL y estados borde.\n"
            "- [ ] Pruebas unitarias, de arquitectura modular y de UI headless pasando al 100%."
        )

    change_spec_line = (
        f"\n- **Detalle de Cambio:** `docs/backlog/changes/{req_id}.md`"
        if with_change_spec
        else ""
    )

    req_block = f"""
### [{req_id}] {title}
- **Prioridad:** {priority}
- **Tipo:** {tipo_label}
- **Alcance (Scope):** `{resolved_scope}`
- **Versión Objetivo:** `{target_version}`
- **Flujos UX (`UF-*`):** `{resolved_uf}`
- **Casos de Uso (`UC-*`):** `{resolved_uc}`
- **Referencias Técnicas:** {tech_refs}{change_spec_line}
- **Módulos Afectados:** `{mod_lower}`
- **Tokens Consumidos:** {token_spans}

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `{src_artifact}` [{action_src}]
  - `{test_artifact}` [NEW]
- **Restricciones:**
{restrictions_block}

#### Criterios de Aceptación:
{criteria_block}
"""

    if use_per_file:
        items_dir = pending_file.parent / "items"
        items_dir.mkdir(parents=True, exist_ok=True)
        item_file = items_dir / f"{req_id}.md"
        item_file.write_text(req_block.strip() + "\n", encoding="utf-8")
        created_target_rel = f"docs/backlog/items/{req_id}.md"
    else:
        updated_pending = _insert_req_under_milestone(pending_content, req_block, target_version)
        pending_file.write_text(updated_pending, encoding="utf-8")
        created_target_rel = "docs/backlog/pending.md"

    if from_audit and _mark_audit_promoted(project_root, from_audit, req_id):
        print(f"[OK] Estado actualizado en audit-proposals.md: Promovido a {req_id}")

    today_iso = datetime.date.today().isoformat()
    if with_change_spec:
        change_spec_rel, created_cs = _scaffold_change_spec(
            project_root=project_root,
            req_id=req_id,
            impact=impact,
            title=title,
            today_iso=today_iso,
        )
        if created_cs:
            print(f"[OK] Detalle de cambio generado: {change_spec_rel}")

    created_specs = []
    if scaffold_specs:
        mod_pascal = "".join(p.capitalize() for p in re.split(r"[-_]", mod_lower) if p) or "Core"
        has_uc_path = (
            not resolved_uc.upper().startswith("N/A")
            and resolved_uc.replace("\\", "/").lstrip("./").startswith("docs/functional/")
        )
        uc_id_for_uf = (
            _extract_spec_id(resolved_uc, "UC", mod_upper, next_num) if has_uc_path else "N/A"
        )
        if has_uc_path:
            created_uc = _scaffold_use_case_spec(
                project_root=project_root,
                uc_rel=resolved_uc,
                uc_id=uc_id_for_uf,
                req_id=req_id,
                title=title,
                mod_lower=mod_lower,
                mod_pascal=mod_pascal,
                slug_pascal=slug_pascal,
                target_version=target_version,
                today_iso=today_iso,
            )
            if created_uc:
                created_specs.append(created_uc)
                print(f"[OK] Borrador UC generado: {created_uc}")

        has_uf_path = (
            not resolved_uf.upper().startswith("N/A")
            and resolved_uf.replace("\\", "/").lstrip("./").startswith("docs/functional/")
        )
        if has_uf_path:
            uf_id = _extract_spec_id(resolved_uf, "UF", mod_upper, next_num)
            created_uf = _scaffold_user_flow_spec(
                project_root=project_root,
                uf_rel=resolved_uf,
                uf_id=uf_id,
                uc_id_or_na=uc_id_for_uf,
                req_id=req_id,
                title=title,
                mod_lower=mod_lower,
                target_version=target_version,
                today_iso=today_iso,
            )
            if created_uf:
                created_specs.append(created_uf)
                print(f"[OK] Borrador UF generado: {created_uf}")

    run_sync_index(project_root, sync_pending_items=not use_per_file)
    print(f"[OK] Requerimiento creado: {req_id} en {created_target_rel}")
    if not is_fast_track:
        if not resolved_uf.upper().startswith("N/A") and resolved_uf not in created_specs:
            print(f"[INFO] Crea/actualiza '{resolved_uf}' antes de ejecutar 'desktop-spec check'.")
        if not resolved_uc.upper().startswith("N/A") and resolved_uc not in created_specs:
            print(f"[INFO] Crea/actualiza '{resolved_uc}' antes de ejecutar 'desktop-spec check'.")
    return req_id
