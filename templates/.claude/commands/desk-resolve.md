---
description: "Implementa un requerimiento REQ-DESK-* aprobado de docs/backlog/pending.md respetando fronteras modulares, tokens nativos, FSM y verificacion."
---

# /desk-resolve — Ejecucion de Requerimiento Desktop Aprobado

Objetivo: Implementar y cerrar de forma autonoma el requerimiento `$ARGUMENTS` previamente aprobado en `docs/backlog/pending.md` (pasos 7 a 12). El usuario nunca necesita ejecutar `dspec sync`, `dspec check` ni `dspec resolve` manualmente.

## Guardias Previas a Codificar

1. Verifica que el `REQ-DESK-*` exista en `docs/backlog/pending.md`, este aprobado por el usuario y enumere explicitamente **Fronteras y Artefactos** (`[NEW]`, `[MODIFY]`, `[DELETE]`). Si no existe o faltan contratos (`UF-*`/`UC-*` para `MAJOR`/`MINOR`), detente y ejecuta `/desk-plan`.
2. **PROHIBIDO** modificar archivos fuera de las fronteras declaradas en el requerimiento o alterar `docs/backlog/audit-proposals.md`.

## Flujo Autonomo de Ejecucion y Cierre (Pasos 7 a 12)

7. **Implementacion acotada a `Fronteras y Artefactos`:**
   - Respeta fronteras entre modulos `MOD-*` (comunicacion unicamente via fachada publica o Event Bus interno; cero SQL en vistas).
   - Consume unicamente semantic design tokens de `docs/design/tokens-and-themes.md` (`light`, `dark`, `system`, `high-contrast` y densidad desktop).
   - Implementa la maquina de estados (FSM), trabajo asincrono sin bloquear UI (`NoMainThreadBlock`), `GuardUnsavedChangesOnClose`, restauracion de foco y seguridad local (OS Keyring, Path Traversal, deserializacion segura).
   - Si el hook `PreToolUse` bloquea, registra o actualiza el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadas el hook.
8. **Ejecutar pruebas en bucle hasta 100% en verde:**
   - Ejecuta tests de arquitectura modular + dominio/persistencia local + ViewModel/UI headless hasta obtener 100% de exito. Si fallan, vuelve al paso 7.
   - Si se modificaron dependencias o alertas de Dependabot (`REQ-DESK-SEC-*`), valida el auditor local del ecosistema limpio.
9. **`/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:**
   - Realiza auditoria del diff (`/code-review`) verificando ausencia de fugas entre modulos y cumplimiento de presupuestos desktop.
   - Completa el **Checklist `Pre-Resolve`**: enriquece documentos vivos funcionales (`UF-*`, `UC-*`), de diseno (`tokens-and-themes.md`) y tecnicos (`Referencias Tecnicas`) impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara `Sin impacto`.
   - Marca `[x]` los criterios de aceptacion en `docs/backlog/pending.md` (y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica).
10. **`dspec sync && dspec check` (y `--security` si aplica) + Graphify condicional:**
    - Ejecuta `dspec sync && dspec check` (y `--security` si aplica).
    - Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
11. **`dspec resolve <REQ-DESK-ID>`:**
    - Ejecuta `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito).
12. **Confirmar cierre:**
    - Confirma `pending.md` limpio + archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).
