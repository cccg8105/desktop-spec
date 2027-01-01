# Guía 03: Flujo Diario en Dos Velocidades

`desktop-spec` organiza el trabajo diario en dos carriles según el impacto del cambio, evitando burocracia innecesaria en correcciones menores sin sacrificar rigor en nuevas capacidades. El usuario nunca necesita conocer ni ejecutar manualmente `dspec req:new`, `dspec sync`, `dspec check` ni `dspec resolve`; el agente los ejecuta de forma autónoma en cada punto de control.

> Anterior: [Guía 02: Proyectos Existentes (Brownfield)](02-existing-projects-brownfield.md) | Siguiente: [Guía 04: Referencia de CLI, Harnesses y Contratos](04-cli-harnesses-and-contracts.md)

---

## Modelo de 3 Capas y Regla "Enriquecer antes de crear"

`desktop-spec` separa la verdad permanente del sistema de los cambios tácticos diarios en tres capas interconectadas:

```mermaid
flowchart LR
    Living["Capa 1: Documentos Vivos (UC-*, UF-*, Design, Technical)"] <-->|"Referencias y Enriquecimiento (Pre-Resolve)"| Backlog["Capa 2: Backlog (pending.md / items/*.md, changelog.md)"]
    Backlog <-->|"Vinculo 1:1 (--with-change-spec) obligatorio en MAJOR/MINOR"| ChangeSpec["Capa 3: Detalle de Cambio (docs/backlog/changes/REQ-*.md)"]
    ChangeSpec -.->|"Delta planificado y /diagnose"| Living
```

Antes de crear un `UC-*` o `UF-*` nuevo, consulta `docs/functional/index.md`: si el requerimiento extiende reglas, estados FSM o excepciones `[EX-XX]` de un documento existente, enriquece el documento vivo (manteniendo `## Historial de Revisiones` <= 3 filas).

## Flujo Autónomo de 12 Pasos (Mermaid)

```mermaid
flowchart TD
    Start(["Solicitud / Incidencia"]) --> Classify{"Clasificar impacto (versioning-strategy.md)"}

    Classify -->|"MAJOR / MINOR"| Full1["1. Entrevista (/grill-me o /desk-grill)"]
    Full1 --> Full2["2. Enriquecer o crear docs vivos (UF-*, UC-*, Diseno, Tecnicos)"]
    Full2 --> Full3["3. Registrar REQ-DESK-* en pending.md (--with-change-spec)"]
    Full3 --> Full4["4. Pruebas Spec-First en rojo"]
    Full4 --> Full5["5. dspec sync && dspec check"]
    Full5 --> Full6{"6. Gatekeeper /plan (Aprobacion)"}

    Classify -->|"PATCH (Fast-Track)"| Fast1["1. Bloque compacto en pending.md + dspec sync"]
    Fast1 --> Fast2["2. /diagnose (o gh + auditor local) + test de regresion en rojo"]
    Fast2 --> Fast3{"3. Confirmacion breve"}

    Full6 -->|"Aprobado"| Step7["7. Implementacion acotada a Fronteras y Artefactos (Hook PreToolUse)"]
    Fast3 -->|"Aprobado"| Step7

    Step7 --> Step8{"8. Ejecutar pruebas en bucle (100% verde?)"}
    Step8 -->|"Fallo"| Step7
    Step8 -->|"Verde"| Step9["9. /code-review + Checklist Pre-Resolve (<= 3 filas) + criterios [x]"]
    Step9 --> Step10["10. dspec sync && dspec check (--security si aplica) + graphify update condicional"]
    Step10 --> Step11["11. dspec resolve REQ-DESK-ID (--bump solo al cerrar hito)"]
    Step11 --> Step12(["12. Confirmar pending.md limpio y changelog.md + Hook Stop"])
```

- **Graphify condicional (Paso 10):** Si existe `graphify-out/` y la CLI `graphify` (o la skill `/graphify`) está disponible en el entorno, ejecuta `graphify update` respetando `.graphifyignore`; si no está disponible, omítelo sin bloquear el cierre.
- **Guardia `PreToolUse` (Paso 7):** Si el hook bloquea una edición, registra o actualiza el `REQ-DESK-*` y su versión SemVer en `pending.md`; nunca evadas el hook.
- **Guardia `Stop` (Paso 12):** Al finalizar el turno, `spec_stop_check.py` ejecuta automáticamente `dspec check --dir <project_root>` con protección anti-bucle (máximo 1 auto-continuación por turno).
- **Sugerencia de Release (`[RELEASE-HINT]` en Paso 11-12):** Al ejecutar `dspec resolve`, si no quedan requerimientos activos en el milestone o se pasa `--bump`, el CLI emite `[RELEASE-HINT]`. El agente debe proponer explícitamente al usuario crear el tag `vX.Y.Z` y el GitHub Release tras integrar los cambios en `main` (`git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `git push origin main --follow-tags`, `gh release create vX.Y.Z --generate-notes`), sin crear ni publicar tags en silencio.

---

## 1. Carril Completo (`MAJOR` / `MINOR`)

Úsalo para nuevas funcionalidades, nuevas ventanas/flujos o cambios en contratos de dominio o persistencia local.

1. **Entrevista:** `/grill-me` (Antigravity) o `/desk-grill` (Claude/Cursor/Windsurf).
2. **Enriquecer/Crear docs vivos (`UF -> UC` + diseño + técnicos):** Consulta `docs/functional/index.md` y enriquece los `UF-*`/`UC-*` existentes o crea nuevos manteniendo delegación unidireccional (`UF-*` invoca a `UC-*`; `UC-*` nunca referencia UI). Actualiza `docs/design/` y `docs/technical/` impactados.
3. **Requerimiento y Detalle de Cambio:**
   ```bash
   dspec req:new "Agregar facturacion local y exportacion de recibos" --impact MINOR --module billing --scope full-module --with-change-spec
   ```
   Esto autogenera el identificador (por ejemplo, `REQ-DESK-BILLING-001`) en `docs/backlog/pending.md` (modo `single-file` por defecto) o en `docs/backlog/items/REQ-DESK-BILLING-001.md` si se pasa `--per-file` / `--multi-file` (o si `.spec/config.yaml` define `backlog.mode: multi-file` para evitar conflictos de merge en equipo), junto con su documento táctico en `docs/backlog/changes/REQ-DESK-BILLING-001.md` desde `.spec/templates/_template_change_spec.md`.
   Al ejecutar `dspec sync`, el bloque `<!-- SYNC:ITEMS:START --> ... <!-- SYNC:ITEMS:END -->` de `pending.md` consolida tanto los ítems inline como `docs/backlog/items/REQ-DESK-*.md` agrupados por `## Milestone vX.Y.Z` (SemVer ascendente), mostrando el impacto individual y el impacto máximo agregado (`MAJOR` > `MINOR` > `PATCH`) que determina el próximo bump SemVer del hito.
4. **Pruebas *Spec-First* (en rojo):** Crea esqueletos de prueba desde `_template_domain_test.md` y/o `_template_ui_test.md`.
5. **Sincronización y Validación:** `dspec sync && dspec check` (verifica enlaces, esquemas y la presencia física del `Detalle de Cambio` en `MAJOR`/`MINOR`).
6. **Gatekeeper `/plan`:** Presenta el plan acotado y espera aprobación explícita antes de pasar a los pasos 7-12.

---

## 2. Carril Fast-Track (`PATCH`)

Úsalo para correcciones de bugs, regresiones o ajustes menores que no alteran contratos `UF-*` ni `UC-*`.

1. **Bloque compacto + sync:**
   ```bash
   dspec req:new "Corregir bloqueo en hilo UI al exportar CSV" --impact PATCH --module export
   dspec sync
   ```
   En modo `PATCH` (o con `--fast-track`), no se crean nuevos `UC-*` o `UF-*`; sin embargo, si el fix descubre un caso borde o excepción `[EX-XX]` en un documento existente, puedes vincularlo con `--uc` / `--uf` (y usar `--with-change-spec` opcionalmente para documentar el `/diagnose`).
2. **Diagnóstico y regresión en rojo:** Aplica `/diagnose` (o `gh` + auditor local en `REQ-DESK-SEC-*`) y escribe el test de regresión en rojo.
3. **Confirmación breve:** Lista los archivos exactos a modificar y solicita confirmación breve antes de continuar al tramo común (pasos 7-12).

---

## 3. Flags de Validación Especializada

Además de `dspec check`, utiliza los siguientes flags según la etapa del cambio:

| Flag | Propósito |
| :--- | :--- |
| `--staged` | Bloquea *commits fantasma* (cambios en código fuente sin `REQ-DESK-*` activo) y valida fronteras de módulo sobre los archivos en *staging* de Git. |
| `--strict-tokens` | Detecta colores hexadecimales quemados (`#RRGGBB` / `#AARRGGBB`) en archivos de UI fuera de los archivos de tema/tokens autorizados. |
| `--security` | Consulta alertas abiertas de Dependabot en GitHub mediante GitHub CLI (`gh api repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100`), complementado con el auditor local del ecosistema. |

Ejemplo combinado antes de un release:

```bash
dspec check --strict-tokens --security
```

---

## 4. Defensa en Profundidad (`PreToolUse` + `Stop` + `pre-commit` + CI)

`desktop-spec` protege las fronteras y la consistencia del backlog en capas complementarias:

1. **Capa 1a — Hook `PreToolUse` (preventiva al editar):** Antes de herramientas de escritura/edición sobre código fuente, `spec_backlog_guard.py` (en `.spec/hooks/` para Claude Code, Cursor y Grok Build, y en `.agents/hooks/` para Antigravity) invoca `dspec check --guard-path <ruta>` y exige: (a) un `REQ-DESK-*` activo en `docs/backlog/pending.md` o `docs/backlog/items/`, (b) la ruta declarada en `Fronteras y Artefactos`, y (c) una `Versión Objetivo` SemVer válida (`vX.Y.Z`, no vacía ni `TBD`).
2. **Capa 1b — Hook `Stop` (cierre de turno):** Al terminar el turno del agente, `spec_stop_check.py` (habilitado por defecto via `hooks.stop_check_enabled: true`) ejecuta `dspec check --dir <project_root>` (sin `--strict-backlog` para evitar falsos positivos durante `/plan`). Incluye protección anti-bucle estricta (máximo 1 auto-continuación por turno) y opera siempre en modo *fail-open*.
3. **Capa 2 — Hook Git `pre-commit` (local):** `.git/hooks/pre-commit` ejecuta `dspec check --staged` bloqueando *commits fantasma* y fugas de módulo antes de confirmar cambios.
4. **Capa 3 — Pipeline CI (remota):** `.github/workflows/desktop-spec-check.yml` verifica esquemas, fronteras, tokens y backlog en cada Pull Request.

### Matriz de Hooks `PreToolUse` y `Stop` por Harness

| Harness | Archivo de Configuración | Scripts / Flag `--format` | Contrato `Stop` si `check` falla | Notas |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` (clave `desktop-spec-backlog-guard`) | `.agents/hooks/spec_backlog_guard.py`, `spec_stop_check.py --format antigravity` | Exit `0`, `{"decision": "continue", "reason": "..."}` | Anti-bucle: `continuationActive` / `terminationReason`. |
| **Claude Code** | `.claude/settings.json` (`hooks.PreToolUse`, `hooks.Stop`) | `.spec/hooks/spec_backlog_guard.py`, `spec_stop_check.py --format claude` | Exit `0`, `{"decision": "block", "reason": "..."}` | Anti-bucle: `stop_hook_active` / `continuationActive`. |
| **Cursor** | `.cursor/hooks.json` (`version: 1`, `hooks.preToolUse`, `hooks.stop`) | `.spec/hooks/spec_backlog_guard.py`, `spec_stop_check.py --format cursor` | Exit `0`, `{"followup_message": "..."}` | Anti-bucle: `status` (`aborted`/`error`), `loop_count >= 1`, `stop_hook_active`. |
| **Grok Build** | `.grok/hooks/desktop-spec-backlog-guard.json` (`hooks.PreToolUse`, `hooks.Stop`) | `.spec/hooks/spec_backlog_guard.py`, `spec_stop_check.py --format grok` | `stderr` + exit `2` | Anti-bucle: `stop_hook_active` / `continuationActive`; requiere `/hooks-trust`. |

### Configuración de Hooks en `.spec/config.yaml`

```yaml
hooks:
  pre_tool_use_mode: deny # deny | ask | off
  stop_check_enabled: true # true | false
```

- `pre_tool_use_mode`: `deny` (por defecto) bloquea ediciones sin `REQ-DESK-*` válido; `ask` solicita confirmación; `off` desactiva `PreToolUse`.
- `stop_check_enabled`: `true` (por defecto) ejecuta `dspec check --dir <project_root>` al cerrar el turno con guardia anti-bucle; `false` desactiva `Stop`.
