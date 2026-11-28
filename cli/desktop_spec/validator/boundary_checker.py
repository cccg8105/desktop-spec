import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .schema_validator import parse_yaml_frontmatter


SOURCE_EXTENSIONS: Set[str] = {
    ".cs",
    ".py",
    ".rs",
    ".ts",
    ".tsx",
    ".js",
    ".kt",
    ".java",
    ".go",
    ".dart",
}

IGNORED_DIRS: Set[str] = {
    "bin",
    "obj",
    "target",
    "build",
    "node_modules",
    ".dart_tool",
    "__pycache__",
    ".venv",
    "venv",
    ".git",
}

UI_ENTRYPOINT_NAMES: Set[str] = {
    "program.cs",
    "main.py",
    "main.rs",
    "main.ts",
    "app.axaml.cs",
    "app.xaml.cs",
    "main.kt",
    "main.java",
    "main.go",
    "main.dart",
}

PRIVATE_SUBPATH_SEGMENTS: Set[str] = {
    "internal",
    "infra",
    "persistence",
    "repository",
}

EMBEDDED_DB_DRIVERS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Microsoft.Data.Sqlite", re.compile(r"\bMicrosoft\.Data\.Sqlite\b")),
    ("sqlite3", re.compile(r"(?:^|[\s.,:/'\"])sqlite3(?:$|[\s.,;:/'\"])")),
    ("rusqlite", re.compile(r"\brusqlite\b")),
    ("better-sqlite3", re.compile(r"\bbetter-sqlite3\b")),
    ("sqflite", re.compile(r"\bsqflite\b")),
)

UF_PERSISTENCE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("SELECT ... FROM", re.compile(r"\bSELECT\b.+\bFROM\b", re.IGNORECASE)),
    ("INSERT INTO", re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE)),
    ("UPDATE ... SET", re.compile(r"\bUPDATE\b.+\bSET\b", re.IGNORECASE)),
    ("DELETE FROM", re.compile(r"\bDELETE\s+FROM\b", re.IGNORECASE)),
    ("CREATE TABLE", re.compile(r"\bCREATE\s+TABLE\b", re.IGNORECASE)),
    ("PRAGMA ", re.compile(r"\bPRAGMA\s+", re.IGNORECASE)),
    ("sqlite3.connect", re.compile(r"\bsqlite3\.connect\b")),
    ("SqliteConnection", re.compile(r"\bSqliteConnection\b")),
    ("keyring.set_password", re.compile(r"\bkeyring\.set_password\b")),
    ("sqlx::", re.compile(r"sqlx::")),
)

UC_UI_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Avalonia.Controls", re.compile(r"\bAvalonia\.Controls\b")),
    ("QMainWindow", re.compile(r"\bQMainWindow\b")),
    ("QWidget", re.compile(r"\bQWidget\b")),
    ("MainWindow", re.compile(r"\bMainWindow\b")),
    ("UserControl", re.compile(r"\bUserControl\b")),
    ("MessageBox.Show", re.compile(r"\bMessageBox\.Show\b")),
    ("ShowDialog", re.compile(r"\bShowDialog\b")),
    ("document.getElementById", re.compile(r"\bdocument\.getElementById\b")),
    ("SwiftUI", re.compile(r"\bSwiftUI\b")),
    ("StatefulWidget", re.compile(r"\bStatefulWidget\b")),
    ("<Window ", re.compile(r"<Window\s")),
    ("<UserControl ", re.compile(r"<UserControl\s")),
)

_UC_CONTEXTUAL_TOKENS: Set[str] = {"MainWindow"}


def _format_rel_path(path: Path, base_dir: Path) -> str:
    try:
        return path.relative_to(base_dir).as_posix()
    except ValueError:
        return path.as_posix()


def _is_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        return "{{" in value and "}}" in value
    if isinstance(value, list):
        return any(_is_placeholder(item) for item in value)
    return False


def _strip_quotes(raw: str) -> str:
    val = raw.strip()
    if len(val) >= 2 and (
        (val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")
    ):
        return val[1:-1].strip()
    return val


def _parse_inline_list(raw: str) -> List[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    items: List[str] = []
    for part in inner.split(","):
        cleaned = _strip_quotes(part)
        if cleaned and not _is_placeholder(cleaned):
            items.append(cleaned)
    return items


def _parse_modules_from_frontmatter(md_text: str) -> Dict[str, Dict[str, Any]]:
    """Extrae la lista `modules` (`name`, `public_facade`, `allowed_dependencies`) del YAML frontmatter."""
    clean_text = md_text.lstrip("\ufeff")
    match = re.match(
        r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", clean_text, re.DOTALL
    )
    if not match:
        return {}

    raw_yaml = match.group(1)
    # Validacion basica con parse_yaml_frontmatter para asegurar cabecera consistente
    parse_yaml_frontmatter(clean_text)

    lines = raw_yaml.splitlines()
    modules: Dict[str, Dict[str, Any]] = {}
    in_modules = False
    current_mod: Optional[Dict[str, Any]] = None
    in_allowed_deps = False

    def _commit_current() -> None:
        nonlocal current_mod
        if current_mod and current_mod.get("name"):
            mod_name = str(current_mod["name"]).strip()
            if mod_name and not _is_placeholder(mod_name):
                modules[mod_name.lower()] = current_mod
        current_mod = None

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            if in_modules:
                _commit_current()
                in_modules = False
                in_allowed_deps = False
            if re.match(r"^modules\s*:\s*(?:\[\s*\])?\s*$", stripped):
                in_modules = True
            continue

        if not in_modules:
            continue

        item_match = re.match(r"^-\s+([A-Za-z0-9_-]+)\s*:\s*(.*)$", stripped)
        if item_match:
            _commit_current()
            in_allowed_deps = False
            key = item_match.group(1)
            val = _strip_quotes(item_match.group(2))
            current_mod = {}
            if key == "name" and val and not _is_placeholder(val):
                current_mod["name"] = val
            elif key != "name" and not _is_placeholder(val):
                current_mod[key] = val
            continue

        if current_mod is None:
            continue

        if in_allowed_deps and stripped.startswith("- "):
            dep_val = _strip_quotes(stripped[2:])
            if dep_val and not _is_placeholder(dep_val):
                current_mod.setdefault("allowed_dependencies", []).append(dep_val)
            continue

        kv_match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", stripped)
        if kv_match:
            in_allowed_deps = False
            key = kv_match.group(1)
            raw_val = kv_match.group(2).strip()
            if key == "allowed_dependencies":
                if raw_val.startswith("[") and raw_val.endswith("]"):
                    current_mod["allowed_dependencies"] = _parse_inline_list(raw_val)
                elif raw_val == "":
                    current_mod["allowed_dependencies"] = []
                    in_allowed_deps = True
                else:
                    val = _strip_quotes(raw_val)
                    if val and not _is_placeholder(val):
                        current_mod["allowed_dependencies"] = [val]
            else:
                val = _strip_quotes(raw_val)
                if val and not _is_placeholder(val):
                    current_mod[key] = val

    if in_modules:
        _commit_current()

    return modules


def check_functional_boundaries(docs_dir: Path) -> List[str]:
    """Verifica fronteras funcionales en UF-*.md (sin persistencia) y UC-*.md (sin UI)."""
    errors: List[str] = []
    if not docs_dir.exists():
        return errors

    user_flows_dir = docs_dir / "functional" / "user-flows"
    if user_flows_dir.exists():
        for uf_path in sorted(user_flows_dir.rglob("UF-*.md")):
            rel_path = _format_rel_path(uf_path, docs_dir)
            lines = uf_path.read_text(encoding="utf-8", errors="replace").splitlines()
            for line_no, line in enumerate(lines, start=1):
                for label, pattern in UF_PERSISTENCE_PATTERNS:
                    if pattern.search(line):
                        errors.append(
                            f"[BOUNDARY-UF] {rel_path}:{line_no}: fuga de persistencia/SQL/keyring "
                            f"directo ('{label}') en flujo UI UF-*."
                        )

    use_cases_dir = docs_dir / "functional" / "use-cases"
    if use_cases_dir.exists():
        for uc_path in sorted(use_cases_dir.rglob("UC-*.md")):
            rel_path = _format_rel_path(uc_path, docs_dir)
            lines = uc_path.read_text(encoding="utf-8", errors="replace").splitlines()
            in_frontmatter = False
            frontmatter_done = False
            in_mermaid = False
            in_preconditions = False

            for line_no, line in enumerate(lines, start=1):
                stripped = line.strip()

                if line_no == 1 and stripped == "---":
                    in_frontmatter = True
                    continue
                if in_frontmatter:
                    if stripped == "---":
                        in_frontmatter = False
                        frontmatter_done = True
                        continue
                    is_metadata_trigger = bool(
                        re.match(r"^(trigger|process_diagram_mermaid)\s*:", stripped)
                    )
                    for label, pattern in UC_UI_PATTERNS:
                        if label in _UC_CONTEXTUAL_TOKENS and is_metadata_trigger:
                            continue
                        if pattern.search(line):
                            errors.append(
                                f"[BOUNDARY-UC] {rel_path}:{line_no}: fuga de widget/toolkit UI "
                                f"('{label}') en logica de dominio UC-*."
                            )
                    continue

                if frontmatter_done or line_no > 1:
                    if stripped.startswith("```mermaid"):
                        in_mermaid = True
                        continue
                    if in_mermaid and stripped.startswith("```"):
                        in_mermaid = False
                        continue
                    if stripped.startswith("## "):
                        in_preconditions = stripped.lower().startswith("## precondiciones")

                for label, pattern in UC_UI_PATTERNS:
                    if label in _UC_CONTEXTUAL_TOKENS and (in_mermaid or in_preconditions):
                        continue
                    if pattern.search(line):
                        errors.append(
                            f"[BOUNDARY-UC] {rel_path}:{line_no}: fuga de widget/toolkit UI "
                            f"('{label}') en logica de dominio UC-*."
                        )

    return errors


def _iter_source_files(root_dir: Path) -> List[Path]:
    if not root_dir.exists():
        return []
    files: List[Path] = []
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in SOURCE_EXTENSIONS:
            files.append(path)
    return files


def _extract_imports(file_path: Path) -> List[Tuple[int, str, List[str]]]:
    """Extrae sentencias de import multi-lenguaje como (linea, target, simbolos)."""
    ext = file_path.suffix.lower()
    lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
    results: List[Tuple[int, str, List[str]]] = []
    in_go_import_block = False

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue

        if ext == ".cs":
            m = re.match(r"^using\s+(?:static\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*;", line)
            if m:
                results.append((line_no, m.group(1), []))

        elif ext == ".py":
            m_from = re.match(r"^from\s+([A-Za-z0-9_.]+)\s+import\s+(.+)$", line)
            if m_from:
                target = m_from.group(1)
                raw_syms = m_from.group(2).split("#", 1)[0].strip("() ")
                syms = [s.strip().split(" as ")[0].strip() for s in raw_syms.split(",") if s.strip()]
                results.append((line_no, target, syms))
                continue
            m_imp = re.match(r"^import\s+([A-Za-z0-9_.]+)", line)
            if m_imp:
                results.append((line_no, m_imp.group(1), []))

        elif ext == ".rs":
            m = re.match(r"^use\s+([A-Za-z0-9_:{}*,\s]+)\s*;", line)
            if m:
                results.append((line_no, m.group(1).strip(), []))

        elif ext in {".ts", ".tsx", ".js"}:
            m_from = re.match(
                r"^import\s+(?:type\s+)?(?:\{([^}]*)\}|([A-Za-z0-9_*$]+))?\s*(?:from\s+)?['\"]([^'\"]+)['\"]",
                line,
            )
            if m_from:
                syms: List[str] = []
                if m_from.group(1):
                    syms = [
                        s.strip().split(" as ")[0].strip()
                        for s in m_from.group(1).split(",")
                        if s.strip()
                    ]
                elif m_from.group(2):
                    syms = [m_from.group(2).strip()]
                results.append((line_no, m_from.group(3), syms))
                continue
            m_req = re.search(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", line)
            if m_req:
                results.append((line_no, m_req.group(1), []))

        elif ext in {".kt", ".java"}:
            m = re.match(r"^import\s+(?:static\s+)?([A-Za-z0-9_.*]+)\s*;?$", line)
            if m:
                results.append((line_no, m.group(1), []))

        elif ext == ".go":
            if re.match(r"^import\s*\(", line):
                in_go_import_block = True
                continue
            if in_go_import_block:
                if line.startswith(")"):
                    in_go_import_block = False
                    continue
                m_pkg = re.search(r'"([^"]+)"', line)
                if m_pkg:
                    results.append((line_no, m_pkg.group(1), []))
                continue
            m_single = re.match(r'^import\s+(?:[A-Za-z0-9_.]+\s+)?"([^"]+)"', line)
            if m_single:
                results.append((line_no, m_single.group(1), []))

        elif ext == ".dart":
            m = re.match(r"^import\s+['\"]([^'\"]+)['\"]", line)
            if m:
                results.append((line_no, m.group(1), []))

    return results


def _split_target_segments(target: str) -> List[str]:
    clean = re.sub(r"\{[^}]*\}", "", target)
    parts = [p for p in re.split(r"[./:\\]+", clean) if p and p not in {".", "..", "*"}]
    return parts


def _detect_referenced_module(
    segments: List[str],
    known_modules: Dict[str, str],
) -> Optional[Tuple[str, List[str]]]:
    """Devuelve (nombre_modulo_canonico, subsegmentos_posteriores) si el import apunta a un modulo."""
    lowered = [seg.lower() for seg in segments]
    for idx, seg in enumerate(lowered):
        if seg in known_modules:
            if idx == 0 or lowered[idx - 1] in {"modules", "module"} or idx > 0:
                return known_modules[seg], segments[idx + 1 :]
    return None


def _is_private_module_access(
    target_mod: str,
    after_segments: List[str],
    symbols: List[str],
    module_specs: Dict[str, Dict[str, Any]],
) -> Optional[str]:
    lowered_after = [s.lower() for s in after_segments]
    for seg in lowered_after:
        if seg in PRIVATE_SUBPATH_SEGMENTS:
            return f"subruta privada '{seg}' de modulo '{target_mod}'"

    spec = module_specs.get(target_mod.lower(), {})
    public_facade = str(spec.get("public_facade") or "").strip()
    if not public_facade:
        return None

    facade_norm = Path(public_facade).stem.lower()
    if lowered_after:
        # Ignorar el nombre de archivo si coincide con facade o index/__init__/mod
        non_index = [
            s for s in lowered_after if s not in {"index", "__init__", "mod", "facade"}
        ]
        if non_index and all(
            facade_norm not in seg and seg not in facade_norm for seg in non_index
        ):
            return (
                f"simbolo/subruta interna '{'.'.join(after_segments)}' de modulo '{target_mod}' "
                f"(solo se permite fachada publica '{public_facade}')"
            )

    if symbols:
        for sym in symbols:
            sym_low = sym.lower()
            if sym_low and facade_norm not in sym_low and sym_low not in facade_norm:
                return (
                    f"simbolo interno '{sym}' de modulo '{target_mod}' "
                    f"(solo se permite fachada publica '{public_facade}')"
                )

    return None


def check_module_import_boundaries(
    project_root: Path,
    docs_dir: Path,
    cfg: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    """Verifica fronteras de imports entre modulos y desde UI hacia BD/subrutas internas."""
    errors: List[str] = []
    warnings: List[str] = []

    arch_doc = docs_dir / "technical" / "modular-architecture.md"
    module_specs: Dict[str, Dict[str, Any]] = {}
    if arch_doc.exists():
        module_specs = _parse_modules_from_frontmatter(
            arch_doc.read_text(encoding="utf-8", errors="replace")
        )

    ecosystem = cfg.get("ecosystem") if isinstance(cfg.get("ecosystem"), dict) else {}
    modules_dir_rel = cfg.get("modules_dir") or ecosystem.get("modules_dir") or "src/Modules"
    ui_dir_rel = cfg.get("ui_dir") or ecosystem.get("ui_dir") or "src/Views"

    modules_dir = project_root / modules_dir_rel
    ui_dir = project_root / ui_dir_rel

    known_modules: Dict[str, str] = {
        k: str(v.get("name") or k) for k, v in module_specs.items()
    }
    if modules_dir.exists():
        for entry in sorted(modules_dir.iterdir()):
            if entry.is_dir() and entry.name not in IGNORED_DIRS:
                known_modules.setdefault(entry.name.lower(), entry.name)

    # 1. Validar imports cruzados entre modulos A -> B
    if modules_dir.exists():
        for mod_dir in sorted(modules_dir.iterdir()):
            if not mod_dir.is_dir() or mod_dir.name in IGNORED_DIRS:
                continue
            mod_a = mod_dir.name
            mod_a_spec = module_specs.get(mod_a.lower(), {})
            has_allowed_decl = "allowed_dependencies" in mod_a_spec
            allowed_set = {
                str(d).strip().lower()
                for d in mod_a_spec.get("allowed_dependencies", [])
                if str(d).strip()
            }

            for src_file in _iter_source_files(mod_dir):
                rel_src = _format_rel_path(src_file, project_root)
                for line_no, target, symbols in _extract_imports(src_file):
                    segments = _split_target_segments(target)
                    ref = _detect_referenced_module(segments, known_modules)
                    if not ref:
                        continue
                    mod_b, after_segments = ref
                    if mod_b.lower() == mod_a.lower():
                        continue

                    if has_allowed_decl and mod_b.lower() not in allowed_set:
                        errors.append(
                            f"[BOUNDARY-MOD] {rel_src}:{line_no}: modulo '{mod_a}' importa a '{mod_b}' "
                            f"sin estar declarado en allowed_dependencies."
                        )

                    priv_reason = _is_private_module_access(
                        mod_b, after_segments, symbols, module_specs
                    )
                    if priv_reason:
                        errors.append(
                            f"[BOUNDARY-MOD] {rel_src}:{line_no}: modulo '{mod_a}' accede a {priv_reason}."
                        )

    # 2. Validar UI -> BD embebida directa o subrutas privadas de modulos
    if ui_dir.exists():
        for ui_file in _iter_source_files(ui_dir):
            if ui_file.name.lower() in UI_ENTRYPOINT_NAMES:
                continue
            rel_ui = _format_rel_path(ui_file, project_root)
            for line_no, target, symbols in _extract_imports(ui_file):
                for driver_name, driver_pat in EMBEDDED_DB_DRIVERS:
                    if driver_pat.search(target):
                        errors.append(
                            f"[BOUNDARY-UI] {rel_ui}:{line_no}: la capa UI importa directamente "
                            f"el driver de BD embebida '{driver_name}'."
                        )

                segments = _split_target_segments(target)
                ref = _detect_referenced_module(segments, known_modules)
                if ref:
                    mod_b, after_segments = ref
                    priv_reason = _is_private_module_access(
                        mod_b, after_segments, symbols, module_specs
                    )
                    if priv_reason:
                        errors.append(
                            f"[BOUNDARY-UI] {rel_ui}:{line_no}: la capa UI accede a {priv_reason}."
                        )
                else:
                    lowered_segs = [s.lower() for s in segments]
                    if "modules" in lowered_segs or "module" in lowered_segs:
                        for seg in lowered_segs:
                            if seg in PRIVATE_SUBPATH_SEGMENTS:
                                errors.append(
                                    f"[BOUNDARY-UI] {rel_ui}:{line_no}: la capa UI accede a "
                                    f"subruta privada '{seg}' de modulo."
                                )
                                break

    return errors, warnings


def run_boundary_checks(
    project_root: Path,
    docs_dir: Path,
    cfg: Dict[str, Any],
) -> Tuple[List[str], List[str]]:
    """Ejecuta validaciones de fronteras funcionales (UF/UC) e imports modulares."""
    errors: List[str] = []
    warnings: List[str] = []

    errors.extend(check_functional_boundaries(docs_dir))
    mod_errors, mod_warnings = check_module_import_boundaries(project_root, docs_dir, cfg)
    errors.extend(mod_errors)
    warnings.extend(mod_warnings)

    return errors, warnings
