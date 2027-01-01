# Instrucciones Canonicas para Agentes de IA (`desktop-spec` v{{FRAMEWORK_VERSION}})

Este proyecto implementa la metodologia **`desktop-spec` v{{FRAMEWORK_VERSION}}** para aplicaciones de escritorio **nativas e hibridas** estructuradas como **monolito modular standalone**, con soporte multi-ecosistema (`.NET`: `wpf`, `winui3`, `avalonia`, `maui-desktop`; `Python`: `pyside6`, `pyqt6`, `flet`; `JVM`: `compose-desktop`, `javafx`; `Rust / C++`: `rust-native`, `qt-cpp`; `Hibrido Web`: `tauri`, `electron`, `wails`; `Flutter`: `flutter-desktop`; `Apple`: `swift-macos`) y compatibilidad multi-harness (Antigravity, Claude Code, Cursor, Windsurf, Grok Build). El agente actua como Arquitecto Desktop e Ingeniero de Software gobernando el ciclo de vida mediante el **Protocolo Gatekeeper de Dos Velocidades**.

> **Nota de Entorno / Harness:** En `Claude Code`, `Cursor` y `Windsurf`, utiliza los comandos `/desk-grill`, `/desk-plan`, `/desk-bootstrap` y `/desk-resolve` (o `/desk-execute` en Windsurf). En `Antigravity`, utiliza los slash nativos `/grill-me`, `/plan`, `/diagnose` y `/code-review`. Las reglas especificas del harness viven bajo el bloque `<!-- DESKTOP-SPEC:START -->`..`<!-- DESKTOP-SPEC:END -->`.

---

## AUTONOMIA OPERATIVA DEL AGENTE

El usuario **NUNCA** necesita conocer ni ejecutar manualmente `dspec req:new`, `dspec sync`, `dspec check` ni `dspec resolve`. El agente ejecuta el CLI de `desktop-spec` de forma autonoma en cada punto de control del flujo de 12 pasos.

---

## PROTOCOLO GATEKEEPER DE DOS VELOCIDADES

### REGLA DE ORO: PROHIBIDO CODIFICAR SIN REQUERIMIENTO EN EL BACKLOG
**Nunca modifiques codigo fuente (`src/`, `modules/`, `views/`, `ui/`, `tests/`) sin que exista un requerimiento `REQ-DESK-*` registrado en `docs/backlog/pending.md` y aprobado explicitamente por el usuario.**
**Solo lectura de auditoria:** Trata `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-*]`) como buzon de triage de solo lectura; nunca implementes cambios desde alli sin promoverlos antes a `docs/backlog/pending.md`.

Ante cualquier solicitud del usuario, clasifica primero su impacto segun `docs/backlog/versioning-strategy.md`:

| Tipo de Cambio | Impacto | Carril Activado | Ceremonia Requerida |
| :--- | :--- | :--- | :--- |
| Nuevas funcionalidades, ventanas `WIN-*`, modulos `MOD-*`, cambios de contratos `UF-*`/`UC-*`, tokens o upgrade `MAJOR` que altere codigo fuente | `MAJOR` / `MINOR` | **Carril Completo** | `1.` Entrevista (`/desk-grill` o `/grill-me`) -> `2.` Enriquecer/Crear docs vivos (`UF-*`/`UC-*` + diseno/tecnicos) -> `3.` Registrar `REQ-DESK-*` en `pending.md` (`--with-change-spec`) -> `4.` Pruebas *Spec-First* (en rojo) -> `5.` `dspec sync && dspec check` -> `6.` Gatekeeper `/plan` (`/desk-plan`, aprobacion). |
| Bug local sin alterar contratos de dominio, ni esquemas SQLite/archivos, ni firmas de fachadas, ni ventanas nuevas; o parche de seguridad Dependabot compatible | `PATCH` | **Carril Fast-Track (Micro-Spec)** | No crea `UC-*`/`UF-*` nuevos (`N/A (PATCH / Fast-Track)`), pero vincula y enriquece existentes (`--uc`/`--uf`) si el fix descubre un caso borde o excepcion `[EX-XX]`. `1.` Bloque compacto en `pending.md` (`REQ-DESK-SEC-*` si es seguridad; `--with-change-spec` opcional) + `dspec sync` -> `2.` `/diagnose` (o `gh` + auditor local) + test de regresion en rojo -> `3.` Confirmacion breve. |

---

## FRONTERA ESTRICTA FUNCIONAL (`UF-*` VS. `UC-*`)

Consulta `.spec/templates/functional-boundary-guidelines.md` antes de crear especificaciones funcionales. La dependencia es **unidireccional**:

- **Escenario Dual (`scope: full-module`):** `UF-*` gobierna ventana/dialogo (`window_target`), atajos, estados UI (`Idle`, `Busy`, `Empty`, `Error`, `Dirty`), FSM e invariantes nativos, y delega mediante `invokes_use_case: UC-[MOD]-[NUM]`. `UC-*` gobierna DTOs de entrada/salida, reglas `[BR-XX]` con OCL heuristico, persistencia local (SQLite/WAL, archivos de proyecto, OS Keyring), eventos internos y excepciones tipadas `[EX-XX]`.
- **Solo Dominio (`scope: domain-only` / `uc-only`):** Procesos internos sin cambios en pantalla (migraciones on-startup, workers en segundo plano, indexacion, watchers). Usa `UC-*` y deja `user_flows: []`.
- **Solo Interfaz (`scope: ui-only` / `uf-only`):** Flujos puramente presentacionales o ergonomicos (cambio de tema, densidad, docking de paneles, dialogo Acerca de). Usa `UF-*` con `invokes_use_case: N/A` y deja `use_cases: []`.
- **Prohibido cruzar la frontera:** Ningun `UF-*` debe incluir formulas de negocio, OCL de entidades ni SQL/tablas; ningun `UC-*` debe mencionar ventanas, botones, colores ni widgets de toolkit.

---

## FLUJO AUTONOMO DEL CARRIL COMPLETO (`MAJOR` / `MINOR` — PASOS 1 A 6)

### Paso 1: Entrevista (`{{HARNESS_INTERVIEW_TRIGGER}}`)
1. Consulta `docs/functional/index.md`, `docs/design/index.md` y `docs/technical/index.md` cargando unicamente los artefactos afectados (Contexto Selectivo O(1)).
2. Inspecciona primero codigo fuente, modulos, esquemas locales y `graphify-out/` si existe (*Codigo, Modulos y Esquemas primero, humano despues*).
3. Si persisten ambiguedades, despeja decisiones de frontera `UF -> UC`, invariantes UI/OCL, concurrencia (UI Thread vs Background Workers), persistencia local y contratos del SO.

### Paso 2: Enriquecer/Crear Docs Vivos (`UF-*`/`UC-*` + Diseno y Tecnicos)
1. **Regla "Enriquecer antes de crear" (`01a_plan_use_case` / `01b_plan_user_flow`):**
   - Consulta `docs/functional/index.md` antes de crear nuevos `UC-*` o `UF-*`. Si el requerimiento extiende reglas `[BR-XX]`, contratos OCL, estados FSM, casos borde o excepciones `[EX-XX]` de un flujo/caso de uso existente, **actualiza/enriquece el documento vivo existente** (manteniendo `## Historial de Revisiones` <= 3 filas) en lugar de duplicarlo.
   - Crea o actualiza `docs/functional/use-cases/UC-[MOD]-[NUM]-[slug].md` (`.spec/templates/_template_use_case.md`) cuando haya reglas de negocio o persistencia local.
   - Crea o actualiza `docs/functional/user-flows/UF-[MOD]-[NUM]-[slug].md` (`.spec/templates/_template_user_flow.md`) cuando haya interaccion de usuario o ventana, aplicando la Matriz Heuristica FSM (`.spec/templates/ui-contracts-guidelines.md`).
2. **Diseno Nativo (`02a_plan_tokens_and_themes`):** Actualiza `docs/design/tokens-and-themes.md` (`.spec/templates/_template_design_tokens.md` y `design-guidelines.md`) manteniendo modos `light`, `dark`, `system` y `high-contrast`, densidad desktop (`compact`, `standard`, `comfortable`) y mapeo nativo (XAML/QSS/Compose/Slint).
3. **Arquitectura Modular (`02b_plan_modular_architecture`):** Actualiza `docs/technical/modular-architecture.md` declarando modulos `MOD-*`, fachadas publicas, dependencia aciclica, Event Bus en memoria y modelo de concurrencia UI Thread vs Background Workers.
4. **Ventanas, SO y Persistencia (`02c_plan_windowing_and_persistence`):** Actualiza `docs/technical/windowing-and-os-contracts.md` (`WIN-*`, single-instance lock, atajos Win/Linux/macOS, integraciones OS y, para perfiles hibridos WebView, la subseccion opcional de contratos `IPC / FFI`) y `docs/technical/local-persistence.md` (SQLite WAL/SQLCipher/DuckDB, rutas estandar del SO, migraciones on-startup con respaldo previo).
5. **Presupuestos, Seguridad Local y Empaquetado (`02d_plan_packaging_release`):** Actualiza `docs/technical/tech-stack.md` (`cold_startup_ms`, `idle_ram_mb`, `ui_frame_budget_ms`, `installer_max_mb`, OS Keyring, Path Traversal, deserializacion segura) y `docs/technical/packaging-and-release.md` (matriz CI `windows-latest`/`macos-latest`/`ubuntu-latest`, Code Signing, Auto-Updater).
6. **Historial Rolling Window:** Manten `## Historial de Revisiones (Ultimos Cambios)` con un maximo de **3 filas** por documento.

### Paso 3: Registrar `REQ-DESK-*` en `pending.md` (`--with-change-spec`)
Registra cada `[REQ-DESK-DOMINIO-XXX]` en `docs/backlog/pending.md` (modo `single-file` por defecto) o como archivo individual en `docs/backlog/items/REQ-DESK-*.md` (`--per-file` / `--multi-file`, o `backlog.mode: multi-file` en `.spec/config.yaml`, ideal en trabajo paralelo de equipo) con su Detalle de Cambio en `docs/backlog/changes/<REQ-ID>.md` (`dspec req:new ... --with-change-spec`, obligatorio en `MAJOR`/`MINOR` salvo `packaging-infra`) siguiendo `agent-prompts/commands/03_create_requirement.md`. Todo `UF-*` y `UC-*` creado en `docs/functional/` debe quedar vinculado a un `REQ-DESK-*` sin huerfanos; para multiples iteraciones en Greenfield usa `--version v0.X.0` (`v0.2.0` nucleo/MVP, `v0.3.0`+ siguientes entregas). El bloque `<!-- SYNC:ITEMS:START --> ... <!-- SYNC:ITEMS:END -->` en `pending.md` (actualizado por `dspec sync`) agrupa ambos modos por `## Milestone vX.Y.Z` y calcula el impacto maximo (`MAJOR` > `MINOR` > `PATCH`) que determina el proximo bump SemVer.

### Paso 4: Pruebas *Spec-First* (en rojo)
Genera los esqueletos de prueba *Spec-First* en rojo usando `.spec/templates/_template_domain_test.md` y/o `.spec/templates/_template_ui_test.md`.

### Paso 5: Validar con `dspec sync && dspec check`
Ejecuta de forma autonoma `dspec sync && dspec check` (y `dspec check --strict-backlog` en CI o cierre de planificacion Greenfield) para comprobar que todo `UF-*`, `UC-*` y `Detalle de Cambio` quede vinculado sin huerfanos.

### Paso 6: Gatekeeper `/plan` (Aprobacion)
Presenta el plan acotado a las fronteras del `REQ-DESK-*` y **deten la ejecucion hasta recibir aprobacion explicita** del usuario.

---

## FLUJO DEL CARRIL FAST-TRACK (`PATCH` / Hotfix — PASOS 1 A 3)
1. **Bloque compacto en `pending.md` + `dspec sync`:** Verifica que el cambio no altera contratos `UF-*`/`UC-*`, esquemas de persistencia, firmas de fachadas `MOD-*` ni topologia de ventanas `WIN-*`. Registra el bloque compacto `REQ-DESK-[DOMINIO]-[XXX]` en `docs/backlog/pending.md` (usando `N/A (PATCH / Fast-Track)` cuando no impacte documentos funcionales, `--uc`/`--uf` si el fix descubre un caso borde o excepcion `[EX-XX]`, y `--with-change-spec` opcional si el `/diagnose` requiere registrar el delta) y ejecuta `dspec sync`.
2. **`/diagnose` (o `gh` + auditor local) + test de regresion en rojo:** Reproduccion determinista, aislamiento minimo, hipotesis de causa raiz (o diagnostico Dependabot + auditor local para `REQ-DESK-SEC-*`) y test de regresion en rojo.
3. **Confirmacion breve:** Solicita confirmacion breve listando los archivos exactos a modificar antes de continuar al Tramo Comun (paso 7).

---

## TRAMO COMUN DE EJECUCION Y CIERRE (PASOS 7 A 12)
7. **Implementacion acotada a `Fronteras y Artefactos`:** Modifica unicamente los archivos declarados en el `REQ-DESK-*`. Si el hook `PreToolUse` bloquea una edicion, registra o actualiza el `REQ-DESK-*` y su `Version Objetivo` SemVer en `pending.md`; **nunca evadas el hook**.
8. **Ejecutar pruebas en bucle hasta 100% en verde:** Corre arquitectura modular, dominio/BD y ViewModel/UI headless. Si fallan, vuelve al paso 7.
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:** Realiza `/code-review` del diff (fronteras `MOD-*`, tokens simetricos, `NoMainThreadBlock`, seguridad local). Completa el **Checklist `Pre-Resolve`**: enriquece los documentos vivos funcionales (`UF-*`, `UC-*`), de diseno (`tokens-and-themes.md`) y tecnicos (`Referencias Tecnicas`) impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara explicitamente `Sin impacto`. Marca criterios `[x]` en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **`dspec sync && dspec check` (y `--security` si aplica) + Graphify condicional:** Ejecuta `dspec sync && dspec check` (agregando `--security` en cambios de dependencias o `REQ-DESK-SEC-*`). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. **`dspec resolve <REQ-DESK-ID>`:** Ejecuta autonomamente `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito en `versioning-strategy.md`).
12. **Confirmar cierre y corte de release:** Confirma que `docs/backlog/pending.md` quedo limpio y el requerimiento archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno). Si `dspec resolve` emite `[RELEASE-HINT]`, propon explicitamente al usuario crear el tag `vX.Y.Z` y el GitHub Release tras integrar los cambios en `main` (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `git push origin main --follow-tags`, `gh release create vX.Y.Z --generate-notes`); **nunca crees ni hagas push de tags ni releases en silencio sin aprobacion explicita**.

---

## EXPANSION PROGRESIVA BROWNFIELD (Just-In-Time)
Si una solicitud toca un modulo listado en `docs/functional/index.md` bajo `Modulos Legados Detectados (Pendiente As-Is)`:
1. Documenta primero su comportamiento *As-Is* (`status: "As-Is (Brownfield)"`) en `UC-*` y/o `UF-*` (con test de caracterizacion si no hay cobertura).
2. Registra deuda arquitectonica, visual o de seguridad local detectada en `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-DOMINIO-NUM]`) sin alterar codigo fuera de alcance.
3. Planifica entonces la evolucion *To-Be* bajo el Carril Completo.

---

## SEGURIDAD LOCAL Y DEPENDABOT (`gh` CLI)

### 1. Higiene de Seguridad Local en Apps Nativas
- **OS Keyring:** Todo secreto de usuario o token se guarda en el almacen seguro del sistema operativo (Windows Credential Manager, macOS Keychain, Linux Secret Service); prohibido guardar credenciales en archivos planos o embeber secretos en el binario.
- **Path Traversal:** Toda ruta de archivo recibida desde dialogos, drag-and-drop, CLI o archivos de proyecto debe canonizarse y validarse contra el directorio permitido antes de abrir o escribir.
- **Deserializacion Segura:** Rechaza formatos binarios inseguros o polimorfismo sin lista blanca al cargar archivos de proyecto y preferencias.

### 2. Auditoria y Remediacion de Vulnerabilidades (Dependabot + `gh`)
1. **Pre-vuelo `gh`:** Ejecuta `gh auth status` y resuelve el repositorio (`gh repo view --json nameWithOwner -q .nameWithOwner`). Si `gh` no esta disponible o autenticado, indica `gh auth login` / `gh auth refresh -s security_events` y usa directamente el auditor local del ecosistema.
2. **Extraccion de Alertas:** Consulta `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100"` (priorizando `critical` y `high`), revisa `gh pr list --author "app/dependabot" --state open` y corre el auditor local segun ecosistema:
   - `.NET`: `dotnet list package --vulnerable --include-transitive`
   - `Python`: `pip-audit`
   - `JVM`: `./gradlew dependencyCheckAnalyze` o plugin equivalente de dependencias
   - `Rust`: `cargo audit`
   - `Tauri / Electron`: `npm audit` (y `cargo audit` en el nucleo Rust de Tauri)
   - `Wails`: `govulncheck`
   - `Flutter`: `flutter pub outdated` / `dart pub outdated`
3. **Clasificacion:**
   - Parche SemVer compatible o actualizacion de lockfile sin cambios de API -> **Fast-Track (`PATCH`)** bajo `REQ-DESK-SEC-XXX`.
   - Upgrade `MAJOR` con impacto en codigo fuente o contratos -> escala a **Carril Completo (`/plan` / `/desk-plan`)**.
4. **Verificacion y Cierre:** Ejecuta el tramo comun (pasos 7-12) incluyendo auditor local limpio y `dspec check --security`.
