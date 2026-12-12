# Comando: 04_execute_requirement

> **Proposito:** Ejecutar la implementacion aprobada de un `REQ-DESK-*` dentro de sus fronteras autorizadas aplicando modularidad estricta, tokens nativos, contratos FSM y verificacion multi-nivel.

## Instrucciones para el Agente:
1. Lee unicamente el bloque `REQ-DESK-*` activo en `docs/backlog/pending.md` (o `docs/backlog/items/`), su `Detalle de Cambio` (`docs/backlog/changes/<REQ-ID>.md`) si existe y sus documentos vivos referenciados (`UF-*`, `UC-*`, `docs/design/`, `docs/technical/`).
2. **Descomposicion e Implementacion Acotada:**
   - Si el requerimiento abarca multiples capas, implementa en orden de dependencia interna: contratos/fachadas del modulo y reglas de dominio (`UC-*`) -> persistencia local y migraciones -> ViewModel/Presenter/FSM -> Vista/Ventana (`UF-*`).
   - Modifica **unicamente** los archivos listados en `Fronteras y Artefactos` (de lo contrario `dspec check --staged` bloqueara el commit).
   - Consume unicamente recursos/tokens definidos en `docs/design/tokens-and-themes.md` (soporte `light`, `dark`, `system`, `high-contrast` y densidad desktop), implementando invariantes UI (`NoDoubleSubmit`, `PreserveDraftOnError`, `FocusRestoration`, `NoMainThreadBlock`, `GuardUnsavedChangesOnClose`) y seguridad local (OS Keyring, Path Traversal, deserializacion segura).
3. **Verificacion Multi-Nivel:**
   - Ejecuta la suite de arquitectura modular + tests unitarios de dominio/BD + tests de ViewModel/UI Headless hasta obtener 100% de exito sin omisiones.
   - Si el requerimiento remedia vulnerabilidades o actualiza dependencias (`REQ-DESK-SEC-*`), valida el auditor local del ecosistema limpio y ejecuta `dspec check --security`.
   - Realiza auditoria del diff (`/code-review`) comprobando ausencia de acoplamiento entre internos de modulos, llamadas de persistencia desde vistas, colores/dimensiones quemadas o bloqueos del hilo UI.
4. **Cierre, Pre-Resolve, Sync y Graphify:**
   - Marca `[x]` los criterios cumplidos en `docs/backlog/pending.md` (o `docs/backlog/items/`), y marca `status: Completado` en `docs/backlog/changes/<REQ-ID>.md` si aplica.
   - **Pre-Resolve (Documentos Vivos Funcionales, Diseno y Tecnicos):** Revisa tanto los documentos funcionales (`UF-*`, `UC-*`, incluyendo casos borde o excepciones `[EX-XX]` descubiertas en un `PATCH`) como `docs/design/tokens-and-themes.md` y las `Referencias Tecnicas` del `REQ-DESK-*` antes de `dspec resolve`; enriquece los documentos vivos impactados (manteniendo `## Historial de Revisiones` <= 3 filas) o confirma explicitamente `Sin impacto`.
   - Ejecuta `dspec sync` y `dspec check`, y si existe `graphify-out/`, ejecuta `graphify update` respetando `.graphifyignore`.
   - Cierra con `dspec resolve <REQ-DESK-ID>` (o `--bump` cuando complete el hito en `versioning-strategy.md`), conservando `- **Detalle de Cambio:**` en `docs/backlog/changelog.md`.
