from pathlib import Path
from typing import List, Tuple

from desktop_spec.security.local_audit import run_local_dependency_audits
from desktop_spec.security.secret_scanner import scan_secrets

__all__ = [
    "run_offline_security_audit",
    "scan_secrets",
    "run_local_dependency_audits",
]


def run_offline_security_audit(
    project_root: Path,
    run_secret_scan: bool = True,
    run_dep_audits: bool = False,
    staged_only: bool = False,
) -> Tuple[List[str], List[str], List[str]]:
    """Ejecuta auditorias de seguridad offline (escaneo de secretos y dependencias locales)."""
    sec_errors: List[str] = []
    sec_warnings: List[str] = []
    sec_infos: List[str] = []

    if run_secret_scan:
        errs, warns, infos = scan_secrets(project_root, staged_only=staged_only)
        sec_errors.extend(errs)
        sec_warnings.extend(warns)
        sec_infos.extend(infos)

    if run_dep_audits:
        errs, warns, infos = run_local_dependency_audits(project_root)
        sec_errors.extend(errs)
        sec_warnings.extend(warns)
        sec_infos.extend(infos)

    return sec_errors, sec_warnings, sec_infos
