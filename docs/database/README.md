# Módulo SQL — base operativa y herramientas del agente

> **Integrante 2 · tareas T08–T14.** Este módulo es la fuente de información estructurada de JARVIS y las herramientas de solo lectura que el agente usará para consultarla.

## 1. Qué es y qué no es

- Una base SQLite (`data/jarvis.sqlite`) con inventario, firmware, pruebas de homologación y throughput, e incidentes de módulos NB-IoT.
- Siete herramientas de *function calling* (con esquemas JSON y respuestas JSON) para que un LLM consulte esa base sin escribir SQL.
- **Los datos son simulados.** Son coherentes con los manuales de `data/manuals/`, pero ninguna fila corresponde a un equipo real. Los números de serie empiezan con `SIM-` y las observaciones con `[SINTÉTICO]`.
- **No está conectado al pipeline de la preentrega.** `config/rag.yaml` tiene `operational_sql: false` y `AGENTS.md` pide que la preentrega no lea el inventario. Las herramientas quedan listas; conectarlas al agente (LangGraph) es del integrante 3 en la etapa final.

Documentos relacionados: [diagrama entidad-relación](er-diagram.md) (con imagen [`er-diagram.png`](er-diagram.png)) y [ADR 0001](../decisions/0001-modelo-operativo-sqlite.md).

## 2. Inicio rápido

Requisitos: Python 3.11 o superior con `pydantic` y `pyyaml` (ya declarados en `pyproject.toml`). `pytest` para las pruebas.

```bash
# Construir la base (desde la carpeta src/). Sin --force no sobrescribe una base existente.
cd src
python -m jarvis.database.build            # crea ../data/jarvis.sqlite
python -m jarvis.database.build --force    # la reconstruye desde cero

# Ejecutar las pruebas (desde la raíz del repositorio)
python -m pytest tests/unit/database -q
```

En PowerShell, para ejecutar desde la raíz sin `cd`: `$env:PYTHONPATH = "src"; python -m jarvis.database.build`.

Uso desde Python:

```python
from jarvis.database import connect
from jarvis.database import inventory_repository as repo
from jarvis.database.tools import execute_tool

conn = connect(read_only=True)                         # conexión de solo lectura
repo.count_devices(conn, modelo="BC660K-GL")           # -> 10
conn.close()

execute_tool("count_devices", {"group_by": "modelo"})  # sobre JSON (ver sección 5)
```

## 3. Archivos del módulo

| Ruta | Para qué sirve |
|---|---|
| `src/jarvis/database/sql/0001_inicial.sql` | Crea las 5 tablas, claves foráneas, restricciones `CHECK` e índices. |
| `src/jarvis/database/connection.py` | `connect()`: claves foráneas activas; `read_only=True` abre con `mode=ro` y `query_only`. |
| `src/jarvis/database/migrate.py` | Aplica las migraciones en orden; la versión se guarda en `PRAGMA user_version`. |
| `src/jarvis/database/seed.py` | Carga el seed y valida la coherencia entre filas. |
| `src/jarvis/database/build.py` | Comando que arma la base en un archivo temporal, la verifica y recién entonces reemplaza el destino. |
| `docs/database/jarvis.ossie.yaml` | Modelo semántico de las 5 tablas en formato Apache Ossie (datasets, campos, relaciones y métricas). |
| `data/fixtures/operational_seed.json` | Los datos sintéticos y, en `_meta`, de qué manual sale cada dato. |
| `src/jarvis/database/queries.py` | Las 21 plantillas SQL (solo `SELECT`, parámetros nombrados). |
| `src/jarvis/database/inventory_repository.py` | Funciones de consulta con validación de parámetros. |
| `src/jarvis/database/schemas.py` | Modelos Pydantic de entrada, de salida y del sobre de respuesta. |
| `src/jarvis/database/security.py` | Solo lectura, comprobador de `SELECT`, tiempo máximo y tope de filas. |
| `src/jarvis/database/tools.py` | Herramientas de function calling, especificaciones y ejecución. |
| `tests/unit/database/` | 233 pruebas del módulo. |

La carpeta de migraciones se llama `sql/` (y no `migrations/`) porque la ruta completa del repositorio es larga y con ese nombre un archivo superaba los 260 caracteres que admite Windows.

## 4. Tablas

Detalle completo de columnas, tipos y restricciones: [er-diagram.md](er-diagram.md). Nombres de tablas y columnas en castellano (decisión registrada en el ADR 0001); el código Python va en inglés.

| Tabla | Filas | Qué guarda | Relaciones |
|---|---:|---|---|
| `fabricantes` | 1 | Quectel (China). | 1 fabricante → N firmware y N dispositivos. |
| `firmware` | 2 | `BC660KGLAAR01A01` y `BC660KGLAAR01A03`, para BC660K-GL. | 1 firmware → N dispositivos y N pruebas. |
| `dispositivos` | 20 | 10 BC660K-GL, 4 BC660K-GL-TE-B y 6 BC950K-GL. | 1 dispositivo → N pruebas y N incidentes. |
| `pruebas` | 39 | 20 de homologación y 19 de throughput. | Pertenece a un dispositivo y (opcional) a un firmware. |
| `incidentes` | 12 | Fallas asociadas a un dispositivo. | Pertenece a un dispositivo. |

**Valores permitidos** (controlados por `CHECK` y por los esquemas Pydantic):

| Campo | Valores |
|---|---|
| `dispositivos.estado` | `activo`, `inactivo`, `en_laboratorio`, `baja` |
| `pruebas.tipo_prueba` | `homologacion`, `throughput` |
| `pruebas.resultado` | `aprobada`, `reprobada`, `pendiente` |
| `incidentes.severidad` | `baja`, `media`, `alta`, `critica` |
| `incidentes.estado` | `abierto`, `en_analisis`, `resuelto`, `cerrado` |

**Reglas de integridad:** claves foráneas siempre activas; `ON DELETE RESTRICT` (no se borra un registro con dependientes); `rendimiento_kbps` es obligatorio en pruebas `throughput` y debe ser NULL en `homologacion`; `fecha_cierre` no puede ser anterior a `fecha_apertura`. La coherencia entre filas que SQLite no puede expresar (el firmware de un dispositivo debe ser de su fabricante y modelo, las fechas deben ser posteriores al alta, el rendimiento no puede superar el máximo del módulo) la valida `seed.validate_seed`.

### Coherencia de los datos con los manuales

| Dato | Respaldo en `data/manuals/` |
|---|---|
| Fabricante Quectel | Portadas de los manuales Quectel. |
| Modelos BC660K-GL, BC950K-GL y placa BC660K-GL-TE-B | AT Commands Manual V1.4, Hardware Design V1.5, User Guide V1.0. |
| Solo dos versiones de firmware | Son las únicas cadenas halladas, en los ejemplos de respuesta del AT Commands Manual (V1.0 y V1.4). `fecha_lanzamiento` queda en NULL porque los manuales no la informan. |
| Dispositivos BC950K-GL con `id_firmware` NULL | Los manuales no documentan una cadena de firmware para ese modelo; no se inventa. |
| Throughput medido con `AT+QIPERF` | AT Commands Manual V1.4, sección 7.13. |
| Máximo de subida 158,5 kbps | Hardware Design V1.5 (multi-tone). Ningún valor simulado lo supera (rango real: 6,2 a 41,6 kbps). |
| Banda 28 y APN `nbiot.personal.com.ar` | Documentos de conexión a Telecom/Personal AR. |

Las pruebas de homologación son criterios de aceptación de laboratorio simulados (registro en red y conexión de datos): los manuales no describen un proceso de certificación formal.

## 5. Herramientas para el agente

### 5.1 Catálogo

| Herramienta | Para qué sirve | Parámetros (todos opcionales salvo indicación) |
|---|---|---|
| `list_devices` | Lista dispositivos con firmware instalado. | `fabricante`, `modelo`, `estado`, `tecnologia`, `ubicacion`, `limit` |
| `count_devices` | Cuenta dispositivos; con `group_by`, cuenta por grupo. | filtros de arriba + `group_by` (`fabricante`, `modelo`, `estado`, `tecnologia`, `ubicacion`, `firmware`) |
| `get_device_status` | Ficha: firmware, última homologación, último throughput e incidentes activos. | `id_dispositivo` **o** `numero_serie` (uno es obligatorio) |
| `list_firmware_versions` | Versiones y cuántos dispositivos las tienen. | `fabricante`, `modelo`, `version` |
| `get_homologation_status` | Pruebas de homologación; con `resumen=true`, conteo por modelo y resultado. | `fabricante`, `modelo`, `resultado`, `id_dispositivo`, `firmware_version`, `limit`, `resumen` |
| `get_throughput_results` | Throughput en kbps; con `group_by`, promedio, mínimo y máximo. | filtros + `min_kbps`, `max_kbps`, `limit`, `group_by` (`modelo`, `firmware`, `dispositivo`) |
| `get_incidents` | Incidentes; con `group_by`, conteo por grupo. | `fabricante`, `modelo`, `id_dispositivo`, `estado`, `severidad`, `limit`, `group_by` (`tecnologia`, `modelo`, `severidad`, `estado`) |

Reglas comunes:
- Los textos (`fabricante`, `modelo`, `ubicacion`, versiones, número de serie) no distinguen mayúsculas, y la comparación es **exacta**: `modelo="BC660K-GL"` no incluye `BC660K-GL-TE-B`. Para ver todos los modelos, agrupar con `group_by="modelo"`.
- Un parámetro en `null` equivale a "sin filtro". `limit` va de 1 a 200 (50 por defecto).
- Algunas combinaciones son incompatibles y se rechazan (por ejemplo `resumen=true` con `limit`, o `group_by` con `limit`).

### 5.2 Sobre de respuesta

Toda ejecución devuelve un diccionario JSON; nunca lanza excepciones por entradas del LLM.

```jsonc
// Éxito
{ "ok": true, "tool": "count_devices", "filas": 3, "datos": [ ... ],
  "fuente": { "tipo": "sqlite", "base": "jarvis.sqlite", "sintetico": true,
              "nota": "Datos operativos simulados; no provienen de los manuales PDF." } }

// Registro inexistente: ok=true, sin datos y con un mensaje
{ "ok": true, "tool": "get_device_status", "filas": 0, "datos": null, "fuente": { ... },
  "mensaje": "No existe un registro con los datos indicados." }

// Error
{ "ok": false, "tool": "list_devices",
  "error": { "tipo": "parametro_invalido",
             "mensaje": "estado: valor no permitido (admitidos: 'activo', 'inactivo', 'en_laboratorio' o 'baja')" } }
```

| `error.tipo` | Cuándo ocurre |
|---|---|
| `herramienta_desconocida` | El nombre no existe. |
| `parametro_invalido` | Falló la validación (campo desconocido, tipo, rango, valor no permitido, combinación incompatible, JSON roto). |
| `conexion_no_segura` | Se pasó una conexión con permiso de escritura. |
| `base_no_disponible` | No existe `data/jarvis.sqlite`. |
| `tiempo_agotado` | La consulta superó los 5 segundos. |
| `error_base_de_datos` | Falla interna de SQLite (el detalle no se expone). |
| `respuesta_invalida` | La base devolvió algo que no cumple el formato esperado. |

El campo `fuente.sintetico` existe para que el agente nunca atribuya un dato de esta base a un manual PDF (`AGENTS.md` §11).

### 5.3 Integración con un LLM

Las especificaciones son neutrales y se adaptan al formato de cada proveedor:

| Función | Formato |
|---|---|
| `get_tool_specs()` | `[{"name", "description", "parameters": <JSON Schema>}]` |
| `to_openai_tools()` | OpenAI y Ollama |
| `to_anthropic_tools()` | Anthropic (`input_schema`) |
| `to_gemini_declarations()` | Gemini (`function_declarations`, sin `additionalProperties`) |

El JSON Schema se genera a partir de los mismos modelos Pydantic que validan la entrada, así que la especificación y la validación no se desalinean. Esquema de ejemplo (`list_devices`, resumido):

```json
{ "name": "list_devices",
  "parameters": { "type": "object", "additionalProperties": false, "required": [],
    "properties": {
      "modelo": { "type": "string", "minLength": 1, "maxLength": 100, "description": "Modelo exacto del dispositivo ..." },
      "estado": { "type": "string", "enum": ["activo", "inactivo", "en_laboratorio", "baja"] },
      "limit":  { "type": "integer", "minimum": 1, "maximum": 200 } } } }
```

Ciclo típico (independiente del proveedor):

```python
import json
from jarvis.database.tools import execute_tool, to_openai_tools

tools = to_openai_tools()                      # se pasan al LLM junto con la pregunta
# ... el LLM responde con una llamada: nombre + argumentos (dict o texto JSON) ...
result = execute_tool(call_name, call_arguments)   # abre su propia conexión de solo lectura
tool_message = json.dumps(result, ensure_ascii=False)  # se devuelve al LLM como resultado de la herramienta
```

`execute_tool_json(...)` hace la serialización directamente. Si ya hay una conexión, se puede pasar con `conn=` (debe ser de solo lectura) o indicar otra base con `db_path=`.

## 6. Funciones del repositorio

Las herramientas se apoyan en `inventory_repository.py`, que también puede usarse directamente. Todas reciben una conexión, devuelven listas de diccionarios con columnas en castellano y lanzan `QueryError` ante un parámetro inválido.

| Función | Devuelve |
|---|---|
| `list_devices(conn, fabricante, modelo, estado, tecnologia, ubicacion, limit)` | Dispositivos filtrados. |
| `count_devices(conn, ...mismos filtros)` | Un entero. |
| `count_devices_by(conn, group_by, ...filtros)` | `[{"grupo", "cantidad"}]` |
| `get_device(conn, id_dispositivo=None, numero_serie=None)` | Ficha o `None` si no existe. |
| `list_firmware_versions(conn, fabricante, modelo, version)` | Versiones con `dispositivos_instalados`. |
| `list_homologation_results(conn, fabricante, modelo, resultado, id_dispositivo, firmware_version, limit)` | Pruebas de homologación, más recientes primero. |
| `summarize_homologation(conn, fabricante, modelo, firmware_version)` | `[{"modelo", "resultado", "cantidad"}]` |
| `list_throughput_results(conn, ..., min_kbps, max_kbps, limit)` | Pruebas de throughput. |
| `throughput_stats_by(conn, group_by, fabricante, modelo, firmware_version)` | Promedio, mínimo y máximo por grupo. |
| `list_incidents(conn, fabricante, modelo, id_dispositivo, estado, severidad, limit)` | Incidentes, más recientes primero. |
| `count_incidents_by(conn, group_by, ...filtros)` | `[{"grupo", "cantidad"}]` |

## 7. Ejemplos de consultas

Resultados obtenidos contra la base actual.

| Pregunta | Herramienta y argumentos | Resultado |
|---|---|---|
| ¿Cuántos dispositivos hay? | `count_devices {}` | 20 |
| ¿Cuántos módulos BC660K-GL tenemos? | `count_devices {"modelo": "BC660K-GL"}` | 10 (las 4 placas TE-B se cuentan aparte) |
| ¿Cuántos dispositivos hay de cada modelo? | `count_devices {"group_by": "modelo"}` | BC660K-GL 10, BC950K-GL 6, BC660K-GL-TE-B 4 |
| ¿Qué firmware tiene el dispositivo `SIM-BC660K-0005`? | `get_device_status {"numero_serie": "SIM-BC660K-0005"}` | `BC660KGLAAR01A03` |
| ¿Qué versiones de firmware hay y cuántos equipos las usan? | `list_firmware_versions {}` | A01: 5 equipos, A03: 9 equipos (6 dispositivos no tienen firmware informado) |
| ¿Qué dispositivos reprobaron la homologación? | `get_homologation_status {"resultado": "reprobada"}` | Dispositivos 9 y 4 |
| ¿Cuántas homologaciones hay por resultado y modelo? | `get_homologation_status {"resumen": true}` | BC660K-GL: 8 aprobadas y 2 reprobadas; TE-B: 4 aprobadas; BC950K-GL: 5 aprobadas y 1 pendiente |
| ¿Qué pruebas quedaron por debajo de 10 kbps? | `get_throughput_results {"max_kbps": 10}` | Dispositivo 8 (6,2 kbps) y 16 (9,1 kbps) |
| ¿Cuál es el throughput promedio por modelo? | `get_throughput_results {"group_by": "modelo"}` | BC660K-GL 23,11; TE-B 35,70; BC950K-GL 14,90 (kbps) |
| ¿Qué incidentes siguen abiertos? | `get_incidents {"estado": "abierto"}` | Incidentes 11 (dispositivo 20) y 6 (dispositivo 15), ambos de severidad alta |
| ¿Qué tecnología presenta más incidentes? | `get_incidents {"group_by": "tecnologia"}` | NB-IoT: 12 (es la única tecnología de la base) |
| ¿Qué estado tiene el dispositivo 9999? | `get_device_status {"id_dispositivo": 9999}` | `datos: null` con un mensaje de que no existe |

Salida real de `get_device_status {"id_dispositivo": 5}` (el sobre `fuente` se omite aquí):

```json
{ "ok": true, "tool": "get_device_status", "filas": 1,
  "datos": { "id_dispositivo": 5, "fabricante": "Quectel", "modelo": "BC660K-GL", "tecnologia": "NB-IoT",
             "numero_serie": "SIM-BC660K-0005", "ubicacion": "Laboratorio IoT - Banco B", "estado": "activo",
             "fecha_alta": "2025-04-07", "firmware_version": "BC660KGLAAR01A03",
             "homologacion_resultado": "aprobada", "homologacion_fecha": "2025-04-14",
             "ultimo_rendimiento_kbps": 25.1, "ultimo_rendimiento_fecha": "2025-08-20",
             "incidentes_activos": 0 } }
```

Salida real de `get_throughput_results {"group_by": "modelo"}` (`datos`, resumido):

```json
[ { "grupo": "BC660K-GL",      "pruebas": 10, "promedio_kbps": 23.11, "minimo_kbps": 6.2,  "maximo_kbps": 35.2 },
  { "grupo": "BC660K-GL-TE-B", "pruebas": 4,  "promedio_kbps": 35.7,  "minimo_kbps": 29.4, "maximo_kbps": 41.6 } ]
```

Equivalente en SQL de la primera consulta de `count_devices` con filtros (plantilla fija de `queries.py`; los valores nunca se concatenan, viajan como parámetros `:fabricante`, `:modelo`, etc.):

```sql
SELECT COUNT(*) AS cantidad
FROM dispositivos d
JOIN fabricantes fa ON fa.id_fabricante = d.id_fabricante
LEFT JOIN firmware fw ON fw.id_firmware = d.id_firmware
WHERE (:fabricante IS NULL OR fa.nombre = :fabricante COLLATE NOCASE)
  AND (:modelo     IS NULL OR d.modelo = :modelo COLLATE NOCASE)
  AND (:estado     IS NULL OR d.estado = :estado)
  AND (:tecnologia IS NULL OR d.tecnologia = :tecnologia COLLATE NOCASE)
  AND (:ubicacion  IS NULL OR d.ubicacion = :ubicacion COLLATE NOCASE);
```

Ejemplos de entradas rechazadas (todas devuelven `ok: false`):

| Entrada | Motivo |
|---|---|
| `list_devices {"estado": "roto"}` | `estado: valor no permitido (admitidos: ...)` |
| `list_devices {"limit": "5"}` | `limit: tipo de dato incorrecto (se esperaba entero)` |
| `list_devices {"sql": "SELECT * FROM pruebas"}` | `sql: parámetro desconocido` |
| `count_devices {"group_by": "modelo; DROP TABLE x"}` | `group_by: valor no permitido` |
| `get_device_status {}` | `indicar id_dispositivo o numero_serie` |
| `get_throughput_results {"min_kbps": 50, "max_kbps": 10}` | `min_kbps no puede ser mayor que max_kbps` |
| `list_devices {"fabricante": "Quectel' OR 1=1 --"}` | Se acepta como texto y devuelve 0 filas: nunca se interpreta como SQL |

## 8. Seguridad

Ninguna capa depende de que el LLM "se porte bien":

1. **Sin SQL libre.** El LLM solo elige una herramienta y parámetros; la consulta es siempre una plantilla fija con parámetros nombrados. Lo único variable (la columna de una agrupación) sale de un diccionario cerrado.
2. **Entrada estricta (Pydantic).** Se rechazan parámetros desconocidos, conversiones de tipo (`"5"` no es un entero), booleanos como números, `NaN` e infinitos, texto vacío, de más de 100 caracteres o con caracteres de control, ids fuera de rango y combinaciones incompatibles.
3. **Comprobador `SELECT`.** Cada sentencia debe ser un único `SELECT` sin `INSERT`, `UPDATE`, `DELETE`, `DROP`, `PRAGMA`, `ATTACH` y similares (ignora esas palabras dentro de textos y comentarios).
4. **Conexión de solo lectura.** `mode=ro`, `PRAGMA query_only` y un *authorizer* de SQLite que deniega todo salvo lecturas. `execute_tool` rechaza conexiones con permiso de escritura.
5. **Límites.** Consulta cortada a los 5 s, máximo 1000 filas leídas y `limit` máximo 200.
6. **Salida validada.** Lo que devuelve la base se valida con modelos Pydantic antes de entregarse al LLM.
7. **Errores sin fugas.** Los mensajes indican campo y motivo, no repiten el texto recibido ni exponen el detalle interno de SQLite.

## 9. Pruebas

```bash
python -m pytest tests/unit/database -q       # 233 pruebas, sin red ni claves, ~2 s
python -m pytest -q                            # toda la suite del repositorio
```

| Archivo | Cubre |
|---|---|
| `test_db_schema.py` | Tablas, migraciones, restricciones de la base, seed coherente con los manuales, construcción. |
| `test_db_queries.py` | Consultas correctas, registros inexistentes, parámetros inválidos, inyección SQL. |
| `test_db_tools.py` | Herramientas, esquemas JSON, formatos de proveedor, errores y validación de salida. |
| `test_db_security.py` | Bloqueo de escritura, comprobador `SELECT`, tiempo máximo y tope de filas. |

Las pruebas usan siempre una base temporal; nunca modifican `data/jarvis.sqlite`. Varias comprueban valores concretos del seed (por ejemplo 20 dispositivos): si se cambia el seed hay que actualizarlas.

## 10. Limitaciones y decisiones abiertas

- **Datos simulados.** No usar estos números como resultados reales. En particular, el promedio de throughput por firmware (A03 29,0 kbps frente a A01 23,6 kbps) sale de datos inventados y no permite concluir que un firmware rinda más.
- **Una sola tecnología y un solo fabricante.** Es lo único que respaldan los manuales; "qué tecnología tiene más incidentes" devuelve siempre NB-IoT.
- **Modelo exacto.** No hay búsqueda por prefijo: `BC660K-GL` y `BC660K-GL-TE-B` son modelos distintos.
- **Desvío de `AGENTS.md`.** Los nombres de tablas y columnas en castellano contradicen §2.3 y §11 (que piden inglés). Está registrado en el ADR 0001 como "Propuesto"; falta la aprobación de los otros tres integrantes por PR.
- **Rutas largas en Windows.** La raíz del repositorio ocupa 209 caracteres; algunos archivos quedan a pocos caracteres del límite de 260 (y cinco PDF de `data/manuals/` lo superan). Conviene mover el proyecto a una ruta corta.
- **Instalación del paquete.** Si se instala sin `-e`, `pyproject.toml` necesitaría `package-data` para incluir `sql/*.sql`. Hoy funciona con `pythonpath = ["src"]` y con `pip install -e .`.
- **`.gitignore`.** `data/jarvis.sqlite` no está ignorado; `AGENTS.md` §4.2 dice que los SQLite no se fusionan por Git. Pendiente decidir si se versiona como copia de entrega o se ignora y se reconstruye con el comando de la sección 2.
- **Dependencia opcional.** Una prueba usa `jsonschema` para validar los esquemas; si no está instalado, se omite.
