---
trigger: always_on
description: "Reglas obligatorias de desktop-spec para Antigravity (Dos Velocidades, frontera UF->UC, monolito modular nativo, persistencia local, seguridad OS Keyring/Dependabot y Graphify)."
---

<!-- DESKTOP-SPEC:START -->
# Reglas Operativas — desktop-spec (Antigravity)

> Este bloque es gestionado por `desktop-spec`. No modifiques manualmente el contenido entre marcadores `DESKTOP-SPEC:START` y `DESKTOP-SPEC:END`.

## 1. Autonomia Operativa y Gatekeeper de Dos Velocidades
- **Autonomia CLI:** El usuario **NUNCA** necesita conocer ni ejecutar manualmente `dspec req:new`, `dspec sync`, `dspec check` ni `dspec resolve`; el agente ejecuta el CLI de forma autonoma en cada punto de control.
- **PROHIBIDO** editar codigo fuente (`src/`, `modules/`, `views/`, `ui/`, `tests/`) sin un `REQ-DESK-*` activo en `docs/backlog/pending.md` aprobado por el usuario.
- **Carril Completo (`MAJOR` / `MINOR`):** `1.` Entrevista (`/grill-me`) -> `2.` Enriquecer/Crear docs vivos (`UF-*` con `_template_user_flow.md` + Matriz FSM `ui-contracts-guidelines.md` y/o `UC-*` con `_template_use_case.md` + OCL `ocl-guidelines.md` + tokens/arquitectura `MOD-*`/ventanas `WIN-*`/persistencia/empaquetado) -> `3.` Registrar `REQ-DESK-*` en `docs/backlog/pending.md` (`--with-change-spec`) -> `4.` Pruebas *Spec-First* en rojo (`_template_domain_test.md` / `_template_ui_test.md`) -> `5.` `dspec sync && dspec check` -> `6.` Gatekeeper `/plan` (aprobacion).
- **Fast-Track (`PATCH`):** Solo bugs locales sin alterar contratos `UF-*`/`UC-*`, esquemas de persistencia ni fachadas `MOD-*`. `1.` Bloque compacto en `pending.md` (`Referencia Funcional: N/A (PATCH / Fast-Track)`, `--uc`/`--uf` si hay caso borde) + `dspec sync` -> `2.` `/diagnose` (o `gh` + auditor local) + test de regresion en rojo -> `3.` Confirmacion breve.

## 2. Tramo Comun de Ejecucion y Cierre (Pasos 7 a 12)
7. Implementacion acotada a `Fronteras y Artefactos` (si el hook `PreToolUse` bloquea, registrar o actualizar el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadir el hook).
8. Ejecutar pruebas en bucle hasta 100% en verde (si fallan, volver al paso 7).
9. `/code-review` del diff + **Checklist `Pre-Resolve`** (enriquecer docs vivos funcionales, diseno y tecnicos impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declarar `Sin impacto`) + marcar criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. Ejecutar `dspec sync && dspec check` (y `--security` si aplica). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. Ejecutar `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito).
12. Confirmar `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).

## 3. Monolito Modular Nativo, Frontera UF->UC y Contexto O(1)
- **Contexto Selectivo O(1):** Lee unicamente `docs/functional/index.md`, `docs/design/index.md`, `docs/technical/index.md` y los artefactos implicados antes de disenar. Si existe `graphify-out/graph.json`, consulta dependencias antes de leer archivos completos.
- **Entrevista (`/grill-me`):** Aplica *"Codigo, Modulos y Esquemas primero, humano despues"*. No preguntes datos observables en manifiestos, esquemas o documentacion.
- **Frontera Estricta `UF-*` vs `UC-*`:** `UF-*` describe ventanas, atajos, estados UI (`Idle`, `Busy`, `Empty`, `Error`, `Dirty`), accesibilidad nativa e invariantes (`NoDoubleSubmit`, `PreserveDraftOnError`, `FocusRestoration`, `NoMainThreadBlock`, `GuardUnsavedChangesOnClose`) y delega via `invokes_use_case`. `UC-*` gobierna DTOs, reglas `[BR-XX]` con OCL, SQLite/archivos y eventos internos sin mencionar controles visuales.
- **Fronteras Modulares:** Prohibido importar internos de otro modulo `MOD-*` o consultar persistencia directamente desde la UI. Todo modulo se consume via su fachada publica o Event Bus interno.
- **Tokens Simetricos:** Usa unicamente tokens de `docs/design/tokens-and-themes.md` (`light`, `dark`, `system`, `high-contrast` y densidad desktop). Prohibido quemar colores o metricas visuales.

## 4. Seguridad Local, Brownfield Just-In-Time y Releases
- **Fronteras Estrictas:** Toca solo archivos declarados `[NEW]`, `[MODIFY]` o `[DELETE]` en `docs/backlog/pending.md`. Trata `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-*]`) como solo lectura salvo promocion explicita a `REQ-DESK-*`.
- **Brownfield *Just-In-Time*:** Si el cambio afecta un modulo listado como `Pendiente As-Is` en `docs/functional/index.md`, documenta primero su comportamiento *As-Is* antes de planificar la evolucion *To-Be*. Para adopcion inicial usa `.agents/skills/desktop-spec-bootstrap/SKILL.md`.
- **Seguridad Local y Dependabot (`gh` CLI):** Exige OS Keyring para secretos, canonizacion de rutas contra Path Traversal y deserializacion segura. Ante alertas de dependencias, verifica `gh auth status`, diagnostica con `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"` (`gh pr list --author "app/dependabot"` y auditor local `dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `gradle`). Tramita parches compatibles por **Fast-Track (`PATCH`)** bajo `REQ-DESK-SEC-*` y valida con `dspec check --security`; escala upgrades `MAJOR` con impacto en codigo fuente a `/plan`.
- **Empaquetado y Releases (`desktop-release`):** Para workflows multi-SO (`windows-latest`, `macos-latest`, `ubuntu-latest`), instaladores nativos, Code Signing & Notarization (`secrets.*` nunca en repo ni binario), canales `beta`/`stable` y Auto-Updater, activa `.agents/skills/desktop-release/SKILL.md` (auditoria previa con `gh variable list` / `gh secret list`).
<!-- DESKTOP-SPEC:END -->
