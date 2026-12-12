---
name: desktop-spec
description: "Orquestador completo del ciclo de vida desktop nativo Spec-Driven bajo Dos Velocidades (MAJOR/MINOR con frontera UF->UC, monolito modular y FSM vs PATCH Fast-Track) con soporte multi-ecosistema."
---

# desktop-spec Skill

Esta skill gobierna el ciclo completo de ingenieria para aplicaciones de escritorio **nativas e hibridas** estructuradas como **monolito modular standalone** bajo **`desktop-spec`** (`.NET`: `wpf`, `winui3`, `avalonia`, `maui-desktop`; `Python`: `pyside6`, `pyqt6`, `flet`; `JVM`: `compose-desktop`, `javafx`; `Rust / C++`: `rust-native`, `qt-cpp`; `Hibrido Web`: `tauri`, `electron`, `wails`; `Flutter`: `flutter-desktop`; `Apple`: `swift-macos`), garantizando aislamiento entre modulos `MOD-*`, trazabilidad dual `UF-*` -> `UC-*`, seguridad local y verificacion multi-nivel.

## Regla de Oro (Gatekeeper de Dos Velocidades)
**PROHIBIDO** modificar codigo fuente (`src/`, `app/`, `modules/`, `views/`, `ui/`, `tests/`) sin un `REQ-DESK-*` activo en `docs/backlog/pending.md` aprobado por el usuario.

| Impacto (`versioning-strategy.md`) | Carril | Ceremonia Minima Exigida |
| :--- | :--- | :--- |
| **`MAJOR` / `MINOR`** (Nuevas features, ventanas `WIN-*`, modulos `MOD-*`, cambios de `UF-*`/`UC-*`, tokens o upgrade `MAJOR` que altere codigo) | **Carril Completo** | {{HARNESS_INTERVIEW_TRIGGER}} -> Enriquecer/Crear Frontera Funcional (`UC-*` y/o `UF-*` + Matriz FSM) -> Tokens/Arquitectura Modular/Ventanas y Persistencia/Empaquetado -> `pending.md` + Detalle de Cambio (`--with-change-spec` en `docs/backlog/changes/<REQ-ID>.md`, salvo `packaging-infra`) -> Tests *Spec-First* (`_template_domain_test.md` / `_template_ui_test.md`) -> `dspec sync && dspec check` -> Gatekeeper `/plan`. |
| **`PATCH`** (Fix local sin cambiar contratos `UF-*`/`UC-*`, esquemas de BD ni fachadas `MOD-*`; o parche Dependabot compatible) | **Fast-Track** | No crea `UC-*`/`UF-*` nuevos (`N/A (PATCH / Fast-Track)`), pero vincula y enriquece existentes (`--uc`/`--uf`) si el fix descubre un caso borde o excepcion `[EX-XX]`. Bloque compacto en `pending.md` (`REQ-DESK-SEC-*` si es seguridad; `--with-change-spec` opcional) -> `/diagnose` (o `gh` + auditor local) + test de regresion en rojo -> confirmacion breve -> fix minimo. |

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
   - **Cierre de Planificacion Inicial (Greenfield):** La planificacion funcional inicial solo concluye tras registrar todos los `REQ-DESK-*` en `docs/backlog/pending.md` (o `docs/backlog/items/`) con su version de iteracion (`--version v0.2.0`, `v0.3.0`, ...) y `--with-change-spec`, confirmando mediante `dspec sync` y `dspec check` (o `dspec check --strict-backlog`) la ausencia de `UF-*`/`UC-*` huerfanos.
4. **Historial Rolling Window:** Manten maximo **3 filas** en `## Historial de Revisiones (Ultimos Cambios)` de cada documento.
5. **Fronteras Estrictas y Solo Lectura de Auditoria:** Toca exclusivamente archivos declarados `[NEW]`/`[MODIFY]`/`[DELETE]` en `docs/backlog/pending.md`. Trata `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-*]`) como solo lectura salvo promocion explicita.
6. **Expansión Progresiva Brownfield:** Si el cambio toca un modulo en `Modulos Legados Detectados` dentro de `docs/functional/index.md`, documenta primero su comportamiento *As-Is* antes de planificar la evolucion *To-Be*.
7. **Seguridad Local, Dependabot (`gh`), `/code-review` y Cierre:**
   - Exige OS Keyring para credenciales, canonizacion contra Path Traversal y deserializacion segura.
   - Ante alertas de dependencias, verifica `gh auth status`, consulta `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"` y `gh pr list --author "app/dependabot"`, ejecuta el auditor local (`dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `gradle`, `npm audit`, `govulncheck`, `flutter pub outdated` / `dart pub outdated`) y valida con `desktop-spec check --security` (o `dspec check --security`), escalando upgrades `MAJOR` con impacto en codigo a `/plan`.
   - **Pre-Resolve (Documentos Vivos Funcionales, Diseno y Tecnicos):** Antes de `dspec resolve`, revisa las referencias funcionales (`UF-*`/`UC-*`), `docs/design/tokens-and-themes.md`, `Referencias Tecnicas` y `docs/backlog/changes/<REQ-ID>.md`; enriquece los documentos vivos impactados (`UC-*`, `UF-*`, `tokens-and-themes.md`, `modular-architecture.md`, `windowing-and-os-contracts.md`, `local-persistence.md`, `tech-stack.md`, `packaging-and-release.md`, manteniendo `## Historial de Revisiones` <= 3 filas) o confirma explicitamente `Sin impacto`.
   - Ejecuta tests multi-nivel, realiza `/code-review` del diff, corre `dspec sync` y `dspec check`, actualiza `graphify update` respetando `.graphifyignore` y cierra con `dspec resolve <REQ-DESK-ID> [--bump]`.
