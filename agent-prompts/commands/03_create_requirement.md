# Comando: 03_create_requirement

> **Proposito:** Sintetizar las especificaciones en un requerimiento atomico dentro de `docs/backlog/pending.md` con fronteras estrictas de archivos y pruebas iniciales, validado contra `schemas/requirement.schema.json`.

## Instrucciones para el Agente:
1. Consulta `docs/backlog/versioning-strategy.md` y `docs/functional/index.md` (**"Enriquecer antes de crear"**) para clasificar el impacto, el alcance (`scope`) y el carril:
   - `MAJOR` / `MINOR` -> **Carril Completo** (exige `UF-*` y/o `UC-*` fisicos en disco segun `functional-boundary-guidelines.md` —creados o existentes enriquecidos—, referencias tecnicas existentes y Detalle de Cambio en `docs/backlog/changes/<REQ-ID>.md` mediante `--with-change-spec`, salvo `scope: packaging-infra`).
   - `PATCH` -> **Carril Fast-Track** (no crea `UC-*`/`UF-*` nuevos y permite `N/A (PATCH / Fast-Track)`, pero si el fix descubre un caso borde o excepcion `[EX-XX]`, vincula el documento vivo existente con `--uc`/`--uf` para enriquecerlo y usa `--with-change-spec` opcional si el `/diagnose` lo amerita).
2. Asigna un ID unico `REQ-DESK-[DOMINIO]-[NUMERO]` verificando `docs/backlog/pending.md` y `docs/backlog/changelog.md` (o ejecuta `desktop-spec req:new` / `dspec req:new --with-change-spec`).
   - **Modo `single-file` vs `--per-file` (`--multi-file`):** por defecto (`single-file`), `dspec req:new` inserta el bloque en `docs/backlog/pending.md` bajo `## Milestone vX.Y.Z`. En equipos o ramas paralelas, usa `--per-file` (alias `--multi-file`, o `backlog.mode: multi-file` en `.spec/config.yaml`) para crear `docs/backlog/items/REQ-DESK-*.md` sin colisiones de merge.
   - **Milestones e Impacto SemVer (`<!-- SYNC:ITEMS:START/END -->`):** al ejecutar `dspec sync`, el bloque `<!-- SYNC:ITEMS:START/END -->` de `pending.md` consolida items inline e `items/REQ-DESK-*.md` agrupados por `## Milestone vX.Y.Z` (SemVer ascendente) con su `Impacto` individual y el impacto maximo agregado (`MAJOR` > `MINOR` > `PATCH`), el cual determina el proximo bump SemVer al cerrar el milestone con `dspec resolve --bump`.
   - Cuando existan multiples `UF-*` / `UC-*` planificados (por ejemplo, en arranque Greenfield), agrupa las funcionalidades por iteracion (`v0.2.0` para nucleo/MVP, `v0.3.0`, etc.) registrando cada bloque con `dspec req:new ... --with-change-spec --version v0.X.0` en `docs/backlog/pending.md` (o `docs/backlog/items/`), de modo que ningun `UF-*` ni `UC-*` quede huerfano sin `REQ-DESK-*`.
3. Registra el bloque en `docs/backlog/pending.md` respetando el formato exacto:
   - `### [REQ-DESK-DOMINIO-NNN] Titulo`
   - `- **Prioridad:** P1 | P2 | P3`
   - `- **Tipo:** Feature (MINOR) | Breaking (MAJOR) | Hotfix / Fix (PATCH - Fast-Track)`
   - `- **Alcance (Scope):** ui-only | domain-only | full-module | packaging-infra`
   - `- **Version Objetivo:** \`v...\``
   - `- **Flujos UX (\`UF-*\`):** \`ruta\` (o \`N/A\`)`
   - `- **Casos de Uso (\`UC-*\`):** \`ruta\` (o \`N/A\`)`
   - `- **Referencias Tecnicas:** \`ruta1\`, \`ruta2\``
   - `- **Detalle de Cambio:** \`docs/backlog/changes/REQ-DESK-DOMINIO-NNN.md\`` (obligatorio en `MAJOR`/`MINOR` salvo `packaging-infra`, creado desde `.spec/templates/_template_change_spec.md`)
   - `#### Fronteras y Artefactos:` con `- **Modulos Afectados:**`, `- **Artefactos a Modificar / Crear:**` (`[NEW]`, `[MODIFY]`, `[DELETE]`) y `- **Restricciones:**`
   - `#### Criterios de Aceptacion:` con casillas `- [ ]` verificables mediante tests automatizados.
4. **Scaffolding Spec-First o Diagnostico `/diagnose`:**
   - En `MAJOR`/`MINOR`: completa el Delta de Documentos Vivos y el diseno tactico en `docs/backlog/changes/<REQ-ID>.md`, y crea los tests iniciales en rojo basados en `.spec/templates/_template_domain_test.md` (dominio/SQLite/arquitectura) y/o `.spec/templates/_template_ui_test.md` (ViewModel + UI Headless/Automation) con anotaciones `@spec`, `@req`, `@businessRule` / `@invariant`.
   - En `PATCH` (Fast-Track): aplica `/diagnose` (documentando en `docs/backlog/changes/<REQ-ID>.md` si se uso `--with-change-spec`):
     1. Reproduccion determinista del fallo.
     2. Aislamiento del caso minimo reproducible.
     3. Formulacion explicita de hipotesis de causa raiz.
     4. Test de regresion automatizado en rojo antes de editar la implementacion.
5. Ejecuta `dspec sync` y `dspec check` (o `dspec check --strict-backlog` en CI) para validar enlaces, `Detalle de Cambio`, fronteras, esquemas y ausencia de `UF-*`/`UC-*` huerfanos.
6. **Gatekeeper:** Presenta el plan acotado (`/plan` o `/desk-plan` en Carril Completo, o resumen de diagnostico y test de regresion en `PATCH`) y **deten la ejecucion** hasta recibir aprobacion explicita del usuario.
