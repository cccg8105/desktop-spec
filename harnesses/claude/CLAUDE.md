<!-- DESKTOP-SPEC:START -->
# desktop-spec — Reglas Operativas para Claude Code

> Bloque gestionado por `desktop-spec`. No edites manualmente dentro de `DESKTOP-SPEC:START` / `DESKTOP-SPEC:END`.

## 1. Slash Commands Integrados y Autonomia CLI
- **Autonomia Operativa:** El usuario **NUNCA** necesita conocer ni ejecutar manualmente `dspec req:new`, `dspec sync`, `dspec check` ni `dspec resolve`; el agente ejecuta el CLI de forma autonoma en cada punto de control.
- **`/plan`**: Gatekeeper obligatorio antes de implementar cambios `MAJOR` o `MINOR`.
- **`/diff`**: Audita que los archivos modificados coincidan exactamente con las fronteras del `REQ-DESK-*`.
- **`/compact`**: Compacta contexto preservando el `REQ-DESK-*` activo y enlaces a `docs/`.
- **Comandos en `.claude/commands/`:**
  - `/desk-plan`: Flujo guiado de dos velocidades (`MAJOR`/`MINOR` completo vs `PATCH` Fast-Track).
  - `/desk-grill`: Entrevista arquitectonica interactiva (`AskUserQuestion`) sobre frontera `UF->UC`, modulos `MOD-*`, FSM, persistencia local y contratos OS.
  - `/desk-bootstrap`: Adopcion *Brownfield* en 4 fases con checklist persistente en `.spec/bootstrap-report.md`.
  - `/desk-resolve`: Ejecucion, verificacion, cierre y archivado seguro con `dspec resolve <REQ-DESK-ID> [--bump]`.

## 2. Protocolo Gatekeeper de Dos Velocidades
1. **PROHIBIDO codificar sin backlog:** Ningun archivo de codigo fuente puede modificarse sin un requerimiento `REQ-DESK-*` activo en `docs/backlog/pending.md` aprobado por el usuario.
2. **Carril Completo (`MAJOR` / `MINOR`):**
   - `1.` Entrevista (`/desk-grill`). Si el cambio toca un modulo listado como `Pendiente As-Is` en `docs/functional/index.md`, documenta primero su comportamiento *As-Is*.
   - `2.` Enriquecer/Crear docs vivos: `UC-*` (`_template_use_case.md` + OCL) y/o `UF-*` (`_template_user_flow.md` + Matriz FSM `ui-contracts-guidelines.md`) bajo `.spec/templates/functional-boundary-guidelines.md` (`UF -> invokes_use_case -> UC`), mas `docs/design/` (`tokens-and-themes.md` con modos `light`/`dark`/`system`/`high-contrast` y densidad) y `docs/technical/` (`modular-architecture.md`, `windowing-and-os-contracts.md`, `local-persistence.md`, `tech-stack.md`, `packaging-and-release.md`), respetando `<= 3` filas en `## Historial de Revisiones`.
   - `3.` Registrar `REQ-DESK-*` en `docs/backlog/pending.md` (`--with-change-spec`).
   - `4.` Crear pruebas *Spec-First* en rojo (`_template_domain_test.md` / `_template_ui_test.md`).
   - `5.` Ejecutar `dspec sync && dspec check`.
   - `6.` Gatekeeper `/plan` (`/desk-plan`, aprobacion explicita antes de codificar).
3. **Carril Fast-Track (`PATCH` / Hotfix sin cambio de contratos ni esquemas):**
   - `1.` Bloque compacto en `docs/backlog/pending.md` (`Referencia Funcional: N/A (PATCH / Fast-Track)`, `--uc`/`--uf` si hay caso borde) + `dspec sync`.
   - `2.` `/diagnose` (o `gh` + auditor local) + test de regresion en rojo.
   - `3.` Confirmacion breve.

## 3. Tramo Comun de Ejecucion y Cierre (Pasos 7 a 12)
7. Implementacion acotada a `Fronteras y Artefactos` (si el hook `PreToolUse` bloquea, registrar o actualizar el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadir el hook).
8. Ejecutar pruebas en bucle hasta 100% en verde (arquitectura + dominio/BD + UI headless; si fallan, volver al paso 7).
9. `/code-review` del diff + **Checklist `Pre-Resolve`** (enriquecer docs vivos funcionales, diseno y tecnicos impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declarar `Sin impacto`) + marcar criterios `[x]` en `pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. Ejecutar `dspec sync && dspec check` (y `--security` si aplica). Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. Ejecutar `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito).
12. Confirmar `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).

## 4. Modularidad, Seguridad Local, Dependabot y Releases
- **Monolito Modular y Solo Lectura:** Prohibido violar fronteras entre modulos `MOD-*` o acceder a persistencia desde vistas UI. Trata `docs/backlog/audit-proposals.md` (`[AUDIT-DESK-*]`) como solo lectura salvo promocion explicita a `pending.md`.
- **Seguridad Local:** Credenciales solo en OS Keyring (nunca en binario ni archivos planos), canonizacion de rutas contra Path Traversal y deserializacion segura.
- **Dependabot (`gh` CLI):** Ante vulnerabilidades en paquetes, verifica `gh auth status`, inspecciona `gh api "repos/{owner}/{repo}/dependabot/alerts?state=open"`, `gh pr list --author "app/dependabot"` y el auditor local (`dotnet list package --vulnerable`, `pip-audit`, `cargo audit`, `gradle`). Tramita parches compatibles por **Fast-Track (`PATCH`)** bajo `REQ-DESK-SEC-*` y valida con `dspec check --security`; escala upgrades `MAJOR` con impacto en codigo fuente a `/desk-plan`.
- **Empaquetado y Releases (`desktop-release`):** Para matriz CI multi-SO (`windows-latest`, `macos-latest`, `ubuntu-latest`), Code Signing & Notarization (`secrets.*` nunca en repo/binario), canales `beta`/`stable` y Auto-Updater, activa `.claude/skills/desktop-release/SKILL.md` (con `gh variable list` / `gh secret list`).
<!-- DESKTOP-SPEC:END -->
