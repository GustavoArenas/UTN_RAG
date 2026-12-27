# ADR 0001 — Modelo de datos operativo en SQLite

- **Estado:** Propuesto (pendiente de aprobación de los cuatro integrantes)
- **Responsable:** Integrante 2
- **Tarea:** T08
- **Fecha:** 2026-12-20

## Contexto

El agente necesita consultar información estructurada (inventario, firmware, pruebas de homologación y throughput, incidentes) mediante herramientas SQL de solo lectura. `AGENTS.md` §11 propone las tablas `devices`, `incidents` y `measurements` en inglés (§2.3 pide nombres de tablas en inglés). El backlog (`Tareas por integrante.txt`, T08) pide relaciones entre dispositivos, fabricantes, firmware, pruebas e incidentes.

## Decisión

1. La base operativa es `data/jarvis.sqlite`.
2. Tiene cinco tablas: `fabricantes`, `dispositivos`, `firmware`, `pruebas` e `incidentes`. El detalle de columnas, claves y restricciones está en `docs/database/er-diagram.md`.
3. **Los nombres de tablas y columnas están en castellano** (`snake_case`, sin acentos). El código Python (funciones, clases, variables) sigue en inglés según `AGENTS.md` §2.3.
4. Homologación y throughput comparten la tabla `pruebas` (`tipo_prueba`); no hay tabla `measurements`. El throughput se guarda en `rendimiento_kbps`.
5. Los valores enumerados se controlan con `CHECK`, no con tablas catálogo.
6. Los datos son simulados y coherentes con `data/manuals/`; se etiquetan como sintéticos.
7. Las herramientas SQL se dejan disponibles, pero no se conectan al pipeline de preentrega (`operational_sql: false`). La integración con el agente es del integrante 3 en la etapa final.

## Desvío respecto de `AGENTS.md`

Se aparta de §2.3 (nombres de tablas en inglés) y de §11 (`devices`, `incidents`, `measurements`). Esta decisión debe ser aceptada por los otros tres integrantes mediante PR; hasta entonces el esquema es una propuesta. Si el equipo la rechaza, solo cambian los nombres en las migraciones y consultas, no la estructura.

## Alternativas consideradas

- **Nombres en inglés y tabla `measurements` aparte** (lo que dice `AGENTS.md`): más alineado con el acuerdo, descartado por indicación del integrante 2 para facilitar la lectura de la base en la defensa.
- **Tablas catálogo** para estado, severidad y tecnología: más normalizado, pero amplía el modelo a más de cinco tablas sin necesidad en una PoC.
- **Throughput en Mbps:** descartado; NB-IoT trabaja con tasas del orden de kbps.

## Consecuencias

- Los consumidores (integrantes 3 y 4) verán nombres de columnas en castellano en las respuestas JSON de las herramientas.
- La coherencia entre filas (firmware del dispositivo vs. fabricante y modelo) se valida en el seed y en pruebas, no con restricciones de SQLite.
- Si se agregan tablas documentales o de otro tipo, se hará en una migración posterior con su propio ADR.
