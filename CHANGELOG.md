# Registro de Cambios (Changelog)

Todos los cambios notables en `desktop-spec` se documentan en este archivo.

El formato se basa en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y este proyecto se adhiere a [Semantic Versioning 2.0.0](https://semver.org/lang/es/).

---

## Guía de Versionamiento Semántico (SemVer)

- **MAJOR (x.0.0):** Cambios que rompen la compatibilidad hacia atrás en estructura (`.spec/`, `docs/`), campos obligatorios de `schemas/` o contratos públicos del CLI (`desktop-spec` / `dspec`).
- **MINOR (0.x.0):** Nuevas capacidades compatibles hacia atrás (nuevos perfiles de ecosistema desktop, nuevos blueprints, comandos o validaciones opcionales).
- **PATCH (0.0.x):** Correcciones y mejoras internas compatibles hacia atrás.

---

## [Unreleased]

### Added
- Compuerta `Pre-Resolve` de sincronización técnica y de diseño por iteración (Wave 11): checklist obligatorio en `04_execute_requirement.md`, `AGENTS.md`, `desktop-spec/SKILL.md` y `guides/03-daily-workflow-two-speeds.md`, más recordatorio automático de `Referencias Técnicas` en `resolve_cmd.py` (`101/101` pruebas en verde).
- Trazabilidad inversa `UF/UC -> REQ` y planificación multi-iteración de Fase 10 (`Wave 10`): reglas de cierre Greenfield en `AGENTS.md`, `03_create_requirement.md`, `desktop-spec/SKILL.md`, `desk-grill/SKILL.md` y `guides/01-new-projects-greenfield.md` exigiendo vinculación completa de `UF-*`/`UC-*` a `REQ-DESK-*` por versión objetivo; agrupación automática bajo `## Milestone vX.Y.Z` en `new_req_cmd.py`; columna `Version` ordenada por SemVer y prioridad en `sync_index_cmd.py`; y validación inversa en `check_cmd.py` (`[WARN]` por defecto y `--strict-backlog` para CI) excluyendo `As-Is (Brownfield)` (`101/101` pruebas en verde).

---

## [1.2.0] - 2026-11-29

### Added
- Estructura inicial del repositorio (`cli/`, `schemas/`, `templates/`, `harnesses/`, `agent-prompts/`, `guides/`, `examples/`, `scripts/`).
- Definición de arquitectura base en `ARCHITECTURE.md` (enfoque *native-first* para monolitos modulares y frontera estricta entre `UC-*` y `UF-*`).
- Plan iterativo en fases y estrategia de ejecución paralela multi-agente (`/teamwork`) en `ROADMAP.md`.
- Contratos formales de Fase 1 (`Wave 1`): 9 esquemas JSON Schema Draft-07 sin dependencias externas (`requirement`, `use-case`, `user-flow`, `design/tokens-and-themes`, `technical/{tech-stack,modular-architecture,windowing-and-os-contracts,local-persistence,packaging-and-release}`), plantilla `templates/.spec/config.yaml` y 4 guías normativas (`functional-boundary-guidelines.md`, `ocl-guidelines.md`, `ui-contracts-guidelines.md`, `design-guidelines.md`).
- Gobernanza propia del repositorio: regla de rama nueva por bloque de cambios en `.gemini/rules/repo-workflow.md` y `CONTRIBUTING.md`, junto con validador/actualizador atómico SemVer en `scripts/bump_version.py`.
- Activos de Fase 2 (`Wave 2`): documentos base en `templates/.spec/docs/` (`functional/`, `design/`, `technical/`, `backlog/`), 11 blueprints ejecutables en `templates/.spec/templates/`, protocolo agnóstico en `agent-prompts/`, 5 skills bajo `templates/.spec/skills/`, adaptadores `harnesses/` (`antigravity`, `claude`, `cursor`, `windsurf`) con marcadores `DESKTOP-SPEC:START/END`, comandos `/desk-*`, hook `pre-commit` y workflow CI opt-in `desktop-spec-check.yml`.
- Núcleo CLI de Fase 3 parte 1 (`Wave 2`): `cli/desktop_spec/common.py`, detectores para los 11 ecosistemas nativos y extractor/actualizador de versiones (`xml`, `toml`, `gradle`, `cfg`, `cmake`, `plain`, `json`) en `cli/desktop_spec/detector/`, validador Draft-07 `stdlib` con extractores Markdown y exportación/validación W3C DTCG en `cli/desktop_spec/validator/schema_validator.py`, más 30 pruebas unitarias en `cli/tests/`.
- Integración CLI de Fase 3 parte 2 (`Wave 3`): `cli/main.py`, `cli/desktop_spec/__main__.py`, wrappers `dspec` / `dspec.ps1`, los 7 subcomandos en `cli/desktop_spec/commands/` (`init_cmd.py`, `update_cmd.py`, `bootstrap_cmd.py`, `new_req_cmd.py`, `sync_index_cmd.py`, `check_cmd.py`, `resolve_cmd.py`) con soporte dual `UF-* -> UC-*`, `--staged` con fronteras modulares, `--strict-tokens`, `--security`, `--export-tokens` y `--refresh-stack`, más 11 pruebas de integración E2E (`41/41` pruebas en verde).
- Pilotos, Guías y Release de Fase 4 (`Wave 4`): 2 proyectos piloto nativos (`examples/sample-dotnet-desktop/` en Avalonia/.NET y `examples/sample-pyside6-desktop/` en Python PySide6) validados sin advertencias con `dspec check --strict-tokens`, 4 guías Hub & Spoke en `guides/`, portada ejecutiva actualizada en `README.md`, ampliación de `scripts/bump_version.py` (6 ubicaciones), workflows `.github/workflows/{ci,release}.yml` con Hatchling y `cli/tests/test_packaging_and_e2e.py` (`45/45` pruebas en verde).
- Extensión de Perfiles de Fase 5 (`Wave 5`): 5 perfiles adicionales retrocompatibles con `v1.0.0` (`tauri`, `electron`, `wails`, `flutter-desktop`, `swift-macos`) en `schemas/technical/`, `detector/`, `version_extractor.py` (formato `yaml` y `sync_multi_manifest_versions`), `common.py` y `commands/`, subsección opcional IPC/FFI en `templates/`, 2 pilotos nuevos (`examples/sample-tauri-desktop/`, `examples/sample-flutter-desktop/`) y `cli/tests/test_wave5_profiles.py` (`53/53` pruebas en verde).
- Alineación Documental de Fase 6 (`Wave 6`): corrección de *doc drift* en `guides/01..04` y `README.md` (sintaxis real de `req:new`/`bootstrap`/`resolve`, rutas reales, Rolling Window `<= 3` filas, Windsurf `.windsurfrules`, catálogo real de los 9 esquemas Draft-07 y 16 ecosistemas), propagación de los 16 ecosistemas e `IPC / FFI` en `agent-prompts/AGENTS.md`, `templates/.spec/config.yaml` y `templates/.spec/skills/`, y blindaje de `cli/tests/test_packaging_and_e2e.py` con `__version__` dinámico, 4 pilotos E2E y pruebas automatizadas anti-*doc drift*.
- Endurecimiento CLI de Fase 7 (`Wave 7`): cierre del bypass `--staged` al incluir `docs/`, detección de archivos fuente en raíz (`Program.cs`, `main.py`, `app.go`), paridad de `--strict-tokens` y `bootstrap` para los 5 ecosistemas Wave 5 (`tauri`, `electron`, `wails`, `flutter-desktop`, `swift-macos`), validación completa de frontmatter en diseño y pilares técnicos, y sincronización multi-manifiesto (`sync_multi_manifest_versions`) + `pending.md`/`backlog/index.md` en `resolve --bump` (`65/65` pruebas en verde).
- Experiencia Greenfield Día 0 y Adopción Progresiva Brownfield de Fase 8 (`Wave 8`): marcador provisional `.spec/.initial-profile.json` y flujo de 3 pasos en `init` para directorios vacíos, rehidratación integral de menciones starter y auto-registro trazable de `REQ-DESK-CORE-001` (`packaging-infra`, opt-out `--no-register-scaffold`) en `update --refresh-stack`, generación idempotente de borradores `UF-*`/`UC-*` mediante `req:new --scaffold-specs`, detección de documentación previa dentro de `docs/` (excluyendo subcarpetas gestionadas) y agrupaciones de monolito plano en `bootstrap`, inclusión condicional de `core` en `PENDING_MODULES` para repos bootstrapped en `sync`, y modos progresivos `--save-baseline` (`.spec/check-baseline.json`), `--no-baseline` y `--warn-only` en `check` (`76/76` pruebas en verde).
- Guardrails Avanzados y Escalabilidad en Equipo de Fase 9 (`Wave 9`): paquete `cli/desktop_spec/security/` con escáner offline de secretos (`--security-offline` y activación automática en `--security`) y ejecutores opcionales de auditores locales (`--audit-deps`: `dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `npm audit`), verificador estático de fronteras `UF/UC`, imports entre módulos y salto UI -> BD (`boundary_checker.py` + `--check-boundaries`) junto con blueprint `templates/.spec/templates/_template_arch_test.md` (`NetArchTest`, `import-linter`, `ArchUnit`, Rust, TypeScript), y soporte concurrente anti-colisión de backlog multi-archivo `docs/backlog/items/REQ-DESK-*.md` (`req:new --per-file` o `backlog.mode: multi-file` en `.spec/config.yaml`, agregado por `collect_active_requirements` en `sync`, `check` y `resolve`) manteniendo retrocompatibilidad `v1.0.0` (`97/97` pruebas en verde).

### Fixed
- Registro de `CLI_DIR` en `sys.path` en `cli/tests/test_boundary_checker.py` y `cli/tests/test_security_offline.py` para descubrimiento directo con `python -m unittest discover -s cli/tests -v` en CI.
- Actualización de `vite` de `^5.4.0` a `^6.4.4` en `examples/sample-tauri-desktop/package.json` cerrando las 8 alertas abiertas de Dependabot (`GHSA-4w7w-66w2-5vf9` a `GHSA-9jrq-w75r-8gcw`).
