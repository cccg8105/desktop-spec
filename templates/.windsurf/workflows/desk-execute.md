---
description: "Implementa un REQ-DESK-* aprobado en docs/backlog/pending.md respetando fronteras modulares, tokens nativos, FSM y tests de arquitectura/dominio/UI."
---

# /desk-execute — Implementacion de Requerimiento Desktop Aprobado (Windsurf)

El usuario nunca necesita ejecutar `dspec sync`, `dspec check` ni `dspec resolve` manualmente; el agente ejecuta el tramo comun (pasos 7 a 12) de forma autonoma.

## Validacion de Gatekeeper

- Verifica que el `REQ-DESK-*` exista en `docs/backlog/pending.md`, este aprobado y declare **Fronteras y Artefactos** (`[NEW]`, `[MODIFY]`, `[DELETE]`). Si falta especificacion o aprobacion, detente y ejecuta `/desk-plan`.
- Prohibido modificar archivos fuera de fronteras o editar `docs/backlog/audit-proposals.md`.

## Flujo Autonomo de Ejecucion y Cierre (Pasos 7 a 12)

7. **Implementacion acotada a `Fronteras y Artefactos`:**
   - Respeta aislamiento entre modulos `MOD-*` (solo fachadas publicas y Event Bus interno; prohibido SQL en vistas).
   - Usa exclusivamente semantic design tokens de `docs/design/tokens-and-themes.md` (`light`, `dark`, `system`, `high-contrast` y densidad desktop).
   - Implementa FSM e invariantes (`NoDoubleSubmit`, `PreserveDraftOnError`, `FocusRestoration`, `NoMainThreadBlock`, `GuardUnsavedChangesOnClose`) y seguridad local (OS Keyring, Path Traversal, deserializacion segura).
   - Si el hook `PreToolUse` bloquea, registra o actualiza el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadas el hook.
8. **Ejecutar pruebas en bucle hasta 100% en verde:**
   - Ejecuta suite completa (arquitectura + dominio/SQLite + ViewModel/UI headless). Si fallan, vuelve al paso 7.
   - Si el requerimiento cubre dependencias o Dependabot (`REQ-DESK-SEC-*`), valida auditor local limpio.
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:**
   - Ejecuta `/code-review` sobre el diff.
   - Completa el **Checklist `Pre-Resolve`**: enriquece documentos vivos funcionales (`UF-*`, `UC-*`), de diseno (`tokens-and-themes.md`) y tecnicos (`Referencias Tecnicas`) impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara `Sin impacto`.
   - Marca `[x]` los criterios en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **`dspec sync && dspec check` (y `--security` si aplica) + Graphify condicional:**
    - Ejecuta `dspec sync && dspec check` (y `--security` si aplica).
    - Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. **`dspec resolve <REQ-DESK-ID>`:**
    - Ejecuta `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito).
12. **Confirmar cierre:**
    - Confirma `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).
