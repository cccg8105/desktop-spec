# Comando: 04_execute_requirement

> **Proposito:** Ejecutar de forma autonoma el tramo comun (pasos 7-12) de un `REQ-DESK-*` aprobado dentro de sus fronteras autorizadas aplicando modularidad estricta, tokens nativos, contratos FSM y verificacion multi-nivel. El usuario nunca necesita ejecutar `dspec sync`, `dspec check` ni `dspec resolve` manualmente.

## Instrucciones para el Agente (Pasos 7 a 12):
1. Lee unicamente el bloque `REQ-DESK-*` activo en `docs/backlog/pending.md` (o `docs/backlog/items/`), su `Detalle de Cambio` (`docs/backlog/changes/<REQ-ID>.md`) si existe y sus documentos vivos referenciados (`UF-*`, `UC-*`, `docs/design/`, `docs/technical/`).
2. **Paso 7 — Implementacion acotada a `Fronteras y Artefactos`:**
   - Implementa en orden de dependencia interna: contratos/fachadas del modulo y reglas de dominio (`UC-*`) -> persistencia local y migraciones -> ViewModel/Presenter/FSM -> Vista/Ventana (`UF-*`).
   - Modifica **unicamente** los archivos listados en `Fronteras y Artefactos`. Si el hook `PreToolUse` bloquea una edicion, registra o actualiza el `REQ-DESK-*` y su version SemVer en `pending.md`; nunca evadas el hook.
   - Consume unicamente recursos/tokens definidos en `docs/design/tokens-and-themes.md` (soporte `light`, `dark`, `system`, `high-contrast` y densidad desktop), implementando invariantes UI (`NoDoubleSubmit`, `PreserveDraftOnError`, `FocusRestoration`, `NoMainThreadBlock`, `GuardUnsavedChangesOnClose`) y seguridad local (OS Keyring, Path Traversal, deserializacion segura).
3. **Paso 8 — Ejecutar pruebas en bucle hasta 100% en verde:**
   - Ejecuta la suite de arquitectura modular + tests unitarios de dominio/BD + tests de ViewModel/UI headless hasta obtener 100% de exito sin omisiones. Si alguna prueba falla, corrige dentro de fronteras (volver al paso 7).
   - Si el requerimiento remedia vulnerabilidades o actualiza dependencias (`REQ-DESK-SEC-*`), valida tambien el auditor local del ecosistema limpio.
4. **Paso 9 — `/code-review` + Checklist `Pre-Resolve` + criterios `[x]`:**
   - Realiza auditoria del diff (`/code-review`) comprobando ausencia de acoplamiento entre internos de modulos, llamadas de persistencia desde vistas, colores/dimensiones quemadas o bloqueos del hilo UI.
   - **Checklist `Pre-Resolve`:** Revisa tanto los documentos vivos funcionales (`UF-*`, `UC-*`, incluyendo casos borde o excepciones `[EX-XX]` descubiertas en un `PATCH`) como `docs/design/tokens-and-themes.md` y las `Referencias Tecnicas` del `REQ-DESK-*`; enriquece los documentos vivos impactados manteniendo `<= 3` filas en `## Historial de Revisiones`, o declara explicitamente `Sin impacto`.
   - Marca `[x]` los criterios cumplidos en `docs/backlog/pending.md` (o `docs/backlog/items/`), y `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica.
5. **Paso 10 — `dspec sync && dspec check` (y `--security` si aplica) + Graphify condicional:**
   - Ejecuta `dspec sync && dspec check` (y `--security` si aplica).
   - Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) esta disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no esta disponible, omitelo sin bloquear el cierre.
6. **Paso 11 — `dspec resolve <REQ-DESK-ID>`:**
   - Ejecuta `dspec resolve <REQ-DESK-ID>` (añadiendo `--bump` solo al completar la version del hito en `versioning-strategy.md`), conservando `- **Detalle de Cambio:**` en `docs/backlog/changelog.md`.
7. **Paso 12 — Confirmar cierre y corte de release:**
   - Confirma que `docs/backlog/pending.md` quedo limpio y el requerimiento archivado en `docs/backlog/changelog.md` (con validacion automatica del hook `Stop` al cerrar el turno).
   - Si `dspec resolve` emite `[RELEASE-HINT]`, propon explicitamente al usuario crear el tag `vX.Y.Z` y el GitHub Release despues de integrar en `main` (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `git push origin main --follow-tags`, `gh release create vX.Y.Z --generate-notes`). Nunca crees ni hagas push de tags o releases de forma silenciosa.
