# Chunking padre/hijo del piloto

Generado por `python -m jarvis.ingestion.chunking_report`. Procesamiento 100 % local.
Objetivos (config/rag.yaml): padre 1600 tokens, hijo 400, solapamiento 60.
Los tokens son una aproximación de 4 caracteres por token, no el conteo del modelo.

## Totales

- Documentos: 6. Padres: 215. Hijos: 325.
- Tokens por padre: mín 11 · mediana 261 · p95 938 · máx 1573.
- Tokens por hijo (aprox.): mín 11 · mediana 241 · p95 387 · máx 397.
- Hijos con algún identificador AT: 218.

## Por documento

| documento | versión | padres | hijos | omitidos | secciones subdivididas |
|---|---|---:|---:|---:|---:|
| quectel-at-commands-v1-5 | 1.5 | 113 | 175 | 15 | 1 |
| quectel-mqtt-v1-2 | 1.2 | 24 | 41 | 5 | 1 |
| quectel-psm-v1-0 | 1.0 | 13 | 18 | 7 | 0 |
| quectel-network-searching-v1-1 | 1.1 | 21 | 24 | 4 | 0 |
| quectel-http-s-v1-1 | 1.1 | 27 | 37 | 10 | 0 |
| quectel-coap-v1-1 | 1.1 | 17 | 30 | 7 | 0 |

## Secciones subdivididas en varios padres

- `quectel-at-commands-v1-5`: 5.4. AT+CGDCONT Define PDP Context
- `quectel-mqtt-v1-2`: 3.3.1. AT+QMTCFG Configure Optional Parameters of MQTT

## Omitidos (no se indexan)

- `quectel-at-commands-v1-5`: {'front_matter': 1, 'toc': 2, 'sin_contenido': 12}
- `quectel-mqtt-v1-2`: {'front_matter': 1, 'toc': 2, 'sin_contenido': 2}
- `quectel-psm-v1-0`: {'front_matter': 1, 'toc': 3, 'sin_contenido': 3}
- `quectel-network-searching-v1-1`: {'front_matter': 1, 'toc': 3}
- `quectel-http-s-v1-1`: {'front_matter': 1, 'toc': 2, 'sin_contenido': 7}
- `quectel-coap-v1-1`: {'front_matter': 1, 'toc': 2, 'sin_contenido': 4}

## Avisos

Ninguno.

## Muestra documento → hijo → padre (Fase 1)

Identificador buscado: `AT+QMTOPEN`
- Documento: `quectel-mqtt-v1-2` (versión 1.2)
- Hijo `quectel-mqtt-v1-2:p0009-88bfcded:c00-feae3d46`: páginas 16-17, posición 0, ~298 tokens
  - texto: «3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client This command opens a network connection for an MQTT client. AT+QMTOPEN Open a Network Connection for MQTT Client Test Command AT+QMTOPEN=? Response +QMTOPEN: (range of supported <TCP_connectID>s),<host_name>,(range of su…»
- Padre `quectel-mqtt-v1-2:p0009-88bfcded`: sección «3 MQTT AT Commands > 3.3. Description of MQTT Related AT Commands > 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client», páginas 16-17, 298 tokens
  - hijos de este padre: 1
- Lo que se enviaría a generar: el texto completo del padre (no el hijo).
