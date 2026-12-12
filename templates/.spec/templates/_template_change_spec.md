---
id: CHG-REQ-DESK-[MODULO]-[NUM]
requirement: REQ-DESK-[MODULO]-[NUM]
impact_type: "[MAJOR | MINOR | PATCH]"
status: Borrador
date: YYYY-MM-DD
---

# CHG-REQ-DESK-[MODULO]-[NUM]: [Titulo del Requerimiento]

> Detalle de cambio efimero/tactico vinculado a `REQ-DESK-[MODULO]-[NUM]` en `docs/backlog/pending.md`. Documenta el delta respecto a los documentos vivos funcionales, de diseno y tecnicos, el plan de ejecucion y el plan de pruebas antes de cerrar el requerimiento con `dspec resolve`.

---

## 1. Contexto y Objetivo / Diagnostico (/diagnose)
- **Objetivo del cambio:** Describir el problema a resolver o capacidad a incorporar sin duplicar la especificacion canonica de los documentos vivos.
- **Diagnostico / Causa raiz (si aplica `/diagnose` en `PATCH`):**
  1. Reproduccion determinista del defecto o brecha.
  2. Aislamiento del modulo, flujo (`UF-*`) o caso de uso (`UC-*`) afectado.
  3. Hipotesis verificada de causa raiz.

---

## 2. Impacto en Documentos Vivos (Delta)

| Documento Vivo | Tipo (`UC`/`UF`/`Design`/`Technical`) | Accion (`Enriquecer`/`Crear`/`Sin impacto`) | Detalle del Delta |
| :--- | :--- | :--- | :--- |
| `docs/functional/use-cases/UC-MOD-001.md` | `UC` | `Enriquecer` / `Crear` / `Sin impacto` | Nuevas reglas `[BR-XX]`, contratos OCL o excepciones `[EX-XX]` a incorporar. |
| `docs/functional/user-flows/UF-MOD-001.md` | `UF` | `Enriquecer` / `Crear` / `Sin impacto` | Estados FSM, entradas/salidas o invariantes UI a ajustar. |
| `docs/design/tokens-and-themes.md` | `Design` | `Enriquecer` / `Sin impacto` | Tokens semanticos, densidad o mapeo de tema afectados. |
| `docs/technical/modular-architecture.md` | `Technical` | `Enriquecer` / `Sin impacto` | Fachadas `MOD-*`, persistencia local, ventanas o empaquetado afectados. |

---

## 3. Diseno Tactico y Plan Paso a Paso

```mermaid
flowchart TD
    Diag["1. Diagnostico y lectura de Documentos Vivos"] --> Delta["2. Redaccion de pruebas en rojo y delta de specs"]
    Delta --> Impl["3. Implementacion acotada a Fronteras y Artefactos"]
    Impl --> Sync["4. Enriquecimiento de Documentos Vivos y Pre-Resolve"]
```

1. Preparar pruebas iniciales (*Spec-First* o regresion en rojo) acotadas a `Fronteras y Artefactos`.
2. Implementar los cambios en dominio, persistencia local, ViewModel/Presenter y vista nativa respetando fronteras `MOD-*` y tokens semanticos.
3. Enriquecer los documentos vivos impactados (respetando Rolling Window `<= 3` filas en `## Historial de Revisiones`) y ejecutar `dspec sync && dspec check`.

---

## 4. Plan de Pruebas y Riesgos
- **Pruebas unitarias y de dominio:** Casos nuevos o de regresion que verifican invariantes y excepciones `[EX-XX]`.
- **Pruebas de UI / arquitectura modular:** Verificacion headless/automatizada de FSM, accesibilidad y fronteras `MOD-*`.
- **Riesgos y mitigaciones:** Posibles regresiones en hilos UI, migraciones locales SQLite o compatibilidad multi-OS y su estrategia de contencion.
