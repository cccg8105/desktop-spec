---
name: desktop-spec
description: "Orquestador completo del ciclo de vida desktop nativo Spec-Driven bajo Dos Velocidades (MAJOR/MINOR con frontera UF->UC, monolito modular y FSM vs PATCH Fast-Track) con soporte multi-ecosistema."
---

# desktop-spec Skill

Esta skill gobierna el ciclo completo de ingenieria para aplicaciones de escritorio **nativas e hibridas** estructuradas como **monolito modular standalone** bajo **`desktop-spec`** (`.NET`: `wpf`, `winui3`, `avalonia`, `maui-desktop`; `Python`: `pyside6`, `pyqt6`, `flet`; `JVM`: `compose-desktop`, `javafx`; `Rust / C++`: `rust-native`, `qt-cpp`; `Hibrido Web`: `tauri`, `electron`, `wails`; `Flutter`: `flutter-desktop`; `Apple`: `swift-macos`), garantizando aislamiento entre modulos `MOD-*`, trazabilidad dual `UF-*` -> `UC-*`, seguridad local y verificacion multi-nivel.

## Autonomia Operativa y Regla de Oro (Gatekeeper de Dos Velocidades)
El usuario **NUNCA** necesita conocer ni ejecutar manualmente `dspec req:new`, `dspec sync`, `dspec check` ni `dspec resolve`; el agente ejecuta el CLI de forma autonoma en cada punto de control.

**PROHIBIDO** modificar codigo fuente (`src/`, `app/`, `modules/`, `views/`, `ui/`, `tests/`) sin un `REQ-DESK-*` activo en `docs/backlog/pending.md` aprobado por el usuario.

| Impacto (`versioning-strategy.md`) | Carril | Ceremonia Minima Exigida |
| :--- | :--- | :--- |
| **`MAJOR` / `MINOR`** (Nuevas features, ventanas `WIN-*`, modulos `MOD-*`, cambios de `UF-*`/`UC-*`, tokens o upgrade `MAJOR` que altere codigo) | **Carril Completo** | `1.` Entrevista ({{HARNESS_INTERVIEW_TRIGGER}}) -> `2.` Enriquecer/Crear docs vivos (`UF-*`/`UC-*` + Matriz FSM + tokens/tecnicos) -> `3.` Registrar `REQ-DESK-*` en `pending.md` (`--with-change-spec`, salvo `packaging-infra`) -> `4.` Pruebas *Spec-First* (en rojo) -> `5.` `dspec sync && dspec check` -> `6.` Gatekeeper `/plan` (aprobacion). |
| **`PATCH`** (Fix local sin cambiar contratos `UF-*`/`UC-*`, esquemas de BD ni fachadas `MOD-*`; o parche Dependabot compatible) | **Fast-Track** | No crea `UC-*`/`UF-*` nuevos (`N/A (PATCH / Fast-Track)`), pero vincula y enriquece existentes (`--uc`/`--uf`) si el fix descubre un caso borde o excepcion `[EX-XX]`. `1.` Bloque compacto en `pending.md` (`REQ-DESK-SEC-*` si es seguridad; `--with-change-spec` opcional) + `dspec sync` -> `2.` `/diagnose` (o `gh` + auditor local) + test de regresion en rojo -> `3.` Confirmacion breve. |

## Protocolo Operativo Estandar
1. **Contexto Selectivo O(1):** Consulta unicamente `docs/functional/index.md`, `docs/design/index.md` y `docs/technical/index.md` para cargar solo los artefactos implicados. Si existe `graphify-out/`, consulta acoplamientos antes de leer archivos completos.
2. **Aclaracion Preventiva ({{HARNESS_INTERVIEW_TRIGGER}}):** Aplica la regla *"Codigo, Modulos y Esquemas primero, humano despues"*. Despeja ambiguedades antes de especificar ({{HARNESS_QUESTION_STRATEGY}}).
3. **Blueprints Obligatorios (`.spec/templates/`) y Regla "Enriquecer antes de crear":**
   - **Enriquecer antes de crear:** Consulta `docs/functional/index.md` antes de crear nuevos `UC-*`/`UF-*`. Si el requerimiento extiende reglas `[BR-XX]`, estados FSM, contratos OCL o excepciones `[EX-XX]`, actualiza el documento vivo existente (manteniendo `## Historial de Revisiones` <= 3 filas) en lugar de duplicarlo.
   - Frontera Funcional: `functional-boundary-guidelines.md` (escenarios `full-module`, `domain-only` `uc-only`, `ui-only` `uf-only`).
   - Casos de Uso y OCL: `_template_use_case.md` y `ocl-guidelines.md` (sin referencias UI).
   - Flujos UX y FSM: `_template_user_flow.md` y `ui-contracts-guidelines.md` (sin SQL ni reglas de negocio).
   - Detalle de Cambio: `_template_change_spec.md` via `dspec req:new ... --with-change-spec` (`docs/backlog/changes/<REQ-ID>.md`, obligatorio en `MAJOR`/`MINOR` salvo `packaging-infra`).
   - Tokens y Diseno Nativo: `design-guidelines.md` y `_template_design_tokens.md` (`light`, `dark`, `system`, `high-contrast`, densidad desktop).
   - Pilares Tecnicos: `_template_modular_architecture.md`, `_template_windowing_os.md`, `_template_local_persistence.md`, `_template_tech_stack.md`, `_template_packaging_release.md`.
   - **Cierre de Planificacion Inicial (Greenfield):** La planificacion funcional inicial solo concluye tras registrar todos los `REQ-DESK-*` en `docs/backlog/pending.md` (modo `single-file` por defecto) o en `docs/backlog/items/REQ-DESK-*.md` (usando `--per-file` / `--multi-file` o `backlog.mode: multi-file` en `.spec/config.yaml`) con su version de iteracion (`--version v0.2.0`, `v0.3.0`, ...) y `--with-change-spec`, crear pruebas *Spec-First* en rojo y confirmar mediante `dspec sync && dspec check` (o `dspec check --strict-backlog`) la ausencia de `UF-*`/`UC-*` huerfanos antes del Gatekeeper `/plan`. El bloque `<!-- SYNC:ITEMS:START/END -->` en `pending.md` agrupa los requerimientos por `## Milestone vX.Y.Z` y calcula el impacto maximo (`MAJOR` > `MINOR` > `PATCH`) que determina el proximo bump SemVer.
4. **Historial Rolling Window y Solo Lectura de Auditoria:** Manten maximo **3 filas** en `## Historial de Revisiones (Ultimos Cambios)`. Trata `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-*]`) como solo lectura salvo promocion explicita.
5. **Expansion Progresiva Brownfield y Seguridad Local:** Si el cambio toca un modulo en `Modulos Legados Detectados` dentro de `docs/functional/index.md`, documenta primero su comportamiento *As-Is*. Exige OS Keyring para credenciales, canonizacion contra Path Traversal y deserializacion segura. Ante alertas de dependencias, verifica `gh auth status`, consulta `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"` y `gh pr list --author "app/dependabot"`, y ejecuta el auditor local (`dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `gradle`, `npm audit`, `govulncheck`, `flutter pub outdated` / `dart pub outdated`), escalando upgrades `MAJOR` con impacto en codigo a `/plan`.

## Tramo Comun de Ejecucion y Cierre (Pasos 7 a 12)
7. **Implementacion acotada a `Fronteras y Artefactos`:** Modifica solo archivos `[NEW]`/`[MODIFY]`/`[DELETE]` declarados en el `REQ-DESK-*`. Si el hook `PreToolUse` bloquea, registra o actualiza el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadas el hook.
8. **Ejecutar pruebas en bucle hasta 100% en verde:** Corre arquitectura modular, dominio/BD y ViewModel/UI headless. Si fallan, vuelve al paso 7.
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:** Realiza `/code-review` del diff. Completa el **Checklist `Pre-Resolve`**: enriquece documentos vivos funcionales (`UF-*`, `UC-*`), de diseno (`tokens-and-themes.md`) y tecnicos (`modular-architecture.md`, `windowing-and-os-contracts.md`, `local-persistence.md`, `tech-stack.md`, `packaging-and-release.md`) impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara `Sin impacto`. Marca criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **`dspec sync && dspec check` (y `--security` si aplica) + Graphify condicional:** Ejecuta `dspec sync && dspec check` (y `--security` si aplica). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. **`dspec resolve <REQ-DESK-ID>`:** Ejecuta `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito).
12. **Confirmar cierre:** Confirma `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).
