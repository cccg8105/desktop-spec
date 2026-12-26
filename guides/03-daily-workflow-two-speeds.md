# Guía 03: Flujo Diario en Dos Velocidades

`desktop-spec` organiza el trabajo diario en dos carriles según el impacto del cambio, evitando burocracia innecesaria en correcciones menores sin sacrificar rigor en nuevas capacidades.

> Anterior: [Guía 02: Proyectos Existentes (Brownfield)](02-existing-projects-brownfield.md) | Siguiente: [Guía 04: Referencia de CLI, Harnesses y Contratos](04-cli-harnesses-and-contracts.md)

---

## Modelo de 3 Capas y Regla "Enriquecer antes de crear"

`desktop-spec` separa la verdad permanente del sistema de los cambios tácticos diarios en tres capas interconectadas:

```mermaid
flowchart LR
    Living["Capa 1: Documentos Vivos<br/>UC-*, UF-*, Design, Technical"] <-->|"Referencias y Enriquecimiento<br/>(Pre-Resolve)"| Backlog["Capa 2: Backlog<br/>pending.md / items/*.md<br/>changelog.md"]
    Backlog <-->|"Vinculo 1:1 (--with-change-spec)<br/>obligatorio en MAJOR/MINOR"| ChangeSpec["Capa 3: Detalle de Cambio<br/>docs/backlog/changes/REQ-*.md"]
    ChangeSpec -.->|"Delta planificado y /diagnose"| Living
```

Antes de crear un `UC-*` o `UF-*` nuevo, consulta `docs/functional/index.md`: si el requerimiento extiende reglas, estados FSM o excepciones `[EX-XX]` de un documento existente, enriquece el documento vivo (manteniendo `## Historial de Revisiones` <= 3 filas).

## Flujo de Dos Velocidades (Mermaid)

```mermaid
flowchart TD
    Start(["Solicitud / Incidencia"]) --> Classify{"Clasificar impacto<br/>(versioning-strategy.md)"}
    Classify -->|"MAJOR / MINOR"| FullInit["Consultar docs/functional/index.md<br/>Enriquecer o crear UF-* / UC-*"]
    FullInit --> FullReq["dspec req:new ... --with-change-spec<br/>(docs/backlog/changes/REQ-*.md obligatorio salvo packaging-infra)"]
    FullReq --> FullExec["Tests Spec-First -> Implementacion acotada -> dspec check"]
    FullExec --> FullFeedback["Pre-Resolve: enriquecer Documentos Vivos<br/>(UF-*, UC-*, Design, Technical)"]
    FullFeedback --> Resolve(["dspec resolve REQ-ID --bump"])

    Classify -->|"PATCH (Fast-Track)"| PatchDiag["/diagnose + test de regresion en rojo"]
    PatchDiag --> PatchReq["dspec req:new --impact PATCH<br/>(opcional --with-change-spec y --uc/--uf si hay caso borde)"]
    PatchReq --> PatchExec["Fix minimo -> dspec check --staged"]
    PatchExec --> PatchFeedback["Pre-Resolve: enriquecer UC-*/UF-* si aplica<br/>o confirmar Sin impacto -> dspec resolve"]
    PatchFeedback --> Resolve
```

---

## 1. Carril Completo (`MAJOR` / `MINOR`)

Úsalo para nuevas funcionalidades, nuevas ventanas/flujos o cambios en contratos de dominio o persistencia local.

1. **Requerimiento y Detalle de Cambio:**
   ```bash
   dspec req:new "Agregar facturacion local y exportacion de recibos" --impact MINOR --module billing --scope full-module --with-change-spec
   ```
   Esto autogenera el identificador (por ejemplo, `REQ-DESK-BILLING-001`) en `docs/backlog/pending.md` y su documento táctico en `docs/backlog/changes/REQ-DESK-BILLING-001.md` desde `.spec/templates/_template_change_spec.md`.
2. **Frontera `UF -> UC` (Enriquecer antes de crear):**
   - Consulta `docs/functional/index.md` y enriquece los `UF-*`/`UC-*` existentes cuando extiendan flujos o reglas vigentes, o crea nuevos si se trata de una capacidad independiente.
   - Define el flujo de ventana e interacción en `UF-*` (`docs/functional/user-flows/`).
   - Define la lógica de negocio en `UC-*` (`docs/functional/use-cases/`).
   - Mantén la delegación unidireccional: `UF-*` invoca a `UC-*`; `UC-*` nunca importa ni referencia componentes de UI.
3. **Sincronización y Validación:** `dspec sync && dspec check` (verifica enlaces, esquemas y la presencia física del `Detalle de Cambio` en `MAJOR`/`MINOR`).
4. **Pre-Resolve y Cierre:** Antes de `dspec resolve`, confirma o enriquece tanto los documentos vivos funcionales (`UF-*`, `UC-*`) como `tokens-and-themes.md` y las `Referencias Técnicas` (`modular-architecture.md`, `windowing-and-os-contracts.md`, `local-persistence.md`, `tech-stack.md`, `packaging-and-release.md`, manteniendo `## Historial de Revisiones` <= 3 filas), o deja constancia de `Sin impacto`. Luego cierra con `dspec resolve REQ-DESK-BILLING-001 --bump`.

---

## 2. Carril Fast-Track (`PATCH`)

Úsalo para correcciones de bugs, regresiones o ajustes menores que no alteran contratos `UF-*` ni `UC-*`.

1. **Diagnóstico:** Aplica la metodología `/diagnose` (reproducir, aislar, formular hipótesis, instrumentar y prueba de regresión) antes de modificar código.
2. **Requerimiento ligero:**
   ```bash
   dspec req:new "Corregir bloqueo en hilo UI al exportar CSV" --impact PATCH --module export
   ```
   En modo `PATCH` (o con `--fast-track`), no se crean nuevos `UC-*` o `UF-*`; sin embargo, si el fix descubre un caso borde o excepción `[EX-XX]` en un documento existente, puedes vincularlo con `--uc` / `--uf` (y usar `--with-change-spec` opcionalmente para documentar el `/diagnose`).
3. **Pre-Resolve y Cierre:** `dspec check --staged`, confirma el checklist `Pre-Resolve` (enriqueciendo los documentos vivos vinculados si aplica o confirmando `Sin impacto`) y luego `dspec resolve REQ-DESK-EXPORT-001 --bump`.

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

## 4. Defensa en Profundidad (3 Capas)

`desktop-spec` protege las fronteras del backlog en tres capas complementarias:

1. **Capa 1 — Hook `PreToolUse` (preventiva en el agente):** Antes de herramientas de escritura/edición sobre código fuente, el script agnóstico `spec_backlog_guard.py` (copia gestionada en `.spec/hooks/spec_backlog_guard.py` para Claude Code, Cursor y Grok Build, y en `.agents/hooks/spec_backlog_guard.py` para Antigravity) invoca `dspec check --guard-path <ruta>` y exige: (a) un `REQ-DESK-*` activo en `docs/backlog/pending.md` o `docs/backlog/items/`, (b) la ruta declarada en `Fronteras y Artefactos`, y (c) una `Versión Objetivo` SemVer válida (`vX.Y.Z`, no vacía ni `TBD`).
2. **Capa 2 — Hook Git `pre-commit` (local):** `.git/hooks/pre-commit` ejecuta `dspec check --staged` bloqueando *commits fantasma* y fugas de módulo antes de confirmar cambios.
3. **Capa 3 — Pipeline CI (remota):** `.github/workflows/desktop-spec-check.yml` verifica esquemas, fronteras, tokens y backlog en cada Pull Request.

### Matriz de Hooks `PreToolUse` por Harness

| Harness | Archivo de Configuración | Script / Flag | Contrato de Salida | Notas |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` (clave `desktop-spec-backlog-guard`) | `.agents/hooks/spec_backlog_guard.py --format antigravity` | Exit `0`, stdout `{"decision": "allow"}` o `{"decision": "deny"\|"ask", "reason": "..."}` | Fusión segura preservando hooks propios y `"enabled"`. |
| **Claude Code** | `.claude/settings.json` (`hooks.PreToolUse`) | `.spec/hooks/spec_backlog_guard.py --format claude` | Exit `0`, stdout `{}` en `allow` o `hookSpecificOutput` en `deny`/`ask` | Fusión segura preservando `permissions`, `env`, MCPs y hooks ajenos. |
| **Cursor** | `.cursor/hooks.json` (`version: 1`, `hooks.preToolUse`) | `.spec/hooks/spec_backlog_guard.py --format cursor` | Exit `0`, stdout `{"permission": "allow"}` o `permission` + `user_message`/`agent_message` | Fusión segura preservando `version: 1` y hooks ajenos. |
| **Grok Build** | `.grok/hooks/desktop-spec-backlog-guard.json` (`hooks.PreToolUse`) | `.spec/hooks/spec_backlog_guard.py --format grok` | `allow`: exit `0` JSON; `deny`: `stderr` + exit `2`; `ask`: exit `0` JSON | Ejecutar `/hooks-trust` en Grok Build para aprobar el hook del proyecto. |

### Configuración de `PreToolUse`

Controla el comportamiento de la Capa 1 desde `.spec/config.yaml`:

```yaml
hooks:
  pre_tool_use_mode: deny # deny | ask | off
```

- `deny` (por defecto): bloquea la edición hasta que el archivo esté cubierto por un `REQ-DESK-*` activo con `Versión Objetivo` SemVer válida.
- `ask`: solicita confirmación explícita al usuario antes de permitir la edición.
- `off`: desactiva la compuerta (en Antigravity también puedes usar `"enabled": false` en la clave `"desktop-spec-backlog-guard"` de `.agents/hooks.json`).
