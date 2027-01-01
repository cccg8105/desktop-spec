# Guía 04: Referencia de CLI, Harnesses y Contratos

Referencia técnica de los 7 subcomandos de `desktop-spec` (`dspec`), los 16 ecosistemas soportados, los 9 esquemas JSON Schema Draft-07 y los 5 adaptadores de IDE/CLI.

> Anterior: [Guía 03: Flujo Diario en Dos Velocidades](03-daily-workflow-two-speeds.md) | Hub: [README.md](../README.md)

---

## 1. Subcomandos del CLI (7)

| Subcomando | Función principal |
| :--- | :--- |
| `init` | Inicializa `.spec/`, `docs/`, `.gitignore`, `.graphifyignore`, harnesses y hook `pre-commit` en proyectos greenfield o brownfield (`--ecosystem`, `--mode`, `--ci`). |
| `update` | Actualiza blueprints, skills y reglas gestionadas sin sobrescribir `docs/` viva ni reglas personalizadas; soporta `--refresh-stack`, `--ci` y `--dry-run`. |
| `bootstrap` | Escanea un proyecto existente (Brownfield), genera `.spec/bootstrap-report.md` (checklist GPS de 4 fases con preservación de `[x]` y `--reset`), actualiza `SYNC:TECH_STACK` y `modules:`, alimenta `PENDING_MODULES` y asegura `docs/backlog/audit-proposals.md`. |
| `req:new` | Crea un requerimiento `REQ-DESK-*` autogenerado en `docs/backlog/pending.md` (modo `single-file` por defecto) o en `docs/backlog/items/REQ-DESK-*.md` con `--per-file` / `--multi-file` (`--impact MAJOR|MINOR|PATCH`, `--module`, `--scope`, `--fast-track` o `--from-audit AUDIT-DESK-*`). |
| `sync` | Sincroniza `docs/backlog/pending.md` (bloque `<!-- SYNC:ITEMS:START/END -->` agrupado por `## Milestone vX.Y.Z` con impacto máximo `MAJOR` > `MINOR` > `PATCH` para el próximo bump SemVer), `docs/backlog/index.md`, `docs/functional/index.md` y `docs/design/index.md`; con `--export-tokens` exporta `docs/design/tokens-and-themes.md` a `.spec/specs/design.tokens.json` (W3C DTCG). |
| `check` | Valida enlaces, esquemas JSON Draft-07, diagramas Mermaid, Rolling Window (`<= 3` filas en historial de revisiones), commits staged (`--staged`, `--strict-tokens`, `--security`) y compuerta `PreToolUse` (`--guard-path`, `--hook-mode deny|ask|off`). |
| `resolve` | Retira un `REQ-DESK-*` de `pending.md`, lo archiva en `docs/backlog/changelog.md`, sincroniza índices y con `--bump` actualiza el manifiesto y `.spec/config.yaml` con protección anti-downgrade (`--force-version`). |

---

## 2. Ecosistemas Soportados (16)

Todos los perfiles residen en `ECOSYSTEM_PROFILES` y pueden detectarse automáticamente o fijarse con `dspec init --ecosystem <id>`:

| Identificador | Stack / Framework | Lenguaje | Manifiesto principal |
| :--- | :--- | :--- | :--- |
| `wpf` | WPF (.NET) | C# | `*.csproj` |
| `winui3` | WinUI 3 (Windows App SDK) | C# | `*.csproj` |
| `avalonia` | Avalonia UI (.NET) | C# | `*.csproj` |
| `maui-desktop` | .NET MAUI Desktop | C# | `*.csproj` |
| `pyside6` | PySide6 (Qt for Python) | Python | `pyproject.toml` |
| `pyqt6` | PyQt6 (Qt for Python) | Python | `pyproject.toml` |
| `flet` | Flet Desktop (Python) | Python | `pyproject.toml` |
| `compose-desktop` | Compose Multiplatform Desktop (JVM) | Kotlin | `build.gradle.kts` |
| `javafx` | JavaFX (JVM) | Java | `build.gradle.kts` / `pom.xml` |
| `rust-native` | Rust Native (Slint / Iced / egui) | Rust | `Cargo.toml` |
| `qt-cpp` | Qt6 (C++ / CMake) | C++ | `CMakeLists.txt` |
| `tauri` | Tauri (Rust + WebView) | Rust / TypeScript | `src-tauri/Cargo.toml` |
| `electron` | Electron (Node.js + Chromium) | TypeScript / Node.js | `package.json` |
| `wails` | Wails (Go + WebView) | Go / TypeScript | `wails.json` |
| `flutter-desktop` | Flutter Desktop | Dart | `pubspec.yaml` |
| `swift-macos` | SwiftUI / AppKit (macOS) | Swift | `Package.swift` |

---

## 3. Contratos JSON Schema Draft-07 (9)

Todos los esquemas residen en `schemas/` y se validan con el motor interno sin dependencias externas:

1. `schemas/requirement.schema.json` — Estructura y metadatos de requerimientos `REQ-DESK-*`.
2. `schemas/use-case.schema.json` — Frontmatter y secciones obligatorias de casos de uso `UC-*`.
3. `schemas/user-flow.schema.json` — Frontmatter y secciones obligatorias de flujos de ventana `UF-*`.
4. `schemas/design/tokens-and-themes.schema.json` — Contrato de `docs/design/tokens-and-themes.md` y tokens de diseño.
5. `schemas/technical/tech-stack.schema.json` — Contrato de `docs/technical/tech-stack.md`.
6. `schemas/technical/modular-architecture.schema.json` — Contrato de `docs/technical/modular-architecture.md` (Bounded Contexts y fronteras).
7. `schemas/technical/windowing-and-os-contracts.schema.json` — Contrato de `docs/technical/windowing-and-os-contracts.md` (ventanas y contratos del SO).
8. `schemas/technical/local-persistence.schema.json` — Contrato de `docs/technical/local-persistence.md` (SQLite/WAL, migraciones y respaldos).
9. `schemas/technical/packaging-and-release.schema.json` — Contrato de `docs/technical/packaging-and-release.md` (empaquetado, firma y auto-actualización).

---

## 4. Adaptadores de Harnesses (5)

`desktop-spec` distribuye reglas, comandos/workflows, skills y hooks gestionados para:

- `antigravity` — Google Antigravity (`.agents/rules/desktop-spec.md`, `.agents/skills/`, `.agents/hooks.json`, `.agents/hooks/spec_backlog_guard.py`)
- `claude` — Claude Code (`CLAUDE.md`, `.claude/commands/`, `.claude/skills/`, `.claude/settings.json`, `.spec/hooks/spec_backlog_guard.py`)
- `cursor` — Cursor (`.cursor/rules/desktop-spec.mdc`, `.cursor/commands/`, `.cursor/skills/`, `.cursor/hooks.json`, `.spec/hooks/spec_backlog_guard.py`)
- `windsurf` — Windsurf (`.windsurfrules` en la raíz, `.windsurf/workflows/`, `.windsurf/skills/`)
- `grok` — Grok Build (`.grok/hooks/desktop-spec-backlog-guard.json`, `.spec/hooks/spec_backlog_guard.py`)

### Defensa en Profundidad (`PreToolUse` -> `Stop` -> `pre-commit` -> CI)

`dspec init` y `dspec update` instalan `spec_backlog_guard.py` y `spec_stop_check.py` (en `.spec/hooks/` compartido para Claude Code, Cursor y Grok Build, y en `.agents/hooks/` para Antigravity) y configuran los hooks `PreToolUse` y `Stop` de forma no destructiva:

| Harness | Archivo de Configuración | Flag `--format` | Comportamiento `PreToolUse` | Comportamiento `Stop` (si `check` falla) | Notas |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/hooks.json` | `antigravity` | Exit `0`, JSON `{"decision": "allow"\|"deny"\|"ask", ...}` | Exit `0`, `{"decision": "continue", "reason": "..."}` | Preserva hooks propios y `"enabled"` booleano. |
| **Claude Code** | `.claude/settings.json` | `claude` | Exit `0`, JSON `{}` en `allow` o `hookSpecificOutput` en `deny`/`ask` | Exit `0`, `{"decision": "block", "reason": "..."}` | Preserva `permissions`, `env`, MCPs y hooks ajenos en `hooks.PreToolUse` y `hooks.Stop`. |
| **Cursor** | `.cursor/hooks.json` | `cursor` | Exit `0`, JSON `{"permission": "allow"\|"deny"\|"ask", ...}` | Exit `0`, `{"followup_message": "..."}` | Preserva `"version": 1` y hooks ajenos en `hooks.preToolUse` y `hooks.stop`. |
| **Grok Build** | `.grok/hooks/desktop-spec-backlog-guard.json` | `grok` | `allow`: exit `0` JSON; `deny`: `stderr` + exit `2`; `ask`: exit `0` JSON | `stderr` + exit `2` | Requiere `/hooks-trust` dentro de Grok Build para habilitar los hooks. |

Si un archivo JSON existente (`.agents/hooks.json`, `.claude/settings.json` o `.cursor/hooks.json`) contiene JSON inválido, el CLI emite `[WARN]` y lo conserva intacto. Ambos hooks operan en modo *fail-open* ante errores de entrada o CLI ausente, y aceptan `cwd`, `workspacePaths[0]` y `CLAUDE_PROJECT_DIR` (`spec_backlog_guard.py` acepta `toolCall.args` y `tool_input`).

El hook `Stop` (`spec_stop_check.py`) ejecuta `dspec check --dir <project_root>` (sin `--strict-backlog` para evitar falsos positivos durante `/plan`) con timeout de `12s`, y aplica una guardia anti-bucle estricta (máximo 1 auto-continuación por turno):
- **Antigravity:** omite si `continuationActive` es `true` o `terminationReason` no está en `(None, "", "NO_TOOL_CALL")`.
- **Claude Code / Grok Build:** omite si `stop_hook_active` o `continuationActive` es `true`.
- **Cursor:** omite si `status` es `aborted`/`error`, `loop_count >= 1` o `stop_hook_active` es `true`.

La compuerta se ejecuta antes de `pre-commit` (`dspec check --staged`) y del pipeline CI (`.github/workflows/desktop-spec-check.yml`), y se configura en `.spec/config.yaml`:

```yaml
hooks:
  pre_tool_use_mode: deny # deny | ask | off
  stop_check_enabled: true # true | false
```

El flag `--hook-mode deny|ask|off` permite sobrescribir el modo de `PreToolUse` por invocación junto con `dspec check --guard-path <ruta>`, que retorna JSON estricto (`{"decision": "allow"}` o `{"decision": "deny"|"ask", "reason": "..."}`) con código de salida `0`.
