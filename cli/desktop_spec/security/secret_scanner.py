import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Pattern, Sequence, Set, Tuple

MAX_FILE_SIZE_BYTES = 512 * 1024  # 512 KB

EXCLUDED_DIRS: Set[str] = {
    ".git",
    "node_modules",
    "bin",
    "obj",
    "target",
    "build",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".gradle",
    ".spec",
}

EXCLUDED_REL_PATHS: Set[str] = {
    "docs/backlog/changelog.md",
}

IGNORE_MARKER = "desktop-spec: ignore-secret"

PLACEHOLDER_SUBSTRINGS: Tuple[str, ...] = (
    "changeme",
    "example",
    "placeholder",
    "your_",
    "xxxx",
    "test-only",
    "dummy",
)

# Patrones de alta precision para secretos comunes.
SECRET_PATTERNS: Tuple[Tuple[str, Pattern[str]], ...] = (
    (
        "PEM private key",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    (
        "GitHub token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    ),
    (
        "AWS Access Key",
        re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])"),
    ),
    (
        "Google API key",
        re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    ),
    (
        "Slack token",
        re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    ),
    (
        "Secret API key",
        re.compile(r"\bsk-(?:live|test|proj-)?[A-Za-z0-9_-]{20,}\b"),
    ),
    (
        "Connection string con credenciales",
        re.compile(
            r"(?:postgres|postgresql|mysql|mongodb|redis)://[^:\s/]+:[^@\s]{6,}@"
        ),
    ),
)

SUSPICIOUS_ASSIGNMENT_RE: Pattern[str] = re.compile(
    r"""(?i)\b(password|passwd|secret|api_key|apikey|access_token|private_key|client_secret)\b\s*=\s*(["'])([^\r\n]{10,}?)\2"""
)


def mask_secret(value: str) -> str:
    """Enmascara el centro de un secreto para reportarlo sin exponerlo completo."""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}***{value[-4:]}"


def _is_placeholder(value: str) -> bool:
    """Determina si un literal corresponde a un placeholder conocido."""
    lowered = value.strip().lower()
    for token in PLACEHOLDER_SUBSTRINGS:
        if token in lowered:
            return True
    if ("<" in value and ">" in value) or ("${" in value and "}" in value):
        return True
    return False


def _should_skip_rel_path(rel_posix: str) -> bool:
    """Verifica si una ruta relativa pertenece a un directorio o archivo excluido."""
    if rel_posix in EXCLUDED_REL_PATHS:
        return True
    parts = rel_posix.split("/")
    for part in parts[:-1]:
        if part in EXCLUDED_DIRS:
            return True
    return False


def _collect_staged_files(project_root: Path) -> Tuple[List[Path], List[str]]:
    """Obtiene archivos en git stage usando git diff --cached --name-only."""
    warnings: List[str] = []
    git_bin = shutil.which("git")
    if not git_bin:
        warnings.append(
            "[WARN] Git no detectado en PATH; no se pudieron listar archivos en stage."
        )
        return [], warnings

    try:
        proc = subprocess.run(
            [git_bin, "diff", "--cached", "--name-only"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        warnings.append(f"[WARN] No se pudo ejecutar git diff --cached: {exc}.")
        return [], warnings

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        first_line = detail.splitlines()[0] if detail else f"exit code {proc.returncode}"
        warnings.append(
            f"[WARN] Error al listar archivos en stage con git: {first_line}."
        )
        return [], warnings

    files: List[Path] = []
    for raw_line in (proc.stdout or "").splitlines():
        rel_str = raw_line.strip()
        if not rel_str:
            continue
        rel_posix = rel_str.replace("\\", "/")
        if _should_skip_rel_path(rel_posix):
            continue
        candidate = project_root / rel_str
        if candidate.is_file():
            files.append(candidate)
    return files, warnings


def _collect_project_files(project_root: Path) -> List[Path]:
    """Recorre project_root omitiendo directorios y rutas excluidas."""
    files: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(project_root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        current_dir = Path(dirpath)
        for filename in sorted(filenames):
            candidate = current_dir / filename
            try:
                rel_posix = candidate.relative_to(project_root).as_posix()
            except ValueError:
                continue
            if _should_skip_rel_path(rel_posix):
                continue
            files.append(candidate)
    return files


def _read_text_if_valid(file_path: Path) -> Tuple[bool, str]:
    """Lee un archivo si no excede 512 KB y no contiene bytes nulos."""
    try:
        size = file_path.stat().st_size
        if size > MAX_FILE_SIZE_BYTES:
            return False, ""
        raw = file_path.read_bytes()
    except OSError:
        return False, ""

    if b"\x00" in raw:
        return False, ""

    return True, raw.decode("utf-8", errors="replace")


def scan_secrets(
    project_root: Path,
    staged_only: bool = False,
) -> Tuple[List[str], List[str], List[str]]:
    """Escanea archivos de texto en busca de secretos expuestos."""
    errors: List[str] = []
    warnings: List[str] = []
    infos: List[str] = []

    if staged_only:
        candidates, stage_warnings = _collect_staged_files(project_root)
        warnings.extend(stage_warnings)
    else:
        candidates = _collect_project_files(project_root)

    scanned_count = 0
    for file_path in candidates:
        is_valid, content = _read_text_if_valid(file_path)
        if not is_valid:
            continue
        scanned_count += 1
        rel_posix = file_path.relative_to(project_root).as_posix()

        for line_no, line in enumerate(content.splitlines(), start=1):
            if IGNORE_MARKER in line:
                continue

            for rule_name, pattern in SECRET_PATTERNS:
                for match in pattern.finditer(line):
                    masked = mask_secret(match.group(0))
                    errors.append(
                        f"[SECRET] {rel_posix}:{line_no} ({rule_name}): {masked}"
                    )

            for match in SUSPICIOUS_ASSIGNMENT_RE.finditer(line):
                key_name = match.group(1)
                secret_val = match.group(3)
                if _is_placeholder(secret_val):
                    continue
                masked = mask_secret(secret_val)
                errors.append(
                    f"[SECRET] {rel_posix}:{line_no} (Asignacion sospechosa '{key_name}'): {masked}"
                )

    if not errors and not warnings:
        infos.append(
            f"[OK] Escaneo de secretos offline: 0 secretos detectados ({scanned_count} archivos analizados)."
        )

    return errors, warnings, infos
