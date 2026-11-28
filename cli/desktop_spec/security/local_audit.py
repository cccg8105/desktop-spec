import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

AUDIT_TIMEOUT_SECONDS = 30

HIGH_SEVERITIES = {"critical", "high"}
LOW_MOD_SEVERITIES = {"moderate", "medium", "low"}


def _classify_finding(
    ecosystem: str,
    package: str,
    severity: str,
    advisory_id: str,
    errors: List[str],
    warnings: List[str],
) -> None:
    """Clasifica una vulnerabilidad en errors o warnings segun su severidad."""
    sev_norm = (severity or "unknown").strip().lower()
    label = sev_norm.upper()
    adv_part = f" ({advisory_id})" if advisory_id else ""
    msg = f"[{ecosystem}] [{label}] dependencia '{package}'{adv_part} con vulnerabilidad conocida."
    if sev_norm in HIGH_SEVERITIES:
        errors.append(msg)
    else:
        warnings.append(msg)


def _run_tool_json(
    cmd: List[str],
    cwd: Path,
    ecosystem: str,
    binary_name: str,
    warnings: List[str],
) -> Optional[Any]:
    """Ejecuta un auditor local y retorna su salida JSON o emite [WARN] no bloqueante."""
    resolved = shutil.which(binary_name)
    if not resolved:
        warnings.append(
            f"[WARN] Auditor '{binary_name}' ({ecosystem}) no detectado en PATH; auditoria local omitida."
        )
        return None

    full_cmd = [resolved] + cmd
    try:
        proc = subprocess.run(
            full_cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=AUDIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        warnings.append(
            f"[WARN] No se pudo ejecutar '{binary_name}' ({ecosystem}): {exc}."
        )
        return None

    stdout_text = (proc.stdout or "").strip()
    if stdout_text:
        try:
            return json.loads(stdout_text)
        except json.JSONDecodeError as exc:
            if proc.returncode == 0:
                warnings.append(
                    f"[WARN] Salida JSON invalida de '{binary_name}' ({ecosystem}): {exc}."
                )
                return None

    if proc.returncode != 0:
        err_text = (proc.stderr or proc.stdout or "").strip()
        first_line = err_text.splitlines()[0] if err_text else f"exit code {proc.returncode}"
        warnings.append(
            f"[WARN] '{binary_name}' ({ecosystem}) fallo al auditar dependencias: {first_line}."
        )
        return None

    return {}


def _audit_dotnet(
    project_root: Path,
    errors: List[str],
    warnings: List[str],
    infos: List[str],
) -> None:
    """Ejecuta dotnet list package --vulnerable --format json si hay .csproj o .sln."""
    has_dotnet = bool(list(project_root.glob("*.csproj")) or list(project_root.glob("*.sln")))
    if not has_dotnet:
        return

    payload = _run_tool_json(
        ["list", "package", "--vulnerable", "--format", "json"],
        project_root,
        ".NET",
        "dotnet",
        warnings,
    )
    if payload is None or not isinstance(payload, dict):
        return

    found = 0
    for proj in payload.get("projects") or []:
        if not isinstance(proj, dict):
            continue
        for fw in proj.get("frameworks") or []:
            if not isinstance(fw, dict):
                continue
            for pkg_group in ("topLevelPackages", "transitivePackages"):
                for pkg in fw.get(pkg_group) or []:
                    if not isinstance(pkg, dict):
                        continue
                    pkg_id = str(pkg.get("id") or "paquete-desconocido")
                    for vuln in pkg.get("vulnerabilities") or []:
                        if not isinstance(vuln, dict):
                            continue
                        found += 1
                        sev = str(vuln.get("severity") or "moderate")
                        adv = str(vuln.get("advisoryurl") or "")
                        _classify_finding(".NET", pkg_id, sev, adv, errors, warnings)

    if found == 0:
        infos.append("[OK] .NET (dotnet): 0 vulnerabilidades conocidas.")


def _audit_python(
    project_root: Path,
    errors: List[str],
    warnings: List[str],
    infos: List[str],
) -> None:
    """Ejecuta pip-audit -f json si existe pyproject.toml o requirements*.txt."""
    has_python = (project_root / "pyproject.toml").is_file() or bool(
        list(project_root.glob("requirements*.txt"))
    )
    if not has_python:
        return

    payload = _run_tool_json(
        ["-f", "json"],
        project_root,
        "Python",
        "pip-audit",
        warnings,
    )
    if payload is None:
        return

    deps: List[Any] = []
    if isinstance(payload, dict):
        deps = payload.get("dependencies") or []
    elif isinstance(payload, list):
        deps = payload

    found = 0
    for dep in deps:
        if not isinstance(dep, dict):
            continue
        pkg_name = str(dep.get("name") or "paquete-desconocido")
        for vuln in dep.get("vulns") or []:
            if not isinstance(vuln, dict):
                continue
            found += 1
            sev = str(vuln.get("severity") or "moderate")
            adv_id = str(vuln.get("id") or "")
            _classify_finding("Python", pkg_name, sev, adv_id, errors, warnings)

    if found == 0:
        infos.append("[OK] Python (pip-audit): 0 vulnerabilidades conocidas.")


def _audit_rust(
    project_root: Path,
    errors: List[str],
    warnings: List[str],
    infos: List[str],
) -> None:
    """Ejecuta cargo audit --json si existe Cargo.toml en raiz o src-tauri/."""
    rust_dirs: List[Path] = []
    if (project_root / "Cargo.toml").is_file():
        rust_dirs.append(project_root)
    src_tauri = project_root / "src-tauri"
    if (src_tauri / "Cargo.toml").is_file():
        rust_dirs.append(src_tauri)

    for rust_dir in rust_dirs:
        payload = _run_tool_json(
            ["audit", "--json"],
            rust_dir,
            "Rust",
            "cargo",
            warnings,
        )
        if payload is None or not isinstance(payload, dict):
            continue

        vulns_obj = payload.get("vulnerabilities") or {}
        vuln_list = vulns_obj.get("list") or [] if isinstance(vulns_obj, dict) else []
        found = 0
        for item in vuln_list:
            if not isinstance(item, dict):
                continue
            found += 1
            advisory = item.get("advisory") or {}
            pkg_info = item.get("package") or {}
            pkg_name = str(
                pkg_info.get("name") or advisory.get("package") or "crate-desconocido"
            )
            sev = str(advisory.get("severity") or item.get("severity") or "moderate")
            adv_id = str(advisory.get("id") or "")
            _classify_finding("Rust", pkg_name, sev, adv_id, errors, warnings)

        if found == 0:
            rel_label = rust_dir.relative_to(project_root).as_posix() if rust_dir != project_root else "."
            infos.append(f"[OK] Rust (cargo audit en {rel_label}): 0 vulnerabilidades conocidas.")


def _audit_node(
    project_root: Path,
    errors: List[str],
    warnings: List[str],
    infos: List[str],
) -> None:
    """Ejecuta npm audit --json si existe package-lock.json en raiz o frontend/."""
    node_dirs: List[Path] = []
    if (project_root / "package-lock.json").is_file():
        node_dirs.append(project_root)
    frontend_dir = project_root / "frontend"
    if (frontend_dir / "package-lock.json").is_file():
        node_dirs.append(frontend_dir)

    for node_dir in node_dirs:
        payload = _run_tool_json(
            ["audit", "--json"],
            node_dir,
            "Node",
            "npm",
            warnings,
        )
        if payload is None or not isinstance(payload, dict):
            continue

        found = 0
        vulns_map = payload.get("vulnerabilities")
        if isinstance(vulns_map, dict):
            for pkg_key, details in vulns_map.items():
                if not isinstance(details, dict):
                    continue
                found += 1
                pkg_name = str(details.get("name") or pkg_key)
                sev = str(details.get("severity") or "moderate")
                _classify_finding("Node", pkg_name, sev, "", errors, warnings)
        elif isinstance(payload.get("advisories"), dict):
            for adv_id, adv in payload["advisories"].items():
                if not isinstance(adv, dict):
                    continue
                found += 1
                pkg_name = str(adv.get("module_name") or "paquete-desconocido")
                sev = str(adv.get("severity") or "moderate")
                _classify_finding("Node", pkg_name, sev, str(adv_id), errors, warnings)

        if found == 0:
            rel_label = node_dir.relative_to(project_root).as_posix() if node_dir != project_root else "."
            infos.append(f"[OK] Node (npm audit en {rel_label}): 0 vulnerabilidades conocidas.")


def run_local_dependency_audits(
    project_root: Path,
) -> Tuple[List[str], List[str], List[str]]:
    """Detecta manifiestos locales y ejecuta auditores nativos disponibles en PATH."""
    errors: List[str] = []
    warnings: List[str] = []
    infos: List[str] = []

    _audit_dotnet(project_root, errors, warnings, infos)
    _audit_python(project_root, errors, warnings, infos)
    _audit_rust(project_root, errors, warnings, infos)
    _audit_node(project_root, errors, warnings, infos)

    return errors, warnings, infos
