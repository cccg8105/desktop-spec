# Roadmap de Construcción y Plan `/teamwork` — desktop-spec

Este plan divide la construcción completa de `desktop-spec` en **fases iterativas e incrementales** (de `v0.1.0` hasta `v1.0.0` y extensión `v1.1+`) y define los **carriles independientes** preparados para ejecutarse en paralelo con múltiples agentes mediante `/teamwork` sin colisiones de archivos.

---

## 1. Plan Estructurado por Fases (Iterativo e Incremental)

### Fase 0 — Estructura del Repositorio y Contratos Conceptuales *(Completada)*
- **Objetivo:** Establecer la anatomía del repositorio, la definición de los 5 componentes principales, el alcance *native-first* sin backend propio y la frontera estricta `UC-*` vs. `UF-*`.
- **Entregables:** `README.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `CHANGELOG.md`, `pyproject.toml`, `.gitignore` y árbol de directorios esqueleto.
- **Criterio de Salida:** Árbol de directorios creado y arquitectura revisada sin ambigüedades entre `UC-*` y `UF-*`.

### Fase 1 — Contratos Formales y Normativa Base (`v0.2.0-dev`) *(Completada en Wave 1)*
- **Objetivo:** Congelar el esquema de datos, metadatos YAML Frontmatter y reglas normativas antes de escribir plantillas o código del CLI.
- **Entregables:**
  - `schemas/requirement.schema.json` (soportando `REQ-DESK-*`, `scope`, `references.user_flows`, `references.use_cases`, `references.technical` y `boundaries.affected_modules`).
  - `schemas/use-case.schema.json` y `schemas/user-flow.schema.json` (con campo `invokes_use_case` y prohibición cruzada documentada).
  - `schemas/design/tokens-and-themes.schema.json` (modos `light`, `dark`, `system`, `high-contrast`, escala de densidad desktop).
  - 5 esquemas técnicos en `schemas/technical/`: `tech-stack.schema.json`, `modular-architecture.schema.json`, `windowing-and-os-contracts.schema.json`, `local-persistence.schema.json`, `packaging-and-release.schema.json`.
  - Plantilla base `templates/.spec/config.yaml` (perfil de ecosistema desktop nativo, `version_file` y `modules`).
  - Guías normativas en `templates/.spec/templates/`: `ocl-guidelines.md`, `ui-contracts-guidelines.md` (con invariantes `NoMainThreadBlock` y `GuardUnsavedChangesOnClose`), `design-guidelines.md` y `functional-boundary-guidelines.md`.
- **Criterio de Salida:** Todos los JSON Schemas validados sintácticamente dentro del subconjunto Draft-07 sin dependencias y auditados por `w1-contract-auditor`.

### Fase 2 — Activos del Agente: Blueprints, Prompts, Skills y Harnesses (`v0.3.0-dev`) *(Completada en Wave 2)*
- **Objetivo:** Completar todo el contenido textual y parametrizado que `init` y `update` distribuirán hacia proyectos consumidores.
- **Entregables:**
  - Documentos base limpios en `templates/.spec/docs/` (`functional/`, `design/`, `technical/`, `backlog/`).
  - Blueprints en `templates/.spec/templates/` (`_template_use_case.md`, `_template_user_flow.md`, `_template_design_tokens.md`, `_template_tech_stack.md`, `_template_modular_architecture.md`, `_template_windowing_os.md`, `_template_local_persistence.md`, `_template_packaging_release.md`, `_template_domain_test.md`, `_template_ui_test.md`, `_template_audit_proposals.md`).
  - Protocolo agnóstico en `agent-prompts/AGENTS.md` y comandos `01` a `04` (separando planificación funcional dual, arquitectura modular, persistencia local, windowing/OS y packaging).
  - 5 skills en `templates/.spec/skills/`: `desktop-spec`, `desktop-spec-bootstrap`, `desk-grill`, `desktop-testing`, `desktop-release`.
  - Adaptadores multi-harness en `harnesses/` (`antigravity`, `claude`, `cursor`, `windsurf`), comandos `/desk-*` en `templates/.{claude,cursor,windsurf}/`, `templates/.githooks/pre-commit`, `templates/.github/workflows/desktop-spec-check.yml`, `templates/.gitignore` y `templates/.graphifyignore`.
- **Criterio de Salida:** Todos los placeholders (`{{PROJECT_NAME}}`, `{{ECOSYSTEM_NAME}}`, `{{CURRENT_VERSION}}`, `{{HARNESS_INTERVIEW_TRIGGER}}`, etc.) consistentes y cero enlaces rotos internos en `templates/`.

### Fase 3 — Motor CLI Determinista en Python Stdlib (`v0.4.0-dev`) *(Completada en Waves 2 y 3)*
- **Objetivo:** Implementar el CLI ejecutable `desktop-spec` (`dspec`) y su suite de pruebas automatizadas sin dependencias externas.
- **Entregables:**
  - *(Completado en Wave 2)* `cli/desktop_spec/common.py`, `cli/desktop_spec/detector/ecosystem_detector.py` (11 perfiles nativos y detección `empty`/`scaffold`/`brownfield`), `cli/desktop_spec/detector/version_extractor.py` (`xml`, `toml`, `gradle`, `cfg`, `cmake`, `plain`, `json`), `cli/desktop_spec/validator/schema_validator.py` (YAML Frontmatter, Draft-07 `stdlib` con `type` string/lista, extractores `UC-*`/`UF-*`/`REQ-DESK-*`/`tokens` y exportación/validación W3C DTCG) y sus pruebas unitarias (`test_ecosystem_detector.py`, `test_version_extractor.py`, `test_validator_and_negative.py`).
  - *(Completado en Wave 3)* `cli/main.py`, `cli/desktop_spec/__main__.py`, wrappers `dspec` / `dspec.ps1`, los 7 subcomandos en `cli/desktop_spec/commands/` (`init_cmd.py`, `update_cmd.py`, `bootstrap_cmd.py`, `new_req_cmd.py`, `sync_index_cmd.py`, `check_cmd.py`, `resolve_cmd.py`) y pruebas de integración (`test_update_and_brownfield.py`, `test_cli_workflow.py`).
- **Criterio de Salida:** `python -m unittest discover -s cli/tests -v` pasando al 100% (41/41 pruebas) en Windows y Linux.

### Fase 4 — Proyectos Piloto, Guías Hub & Spoke y Automatización de Release (`v1.0.0`) *(Completada en Wave 4)*
- **Objetivo:** Validar el framework de extremo a extremo sobre proyectos nativos reales de referencia, publicar guías operativas y congelar contratos públicos `v1.0.0`.
- **Entregables:**
  - Proyecto piloto 1 en `examples/` (ej. `.NET Avalonia` o `WPF` monolito modular con SQLite local, `UC-*` + `UF-*`, validado sin advertencias con `dspec check`).
  - Proyecto piloto 2 en `examples/` (ej. `Python PySide6` o `Kotlin Compose Desktop`, validado con `dspec check`).
  - 4 guías modulares en `guides/` (`01-new-projects-greenfield.md`, `02-existing-projects-brownfield.md`, `03-daily-workflow-two-speeds.md`, `04-cli-harnesses-and-contracts.md`) + `README.md` ejecutivo actualizado.
  - Automatización del repositorio: ampliación de `scripts/bump_version.py` (ya activo desde `v0.1.0` para archivos base) cubriendo los artefactos de Waves 2 y 3 (`agent-prompts/AGENTS.md`, `templates/.githooks/pre-commit`, `templates/.spec/docs/backlog/changelog.md`), más `.github/workflows/ci.yml` y `.github/workflows/release.yml` verificando build `wheel`/`sdist` con Hatchling.
- **Criterio de Salida:** Ambos pilotos validan ciclo `init -> bootstrap -> req:new -> sync -> check -> resolve` y CI en verde para etiquetar `v1.0.0`.

### Fase 5 — Extensión Posterior (`v1.1.0+`) *(Completada en Wave 5)*
- **Objetivo:** Incorporar perfiles adicionales sin romper compatibilidad `v1.0.0`:
  - Shells híbridos con WebView (`tauri`, `electron`, `wails`) añadiendo soporte de contratos IPC/FFI y sincronización multi-manifiesto en `version_extractor.py`.
  - Perfiles nativos adicionales (`flutter-desktop`, `swift-macos`).

### Fase 6 — Alineación Documental y Consistencia Pre-Release *(Completada en Wave 6)*
- **Objetivo:** Eliminar el *doc drift* interno entre las guías operativas, `README.md`, `AGENTS.md`, skills y el comportamiento real del CLI y sus 16 ecosistemas antes de etiquetar una versión estable.
- **Entregables:**
  - Corrección integral de `guides/01..04`: sintaxis real de `dspec req:new` (`--impact`, `--scope`, `--from-audit AUDIT-DESK-*`), rutas reales (`modular-architecture.md`, `tokens-and-themes.md`, `docs/functional/user-flows/`), definición exacta de Rolling Window (`<= 3` filas en `## Historial de Revisiones`), rol de `.spec/bootstrap-report.md`, `--security`, `maui-desktop`, `.windsurfrules` y catálogo real de los 9 esquemas Draft-07.
  - Propagación de los 16 ecosistemas y 4 proyectos piloto en `README.md`, `guides/04`, `agent-prompts/AGENTS.md`, `templates/.spec/config.yaml` (comentarios de perfiles/formatos) y `templates/.spec/skills/`.
  - Actualización de `cli/tests/test_packaging_and_e2e.py` usando `desktop_spec.__version__` dinámico, cubriendo los 4 pilotos en `examples/` y añadiendo pruebas automatizadas contra *doc drift* en `guides/`.
- **Criterio de Salida:** Cero desalineaciones entre `guides/` y `dspec --help`, 4/4 pilotos verificados en `test_packaging_and_e2e.py`, `bump_version.py --check` y `unittest` al 100%.

### Fase 7 — Endurecimiento del Motor CLI y Paridad Multi-Ecosistema *(Completada en Wave 7)*
- **Objetivo:** Cerrar brechas funcionales en `check`, `resolve` y `bootstrap` para garantizar paridad determinista en los 16 ecosistemas.
- **Entregables:**
  - `check_cmd.py`: eliminar bypass en `--staged` cuando `docs/` también está en stage, cubrir archivos fuente en raíz (`Program.cs`, `main.py`, `app.go`), ampliar `--strict-tokens` a extensiones y raíces de Wave 5 (`.tsx`, `.jsx`, `.ts`, `.css`, `.dart`, `.swift`, `lib/`, `Sources/`, `frontend/src/`), y completar la validación de `density_modes`/`typography`/`window_chrome` más secciones clave de los 5 pilares técnicos Markdown.
  - `resolve_cmd.py`: invocar `sync_multi_manifest_versions()` en `--bump` para híbridos multi-manifiesto y sincronizar `## Milestone` en `pending.md` junto con `docs/backlog/index.md`.
  - `bootstrap_cmd.py`: extender el inventario Brownfield y el detector de *doc drift* a Tauri, Electron, Wails, Flutter Desktop y Swift macOS.
- **Criterio de Salida:** Suite de regresión específica por cada corrección y 100% de tests `unittest` en verde sobre los 16 perfiles.

### Fase 8 — Experiencia Greenfield (Día 0) y Adopción Progresiva Brownfield *(Completada en Wave 8)*
- **Objetivo:** Eliminar fricciones en el arranque de proyectos nuevos y facilitar la adopción incremental en repositorios legados reales.
- **Entregables:**
  - **Greenfield:** soporte explícito para el commit fundacional del scaffold sin choque con `pre-commit`, corrección de `update --refresh-stack` para evitar residuos del perfil por defecto (`avalonia`) al partir de un directorio `empty`, y flag opcional `dspec req:new --scaffold-specs` para generar borradores `UF-*.md` / `UC-*.md` desde `.spec/templates/`.
  - **Brownfield:** detección de monolitos legados planos sin carpeta `modules/` (evitando que el fallback `core` oculte módulos pendientes en `docs/functional/index.md`), convivencia y análisis de *doc drift* ante carpetas `docs/` preexistentes, y modo de transición gradual (`check --warn-only` / baseline temporal).
- **Criterio de Salida:** Tests E2E completos simulando un repo vacío (`git init -> dspec init -> scaffold -> refresh-stack -> primer commit`) y un repo legado plano con `docs/` previos.

### Fase 9 — Guardrails Avanzados y Escalabilidad en Equipo *(Completada en Wave 9)*
- **Objetivo:** Reforzar la verificación automática offline de seguridad y fronteras modulares, y reducir conflictos de merge en trabajo paralelo multi-rama.
- **Entregables:**
  - **Seguridad local offline:** complementar `check --security` (Dependabot/`gh`) con escáner local liviano de secretos hardcodeados e integración opcional con auditores nativos locales (`dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `npm audit`).
  - **Fronteras verificables (`--check-boundaries`):** heurísticas deterministas anti-contaminación en `UF-*.md` / `UC-*.md`, chequeo estático ligero de imports cruzados indebidos en `modules_dir`, y blueprints de tests de arquitectura por ecosistema (`NetArchTest`, `import-linter`, `ArchUnit`).
  - **Backlog concurrente anti-colisión:** soporte aditivo de requerimientos por archivo individual (`docs/backlog/items/REQ-DESK-*.md`) agregados por `dspec sync`, manteniendo 100% retrocompatibilidad con `pending.md`.
- **Criterio de Salida:** Pruebas positivas/negativas para fugas de frontera, secretos locales y backlog multi-archivo sin romper retrocompatibilidad `v1.0.0`.

### Fase 10 — Trazabilidad Inversa e Iteraciones de Backlog en Greenfield *(Completada en Wave 10)*
- **Objetivo:** Garantizar que, al inicializar un proyecto vacío y generar especificaciones funcionales (`UF-*`, `UC-*`), todas las actividades queden registradas en el backlog con su `Versión Objetivo` por iteración sin dejar artefactos huérfanos.
- **Entregables:**
  - **Prompts, Skills y Guías (`AGENTS.md`, `SKILL.md`, `desk-grill`, `03_create_requirement.md`, `guides/01`):** exigir mapeo explícito `UF/UC -> REQ-DESK-*` y asignación de versiones por iteración (`v0.2.0` MVP, `v0.3.0`+ siguientes iteraciones) durante la planificación inicial Greenfield.
  - **Validación inversa en `check_cmd.py`:** detectar `UF-*.md` y `UC-*.md` activos (distintos de `As-Is (Brownfield)`) no referenciados por ningún `REQ-DESK-*` activo o resuelto (`[WARN]` por defecto y `--strict-backlog` opcional para bloquear en CI).
  - **Milestones e Índice Multi-Iteración (`new_req_cmd.py`, `sync_index_cmd.py`):** insertar `REQ-DESK-*` bajo su sección `## Milestone vX.Y.Z` correspondiente en `pending.md` (creándola si no existe) y exponer la columna `Versión` en `docs/backlog/index.md`.
- **Criterio de Salida:** Tests E2E verificando detección de `UF/UC` huérfanos (`--strict-backlog`), agrupación por `## Milestone vX.Y.Z` en `pending.md` y columna `Versión` en `docs/backlog/index.md`.

### Fase 11 — Sincronización Técnica y de Diseño por Iteración (`Pre-Resolve`) *(Completada en Wave 11)*
- **Objetivo:** Garantizar que la documentación técnica (`docs/technical/*`) y de diseño (`docs/design/*`) se revise y actualice de forma sistemática durante la ejecución y el cierre de cada iteración cuando aplique.
- **Entregables:**
  - **Compuerta `Pre-Resolve` en Prompts, Skills y Guía (`04_execute_requirement.md`, `AGENTS.md`, `desktop-spec/SKILL.md`, `guides/03`):** checklist obligatorio tras pruebas y `/code-review` para revisar las `Referencias Técnicas` del `REQ-DESK-*` y actualizar los documentos técnicos/diseño impactados (manteniendo Rolling Window `<= 3` filas) o confirmar `Sin impacto técnico/diseño`.
  - **Recordatorio determinista en `resolve_cmd.py`:** al ejecutar `dspec resolve`, imprimir el recordatorio con los documentos de `Referencias Técnicas` vinculados al `REQ-DESK-*` (cuando no sea `PATCH` trivial), con soporte opt-in `--verify-docs` opcional o salida informativa clara.
- **Criterio de Salida:** Pruebas unitarias en `cli/tests/` verificando el reporte de referencias técnicas en `resolve` y validación anti-*doc drift*.

### Fase 12 — Modelo de 3 Capas (`Living Specs` + `Backlog` + `Detalle de Cambio`), Enriquecimiento y Diagramas Mermaid *(Completada en Wave 12)*
- **Objetivo:** Diferenciar formalmente las especificaciones vivas (`UC-*`, `docs/design/*`, `docs/technical/*`), el backlog resumido (`docs/backlog/pending.md`) y el snapshot inmutable de cambio por requerimiento (`docs/backlog/changes/<REQ-ID>.md`), aplicando la regla de enriquecer casos de uso existentes antes de crear nuevos tanto en Full como en Fast-Track (`PATCH`).
- **Entregables:**
  - **Contrato y Templates (`requirement.schema.json`, `_template_change_spec.md`, `schema_validator.py`):** nueva propiedad `references.change_spec` y plantilla para snapshots por iteración sin duplicar ni contaminar la especificación viva.
  - **Validación estricta y Recordatorio `Pre-Resolve` (`new_req_cmd.py`, `check_cmd.py`, `resolve_cmd.py`):** flag opt-in `--with-change-spec` en `req:new`; `check` exige `Detalle de Cambio` en todo `MAJOR`/`MINOR` activo (excepto `packaging-infra`) y valida existencia y enlaces Markdown siempre que se declare; `resolve` imprime referencias funcionales (`UC-*`) y técnicas en `Checklist Pre-Resolve`.
  - **Documentación y Diagramas Mermaid (`AGENTS.md`, `01a`, `01b`, `03`, `04`, `desktop-spec/SKILL.md`, `guides/03`, `README.md`):** regla **"Enriquecer antes de crear"** y diagramas `flowchart LR` / `flowchart TD` del flujo de 3 capas.
- **Criterio de Salida:** Nueva suite `cli/tests/test_change_spec_and_living_docs.py` y validación integral en verde (`108/108` tests y 4 pilotos).

### Fase 13 — Migración de Rutas Antigravity de `.gemini/` a `.agents/` *(Completada en Wave 13)*
- **Objetivo:** Alinear el adaptador de Antigravity, los proyectos piloto y la gobernanza del propio repositorio con las rutas actuales de workspace `.agents/rules/` y `.agents/skills/`, manteniendo migración segura desde instalaciones legacy `.gemini/`.
- **Entregables:**
  - **CLI y Migración Segura (`update_cmd.py`):** detección dual (`.agents/` y `.gemini/`), instalación en `.agents/rules/desktop-spec.md` y `.agents/skills/`, y helper `migrate_legacy_antigravity_paths` con preservación de contenido propio fuera de marcadores gestionados, eliminación exclusiva de archivos gestionados, poda de directorios vacíos y modo `--dry-run` sin escritura en disco.
  - **Exclusiones Compatibles (`bootstrap_cmd.py`, `check_cmd.py`, `ecosystem_detector.py`, `update_cmd.py`):** inclusión de `.agents` / `.agents/` conservando `.gemini` / `.gemini/` por retrocompatibilidad.
  - **Plantillas, Guía, Gobernanza y Pilotos:** actualización de `harnesses/antigravity/rules/desktop-spec.md` y `guides/04-cli-harnesses-and-contracts.md`, traslado de `.gemini/rules/repo-workflow.md` a `.agents/rules/repo-workflow.md` con referencias activas en `README.md` y `ROADMAP.md`, y migración de `examples/sample-dotnet-desktop/` y `examples/sample-pyside6-desktop/`.
- **Criterio de Salida:** Pruebas de migración legacy y `--dry-run` en `cli/tests/test_update_and_brownfield.py`, `bump_version.py --check`, `unittest` y 4 pilotos en verde.

### Fase 14 — Compuerta Preventiva `PreToolUse` de Backlog y Versión Objetivo *(Completada en Wave 14)*
- **Objetivo:** Añadir una primera capa preventiva de defensa en profundidad (`PreToolUse` -> `pre-commit` -> CI) que bloquee o pregunte antes de editar código fuente sin `REQ-DESK-*` activo, sin frontera declarada o sin `Versión Objetivo` SemVer válida.
- **Entregables:**
  - **Evaluador CLI (`common.py`, `check_cmd.py`, `__main__.py`):** lectura de `hooks.pre_tool_use_mode` (`deny` | `ask` | `off`, por defecto `deny`), función `evaluate_guard_path` reutilizando `NON_SOURCE_PREFIXES`/`DESKTOP_SOURCE_EXTENSIONS`/`collect_active_requirements`, validación SemVer de `Versión Objetivo`, y flags `--guard-path` / `--hook-mode` emitiendo JSON estricto con salida `0`.
  - **Hook Agnóstico y Configuración Antigravity (`templates/.agents/hooks/spec_backlog_guard.py`, `harnesses/antigravity/hooks.json`):** script 100% `stdlib` con estrategia fail-open ante JSON inválido o ausencia de CLI, y matcher para herramientas de escritura/edición.
  - **Instalación y Fusión Segura (`init_cmd.py`, `update_cmd.py`):** copia de `spec_backlog_guard.py` y fusión de `.agents/hooks.json` bajo `"desktop-spec-backlog-guard"` preservando hooks del usuario, `"enabled"` booleano, omisión con `[WARN]` ante JSON inválido y soporte `--dry-run`.
  - **Configuración, Guías y Pruebas:** sección `hooks:` en `templates/.spec/config.yaml`, documentación de 3 capas en `guides/03`, `guides/04` y `README.md`, y suite `cli/tests/test_pre_tool_use_hook.py`.
- **Criterio de Salida:** `bump_version.py --check`, suite `unittest` completa y 4 pilotos en verde.

### Fase 15 — Hooks `PreToolUse` Multi-Harness y Soporte `grok` *(Completada en Wave 15)*
- **Objetivo:** Extender la compuerta preventiva `PreToolUse` de Wave 14 a Claude Code, Cursor y Grok Build mediante un script canónico compartido y fusión JSON segura por harness.
- **Entregables:**
  - **Script Compartido Multi-Formato (`templates/.spec/hooks/spec_backlog_guard.py` y copia sincronizada en `templates/.agents/hooks/spec_backlog_guard.py`):** flag `--format {antigravity,claude,cursor,grok}`, extracción dual `toolCall.args` + `tool_input`, soporte de `CLAUDE_PROJECT_DIR`, traducción fiel por protocolo (incluyendo `stderr` + exit code `2` para `deny` en Grok Build) y *fail-open* garantizado.
  - **Plantillas de Hooks (`harnesses/claude/settings.hooks.json`, `harnesses/cursor/hooks.json`, `harnesses/grok/hooks.json`):** matchers `Edit|Write|MultiEdit` (Claude) y `Edit|Write` (Cursor, Grok).
  - **Harness `grok` y Fusión Segura (`common.py`, `__main__.py`, `update_cmd.py`, exclusiones):** `grok` como 5to harness oficial, exclusión `.grok` / `.grok/` en `bootstrap_cmd.py`, `check_cmd.py`, `ecosystem_detector.py` y `update_cmd.py`, copia compartida en `.spec/hooks/spec_backlog_guard.py`, fusión no destructiva en `.claude/settings.json` y `.cursor/hooks.json`, e instalación dedicada en `.grok/hooks/desktop-spec-backlog-guard.json`.
  - **Documentación y Pruebas:** matriz de 4 harnesses `PreToolUse` (incluyendo `/hooks-trust` para Grok Build) en `guides/03`, `guides/04` y `README.md`, y cobertura E2E parametrizada en `cli/tests/test_pre_tool_use_hook.py` y `cli/tests/test_validator_and_negative.py`.
- **Criterio de Salida:** `bump_version.py --check`, suite `unittest` completa y 4 pilotos en verde.

### Fase 16 — Resolución Autónoma de 12 Pasos y Hook `Stop` Multi-Harness *(Completada en Wave 16)*
- **Objetivo:** Alinear todos los prompts, skills, reglas *always-on* y slash commands al flujo autónomo exacto de 12 pasos (incluyendo `graphify update` condicional y corrección del orden invertido `4 -> 3` en Antigravity y Cursor) e incorporar un hook `Stop` fail-open con guardia anti-bucle en los 4 harnesses compatibles.
- **Entregables:**
  - **Alineación de Prompts, Skills, Harnesses y Comandos:** `agent-prompts/AGENTS.md`, `agent-prompts/commands/04_execute_requirement.md`, `templates/.spec/skills/desktop-spec/SKILL.md`, `harnesses/{antigravity/rules/desktop-spec.md,claude/CLAUDE.md,cursor/rules/desktop-spec.mdc,windsurf/.windsurfrules}`, `templates/.claude/commands/desk-resolve.md` y `templates/.windsurf/workflows/desk-execute.md`.
  - **Hook `Stop` Agnóstico (`templates/.spec/hooks/spec_stop_check.py` + copia LF idéntica en `templates/.agents/hooks/spec_stop_check.py`):** parser `--format` sin exit `2`, ejecución de `dspec check --dir <project_root>` (sin `--strict-backlog`), `hooks.stop_check_enabled: true | false` en `.spec/config.yaml` y `common.py`, guardia anti-bucle estricta por harness y respuesta por protocolo (`continue`, `block`, `followup_message`, `stderr` + exit `2`).
  - **Plantillas y Fusión Segura (`harnesses/*/hooks.json`, `settings.hooks.json`, `update_cmd.py`):** copia de `spec_stop_check.py` junto a `spec_backlog_guard.py` y merge no destructivo de `PreToolUse`/`Stop` (y `preToolUse`/`stop`) en `.claude/settings.json` y `.cursor/hooks.json`.
  - **Documentación y Pruebas:** diagrama Mermaid `flowchart TD` de 12 pasos en `guides/03`, matriz `Stop` en `guides/04` y `README.md`, y suite `cli/tests/test_stop_hook_and_prompt_alignment.py`.
- **Criterio de Salida:** `bump_version.py --check`, suite `unittest` completa y 4 pilotos en verde.

---

## 2. Estrategia de Paralelismo Multi-Agente (`/teamwork`)

Para aprovechar `/teamwork` de forma efectiva sin conflictos de edición sobre los mismos archivos ni contradicciones entre agentes, el trabajo se organiza en **9 Oleadas (*Waves*)** con **propiedad de rutas estrictamente disjunta**.

### Regla de Coordinación en `/teamwork`
1. **Ciclo Git Automático por Oleada (`.agents/rules/repo-workflow.md`):** Antes de lanzar los workers de una oleada, el **Coordinador** sincroniza `main` y crea automáticamente la rama de trabajo (`feat/wave-N-...`). Al cerrar el gate final de la oleada en verde, actualiza `ROADMAP.md` + `CHANGELOG.md` y realiza automáticamente el `git commit` local en esa rama (sin `git push` hasta que el usuario lo solicite).
2. **Ningún par de workers comparte escritura sobre el mismo directorio o archivo en una misma oleada.**
3. **Wave 1 congela el contrato** (`schemas/`, `config.yaml`, convenciones de placeholders y Frontmatter). Ningún worker posterior inventa nombres de campos por su cuenta: lee directamente `schemas/`.
4. El agente **Coordinador** planifica detenidamente (`/plan`) cada oleada antes de lanzarla y verifica integridad entre oleadas.

### Mapa de Oleadas y Carriles Paralelos

| Oleada | Fase(s) del Plan | Carriles en Paralelo (`/teamwork`) | Propiedad Exclusiva de Archivos | Dependencia de Entrada | Gate de Cierre |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Wave 1** *(Contratos Raíz — Completada)* | **Fase 1** *(completa)* | **W1-A (Fase 1 — Funcional y Diseño)**<br>**W1-B (Fase 1 — Técnico y Gobernanza)**<br>**W1-Audit (Gate solo lectura)** | **W1-A:** `schemas/use-case.schema.json`, `schemas/user-flow.schema.json`, `schemas/design/*`, `templates/.spec/templates/{ocl,ui-contracts,design,functional-boundary}-guidelines.md`<br>**W1-B:** `schemas/requirement.schema.json`, `schemas/technical/*`, `templates/.spec/config.yaml` | `ARCHITECTURE.md` (Fase 0) | Revisión cruzada de claves Frontmatter, prefijos (`REQ-DESK-*`, `UC-*`, `UF-*`) y validez JSON Draft-07 (`[audit-ok]`). |
| **Wave 2** *(Activos + Core CLI — Completada)* | **Fase 2** *(completa)* + **Fase 3** *(parte 1: Detectores y Validador)* | **W2-A (Fase 2 — Templates Funcionales/Diseño)**<br>**W2-B (Fase 2 — Templates Técnicos/Backlog)**<br>**W2-C (Fase 2 — Prompts, Skills y Harnesses)**<br>**W2-D (Fase 3 — Detectores y Versiones)**<br>**W2-E (Fase 3 — Validador Draft-07)**<br>**W2-Audit (Gate solo lectura)** | **W2-A:** `templates/.spec/docs/{functional,design}/`, `templates/.spec/templates/_template_{use_case,user_flow,design_tokens,domain_test,ui_test}.md`<br>**W2-B:** `templates/.spec/docs/{technical,backlog}/`, `templates/.spec/templates/_template_{tech_stack,modular_architecture,windowing_os,local_persistence,packaging_release,audit_proposals}.md`<br>**W2-C:** `agent-prompts/`, `harnesses/`, `templates/.{claude,cursor,windsurf,githooks,github}/`, `templates/.spec/skills/`, `templates/.{gitignore,graphifyignore}`<br>**W2-D:** `cli/desktop_spec/detector/`, `cli/tests/test_{ecosystem_detector,version_extractor}.py`<br>**W2-E:** `cli/desktop_spec/validator/`, `cli/desktop_spec/common.py`, `cli/tests/test_validator_and_negative.py` | Contratos congelados de **Wave 1** (Fase 1) | 30/30 tests unitarios en verde + `[audit-ok]` en placeholders, extractores y enlaces. |
| **Wave 3** *(Integración CLI — Completada)* | **Fase 3** *(parte 2: Subcomandos y Cierre)* | **W3-A (Fase 3 — Init, Update, Bootstrap y Sync)**<br>**W3-B (Fase 3 — Entrypoint, Req, Check y Resolve)**<br>**W3-Audit (Gate solo lectura)** | **W3-A:** `cli/desktop_spec/commands/{init_cmd,update_cmd,bootstrap_cmd,sync_index_cmd}.py`, `cli/tests/test_update_and_brownfield.py`<br>**W3-B:** `cli/main.py`, `cli/desktop_spec/__main__.py`, `cli/desktop_spec/commands/{new_req_cmd,check_cmd,resolve_cmd}.py`, `dspec`, `dspec.ps1`, `cli/tests/test_cli_workflow.py` | **Wave 2** completa (Fase 2 + Fase 3 parte 1) | 41/41 tests en verde + `[audit-ok]` en contratos cruzados, cero emojis y stdlib puro. |
| **Wave 4** *(Pilotos, Guías y Release — Completada)* | **Fase 4** *(completa)* | **W4-A (Fase 4 — Piloto .NET Avalonia)**<br>**W4-B (Fase 4 — Piloto Python PySide6)**<br>**W4-C (Fase 4 — Guías Hub & Spoke + CI/Release)**<br>**W4-Audit (Gate solo lectura)** | **W4-A:** `examples/sample-dotnet-desktop/`<br>**W4-B:** `examples/sample-pyside6-desktop/`<br>**W4-C:** `guides/`, `README.md`, `CHANGELOG.md`, `scripts/bump_version.py`, `.github/workflows/{ci,release}.yml`, `cli/tests/test_packaging_and_e2e.py` | **Wave 3** completa (Fase 3 terminada) | Ambos pilotos pasan `dspec check --strict-tokens` sin advertencias + `45/45` tests y `bump_version.py --check` en verde. |
| **Wave 5** *(Extensión Híbridos — Completada)* | **Fase 5** *(completa)* | **W5-A (Fase 5 — Schemas, Detectores y CLI)**<br>**W5-B (Fase 5 — Templates IPC/FFI y Pilotos)**<br>**W5-Audit (Gate solo lectura)** | **W5-A:** `schemas/technical/`, `cli/desktop_spec/`, `cli/tests/`<br>**W5-B:** `templates/`, `examples/sample-tauri-desktop/`, `examples/sample-flutter-desktop/` | **Wave 4** completa | Retrocompatibilidad `v1.0.0` verificada, 4 pilotos sin advertencias y `53/53` tests en verde. |
| **Wave 6** *(Alineación Documental — Completada)* | **Fase 6** *(completa)* | **W6-A (Guías Hub & Spoke + README)**<br>**W6-B (Prompts, Skills y Config Template)**<br>**W6-C (Tests E2E y Anti-Doc-Drift)**<br>**W6-Audit (Gate solo lectura)** | **W6-A:** `guides/01..04`, `README.md`<br>**W6-B:** `agent-prompts/AGENTS.md`, `templates/.spec/config.yaml`, `templates/.spec/skills/**`<br>**W6-C:** `cli/tests/test_packaging_and_e2e.py` | **Wave 5** completa | Cero *doc drift* en guías/skills, 4/4 pilotos y `__version__` dinámico verificados (`58/58` tests + `[audit-ok]`). |
| **Wave 7** *(Endurecimiento CLI — Completada)* | **Fase 7** *(completa)* | **W7-A (Hardening `check_cmd`)**<br>**W7-B (Multi-Manifiesto `resolve` y `bootstrap` Wave 5)**<br>**W7-Audit (Gate solo lectura)** | **W7-A:** `cli/desktop_spec/commands/check_cmd.py`, `cli/tests/test_cli_workflow.py`<br>**W7-B:** `cli/desktop_spec/commands/{resolve_cmd,bootstrap_cmd}.py`, `cli/tests/test_update_and_brownfield.py` | **Wave 5** completa | `65/65` tests en verde, 4 pilotos `--strict-tokens` sin advertencias y `[audit-ok]`. |
| **Wave 8** *(Greenfield + Brownfield DX — Completada)* | **Fase 8** *(completa)* | **W8-A (Día 0 Greenfield + `--scaffold-specs`)**<br>**W8-B (Legados Planos, `docs/` previos y `--warn-only`)**<br>**W8-Audit (Gate solo lectura)** | **W8-A:** `cli/desktop_spec/__main__.py`, `cli/desktop_spec/commands/{init_cmd,update_cmd,new_req_cmd}.py`, `cli/tests/test_greenfield_dx.py`<br>**W8-B:** `cli/desktop_spec/commands/{bootstrap_cmd,sync_index_cmd,check_cmd}.py`, `cli/tests/test_brownfield_dx.py` | **Wave 7** completa | Flujos E2E Greenfield (`empty -> scaffold -> primer commit`) y Brownfield plano verificados al 100% (`76/76` tests + `[audit-ok]`). |
| **Wave 9** *(Guardrails Avanzados y Equipos — Completada)* | **Fase 9** *(completa)* | **W9-A (Seguridad Offline y Auditores Locales)**<br>**W9-B (Fronteras `UF/UC` e Imports Modulares)**<br>**W9-C (Backlog Multi-Archivo Anti-Colisión)**<br>**W9-Audit (Gate solo lectura)** | **W9-A:** `cli/desktop_spec/security/`, `cli/tests/test_security_offline.py`<br>**W9-B:** `cli/desktop_spec/validator/boundary_checker.py`, `templates/.spec/templates/_template_arch_test.md`, `cli/tests/test_boundary_checker.py`<br>**W9-C:** `cli/desktop_spec/commands/{new_req_cmd,sync_index_cmd,resolve_cmd}.py`, `cli/tests/test_concurrent_backlog.py`<br>**Coordinador:** `common.py`, `check_cmd.py`, `__main__.py` | **Wave 8** completa | Tests positivos/negativos de secretos, fronteras y backlog concurrente pasando sin romper `v1.0.0` (`97/97` tests + `[audit-ok]`). |
| **Wave 10** *(Trazabilidad Inversa e Iteraciones Greenfield — Completada)* | **Fase 10** *(completa)* | **W10-A (Prompts, Skills y Guías Greenfield)**<br>**W10-B (CLI: `check` inverso, Milestones y `sync`)**<br>**W10-Audit (Gate solo lectura)** | **W10-A:** `agent-prompts/AGENTS.md`, `agent-prompts/commands/03_create_requirement.md`, `templates/.spec/skills/{desktop-spec,desk-grill}/SKILL.md`, `guides/01-new-projects-greenfield.md`<br>**W10-B:** `cli/desktop_spec/__main__.py`, `cli/desktop_spec/commands/{new_req_cmd,sync_index_cmd,check_cmd}.py`, `cli/tests/test_backlog_traceability.py` | **Wave 9** completa | Detección inversa `UF/UC -> REQ`, agrupación por `## Milestone vX.Y.Z` y tests E2E en verde (`101/101` tests + `[audit-ok]`). |
| **Wave 11** *(Sincronización Técnica `Pre-Resolve` — Completada)* | **Fase 11** *(completa)* | **W-Desk (Sync Técnica `Pre-Resolve` en `desktop-spec`)**<br>**W-Audit (Gate solo lectura)** | `agent-prompts/{AGENTS.md,commands/04_execute_requirement.md}`, `templates/.spec/skills/desktop-spec/SKILL.md`, `guides/03-daily-workflow-two-speeds.md`, `cli/desktop_spec/commands/resolve_cmd.py`, `cli/tests/test_cli_workflow.py` | **Wave 10** completa | Checklist `Pre-Resolve`, recordatorio en `resolve` y suite `unittest` en verde (`101/101` tests). |
| **Wave 12** *(Modelo 3 Capas y Detalle de Cambio — Completada)* | **Fase 12** *(completa)* | **W-Desk (Modelo 3 Capas + Mermaid en `desktop-spec`)**<br>**W-Audit (Gate solo lectura)** | `schemas/requirement.schema.json`, `templates/.spec/templates/_template_change_spec.md`, `cli/desktop_spec/{validator/schema_validator.py,commands/{new_req_cmd.py,check_cmd.py,resolve_cmd.py}}`, `agent-prompts/*`, `templates/.spec/skills/desktop-spec/SKILL.md`, `guides/03-daily-workflow-two-speeds.md`, `README.md`, `cli/tests/test_change_spec_and_living_docs.py` | **Wave 11** completa | `dspec req:new --with-change-spec`, validación estricta `Detalle de Cambio` en `check`, enriquecimiento de `UC-*`, diagramas Mermaid y suite `unittest` (`108/108` tests). |
| **Wave 13** *(Migración Antigravity `.gemini/` -> `.agents/` — Completada)* | **Fase 13** *(completa)* | **W-Desk (Rutas `.agents/` + migración segura)** | `cli/desktop_spec/commands/{update_cmd,bootstrap_cmd,check_cmd}.py`, `cli/desktop_spec/detector/ecosystem_detector.py`, `harnesses/antigravity/rules/desktop-spec.md`, `guides/04-cli-harnesses-and-contracts.md`, `.agents/rules/repo-workflow.md`, `examples/sample-{dotnet,pyside6}-desktop/.agents/`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `cli/tests/test_update_and_brownfield.py` | **Wave 12** completa | Migración legacy segura con `--dry-run`, preservación de archivos propios, 4 pilotos y suite `unittest` en verde. |
| **Wave 14** *(Compuerta `PreToolUse` de Backlog — Completada)* | **Fase 14** *(completa)* | **W-Desk (Hook `PreToolUse` + `--guard-path` + merge `hooks.json`)** | `cli/desktop_spec/{common.py,__main__.py,commands/{check_cmd,init_cmd,update_cmd}.py}`, `templates/.agents/hooks/spec_backlog_guard.py`, `templates/.spec/config.yaml`, `harnesses/antigravity/hooks.json`, `guides/{03-daily-workflow-two-speeds,04-cli-harnesses-and-contracts}.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `cli/tests/test_pre_tool_use_hook.py` | **Wave 13** completa | Pruebas `test_pre_tool_use_hook.py`, `bump_version.py --check`, `unittest` y 4 pilotos en verde. |
| **Wave 15** *(Hooks `PreToolUse` Multi-Harness — Completada)* | **Fase 15** *(completa)* | **W-Desk (5to harness `grok` + `--format` + merges Claude/Cursor/Grok)** | `templates/.spec/hooks/spec_backlog_guard.py`, `templates/.agents/hooks/spec_backlog_guard.py`, `harnesses/{claude/settings.hooks.json,cursor/hooks.json,grok/hooks.json}`, `cli/desktop_spec/{common.py,__main__.py,commands/{update_cmd,bootstrap_cmd,check_cmd}.py,detector/ecosystem_detector.py}`, `guides/{03,04}*.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `cli/tests/{test_pre_tool_use_hook,test_validator_and_negative}.py` | **Wave 14** completa | Pruebas E2E multi-formato, merges JSON, auto-detección `grok`, `bump_version.py --check`, `unittest` y 4 pilotos en verde. |
| **Wave 16** *(Flujo Autónomo 12 Pasos y Hook `Stop` — Completada)* | **Fase 16** *(completa)* | **W-Desk (Alineación prompts/harnesses + `spec_stop_check.py` + merges `Stop`)** | `agent-prompts/{AGENTS.md,commands/04_execute_requirement.md}`, `templates/.spec/skills/desktop-spec/SKILL.md`, `templates/.{claude/commands/desk-resolve.md,windsurf/workflows/desk-execute.md}`, `templates/.{spec,agents}/hooks/spec_stop_check.py`, `templates/.spec/config.yaml`, `harnesses/{antigravity,claude,cursor,grok,windsurf}/*`, `cli/desktop_spec/{common.py,commands/update_cmd.py}`, `guides/{03,04}*.md`, `README.md`, `ROADMAP.md`, `CHANGELOG.md`, `cli/tests/test_stop_hook_and_prompt_alignment.py` | **Wave 15** completa | Paridad LF, pruebas E2E `Stop` y anti-bucle en 4 formatos, merges JSON, anti-*doc drift*, `bump_version.py --check`, `unittest` y 4 pilotos en verde. |

---

## 3. Recomendación Práctica al Invocar `/teamwork` y Optimización de Modelos

Tanto `/teamwork` (`swarm`) como los subagentes directos heredan el modelo del agente padre por defecto. Para optimizar velocidad y consumo de cuota sin perder rigor:

- **Modelo Fuerte (Heredado):** Asignar a diseño de contratos/schemas, arquitectura CLI (`detector/`, `validator/`, `commands/`) y proyectos piloto.
- **Modelo Ligero (`Flash` — ej. `gemini-3.8-flash-medium` en `swarm` / `flash` en subagentes):** Asignar a auditores de solo lectura, verificación cruzada de placeholders/enlaces y validaciones mecánicas entre oleadas.
- **Resiliencia ante cuota:** En `swarm`, si un worker agota cuota durante una oleada larga, usar `action: "model"` para cambiarlo en caliente conservando su historial.

### Orden de Ejecución de Oleadas
1. **Wave 1 (Fase 1 — Completada):** 2 workers de diseño (`W1-A`, `W1-B`) con modelo heredado + 1 auditor (`W1-Audit`) con modelo `Flash`.
2. **Wave 2 (Fase 2 completa + Fase 3 parte 1 — Completada):** 5 workers en paralelo (`workspace: "inherit"`) + 1 auditor (`Flash`) validando 30/30 pruebas unitarias y paridad de los 22 placeholders.
3. **Wave 3 (Fase 3 parte 2 — integración CLI — Completada):** 2 workers (`W3-A`, `W3-B`) con propiedad disjunta + 1 auditor (`Flash`) validando 41/41 pruebas en verde (`init`, `update`, `bootstrap`, `req:new`, `sync`, `check`, `resolve`).
4. **Wave 4 (Fase 4 — Completada):** 3 workers en paralelo (`W4-A`, `W4-B`, `W4-C`) + 1 auditor (`Flash`) validando pilotos Avalonia/PySide6, guías y CI/Release (`45/45` tests).
5. **Wave 5 (Fase 5 — Completada):** 2 workers en paralelo (`W5-A`, `W5-B`) + 1 auditor (`Flash`) incorporando 5 perfiles híbridos/nativos adicionales y 2 pilotos (`53/53` tests).
6. **Wave 6 (Fase 6 — Completada):** 3 workers (`W6-A`, `W6-B`, `W6-C`) + 1 auditor (`Flash`) erradicando el *doc drift* en guías/prompts/skills y blindando `test_packaging_and_e2e.py` (`58/58` tests).
7. **Wave 7 (Fase 7 — Completada):** 2 workers (`W7-A`, `W7-B`) + 1 auditor (`Flash`) endureciendo `--staged`, `--strict-tokens`, multi-manifiesto en `resolve --bump` y `bootstrap` Wave 5 (`65/65` tests).
8. **Wave 8 (Fase 8 — Completada):** 2 workers (`W8-A`, `W8-B`) + 1 auditor (`Flash`) para pulir Día 0 Greenfield y adopción progresiva Brownfield (`76/76` tests).
9. **Wave 9 (Fase 9 — Completada):** 3 workers (`W9-A`, `W9-B`, `W9-C`) + integración Coordinador + 1 auditor (`Flash`) para seguridad offline, chequeo estático de fronteras y backlog concurrente anti-colisión (`97/97` tests).
10. **Wave 10 (Fase 10 — Completada):** 2 workers (`W10-A`, `W10-B`) + 1 auditor (`Flash`) para trazabilidad inversa `UF/UC -> REQ` y planificación multi-iteración en Greenfield (`101/101` tests).
11. **Wave 11 (Fase 11 — Completada):** compuerta `Pre-Resolve` de documentación técnica/diseño por iteración en prompts, skills, guía y `resolve_cmd.py` (`101/101` tests).
12. **Wave 12 (Fase 12 — Completada):** modelo de 3 capas (`Living Specs` + `Backlog` + `Detalle de Cambio`), flag `--with-change-spec`, validación estricta en `check_cmd.py`, regla de enriquecer `UC-*` antes de crear en Full y Fast-Track, y diagramas Mermaid (`108/108` tests).
13. **Wave 13 (Fase 13 — Completada):** migración de rutas Antigravity de `.gemini/` a `.agents/`, migración segura en `update` (con `--dry-run` y preservación de contenido propio), exclusiones compatibles, traslado de `repo-workflow.md` y pilotos `.agents/`.
14. **Wave 14 (Fase 14 — Completada):** compuerta preventiva `PreToolUse` de backlog y `Versión Objetivo` SemVer (`--guard-path`, `--hook-mode`, `spec_backlog_guard.py`, fusión segura de `.agents/hooks.json` y defensa en profundidad en 3 capas).
15. **Wave 15 (Fase 15 — Completada):** hooks `PreToolUse` multi-harness (Claude Code, Cursor, Grok Build) con script compartido `.spec/hooks/spec_backlog_guard.py --format`, 5to harness oficial `grok`, exclusiones `.grok/` y fusión JSON segura.
16. **Wave 16 (Fase 16 — Completada):** alineación del flujo autónomo de 12 pasos (incluyendo `graphify update` condicional y corrección del orden `3 -> 4` en Antigravity/Cursor) y hook `Stop` fail-open con guardia anti-bucle en los 4 harnesses compatibles (`hooks.stop_check_enabled: true | false`).
