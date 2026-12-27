# Extracción del piloto

Generado por `python -m jarvis.ingestion.extraction_report`. Procesamiento 100 % local.
Los tokens son una aproximación (4 caracteres por token); el conteo real lo hace el chunking.

## Resultados por documento

### quectel-at-commands-v1-5

- Archivo: `Quectel_BC660K-GL&BC950K-GL_AT_Commands_Manual_V1.5.pdf` (SHA-256 `93259715d075…`)
- Páginas: 166. Segmentos: 127 (124 contenido, 2 índice, 1 portada).
- Encabezados/pies repetidos descartados: 330 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 12.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 1.
  - `5.4. AT+CGDCONT Define PDP Context`: 8831 caracteres (~2207 tokens), págs. 51-55

### quectel-mqtt-v1-2

- Archivo: `Quectel_BC660K-GL&BC950K-GL_MQTT_Application_Note_V1.2.pdf` (SHA-256 `17495ae84e16…`)
- Páginas: 34. Segmentos: 28 (25 contenido, 2 índice, 1 portada).
- Encabezados/pies repetidos descartados: 66 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 2.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 1.
  - `3.3.1. AT+QMTCFG Configure Optional Parameters of MQTT`: 9181 caracteres (~2295 tokens), págs. 10-16

### quectel-psm-v1-0

- Archivo: `Quectel_BC660K-GL&BC950K-GL_PSM_Application_Note_V1.0.pdf` (SHA-256 `2313e5a05ae1…`)
- Páginas: 18. Segmentos: 20 (16 contenido, 3 índice, 1 portada).
- Encabezados/pies repetidos descartados: 34 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 3.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 0.

### quectel-network-searching-v1-1

- Archivo: `Quectel_BC660K-GL&BC950K-GL_Network_Searching_Scheme_Introduction_V1.1.pdf` (SHA-256 `3e3feb6ce0fd…`)
- Páginas: 21. Segmentos: 25 (21 contenido, 3 índice, 1 portada).
- Encabezados/pies repetidos descartados: 40 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 0.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 0.

### quectel-http-s-v1-1

- Archivo: `Quectel_BC660K-GL&BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf` (SHA-256 `64f39052c1c0…`)
- Páginas: 32. Segmentos: 37 (34 contenido, 2 índice, 1 portada).
- Encabezados/pies repetidos descartados: 62 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 7.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 0.

### quectel-coap-v1-1

- Archivo: `Quectel_BC660K-GL&BC950K-GL_CoAP_Application_Note_V1.1.pdf` (SHA-256 `e13afbb0ba33…`)
- Páginas: 32. Segmentos: 24 (21 contenido, 2 índice, 1 portada).
- Encabezados/pies repetidos descartados: 62 bloques.
- Títulos del índice no localizados en la página: 0.
- Segmentos de contenido con menos de 40 caracteres (solo título; el contenido está en subsecciones): 4.
- Segmentos que superan ~1600 tokens (T3 debe subdividirlos): 0.

## Limitaciones conocidas (a revisar con muestra visual antes de indexar)

- Las tablas se extraen como texto en orden de lectura; no se verificó fila por fila que las columnas queden alineadas (AGENTS.md 6.3).
- El PDF parte algunos parámetros con un salto de línea (`<h` y `ost_name>`). Se unen solo los parámetros entre `<` y `>` sin espacios dentro del mismo bloque. Cuando la continuación cae en otra celda de una tabla (por ejemplo `<TCP_conn` y `ectID>` en `AT+QMTCFG`) no se une: unirlo exigiría inferir la estructura de la tabla.
- El subrayado que marca el valor por defecto de un parámetro (por ejemplo el `0` de «0 Text mode») no existe en el texto extraído. Esa información se pierde salvo que el texto diga «Default value».
- En párrafos justificados algunas palabras quedan una por línea. No cambia las palabras, pero conviene normalizarlo al segmentar.
- Los PDF numeran algunos títulos sin que el número exista como texto; el título conserva el número del marcador.
- La numeración impresa en el pie difiere de la página física (por ejemplo, la página física 23 dice «22 / 165»). Los rangos del informe usan la página física, base 1.
- Las figuras y diagramas no aportan texto; no se hizo OCR ni análisis visual.
