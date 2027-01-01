import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from desktop_spec.commands.sync_index_cmd import collect_active_requirements
from desktop_spec.common import read_config_settings
from desktop_spec.security import run_offline_security_audit
from desktop_spec.validator.boundary_checker import run_boundary_checks
from desktop_spec.validator.schema_validator import (
    count_rolling_history_rows,
    extract_design_tokens_summary,
    extract_requirement_data,
    extract_use_case_data,
    extract_user_flow_data,
    load_json_schema,
    parse_yaml_frontmatter,
    validate_against_schema,
    validate_w3c_tokens_dict,
)

DESKTOP_SOURCE_EXTENSIONS = {
    ".cs",
    ".xaml",
    ".axaml",
    ".py",
    ".kt",
    ".kts",
    ".java",
    ".fxml",
    ".rs",
    ".slint",
    ".cpp",
    ".cc",
    ".cxx",
    ".hpp",
    ".h",
    ".qml",
    ".ui",
    ".qrc",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".go",
    ".dart",
    ".swift",
}

NON_SOURCE_PREFIXES = (
    "docs/",
    ".spec/",
    "tests/",
    "test/",
    ".agents/",
    ".gemini/",
    ".cursor/",
    ".claude/",
    ".windsurf/",
    ".grok/",
    ".github/",
    "assets/",
    "resources/",
)

STRICT_TOKEN_UI_EXTS = {
    ".xaml",
    ".axaml",
    ".qml",
    ".ui",
    ".qss",
    ".slint",
    ".kt",
    ".py",
    ".cs",
    ".rs",
    ".tsx",
    ".jsx",
    ".ts",
    ".js",
    ".css",
    ".scss",
    ".dart",
    ".swift",
}

ROOT_NON_SOURCE_FILES = {
    "setup.py",
    "build.rs",
}

SEMVER_TARGET_RE = re.compile(r"^v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
VALID_HOOK_MODES: Tuple[str, ...] = ("deny", "ask", "off")

STRICT_TOKEN_SKIP_DIRS = {
    "node_modules",
    ".git",
    "bin",
    "obj",
    "target",
    "build",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".gradle",
    ".idea",
    ".vs",
    "out",
    "tests",
    "test",
}

BURNED_HEX_RE = re.compile(r"(?<![0-9A-Za-z_#])#(?:[0-9A-Fa-f]{8}|[0-9A-Fa-f]{6})\b")

EXPECTED_TECHNICAL_DOCS: Tuple[Tuple[str, str, str, str], ...] = (
    (
        "modular-architecture.md",
        "modular-architecture",
        "technical/modular-architecture.schema.json",
        "architecture_style",
    ),
    (
        "windowing-and-os-contracts.md",
        "windowing-and-os-contracts",
        "technical/windowing-and-os-contracts.schema.json",
        "window_topology",
    ),
    (
        "local-persistence.md",
        "local-persistence",
        "technical/local-persistence.schema.json",
        "storage_engine",
    ),
    (
        "tech-stack.md",
        "tech-stack",
        "technical/tech-stack.schema.json",
        "ecosystem",
    ),
    (
        "packaging-and-release.md",
        "packaging-and-release",
        "technical/packaging-and-release.schema.json",
        "branching_model",
    ),
)

VALID_MERMAID_TYPES = (
    "flowchart",
    "sequenceDiagram",
    "classDiagram",
    "erDiagram",
    "stateDiagram",
    "graph",
    "gantt",
    "pie",
    "journey",
)


def _check_markdown_links(md_file: Path, errors: List[str]) -> None:
    content = md_file.read_text(encoding="utf-8")
    stripped = re.sub(r"```.*?```", "", content, flags=re.DOTALL)
    for label, raw_target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", stripped):
        target = raw_target.strip().split()[0]
        if not target or target.startswith(
            ("http://", "https://", "mailto:", "#", "file:", "conversation:", "sidecar:")
        ):
            continue
        clean_rel = target.split("#")[0]
        if not clean_rel or "[" in clean_rel or "{{" in clean_rel:
            continue
        resolved = (md_file.parent / clean_rel).resolve()
        if not resolved.exists():
            errors.append(
                f"Enlace roto en '{md_file.name}': [{label}]({raw_target}) -> no existe '{clean_rel}'"
            )


def _is_source_code_path(rel_posix: str) -> bool:
    if rel_posix.startswith(NON_SOURCE_PREFIXES):
        return False
    p = Path(rel_posix)
    if len(p.parts) == 1:
        low_name = p.name.lower()
        if low_name in ROOT_NON_SOURCE_FILES or ".config." in low_name:
            return False
    return p.suffix.lower() in DESKTOP_SOURCE_EXTENSIONS


def _is_valid_target_version(raw_version: str) -> bool:
    clean = str(raw_version or "").strip().strip("`")
    if not clean:
        return False
    if clean.upper() in ("TBD", "VX.Y.Z", "X.Y.Z"):
        return False
    return bool(SEMVER_TARGET_RE.match(clean))


def _normalize_guard_rel_path(project_root: Path, raw_path: str) -> Optional[str]:
    text = str(raw_path or "").strip()
    if not text:
        return None
    normalized = text.replace("\\", "/")
    candidate = Path(normalized)
    try:
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (project_root / candidate).resolve()
        rel = resolved.relative_to(project_root)
    except (ValueError, OSError):
        return None
    rel_posix = rel.as_posix()
    while rel_posix.startswith("./"):
        rel_posix = rel_posix[2:]
    return rel_posix or None


def evaluate_guard_path(
    project_root: Path,
    raw_path: str,
    hook_mode: Optional[str] = None,
) -> Dict[str, str]:
    """Evalua si la edicion de un archivo cumple la compuerta PreToolUse de backlog."""
    project_root = Path(project_root).resolve()

    if hook_mode is not None:
        eff_mode = str(hook_mode).strip().lower()
    else:
        cfg = read_config_settings(project_root)
        eff_mode = str(
            (cfg.get("hooks") or {}).get("pre_tool_use_mode", "deny")
        ).strip().lower()

    if eff_mode not in VALID_HOOK_MODES:
        eff_mode = "deny"
    if eff_mode == "off":
        return {"decision": "allow"}

    rel_posix = _normalize_guard_rel_path(project_root, raw_path)
    if not rel_posix or not _is_source_code_path(rel_posix):
        return {"decision": "allow"}

    backlog_dir = project_root / "docs" / "backlog"
    active_items = collect_active_requirements(backlog_dir)
    active_reqs: List[Dict[str, object]] = []
    for raw_block, _item_path in active_items:
        req_data = extract_requirement_data(raw_block)
        req_id = str(req_data.get("id") or "").strip()
        if req_id.startswith("REQ-DESK-"):
            active_reqs.append(req_data)

    if not active_reqs:
        return {
            "decision": eff_mode,
            "reason": (
                f"Edicion bloqueada sobre '{rel_posix}': no existe ningun requerimiento "
                "REQ-DESK-* activo en docs/backlog/pending.md ni en docs/backlog/items/. "
                "Registra uno primero por Fast-Track con "
                "'dspec req:new \"<desc>\" --module <MOD> --impact PATCH --version vX.Y.Z' "
                "o por flujo completo con "
                "'dspec req:new \"<desc>\" --module <MOD> --impact MINOR --version vX.Y.Z --with-change-spec'."
            ),
        }

    matching_reqs: List[Dict[str, object]] = []
    active_ids: List[str] = []
    for req_data in active_reqs:
        req_id = str(req_data.get("id") or "").strip()
        if req_id:
            active_ids.append(req_id)
        boundaries = req_data.get("boundaries") or {}
        artifacts = boundaries.get("artifacts") if isinstance(boundaries, dict) else []
        declared_paths = {
            re.sub(r"^(?:\./)+", "", str(art.get("path") or "").replace("\\", "/"))
            for art in (artifacts or [])
            if isinstance(art, dict)
        }
        if rel_posix in declared_paths:
            matching_reqs.append(req_data)

    if not matching_reqs:
        ids_summary = ", ".join(active_ids)
        return {
            "decision": eff_mode,
            "reason": (
                f"Edicion bloqueada sobre '{rel_posix}': ninguno de los requerimientos activos "
                f"({ids_summary}) declara '{rel_posix}' en 'Fronteras y Artefactos'. "
                f"Agrega '{rel_posix}' a la seccion 'Fronteras y Artefactos' de un REQ-DESK-* activo "
                "o crea uno nuevo con '--version vX.Y.Z'."
            ),
        }

    has_valid_version = any(
        _is_valid_target_version(str(req_data.get("target_version") or ""))
        for req_data in matching_reqs
    )
    if not has_valid_version:
        matching_ids = ", ".join(str(r.get("id") or "") for r in matching_reqs)
        return {
            "decision": eff_mode,
            "reason": (
                f"Edicion bloqueada sobre '{rel_posix}': el/los requerimiento(s) coincidente(s) "
                f"({matching_ids}) no tienen una 'Version Objetivo' SemVer valida "
                "(no vacia ni 'TBD'/'vX.Y.Z'). Asigna una version SemVer valida (ej. v0.2.0) "
                "en el campo 'Version Objetivo'."
            ),
        }

    return {"decision": "allow"}


def scan_burned_hex_tokens(project_root: Path) -> List[str]:
    """Escanea archivos UI nativos buscando colores hexadecimales quemados fuera de tokens/temas."""
    cfg = read_config_settings(project_root)
    findings: List[str] = []
    seen: Set[Path] = set()
    candidate_roots = [
        str(cfg.get("src_dir", "src")),
        str(cfg.get("ui_dir", "src/Views")),
        str(cfg.get("modules_dir", "src/Modules")),
        "src",
        "app",
        "ui",
        "views",
        "Resources",
        "lib",
        "Sources",
        "frontend",
        "src/renderer",
    ]
    scan_roots: List[str] = []
    for r in candidate_roots:
        norm = r.strip().rstrip("/\\")
        if norm and norm not in scan_roots:
            scan_roots.append(norm)

    for root_name in scan_roots:
        base_dir = project_root / root_name
        if not base_dir.is_dir():
            continue
        for file_path in sorted(base_dir.rglob("*")):
            if file_path in seen or not file_path.is_file():
                continue
            seen.add(file_path)
            if any(part in STRICT_TOKEN_SKIP_DIRS for part in file_path.parts):
                continue
            if file_path.suffix.lower() not in STRICT_TOKEN_UI_EXTS:
                continue
            low_name = file_path.name.lower()
            if (
                low_name.startswith(("tokens", "theme", "colors", "palette"))
                or "theme" in low_name
                or "tokens" in low_name
                or low_name.endswith((".tokens.json", ".config.js", ".config.ts", ".config.mjs"))
                or low_name.startswith(("tailwind.config.", "vite.config."))
                or re.search(r"(\.|_)(test|spec|tests)\.[a-z]+$", low_name)
                or low_name.startswith("test_")
            ):
                continue

            rel = file_path.relative_to(project_root).as_posix()
            try:
                lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except Exception:
                continue
            for line_no, line in enumerate(lines, 1):
                stripped = line.strip()
                if stripped.startswith(("//", "/*", "*", "<!--", "# ")):
                    continue
                for match in BURNED_HEX_RE.finditer(line):
                    findings.append(
                        f"{rel}:{line_no} contiene color hexadecimal quemado '{match.group(0)}'; "
                        "usa un semantic design token o recurso del tema."
                    )
    return findings


def _verify_staged_commits(
    project_root: Path,
    cfg: Dict,
    declared_artifacts: Set[str],
    declared_modules: Set[str],
    has_active_reqs: bool,
    errors: List[str],
) -> None:
    try:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except Exception:
        return

    if res.returncode != 0:
        return

    staged_files = [
        line.strip().replace("\\", "/") for line in res.stdout.splitlines() if line.strip()
    ]
    if not staged_files:
        return

    staged_source = [f for f in staged_files if _is_source_code_path(f)]
    if not staged_source:
        return

    changelog_staged = "docs/backlog/changelog.md" in staged_files
    if changelog_staged:
        return

    if not has_active_reqs:
        errors.append(
            "Commit fantasma bloqueado: cambios en codigo desktop "
            f"({', '.join(staged_source[:5])}) sin ningun requerimiento activo en "
            "docs/backlog/pending.md ni cierre en changelog.md."
        )
        return

    undeclared = [f for f in staged_source if f not in declared_artifacts]
    if undeclared:
        errors.append(
            "Violacion de fronteras (Commit fantasma parcial): los archivos en stage "
            f"({', '.join(undeclared[:5])}) no figuran en las 'Fronteras y Artefactos' de ningun "
            "REQ-DESK-* activo en docs/backlog/pending.md."
        )

    modules_dir = str(cfg.get("modules_dir", "src/Modules")).replace("\\", "/").strip("/")
    if modules_dir and declared_modules:
        mod_prefix = modules_dir + "/"
        for sf in staged_source:
            if sf.startswith(mod_prefix):
                rest = sf[len(mod_prefix):]
                parts = rest.split("/")
                if len(parts) >= 2:
                    mod_name = parts[0]
                    if mod_name.lower() not in {m.lower() for m in declared_modules}:
                        errors.append(
                            f"Violacion de fronteras de modulo: '{sf}' modifica el modulo '{mod_name}', "
                            "el cual no figura en 'Modulos Afectados' de ningun REQ-DESK-* activo."
                        )


def _record_functional_ref(
    raw_ref: str, covered_paths: Set[str], covered_ids: Set[str]
) -> None:
    clean = raw_ref.strip().replace("\\", "/").lstrip("./")
    if not clean or clean.upper().startswith("N/A"):
        return
    covered_paths.add(clean)
    id_match = re.search(r"\b(U[FC]-[A-Z0-9]+-[0-9]+)\b", clean, re.IGNORECASE)
    if id_match:
        covered_ids.add(id_match.group(1).upper())


def _collect_covered_functional_refs(docs_dir: Path) -> Tuple[Set[str], Set[str]]:
    """Recolecta rutas posix e IDs (UF-*, UC-*) referenciados en backlog activo y changelog.md."""
    covered_paths: Set[str] = set()
    covered_ids: Set[str] = set()
    backlog_dir = docs_dir / "backlog"

    for raw_block, _item_path in collect_active_requirements(backlog_dir):
        req_data = extract_requirement_data(raw_block)
        for ref in req_data["references"]["user_flows"] + req_data["references"]["use_cases"]:
            _record_functional_ref(ref, covered_paths, covered_ids)

    changelog_file = backlog_dir / "changelog.md"
    if changelog_file.is_file():
        cl_clean = re.sub(
            r"```.*?```", "", changelog_file.read_text(encoding="utf-8"), flags=re.DOTALL
        )
        for block in re.findall(
            r"(###\s*\[REQ-[A-Z0-9-]+\].*?)(?=###\s*\[REQ-|\n##\s+(?:Milestone|Release)|\Z)",
            cl_clean,
            re.DOTALL,
        ):
            req_data = extract_requirement_data(block)
            for ref in req_data["references"]["user_flows"] + req_data["references"]["use_cases"]:
                _record_functional_ref(ref, covered_paths, covered_ids)

        for path_match in re.findall(
            r"docs/functional/[^\s`'\"\)\]]+\.md", cl_clean, re.IGNORECASE
        ):
            _record_functional_ref(path_match, covered_paths, covered_ids)

        for id_match in re.findall(r"\b(U[FC]-[A-Z0-9]+-[0-9]+)\b", cl_clean, re.IGNORECASE):
            covered_ids.add(id_match.upper())

    return covered_paths, covered_ids


def _validate_functional_docs(
    docs_dir: Path,
    uf_schema: Dict,
    uc_schema: Dict,
    errors: List[str],
    warnings: List[str],
    strict_backlog: bool = False,
) -> None:
    func_dir = docs_dir / "functional"
    func_index = func_dir / "index.md"
    uf_dir = func_dir / "user-flows"
    uc_dir = func_dir / "use-cases"

    if not func_index.exists():
        errors.append("Falta el archivo obligatorio docs/functional/index.md")
        return

    _check_markdown_links(func_index, errors)
    index_content = func_index.read_text(encoding="utf-8")

    uf_candidates: List[Path] = []
    uc_candidates: List[Path] = []

    if uf_dir.exists():
        for uf_file in sorted(uf_dir.glob("*.md")):
            if not uf_file.name.startswith("_"):
                uf_candidates.append(uf_file)
                if uf_file.name not in index_content:
                    warnings.append(
                        f"El flujo '{uf_file.name}' no esta catalogado en docs/functional/index.md (ejecuta 'desktop-spec sync')"
                    )

    if uc_dir.exists():
        for uc_file in sorted(uc_dir.glob("*.md")):
            if not uc_file.name.startswith("_"):
                uc_candidates.append(uc_file)
                if uc_file.name not in index_content:
                    warnings.append(
                        f"El caso de uso '{uc_file.name}' no esta catalogado en docs/functional/index.md (ejecuta 'desktop-spec sync')"
                    )

    for domain_dir in sorted(func_dir.iterdir()):
        if domain_dir.is_dir() and domain_dir.name not in ("user-flows", "use-cases"):
            domain_index = domain_dir / "index.md"
            if not domain_index.exists():
                warnings.append(
                    f"Modulo funcional '{domain_dir.name}' sin sub-indice docs/functional/{domain_dir.name}/index.md"
                )
            else:
                _check_markdown_links(domain_index, errors)
                dom_content = domain_index.read_text(encoding="utf-8")
                for doc in sorted(domain_dir.rglob("*.md")):
                    if doc.name != "index.md" and not doc.name.startswith("_"):
                        if doc.name.startswith("UC-"):
                            uc_candidates.append(doc)
                        else:
                            uf_candidates.append(doc)
                        if doc.name not in dom_content:
                            warnings.append(
                                f"El artefacto '{doc.name}' no figura en el sub-indice de {domain_dir.name}"
                            )

    covered_paths, covered_ids = _collect_covered_functional_refs(docs_dir)
    backlog_target = errors if strict_backlog else warnings

    def _is_spec_covered(spec_path: Path, spec_id: str) -> bool:
        rel_posix = f"docs/{spec_path.relative_to(docs_dir).as_posix()}"
        if rel_posix in covered_paths:
            return True
        norm_id = spec_id.strip().upper()
        if norm_id and norm_id in covered_ids:
            return True
        stem_m = re.match(r"^(U[FC]-[A-Z0-9]+-[0-9]+)", spec_path.stem, re.IGNORECASE)
        if stem_m and stem_m.group(1).upper() in covered_ids:
            return True
        return False

    discovered_uc_ids: Set[str] = set()
    for uc_path in uc_candidates:
        _check_markdown_links(uc_path, errors)
        uc_data, has_fm = extract_use_case_data(uc_path.read_text(encoding="utf-8"))
        if not has_fm:
            warnings.append(f"Caso de uso '{uc_path.name}': falta cabecera YAML Frontmatter")
        if uc_data.get("id"):
            discovered_uc_ids.add(str(uc_data["id"]))
        if uc_schema:
            errors.extend(validate_against_schema(uc_data, uc_schema, path=uc_path.name))
        if str(uc_data.get("status") or "").strip() != "As-Is (Brownfield)":
            uc_id_val = str(uc_data.get("id") or "").strip()
            if not _is_spec_covered(uc_path, uc_id_val):
                rel_posix = f"docs/{uc_path.relative_to(docs_dir).as_posix()}"
                backlog_target.append(
                    f"Caso de uso '{rel_posix}' ({uc_id_val or uc_path.stem}) sin requerimiento en "
                    "backlog (pending.md/items/changelog.md). Registra uno con: "
                    f"dspec req:new \"<titulo>\" --uc {rel_posix} --version v0.2.0"
                )

    for uf_path in uf_candidates:
        _check_markdown_links(uf_path, errors)
        uf_data, has_fm = extract_user_flow_data(uf_path.read_text(encoding="utf-8"))
        if not has_fm:
            warnings.append(f"Flujo '{uf_path.name}': falta cabecera YAML Frontmatter")
        if uf_schema:
            errors.extend(validate_against_schema(uf_data, uf_schema, path=uf_path.name))

        invoked_uc = str(uf_data.get("invokes_use_case") or "").strip()
        if invoked_uc and invoked_uc.upper() != "N/A":
            if invoked_uc not in discovered_uc_ids:
                errors.append(
                    f"Integridad referencial rota en '{uf_path.name}': "
                    f"invokes_use_case '{invoked_uc}' no existe entre los casos de uso UC-*.md descubiertos."
                )

        if str(uf_data.get("status") or "").strip() != "As-Is (Brownfield)":
            uf_id_val = str(uf_data.get("id") or "").strip()
            if not _is_spec_covered(uf_path, uf_id_val):
                rel_posix = f"docs/{uf_path.relative_to(docs_dir).as_posix()}"
                backlog_target.append(
                    f"Flujo UX '{rel_posix}' ({uf_id_val or uf_path.stem}) sin requerimiento en "
                    "backlog (pending.md/items/changelog.md). Registra uno con: "
                    f"dspec req:new \"<titulo>\" --uf {rel_posix} --version v0.2.0"
                )


def _contains_placeholder(val: object) -> bool:
    if isinstance(val, str):
        return "{{" in val
    if isinstance(val, list):
        return any(_contains_placeholder(item) for item in val)
    if isinstance(val, dict):
        return any(_contains_placeholder(v) for v in val.values())
    return False


def _validate_design_and_technical_docs(
    docs_dir: Path, errors: List[str], warnings: List[str]
) -> None:
    design_dir = docs_dir / "design"
    design_index = design_dir / "index.md"
    tokens_file = design_dir / "tokens-and-themes.md"
    tokens_schema = load_json_schema("design/tokens-and-themes.schema.json")

    if not design_index.exists():
        errors.append("Falta el archivo obligatorio docs/design/index.md")
    else:
        _check_markdown_links(design_index, errors)

    if not tokens_file.exists():
        errors.append("Falta el documento obligatorio docs/design/tokens-and-themes.md")
    else:
        _check_markdown_links(tokens_file, errors)
        tok_info = extract_design_tokens_summary(tokens_file.read_text(encoding="utf-8"))
        if not tok_info["has_fm"] or tok_info["artifact_type"] != "design-tokens":
            errors.append(
                "docs/design/tokens-and-themes.md debe declarar YAML Frontmatter con artifact_type: design-tokens"
            )
        if tokens_schema:
            props = tokens_schema.get("properties", {})
            for key in ("theme_modes", "density_modes", "window_chrome", "semantic_colors"):
                val = tok_info.get(key)
                if val and key in props and not _contains_placeholder(val):
                    errors.extend(
                        validate_against_schema(
                            val,
                            props[key],
                            path=f"tokens-and-themes.md#{key}",
                        )
                    )
            typo = tok_info.get("typography")
            if (
                isinstance(typo, dict)
                and any(str(v).strip() for v in typo.values())
                and "typography" in props
                and not _contains_placeholder(typo)
            ):
                errors.extend(
                    validate_against_schema(
                        typo,
                        props["typography"],
                        path="tokens-and-themes.md#typography",
                    )
                )

    tech_dir = docs_dir / "technical"
    tech_index = tech_dir / "index.md"
    if not tech_index.exists():
        errors.append("Falta el archivo obligatorio docs/technical/index.md")
        return

    _check_markdown_links(tech_index, errors)
    tech_index_content = tech_index.read_text(encoding="utf-8")

    for filename, expected_art_type, schema_rel, _ in EXPECTED_TECHNICAL_DOCS:
        tf_path = tech_dir / filename
        if not tf_path.exists():
            errors.append(f"Falta el documento tecnico obligatorio: docs/technical/{filename}")
            continue

        _check_markdown_links(tf_path, errors)
        fm, body, has_fm = parse_yaml_frontmatter(tf_path.read_text(encoding="utf-8"))
        if not has_fm or fm.get("artifact_type") != expected_art_type:
            warnings.append(
                f"Documento '{filename}': se recomienda frontmatter 'artifact_type: {expected_art_type}'"
            )

        if not re.search(r"^##\s+\S", body, re.MULTILINE):
            errors.append(
                f"Documento tecnico '{filename}': debe incluir al menos un encabezado Markdown '##' en su cuerpo"
            )

        schema = load_json_schema(schema_rel)
        if schema:
            props = schema.get("properties", {})
            for fm_key, fm_val in fm.items():
                if fm_key in props and not _contains_placeholder(fm_val):
                    errors.extend(
                        validate_against_schema(
                            fm_val, props[fm_key], path=f"{filename}#{fm_key}"
                        )
                    )

        if filename not in tech_index_content:
            warnings.append(f"El documento tecnico '{filename}' no figura en docs/technical/index.md")


def _validate_backlog(
    project_root: Path,
    docs_dir: Path,
    req_schema: Dict,
    errors: List[str],
    warnings: Optional[List[str]] = None,
    strict_backlog: bool = False,
) -> Tuple[Set[str], Set[str], bool]:
    backlog_dir = docs_dir / "backlog"
    for name in ("index.md", "audit-proposals.md"):
        doc_p = backlog_dir / name
        if doc_p.exists():
            _check_markdown_links(doc_p, errors)

    pending_file = backlog_dir / "pending.md"
    declared_artifacts: Set[str] = set()
    declared_modules: Set[str] = set()
    has_active_reqs = False

    if not pending_file.exists():
        errors.append("Falta el archivo obligatorio docs/backlog/pending.md")
        return declared_artifacts, declared_modules, has_active_reqs

    active_items = collect_active_requirements(backlog_dir)
    raw_blocks = [block for block, _item_path in active_items]
    print(f"[INFO] Requerimientos activos analizados en backlog: {len(raw_blocks)}")
    has_active_reqs = len(raw_blocks) > 0
    seen_req_ids: Set[str] = set()

    for block in raw_blocks:
        req_data = extract_requirement_data(block)
        req_id = req_data["id"] or "REQ-UNKNOWN"
        if req_id != "REQ-UNKNOWN":
            if req_id in seen_req_ids:
                errors.append(
                    f"{req_id}: identificador duplicado entre pending.md y docs/backlog/items/"
                )
            seen_req_ids.add(req_id)

        if req_schema:
            errors.extend(validate_against_schema(req_data, req_schema, path=req_id))

        if not req_data["boundaries"]["artifacts"]:
            errors.append(
                f"{req_id}: debe declarar al menos un archivo en 'Fronteras y Artefactos'"
            )
        if not req_data["acceptance_criteria"]:
            errors.append(
                f"{req_id}: debe incluir al menos una casilla '- [ ]' en 'Criterios de Aceptacion'"
            )

        scope = req_data.get("scope", "")
        is_patch = req_data.get("impact_type") == "PATCH"
        uf_refs = req_data["references"]["user_flows"]
        uc_refs = req_data["references"]["use_cases"]

        if not is_patch:
            if scope == "full-module":
                if not uf_refs:
                    errors.append(
                        f"{req_id}: scope 'full-module' exige al menos un flujo UX (UF-*.md)"
                    )
                if not uc_refs:
                    errors.append(
                        f"{req_id}: scope 'full-module' exige al menos un caso de uso (UC-*.md)"
                    )
            elif scope == "ui-only":
                if not uf_refs:
                    errors.append(
                        f"{req_id}: scope 'ui-only' exige al menos un flujo UX (UF-*.md)"
                    )
            elif scope == "domain-only":
                if not uc_refs:
                    errors.append(
                        f"{req_id}: scope 'domain-only' exige al menos un caso de uso (UC-*.md)"
                    )

        for uf_ref in uf_refs:
            if not (project_root / uf_ref).exists():
                errors.append(f"{req_id}: el flujo UX '{uf_ref}' no existe en disco")

        for uc_ref in uc_refs:
            if not (project_root / uc_ref).exists():
                errors.append(f"{req_id}: el caso de uso '{uc_ref}' no existe en disco")

        for t_ref in req_data["references"]["technical"]:
            if not t_ref.upper().startswith("N/A") and not (project_root / t_ref).exists():
                errors.append(
                    f"{req_id}: la Referencia Tecnica '{t_ref}' no existe en disco"
                )

        change_spec_ref = str(req_data.get("references", {}).get("change_spec") or "").strip()
        impact_upper = str(req_data.get("impact_type") or "").upper()
        if (
            not is_patch
            and impact_upper in ("MAJOR", "MINOR")
            and scope != "packaging-infra"
            and not change_spec_ref
        ):
            errors.append(
                f"{req_id}: impacto '{req_data.get('impact_type')}' exige declarar 'Detalle de Cambio' "
                f"(usa '--with-change-spec' -> docs/backlog/changes/{req_id}.md)"
            )
        if change_spec_ref:
            cs_path = project_root / change_spec_ref
            if not cs_path.is_file():
                errors.append(
                    f"{req_id}: el Detalle de Cambio '{change_spec_ref}' no existe en disco"
                )
            else:
                _check_markdown_links(cs_path, errors)

        for mod in req_data["boundaries"]["affected_modules"]:
            if mod.strip():
                declared_modules.add(mod.strip())

        for art in req_data["boundaries"]["artifacts"]:
            norm_path = re.sub(r"^(?:\./)+", "", art["path"].replace("\\", "/"))
            declared_artifacts.add(norm_path)
            if art["action"] in ("MODIFY", "DELETE") and not (project_root / norm_path).exists():
                errors.append(
                    f"{req_id}: archivo '{norm_path}' marcado como [{art['action']}] no existe en disco"
                )

    items_dir = backlog_dir / "items"
    if items_dir.is_dir():
        per_file_ids: List[Tuple[str, str]] = []
        for raw_block, item_path in active_items:
            if item_path is not None and item_path.name.startswith("REQ-DESK-"):
                item_id = extract_requirement_data(raw_block).get("id") or item_path.stem
                per_file_ids.append((item_id, item_path.name))
        if per_file_ids:
            pending_text = pending_file.read_text(encoding="utf-8")
            sync_match = re.search(
                r"<!--\s*SYNC:ITEMS:START\s*-->(.*?)<!--\s*SYNC:ITEMS:END\s*-->",
                pending_text,
                re.DOTALL,
            )
            sync_body = sync_match.group(1) if sync_match else ""
            target_list = errors if strict_backlog else (warnings if warnings is not None else errors)
            for item_id, item_filename in per_file_ids:
                if not sync_match or not re.search(rf"\b{re.escape(item_id)}\b", sync_body):
                    target_list.append(
                        f"El requerimiento '{item_id}' en docs/backlog/items/{item_filename} "
                        "no figura en <!-- SYNC:ITEMS:START/END --> de docs/backlog/pending.md "
                        "(ejecuta 'desktop-spec sync')"
                    )

    return declared_artifacts, declared_modules, has_active_reqs


def _validate_spec_json_sidecars(project_root: Path, errors: List[str]) -> None:
    specs_dir = project_root / ".spec" / "specs"
    if not specs_dir.is_dir():
        return
    schema_mapping = {
        "tokens-and-themes.json": "design/tokens-and-themes.schema.json",
        "modular-architecture.json": "technical/modular-architecture.schema.json",
        "windowing-and-os-contracts.json": "technical/windowing-and-os-contracts.schema.json",
        "local-persistence.json": "technical/local-persistence.schema.json",
        "tech-stack.json": "technical/tech-stack.schema.json",
        "packaging-and-release.json": "technical/packaging-and-release.schema.json",
    }
    for json_file in sorted(specs_dir.glob("*.json")):
        if json_file.name.endswith(".tokens.json"):
            try:
                payload = json.loads(json_file.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f".spec/specs/{json_file.name}: JSON invalido ({exc})")
                continue
            errors.extend(
                validate_w3c_tokens_dict(payload, label=f".spec/specs/{json_file.name}")
            )
            continue

        if json_file.name.startswith("user-flow"):
            schema_rel = "user-flow.schema.json"
        elif json_file.name.startswith("use-case"):
            schema_rel = "use-case.schema.json"
        else:
            schema_rel = schema_mapping.get(json_file.name)
        if not schema_rel:
            errors.append(
                f".spec/specs/{json_file.name}: nombre de especificacion JSON no reconocido"
            )
            continue
        schema = load_json_schema(schema_rel)
        if not schema:
            continue
        try:
            payload = json.loads(json_file.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f".spec/specs/{json_file.name}: JSON invalido ({exc})")
            continue
        errors.extend(validate_against_schema(payload, schema, path=json_file.name))


def audit_github_dependabot_alerts(
    project_root: Path,
) -> Tuple[List[str], List[str], List[str]]:
    """Consulta alertas abiertas de Dependabot usando GitHub CLI (gh)."""
    sec_errors: List[str] = []
    sec_warnings: List[str] = []
    sec_infos: List[str] = []

    gh_bin = shutil.which("gh")
    if not gh_bin:
        sec_warnings.append(
            "GitHub CLI (gh) no detectado en PATH. Instala el prerrequisito 'gh' "
            "(ej. 'winget install --id GitHub.cli' o https://cli.github.com/) y ejecuta "
            "'gh auth login' para consultar alertas de Dependabot."
        )
        return sec_errors, sec_warnings, sec_infos

    try:
        proc = subprocess.run(
            [
                gh_bin,
                "api",
                "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100",
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        sec_warnings.append(
            f"No se pudo ejecutar GitHub CLI (gh) para consultar Dependabot: {exc}."
        )
        return sec_errors, sec_warnings, sec_infos

    if proc.returncode != 0:
        raw_err = (proc.stderr or proc.stdout or "").strip()
        detail = raw_err.splitlines()[0] if raw_err else f"exit code {proc.returncode}"
        sec_warnings.append(
            f"No se pudo consultar Dependabot via GitHub CLI (gh): {detail}. "
            "Verifica 'gh auth status' (scope 'security_events') y que el repositorio "
            "tenga un remoto en GitHub."
        )
        return sec_errors, sec_warnings, sec_infos

    try:
        alerts = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        sec_warnings.append(
            f"Respuesta JSON invalida al consultar Dependabot via gh: {exc}."
        )
        return sec_errors, sec_warnings, sec_infos

    if not isinstance(alerts, list):
        sec_warnings.append(
            "Formato inesperado en respuesta de alertas de Dependabot via gh."
        )
        return sec_errors, sec_warnings, sec_infos

    if len(alerts) == 0:
        sec_infos.append("[OK] Dependabot (gh): 0 alertas de seguridad abiertas en GitHub.")
        return sec_errors, sec_warnings, sec_infos

    for alert in alerts:
        if not isinstance(alert, dict):
            continue
        num = alert.get("number", "?")
        advisory = alert.get("security_advisory") or {}
        vuln = alert.get("security_vulnerability") or {}
        dep = alert.get("dependency") or {}
        pkg = ((dep.get("package") or {}).get("name")) or "paquete-desconocido"
        sev = str(advisory.get("severity") or vuln.get("severity") or "unknown").lower()
        ghsa = advisory.get("ghsa_id") or advisory.get("cve_id") or "GHSA-N/A"
        patched = ((vuln.get("first_patched_version") or {}).get("identifier")) or "sin parche directo"
        msg = (
            f"Dependabot #{num} [{sev.upper()}] paquete '{pkg}' ({ghsa}) -> "
            f"actualizar a: {patched} (registra REQ-DESK-SEC-*)"
        )
        if sev in ("critical", "high"):
            sec_errors.append(msg)
        else:
            sec_warnings.append(msg)

    return sec_errors, sec_warnings, sec_infos


def _normalize_error_key(error_msg: str, project_root: Path) -> str:
    """Normaliza un mensaje de error a una clave determinista independiente del path absoluto."""
    norm = error_msg.strip()
    docs_dir = project_root / "docs"
    replacements = [
        (str(docs_dir) + "\\", "docs/"),
        (str(docs_dir) + "/", "docs/"),
        (docs_dir.as_posix() + "/", "docs/"),
        (str(docs_dir), "docs"),
        (docs_dir.as_posix(), "docs"),
        (str(project_root) + "\\", ""),
        (str(project_root) + "/", ""),
        (project_root.as_posix() + "/", ""),
        (str(project_root), "."),
        (project_root.as_posix(), "."),
    ]
    for target, repl in replacements:
        if target and target in norm:
            norm = norm.replace(target, repl)
    return re.sub(r"\s+", " ", norm).strip()


def _load_baseline_keys(baseline_path: Path, project_root: Path) -> Set[str]:
    """Carga el conjunto de claves normalizadas desde .spec/check-baseline.json."""
    try:
        payload = json.loads(baseline_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            return set()
        entries = payload.get("errors", [])
        if not isinstance(entries, list):
            return set()
        return {str(item) for item in entries if isinstance(item, str) and item.strip()}
    except Exception as exc:
        rel = baseline_path.relative_to(project_root).as_posix()
        print(f"[WARN] No se pudo leer el baseline '{rel}': {exc}")
        return set()


def run_check(
    project_root: Path,
    check_staged: bool = False,
    strict_tokens: bool = False,
    check_security: bool = False,
    warn_only: bool = False,
    save_baseline: bool = False,
    use_baseline: bool = True,
    security_offline: bool = False,
    audit_deps: bool = False,
    check_boundaries: bool = False,
    strict_backlog: bool = False,
) -> bool:
    """Ejecuta auditoria integral de especificaciones, esquemas, enlaces, baseline y commits staged."""
    project_root = Path(project_root).resolve()
    docs_dir = project_root / "docs"
    print(f"\n[INFO] Ejecutando verificacion de integridad desktop-spec en: {docs_dir}")

    errors: List[str] = []
    warnings: List[str] = []

    if not docs_dir.exists():
        print("[ERROR] Directorio docs/ no encontrado. Ejecuta 'desktop-spec init'.")
        return False

    uf_schema = load_json_schema("user-flow.schema.json") or {}
    uc_schema = load_json_schema("use-case.schema.json") or {}
    req_schema = load_json_schema("requirement.schema.json") or {}

    _validate_functional_docs(
        docs_dir, uf_schema, uc_schema, errors, warnings, strict_backlog=strict_backlog
    )
    _validate_design_and_technical_docs(docs_dir, errors, warnings)
    declared_artifacts, declared_modules, has_active_reqs = _validate_backlog(
        project_root, docs_dir, req_schema, errors, warnings=warnings, strict_backlog=strict_backlog
    )
    _validate_spec_json_sidecars(project_root, errors)

    for md_file in sorted(docs_dir.rglob("*.md")):
        md_text = md_file.read_text(encoding="utf-8")
        for block in re.findall(r"```mermaid\s*\r?\n(.*?)\r?\n```", md_text, re.DOTALL):
            first_line = block.strip().splitlines()[0].strip() if block.strip() else ""
            if not any(first_line.startswith(vt) for vt in VALID_MERMAID_TYPES):
                warnings.append(
                    f"Diagrama Mermaid sin encabezado estandar en {md_file.name}: '{first_line}'"
                )

        rev_rows = count_rolling_history_rows(md_text)
        if rev_rows > 3:
            warnings.append(
                f"Historial de Revisiones en '{md_file.relative_to(docs_dir).as_posix()}' tiene {rev_rows} filas (maximo Rolling Window: 3)"
            )

    if check_staged:
        if save_baseline:
            print(
                "[WARN] --save-baseline omite la validacion --staged para no persistir errores transitorios de staging en el baseline."
            )
        else:
            cfg = read_config_settings(project_root)
            _verify_staged_commits(
                project_root, cfg, declared_artifacts, declared_modules, has_active_reqs, errors
            )

    if strict_tokens:
        errors.extend(scan_burned_hex_tokens(project_root))

    if check_boundaries:
        b_errors, b_warnings = run_boundary_checks(
            project_root, docs_dir, read_config_settings(project_root)
        )
        warnings.extend(b_warnings)
        errors.extend(b_errors)

    if security_offline or audit_deps or check_security:
        off_errors, off_warnings, off_infos = run_offline_security_audit(
            project_root,
            run_secret_scan=(security_offline or check_security),
            run_dep_audits=audit_deps,
            staged_only=(
                check_staged
                and security_offline
                and not audit_deps
                and not check_security
                and not save_baseline
            ),
        )
        for info_msg in off_infos:
            print(info_msg)
        warnings.extend(off_warnings)
        errors.extend(off_errors)

    if check_security:
        sec_errors, sec_warnings, sec_infos = audit_github_dependabot_alerts(project_root)
        for info_msg in sec_infos:
            print(info_msg)
        warnings.extend(sec_warnings)
        errors.extend(sec_errors)

    print("-" * 60)
    if warnings:
        print(f"[WARN] Advertencias encontradas ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("[OK] Cero advertencias de catalogo, Mermaid o Rolling Window.")

    baseline_path = project_root / ".spec" / "check-baseline.json"
    if save_baseline:
        normalized_keys = sorted({_normalize_error_key(e, project_root) for e in errors})
        baseline_payload = {
            "schema_version": 1,
            "errors": normalized_keys,
        }
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(baseline_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(
            f"\n[OK] Baseline guardado en .spec/check-baseline.json con "
            f"{len(normalized_keys)} errores registrados"
        )
        return True

    baselined_errors: List[str] = []
    remaining_errors: List[str] = list(errors)
    if use_baseline and baseline_path.is_file():
        baseline_keys = _load_baseline_keys(baseline_path, project_root)
        remaining_errors = []
        for err in errors:
            if _normalize_error_key(err, project_root) in baseline_keys:
                baselined_errors.append(err)
            else:
                remaining_errors.append(err)

        if baselined_errors:
            print(f"\n[INFO] Hallazgos diferidos en baseline ({len(baselined_errors)}):")
            for be in baselined_errors:
                print(f"  [BASELINED] {be}")

    if remaining_errors:
        if warn_only:
            print(f"\n[WARN] Errores reportados en modo warn-only ({len(remaining_errors)}):")
            for re_err in remaining_errors:
                print(f"  [WARN-ONLY] {re_err}")
            return True

        print(f"\n[ERROR] Errores de integridad detectados ({len(remaining_errors)}):")
        for re_err in remaining_errors:
            print(f"  - {re_err}")
        return False

    if baselined_errors:
        print(
            f"[OK] Sin errores nuevos ({len(baselined_errors)} hallazgos diferidos en "
            ".spec/check-baseline.json)."
        )
        return True

    print("[OK] Todos los artefactos, enlaces y esquemas superaron la verificacion.")
    return True
