# Historial de Requerimientos y Releases (Changelog) — desktop-spec

> Registro inmutable de requerimientos `REQ-DESK-*` completados y liberados por versión en `desktop-spec`.

---

## Release v1.2.0 - Linea Base de Especificaciones
*Fecha de inicializacion: 2026-11-29*

- **`[INIT]` Adopción de dogfooding de backlog `REQ-DESK-*` para `desktop-spec`**
  - Línea base `v1.2.0` con soporte multi-ecosistema (16 perfiles), 9 esquemas Draft-07, hooks `PreToolUse` / `Stop` y flujo autónomo de 12 pasos.

---

## Release v1.3.0 (Actualizado: 2027-01-01)

### [REQ-DESK-CORE-001] Sugerencia de tags y GitHub Releases al cerrar hitos
- **Fecha de Resolución:** `2027-01-01`
- **Prioridad:** P1
- **Tipo:** Feature (MINOR)
- **Alcance (Scope):** `packaging-infra`
- **Versión Objetivo:** `v1.3.0`
- **Flujos UX (`UF-*`):** `N/A (packaging-infra)`
- **Casos de Uso (`UC-*`):** `N/A (packaging-infra)`
- **Referencias Técnicas:** `docs/technical/packaging-and-release.md`, `docs/technical/tech-stack.md`
- **Módulos Afectados:** `core`
- **Tokens Consumidos:** `color-surface`, `color-primary`, `color-text-main`

#### Fronteras y Artefactos:
- **Artefactos a Modificar / Crear:**
  - `.github/workflows/sugerencia-de-tags-y-github-releases-al-.yml` [NEW]
  - `tests/core/sugerencia-de-tags-y-github-releases-al-Tests.cs` [NEW]
- **Restricciones:**
  - Respetar fronteras del monolito modular (fachadas publicas), no bloquear el hilo UI, usar OS Keyring para secretos y consumir semantic design tokens.

#### Criterios de Aceptación:
- [x] Implementar flujo UX y/o caso de uso segun alcance respetando invariantes OCL y estados borde.
- [x] Pruebas unitarias, de arquitectura modular y de UI headless pasando al 100%.
