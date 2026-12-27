# Modelo entidad-relación — base operativa (`data/jarvis.sqlite`)

> **Tarea T08 · Integrante 2.** Diseño del modelo de datos operativo. Estado: **validado e implementado** (la base se crea con `src/jarvis/database/sql/0001_inicial.sql`; ver [README del módulo](README.md)). El ADR asociado sigue "Propuesto" hasta que el equipo apruebe los nombres en castellano.

La base es la fuente de información estructurada que consultarán las herramientas SQL del agente (etapa final). Los datos que contendrá son **simulados** y deben ser coherentes con los manuales de `data/manuals/` (ver sección 5).

## 1. Diagrama

Imagen del modelo (misma estructura que el diagrama Mermaid de abajo): [`er-diagram.png`](er-diagram.png)

![Diagrama entidad-relación de jarvis.sqlite](er-diagram.png)

Versión en Mermaid (editable como texto):

```mermaid
erDiagram
    fabricantes ||--o{ firmware     : "publica"
    fabricantes ||--o{ dispositivos : "fabrica"
    firmware    ||--o{ dispositivos : "esta instalado en"
    firmware    ||--o{ pruebas      : "se prueba con"
    dispositivos ||--o{ pruebas     : "es sometido a"
    dispositivos ||--o{ incidentes  : "registra"

    fabricantes {
        INTEGER id_fabricante PK
        TEXT    nombre        UK "NOT NULL"
        TEXT    pais
    }
    firmware {
        INTEGER id_firmware       PK
        INTEGER id_fabricante     FK "NOT NULL"
        TEXT    modelo_compatible    "NOT NULL"
        TEXT    version              "NOT NULL"
        TEXT    fecha_lanzamiento
        TEXT    notas
    }
    dispositivos {
        INTEGER id_dispositivo PK
        INTEGER id_fabricante  FK "NOT NULL"
        INTEGER id_firmware    FK "firmware instalado"
        TEXT    modelo            "NOT NULL"
        TEXT    tecnologia        "NOT NULL"
        TEXT    numero_serie   UK "NOT NULL"
        TEXT    ubicacion
        TEXT    estado            "NOT NULL"
        TEXT    fecha_alta        "NOT NULL"
    }
    pruebas {
        INTEGER id_prueba       PK
        INTEGER id_dispositivo  FK "NOT NULL"
        INTEGER id_firmware     FK "firmware con el que se probó"
        TEXT    tipo_prueba        "homologacion | throughput"
        TEXT    resultado          "NOT NULL"
        REAL    rendimiento_kbps   "solo tipo throughput"
        TEXT    fecha_prueba       "NOT NULL"
        TEXT    observaciones
    }
    incidentes {
        INTEGER id_incidente    PK
        INTEGER id_dispositivo  FK "NOT NULL"
        TEXT    severidad          "NOT NULL"
        TEXT    descripcion        "NOT NULL"
        TEXT    estado             "NOT NULL"
        TEXT    fecha_apertura     "NOT NULL"
        TEXT    fecha_cierre
    }
```

## 2. Entidades y atributos

### `fabricantes`
Empresas que fabrican los módulos y publican su firmware.

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id_fabricante` | INTEGER | PK | Identificador. |
| `nombre` | TEXT | NOT NULL, UNIQUE | Nombre comercial (p. ej. Quectel). |
| `pais` | TEXT | — | País de origen. |

### `firmware`
Versiones de firmware publicadas por un fabricante para un modelo.

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id_firmware` | INTEGER | PK | Identificador. |
| `id_fabricante` | INTEGER | FK → `fabricantes`, NOT NULL | Quién lo publica. |
| `modelo_compatible` | TEXT | NOT NULL | Modelo de módulo al que aplica (p. ej. BC660K-GL). |
| `version` | TEXT | NOT NULL | Cadena de versión tal como figura en la fuente. |
| `fecha_lanzamiento` | TEXT | — | Fecha ISO-8601 (`YYYY-MM-DD`). |
| `notas` | TEXT | — | Observaciones. |
| | | UNIQUE (`id_fabricante`, `modelo_compatible`, `version`) | Evita versiones duplicadas. |

### `dispositivos`
Unidades físicas del inventario simulado del laboratorio.

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id_dispositivo` | INTEGER | PK | Identificador. |
| `id_fabricante` | INTEGER | FK → `fabricantes`, NOT NULL | Fabricante. |
| `id_firmware` | INTEGER | FK → `firmware`, NULL permitido | Firmware instalado actualmente (NULL = desconocido). |
| `modelo` | TEXT | NOT NULL | Modelo (p. ej. BC660K-GL, BC950K-GL). |
| `tecnologia` | TEXT | NOT NULL | Tecnología de acceso (p. ej. NB-IoT). |
| `numero_serie` | TEXT | NOT NULL, UNIQUE | Serie ficticia. |
| `ubicacion` | TEXT | — | Ubicación en el laboratorio. |
| `estado` | TEXT | NOT NULL, CHECK | `activo`, `inactivo`, `en_laboratorio`, `baja`. |
| `fecha_alta` | TEXT | NOT NULL | Fecha ISO-8601. |

### `pruebas`
Resultados de pruebas de homologación y de rendimiento (throughput).

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id_prueba` | INTEGER | PK | Identificador. |
| `id_dispositivo` | INTEGER | FK → `dispositivos`, NOT NULL | Dispositivo probado. |
| `id_firmware` | INTEGER | FK → `firmware`, NULL permitido | Firmware **con el que se ejecutó** la prueba (se conserva aunque el dispositivo se actualice después). |
| `tipo_prueba` | TEXT | NOT NULL, CHECK | `homologacion` o `throughput`. |
| `resultado` | TEXT | NOT NULL, CHECK | `aprobada`, `reprobada`, `pendiente`. |
| `rendimiento_kbps` | REAL | CHECK ≥ 0 | Throughput medido en kbps. Obligatorio si `tipo_prueba = 'throughput'`; NULL si es homologación. |
| `fecha_prueba` | TEXT | NOT NULL | Fecha ISO-8601. |
| `observaciones` | TEXT | — | Notas libres. |

### `incidentes`
Fallas o eventos asociados a un dispositivo.

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `id_incidente` | INTEGER | PK | Identificador. |
| `id_dispositivo` | INTEGER | FK → `dispositivos`, NOT NULL | Dispositivo afectado. |
| `severidad` | TEXT | NOT NULL, CHECK | `baja`, `media`, `alta`, `critica`. |
| `descripcion` | TEXT | NOT NULL | Descripción del incidente. |
| `estado` | TEXT | NOT NULL, CHECK | `abierto`, `en_analisis`, `resuelto`, `cerrado`. |
| `fecha_apertura` | TEXT | NOT NULL | Fecha-hora ISO-8601 en UTC. |
| `fecha_cierre` | TEXT | CHECK ≥ `fecha_apertura` | NULL mientras esté abierto. |

## 3. Relaciones y cardinalidad

| Relación | Cardinalidad | Clave foránea |
|---|---|---|
| fabricante → firmware | 1 a N | `firmware.id_fabricante` |
| fabricante → dispositivos | 1 a N | `dispositivos.id_fabricante` |
| firmware → dispositivos | 1 a N (opcional) | `dispositivos.id_firmware` |
| firmware → pruebas | 1 a N (opcional) | `pruebas.id_firmware` |
| dispositivo → pruebas | 1 a N | `pruebas.id_dispositivo` |
| dispositivo → incidentes | 1 a N | `incidentes.id_dispositivo` |

Reglas de integridad:
- `PRAGMA foreign_keys = ON` en toda conexión.
- No se permite borrar un fabricante, firmware o dispositivo con registros dependientes (`ON DELETE RESTRICT`).
- La coherencia entre filas (el firmware de un dispositivo debe pertenecer a su mismo fabricante y modelo) **no se puede expresar con una restricción simple de SQLite**: la garantizan el seed (T09) y una prueba unitaria (T13).

## 4. Decisiones de diseño

- **Cinco tablas**, según lo acordado. El throughput y la homologación comparten `pruebas`, distinguidos por `tipo_prueba`; no existe una tabla `measurements` aparte.
- **Nombres de tablas y columnas en castellano**, `snake_case`, sin acentos ni eñes. Esto se aparta de `AGENTS.md` §2.3/§11 y se registra en el ADR `docs/decisions/0001-modelo-operativo-sqlite.md`.
- **Unidad del throughput: kbps** (`rendimiento_kbps`). NB-IoT opera con tasas del orden de decenas de kbps; Mbps daría valores fraccionarios poco legibles. Término: *throughput* = rendimiento (tasa de transferencia efectiva), distinto del ancho de banda teórico.
- **Fechas** como TEXT ISO-8601 (SQLite no tiene tipo fecha); timestamps en UTC.
- **Valores enumerados** con `CHECK` en lugar de tablas catálogo, para mantener solo cinco tablas.
- **`tecnologia` vive en `dispositivos`**, de modo que "¿qué tecnología presenta más incidentes?" se resuelve con `JOIN` + `GROUP BY` sin una tabla adicional.
- **Historial de firmware**: `pruebas.id_firmware` conserva con qué firmware se probó, mientras que `dispositivos.id_firmware` solo guarda el actual.

## 5. Coherencia con los manuales de `data/manuals/`

Datos verificados leyendo con PyMuPDF los 11 PDF de `data/manuals/` (portada, modelos y cadenas de firmware; no es una extracción exhaustiva, se completará en T09):

| Dato del modelo | Respaldo en los manuales |
|---|---|
| Fabricante **Quectel** (Quectel Wireless Solutions Co., Ltd.) | Portadas de los manuales Quectel. |
| Modelos **BC660K-GL**, **BC950K-GL** y la placa de evaluación **BC660K-GL-TE-B** (también aparece `BC660K-GL-CN-TE-B`) | AT Commands Manual V1.4 (BC660K-GL & BC950K-GL), Hardware Design V1.5 (2025-06-12), User Guide V1.0. |
| Tecnología **NB-IoT** (NB1, Release 13) | Todos los manuales; documentos de conexión a la red Telecom/Personal Argentina. |
| Versiones de firmware con formato `BC660KGLAAR01A01` y `BC660KGLAAR01A03` | AT Commands Manual V1.0 (2021-01-27) y V1.4 (2024-01-26). Son las únicas cadenas de firmware completas halladas. |
| Existe un comando de prueba de rendimiento (*Throughput Test*) | AT Commands Manual V1.4. |

Nota: el PDF `e20e013d-ea30-45b9-a849-abb177d51969.pdf` es el manual de usuario de la herramienta EPAT (no un manual de módulo) y no aporta modelos ni firmware. Cinco PDF tienen rutas de más de 260 caracteres en esta máquina y no se abren con las rutas largas de Windows; para leerlos hubo que copiarlos a una carpeta corta. Conviene tenerlo presente al construir la ingesta y el seed.

Consecuencias para los datos sintéticos de T09:
- Los fabricantes y modelos se limitarán a lo que los manuales respaldan (hoy: Quectel, NB-IoT). Se agregarán otros solo si aparecen documentados en `data/manuals/`.
- Los números de firmware se tomarán de los manuales; no se inventarán versiones que no figuren allí. Si hace falta una versión ficticia, se marcará como sintética.
- Los valores de throughput serán simulados y plausibles para NB-IoT, y se etiquetarán como sintéticos.

## 6. Fuera de alcance de este modelo

- Tablas documentales (`documents`, `parents`, `children`, `ingestion_runs`): corresponden al repositorio documental (integrante 2 también, pero fuera de T08–T14) y se agregarían en una migración posterior si se acuerda.
- Autenticación, permisos por usuario y escritura desde el agente: la base se consulta en modo solo lectura.
