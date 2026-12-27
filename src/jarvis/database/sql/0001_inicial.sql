-- 0001_inicial.sql — base operativa de JARVIS (T09). Modelo: docs/database/er-diagram.md
-- Se aplica sobre una base vacía. La versión se registra con PRAGMA user_version (ver migrate.py),
-- de modo que no hay una sexta tabla de control. Fechas en TEXT ISO-8601 (UTC).

CREATE TABLE fabricantes (
    id_fabricante INTEGER PRIMARY KEY,
    nombre        TEXT NOT NULL UNIQUE,
    pais          TEXT
);

CREATE TABLE firmware (
    id_firmware       INTEGER PRIMARY KEY,
    id_fabricante     INTEGER NOT NULL REFERENCES fabricantes (id_fabricante) ON DELETE RESTRICT,
    modelo_compatible TEXT NOT NULL,
    version           TEXT NOT NULL,
    fecha_lanzamiento TEXT,
    notas             TEXT,
    UNIQUE (id_fabricante, modelo_compatible, version)
);

CREATE TABLE dispositivos (
    id_dispositivo INTEGER PRIMARY KEY,
    id_fabricante  INTEGER NOT NULL REFERENCES fabricantes (id_fabricante) ON DELETE RESTRICT,
    id_firmware    INTEGER REFERENCES firmware (id_firmware) ON DELETE RESTRICT,  -- firmware instalado; NULL = desconocido
    modelo         TEXT NOT NULL,
    tecnologia     TEXT NOT NULL,
    numero_serie   TEXT NOT NULL UNIQUE,
    ubicacion      TEXT,
    estado         TEXT NOT NULL CHECK (estado IN ('activo', 'inactivo', 'en_laboratorio', 'baja')),
    fecha_alta     TEXT NOT NULL
);

CREATE TABLE pruebas (
    id_prueba        INTEGER PRIMARY KEY,
    id_dispositivo   INTEGER NOT NULL REFERENCES dispositivos (id_dispositivo) ON DELETE RESTRICT,
    id_firmware      INTEGER REFERENCES firmware (id_firmware) ON DELETE RESTRICT,  -- firmware con el que se ejecutó la prueba
    tipo_prueba      TEXT NOT NULL CHECK (tipo_prueba IN ('homologacion', 'throughput')),
    resultado        TEXT NOT NULL CHECK (resultado IN ('aprobada', 'reprobada', 'pendiente')),
    rendimiento_kbps REAL CHECK (rendimiento_kbps IS NULL OR rendimiento_kbps >= 0),
    fecha_prueba     TEXT NOT NULL,
    observaciones    TEXT,
    -- rendimiento_kbps es obligatorio en pruebas throughput y debe ser NULL en homologación
    CHECK ((tipo_prueba = 'throughput') = (rendimiento_kbps IS NOT NULL))
);

CREATE TABLE incidentes (
    id_incidente   INTEGER PRIMARY KEY,
    id_dispositivo INTEGER NOT NULL REFERENCES dispositivos (id_dispositivo) ON DELETE RESTRICT,
    severidad      TEXT NOT NULL CHECK (severidad IN ('baja', 'media', 'alta', 'critica')),
    descripcion    TEXT NOT NULL,
    estado         TEXT NOT NULL CHECK (estado IN ('abierto', 'en_analisis', 'resuelto', 'cerrado')),
    fecha_apertura TEXT NOT NULL,
    fecha_cierre   TEXT,
    CHECK (fecha_cierre IS NULL OR fecha_cierre >= fecha_apertura)
);

CREATE INDEX idx_firmware_fabricante    ON firmware (id_fabricante);
CREATE INDEX idx_dispositivos_fabricante ON dispositivos (id_fabricante);
CREATE INDEX idx_dispositivos_firmware   ON dispositivos (id_firmware);
CREATE INDEX idx_dispositivos_modelo     ON dispositivos (modelo);
CREATE INDEX idx_dispositivos_estado     ON dispositivos (estado);
CREATE INDEX idx_pruebas_dispositivo     ON pruebas (id_dispositivo);
CREATE INDEX idx_pruebas_firmware        ON pruebas (id_firmware);
CREATE INDEX idx_pruebas_tipo            ON pruebas (tipo_prueba);
CREATE INDEX idx_incidentes_dispositivo  ON incidentes (id_dispositivo);
CREATE INDEX idx_incidentes_estado       ON incidentes (estado);
