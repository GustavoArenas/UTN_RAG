"""Plantillas SQL permitidas para la base operativa (solo `SELECT`, parámetros nombrados).

Reglas (AGENTS.md sección 11):
- Ninguna consulta se arma con texto del usuario ni del LLM: los valores viajan siempre como parámetros
  (`:nombre`). Un parámetro en NULL significa "sin filtro".
- Las únicas partes variables de una consulta (la columna de una agrupación) salen de los diccionarios
  cerrados `*_GROUP_COLUMNS`, que se expanden una sola vez al importar el módulo.
- Las comparaciones de texto no distinguen mayúsculas (`COLLATE NOCASE`).
"""

from __future__ import annotations

# --- Fragmentos comunes (constantes; no contienen datos del usuario) ----------------------------------------

_DEVICE_FROM = """
FROM dispositivos d
JOIN fabricantes fa ON fa.id_fabricante = d.id_fabricante
LEFT JOIN firmware fw ON fw.id_firmware = d.id_firmware
"""

_DEVICE_FILTERS = """
WHERE (:fabricante IS NULL OR fa.nombre = :fabricante COLLATE NOCASE)
  AND (:modelo     IS NULL OR d.modelo = :modelo COLLATE NOCASE)
  AND (:estado     IS NULL OR d.estado = :estado)
  AND (:tecnologia IS NULL OR d.tecnologia = :tecnologia COLLATE NOCASE)
  AND (:ubicacion  IS NULL OR d.ubicacion = :ubicacion COLLATE NOCASE)
"""

_TEST_FROM = """
FROM pruebas p
JOIN dispositivos d ON d.id_dispositivo = p.id_dispositivo
JOIN fabricantes fa ON fa.id_fabricante = d.id_fabricante
LEFT JOIN firmware fw ON fw.id_firmware = p.id_firmware
"""

_TEST_FILTERS = """
  AND (:fabricante      IS NULL OR fa.nombre = :fabricante COLLATE NOCASE)
  AND (:modelo          IS NULL OR d.modelo = :modelo COLLATE NOCASE)
  AND (:resultado       IS NULL OR p.resultado = :resultado)
  AND (:id_dispositivo  IS NULL OR p.id_dispositivo = :id_dispositivo)
  AND (:firmware_version IS NULL OR fw.version = :firmware_version COLLATE NOCASE)
"""

# --- Dispositivos -------------------------------------------------------------------------------------------

LIST_DEVICES = f"""
SELECT d.id_dispositivo, fa.nombre AS fabricante, d.modelo, d.tecnologia, d.numero_serie,
       d.ubicacion, d.estado, d.fecha_alta, fw.version AS firmware_version
{_DEVICE_FROM}
{_DEVICE_FILTERS}
ORDER BY d.id_dispositivo
LIMIT :limit
"""

COUNT_DEVICES = f"""
SELECT COUNT(*) AS cantidad
{_DEVICE_FROM}
{_DEVICE_FILTERS}
"""

# Agrupaciones permitidas para contar dispositivos: clave pública -> expresión SQL fija.
DEVICE_GROUP_COLUMNS = {
    "fabricante": "fa.nombre",
    "modelo": "d.modelo",
    "estado": "d.estado",
    "tecnologia": "d.tecnologia",
    "ubicacion": "COALESCE(d.ubicacion, '(sin dato)')",
    "firmware": "COALESCE(fw.version, '(sin dato)')",
}

COUNT_DEVICES_BY = {
    clave: f"""
SELECT {expresion} AS grupo, COUNT(*) AS cantidad
{_DEVICE_FROM}
{_DEVICE_FILTERS}
GROUP BY 1
ORDER BY cantidad DESC, grupo
"""
    for clave, expresion in DEVICE_GROUP_COLUMNS.items()
}

GET_DEVICE = """
SELECT d.id_dispositivo, fa.nombre AS fabricante, d.modelo, d.tecnologia, d.numero_serie,
       d.ubicacion, d.estado, d.fecha_alta, fw.version AS firmware_version,
       (SELECT p.resultado FROM pruebas p
         WHERE p.id_dispositivo = d.id_dispositivo AND p.tipo_prueba = 'homologacion'
         ORDER BY p.fecha_prueba DESC, p.id_prueba DESC LIMIT 1) AS homologacion_resultado,
       (SELECT p.fecha_prueba FROM pruebas p
         WHERE p.id_dispositivo = d.id_dispositivo AND p.tipo_prueba = 'homologacion'
         ORDER BY p.fecha_prueba DESC, p.id_prueba DESC LIMIT 1) AS homologacion_fecha,
       (SELECT p.rendimiento_kbps FROM pruebas p
         WHERE p.id_dispositivo = d.id_dispositivo AND p.tipo_prueba = 'throughput'
         ORDER BY p.fecha_prueba DESC, p.id_prueba DESC LIMIT 1) AS ultimo_rendimiento_kbps,
       (SELECT p.fecha_prueba FROM pruebas p
         WHERE p.id_dispositivo = d.id_dispositivo AND p.tipo_prueba = 'throughput'
         ORDER BY p.fecha_prueba DESC, p.id_prueba DESC LIMIT 1) AS ultimo_rendimiento_fecha,
       (SELECT COUNT(*) FROM incidentes i
         WHERE i.id_dispositivo = d.id_dispositivo AND i.estado IN ('abierto', 'en_analisis')) AS incidentes_activos
FROM dispositivos d
JOIN fabricantes fa ON fa.id_fabricante = d.id_fabricante
LEFT JOIN firmware fw ON fw.id_firmware = d.id_firmware
WHERE (:id_dispositivo IS NULL OR d.id_dispositivo = :id_dispositivo)
  AND (:numero_serie   IS NULL OR d.numero_serie = :numero_serie COLLATE NOCASE)
"""

# --- Firmware -----------------------------------------------------------------------------------------------

LIST_FIRMWARE = """
SELECT fw.id_firmware, fa.nombre AS fabricante, fw.modelo_compatible, fw.version,
       fw.fecha_lanzamiento, fw.notas, COUNT(d.id_dispositivo) AS dispositivos_instalados
FROM firmware fw
JOIN fabricantes fa ON fa.id_fabricante = fw.id_fabricante
LEFT JOIN dispositivos d ON d.id_firmware = fw.id_firmware
WHERE (:fabricante IS NULL OR fa.nombre = :fabricante COLLATE NOCASE)
  AND (:modelo     IS NULL OR fw.modelo_compatible = :modelo COLLATE NOCASE)
  AND (:version    IS NULL OR fw.version = :version COLLATE NOCASE)
GROUP BY fw.id_firmware
ORDER BY fa.nombre, fw.modelo_compatible, fw.version
"""

# --- Pruebas de homologación --------------------------------------------------------------------------------

LIST_HOMOLOGATION = f"""
SELECT p.id_prueba, d.id_dispositivo, d.numero_serie, fa.nombre AS fabricante, d.modelo,
       fw.version AS firmware_version, p.resultado, p.fecha_prueba, p.observaciones
{_TEST_FROM}
WHERE p.tipo_prueba = 'homologacion'
{_TEST_FILTERS}
ORDER BY p.fecha_prueba DESC, p.id_prueba DESC
LIMIT :limit
"""

HOMOLOGATION_SUMMARY = f"""
SELECT d.modelo, p.resultado, COUNT(*) AS cantidad
{_TEST_FROM}
WHERE p.tipo_prueba = 'homologacion'
{_TEST_FILTERS}
GROUP BY d.modelo, p.resultado
ORDER BY d.modelo, p.resultado
"""

# --- Pruebas de throughput ----------------------------------------------------------------------------------

LIST_THROUGHPUT = f"""
SELECT p.id_prueba, d.id_dispositivo, d.numero_serie, fa.nombre AS fabricante, d.modelo,
       fw.version AS firmware_version, p.rendimiento_kbps, p.resultado, p.fecha_prueba, p.observaciones
{_TEST_FROM}
WHERE p.tipo_prueba = 'throughput'
{_TEST_FILTERS}
  AND (:min_kbps IS NULL OR p.rendimiento_kbps >= :min_kbps)
  AND (:max_kbps IS NULL OR p.rendimiento_kbps <= :max_kbps)
ORDER BY p.fecha_prueba DESC, p.id_prueba DESC
LIMIT :limit
"""

THROUGHPUT_GROUP_COLUMNS = {
    "modelo": "d.modelo",
    "firmware": "COALESCE(fw.version, '(sin dato)')",
    "dispositivo": "d.numero_serie",
}

THROUGHPUT_STATS_BY = {
    clave: f"""
SELECT {expresion} AS grupo, COUNT(*) AS pruebas,
       ROUND(AVG(p.rendimiento_kbps), 2) AS promedio_kbps,
       MIN(p.rendimiento_kbps) AS minimo_kbps, MAX(p.rendimiento_kbps) AS maximo_kbps
{_TEST_FROM}
WHERE p.tipo_prueba = 'throughput'
{_TEST_FILTERS}
GROUP BY 1
ORDER BY grupo
"""
    for clave, expresion in THROUGHPUT_GROUP_COLUMNS.items()
}

# --- Incidentes ---------------------------------------------------------------------------------------------

_INCIDENT_FROM = """
FROM incidentes i
JOIN dispositivos d ON d.id_dispositivo = i.id_dispositivo
JOIN fabricantes fa ON fa.id_fabricante = d.id_fabricante
"""

_INCIDENT_FILTERS = """
WHERE (:fabricante     IS NULL OR fa.nombre = :fabricante COLLATE NOCASE)
  AND (:modelo         IS NULL OR d.modelo = :modelo COLLATE NOCASE)
  AND (:id_dispositivo IS NULL OR i.id_dispositivo = :id_dispositivo)
  AND (:estado         IS NULL OR i.estado = :estado)
  AND (:severidad      IS NULL OR i.severidad = :severidad)
"""

LIST_INCIDENTS = f"""
SELECT i.id_incidente, d.id_dispositivo, d.numero_serie, d.modelo, d.tecnologia, i.severidad,
       i.estado, i.descripcion, i.fecha_apertura, i.fecha_cierre
{_INCIDENT_FROM}
{_INCIDENT_FILTERS}
ORDER BY i.fecha_apertura DESC, i.id_incidente DESC
LIMIT :limit
"""

INCIDENT_GROUP_COLUMNS = {
    "tecnologia": "d.tecnologia",
    "modelo": "d.modelo",
    "severidad": "i.severidad",
    "estado": "i.estado",
}

COUNT_INCIDENTS_BY = {
    clave: f"""
SELECT {expresion} AS grupo, COUNT(*) AS cantidad
{_INCIDENT_FROM}
{_INCIDENT_FILTERS}
GROUP BY 1
ORDER BY cantidad DESC, grupo
"""
    for clave, expresion in INCIDENT_GROUP_COLUMNS.items()
}
