import argparse
import json
import sys
from pathlib import Path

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

from desktop_spec import __version__
from desktop_spec.commands.bootstrap_cmd import run_bootstrap
from desktop_spec.commands.check_cmd import evaluate_guard_path, run_check
from desktop_spec.commands.init_cmd import run_init
from desktop_spec.commands.new_req_cmd import run_new_req
from desktop_spec.commands.resolve_cmd import run_resolve
from desktop_spec.commands.sync_index_cmd import run_sync_index
from desktop_spec.commands.update_cmd import run_update
from desktop_spec.detector.ecosystem_detector import ECOSYSTEM_PROFILES


def build_parser() -> argparse.ArgumentParser:
    """Construye el parser CLI de desktop-spec."""
    parser = argparse.ArgumentParser(
        prog="desktop-spec",
        description=f"Framework y CLI v{__version__} para ingenieria desktop nativa Spec-Driven con agentes de IA",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", help="Comandos disponibles")

    init_p = subparsers.add_parser("init", help="Inicializa desktop-spec en el proyecto destino")
    init_p.add_argument(
        "--harness",
        choices=["all", "antigravity", "cursor", "claude", "windsurf", "grok"],
        default="all",
        help="Harness de IA a configurar",
    )
    init_p.add_argument(
        "--versioning",
        choices=["semver", "calver", "sequential"],
        default="semver",
        help="Estrategia de versionamiento",
    )
    init_p.add_argument("-i", "--interactive", action="store_true", help="Modo interactivo")
    init_p.add_argument("-f", "--force", action="store_true", help="Sobrescribir archivos existentes")
    init_p.add_argument(
        "--ecosystem",
        choices=[p["ecosystem"] for p in ECOSYSTEM_PROFILES],
        default=None,
        help="Perfil de ecosistema objetivo (ideal en proyectos vacios)",
    )
    init_p.add_argument(
        "--mode",
        choices=["auto", "greenfield", "brownfield"],
        default="auto",
        help="Fuerza deteccion Greenfield o Brownfield (por defecto auto)",
    )
    init_p.add_argument(
        "--ci",
        choices=["none", "github"],
        default="none",
        help="Instala guardrail CI de gobernanza (ej. github -> .github/workflows/desktop-spec-check.yml)",
    )
    init_p.add_argument("--dir", default=".", help="Directorio destino")

    upd_p = subparsers.add_parser(
        "update",
        help="Actualiza blueprints, skills, reglas gestionadas y hook pre-commit sin sobrescribir docs/",
    )
    upd_p.add_argument(
        "--harness",
        choices=["all", "antigravity", "cursor", "claude", "windsurf", "grok"],
        default=None,
        help="Harness a actualizar o agregar (por defecto auto-detecta)",
    )
    upd_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula los cambios sin modificar el disco",
    )
    upd_p.add_argument(
        "--refresh-stack",
        action="store_true",
        help="Re-detecta manifiesto/stack y sincroniza .spec/config.yaml y tech-stack.md sin destruir docs/",
    )
    upd_p.add_argument(
        "--no-register-scaffold",
        action="store_false",
        dest="register_scaffold",
        default=True,
        help="Evita registrar automaticamente REQ-DESK-CORE-001 para el scaffold inicial",
    )
    upd_p.add_argument(
        "--ci",
        choices=["none", "github"],
        default=None,
        help="Instala o actualiza guardrail CI de gobernanza (por defecto actualiza solo si ya existe gestionado)",
    )
    upd_p.add_argument("--dir", default=".", help="Directorio del proyecto")

    boot_p = subparsers.add_parser(
        "bootstrap",
        help="Escanea un proyecto desktop existente (Brownfield) y genera .spec/bootstrap-report.md",
    )
    boot_p.add_argument(
        "--mode",
        choices=["auto", "full", "progressive"],
        default="auto",
        help="Alcance del levantamiento funcional y tecnico inicial",
    )
    boot_p.add_argument(
        "--reset",
        action="store_true",
        help="Reinicia las casillas de verificacion en .spec/bootstrap-report.md",
    )
    boot_p.add_argument("--dir", default=".", help="Directorio del proyecto")

    req_p = subparsers.add_parser("req:new", help="Crea un nuevo requerimiento REQ-DESK-* en pending.md")
    req_p.add_argument("title", nargs="?", default=None, help="Titulo del requerimiento")
    req_p.add_argument(
        "--module",
        "--domain",
        dest="module",
        default="core",
        help="Modulo de dominio desktop (ej. core, catalog, settings)",
    )
    req_p.add_argument(
        "--scope",
        choices=["ui-only", "domain-only", "full-module", "packaging-infra"],
        default=None,
        help="Alcance del requerimiento dentro del monolito modular desktop",
    )
    req_p.add_argument("--priority", choices=["P1", "P2", "P3"], default="P2", help="Prioridad")
    req_p.add_argument(
        "--impact",
        choices=["MAJOR", "MINOR", "PATCH"],
        default="MINOR",
        help="Impacto SemVer (PATCH activa Fast-Track)",
    )
    req_p.add_argument("--version", dest="target_version", default=None, help="Version objetivo")
    req_p.add_argument("--uf", dest="uf_ref", default=None, help="Ruta al flujo UX UF-*.md vinculado")
    req_p.add_argument("--uc", dest="uc_ref", default=None, help="Ruta al caso de uso UC-*.md vinculado")
    req_p.add_argument("--tokens", default=None, help="Tokens semanticos consumidos separados por coma")
    req_p.add_argument("--fast-track", action="store_true", help="Fuerza carril ligero PATCH/Micro-Spec")
    req_p.add_argument(
        "--scaffold-specs",
        action="store_true",
        default=False,
        help="Genera borradores iniciales UF-* y UC-* referenciados si aun no existen en disco",
    )
    req_p.add_argument(
        "--with-change-spec",
        action="store_true",
        default=False,
        help="Genera el documento de Detalle de Cambio en docs/backlog/changes/REQ-*.md",
    )
    req_p.add_argument(
        "--per-file",
        "--multi-file",
        action="store_true",
        default=None,
        dest="per_file",
        help="Crea el requerimiento como archivo individual en docs/backlog/items/REQ-DESK-*.md",
    )
    req_p.add_argument("--from-audit", dest="from_audit", default=None, help="ID AUDIT-DESK-* a promover")
    req_p.add_argument("--dir", default=".", help="Directorio del proyecto")

    sync_p = subparsers.add_parser(
        "sync", help="Sincroniza docs/backlog/index.md, docs/functional/index.md y docs/design/index.md"
    )
    sync_p.add_argument(
        "--export-tokens",
        action="store_true",
        help="Exporta docs/design/tokens-and-themes.md a .spec/specs/design.tokens.json (formato W3C DTCG)",
    )
    sync_p.add_argument("--dir", default=".", help="Directorio del proyecto")

    chk_p = subparsers.add_parser(
        "check", help="Valida enlaces, esquemas JSON Draft-07, Mermaid, Rolling Window y commits staged"
    )
    chk_p.add_argument(
        "--staged",
        action="store_true",
        help="Valida git diff --cached bloqueando commits fantasma sin REQ-DESK-*",
    )
    chk_p.add_argument(
        "--strict-tokens",
        action="store_true",
        help="Detecta colores hexadecimales quemados (#RRGGBB / #AARRGGBB) en archivos UI nativos",
    )
    chk_p.add_argument(
        "--security",
        action="store_true",
        help="Consulta alertas abiertas de Dependabot en GitHub (gh) y ejecuta escaner offline de secretos",
    )
    chk_p.add_argument(
        "--security-offline",
        action="store_true",
        default=False,
        help="Ejecuta escaner local sin red buscando secretos hardcodeados en codigo y configuracion",
    )
    chk_p.add_argument(
        "--audit-deps",
        action="store_true",
        default=False,
        help="Ejecuta auditores nativos locales disponibles (dotnet, pip-audit, cargo audit, npm audit)",
    )
    chk_p.add_argument(
        "--check-boundaries",
        action="store_true",
        default=False,
        help="Verifica fronteras UF/UC e imports entre modulos y capa UI",
    )
    chk_p.add_argument(
        "--strict-backlog",
        action="store_true",
        default=False,
        help="Convierte en error la falta de cobertura de UF-*/UC-* activos en pending.md/changelog.md",
    )
    chk_p.add_argument(
        "--warn-only",
        action="store_true",
        default=False,
        help="Reporta errores de integridad sin retornar codigo de salida distinto de cero",
    )
    chk_p.add_argument(
        "--save-baseline",
        action="store_true",
        default=False,
        help="Guarda la linea base actual de hallazgos para adopcion progresiva",
    )
    chk_p.add_argument(
        "--no-baseline",
        action="store_false",
        dest="use_baseline",
        default=True,
        help="Ignora la linea base guardada al evaluar errores",
    )
    chk_p.add_argument(
        "--guard-path",
        default=None,
        help="Evalua una ruta de archivo para hooks PreToolUse y emite decision JSON estricta en stdout",
    )
    chk_p.add_argument(
        "--hook-mode",
        choices=("deny", "ask", "off"),
        default=None,
        help="Sobrescribe hooks.pre_tool_use_mode de .spec/config.yaml al usar --guard-path",
    )
    chk_p.add_argument("--dir", default=".", help="Directorio del proyecto")

    res_p = subparsers.add_parser(
        "resolve", help="Archiva un REQ-DESK-* en changelog.md y opcionalmente actualiza version"
    )
    res_p.add_argument("req_id", help="Identificador del requerimiento (ej. REQ-DESK-CORE-001)")
    res_p.add_argument(
        "--bump",
        action="store_true",
        help="Actualiza la version en el manifiesto del ecosistema y .spec/config.yaml",
    )
    res_p.add_argument(
        "--force-version",
        action="store_true",
        help="Permite forzar version inferior a la actual en el manifiesto",
    )
    res_p.add_argument("--dir", default=".", help="Directorio del proyecto")
    return parser


def main() -> None:
    """Punto de entrada principal del CLI desktop-spec."""
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    project_dir = Path(getattr(args, "dir", ".")).resolve()

    if args.command == "init":
        run_init(
            target_dir=project_dir,
            harness=args.harness,
            versioning=args.versioning,
            interactive=args.interactive,
            force=args.force,
            ecosystem=args.ecosystem,
            mode=args.mode,
            ci=args.ci,
        )
    elif args.command == "update":
        ok = run_update(
            target_dir=project_dir,
            harness=args.harness,
            dry_run=args.dry_run,
            refresh_stack=args.refresh_stack,
            ci=args.ci,
            register_scaffold=args.register_scaffold,
        )
        sys.exit(0 if ok else 1)
    elif args.command == "bootstrap":
        run_bootstrap(project_root=project_dir, mode=args.mode, reset=args.reset)
    elif args.command == "req:new":
        req_id = run_new_req(
            project_root=project_dir,
            title=args.title,
            module=args.module,
            priority=args.priority,
            impact=args.impact,
            scope=args.scope,
            target_version=args.target_version,
            uf_ref=args.uf_ref,
            uc_ref=args.uc_ref,
            tokens=args.tokens,
            fast_track=args.fast_track,
            from_audit=args.from_audit,
            scaffold_specs=args.scaffold_specs,
            per_file=args.per_file,
            with_change_spec=args.with_change_spec,
        )
        sys.exit(0 if req_id else 1)
    elif args.command == "sync":
        run_sync_index(project_root=project_dir, export_tokens=args.export_tokens)
    elif args.command == "check":
        if args.guard_path is not None:
            guard_result = evaluate_guard_path(
                project_root=project_dir,
                raw_path=args.guard_path,
                hook_mode=args.hook_mode,
            )
            print(json.dumps(guard_result, ensure_ascii=False))
            sys.exit(0)
        ok = run_check(
            project_root=project_dir,
            check_staged=args.staged,
            strict_tokens=args.strict_tokens,
            check_security=args.security,
            warn_only=args.warn_only,
            save_baseline=args.save_baseline,
            use_baseline=args.use_baseline,
            security_offline=args.security_offline,
            audit_deps=args.audit_deps,
            check_boundaries=args.check_boundaries,
            strict_backlog=args.strict_backlog,
        )
        sys.exit(0 if ok else 1)
    elif args.command == "resolve":
        ok = run_resolve(
            project_root=project_dir,
            req_id=args.req_id,
            auto_bump=args.bump,
            force_version=args.force_version,
        )
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
