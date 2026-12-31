# Recuperación sobre el piloto: BM25 + RRF y re-ranking

Generado por `python -m jarvis.retrieval.ranking_report --rerank`.

**Alcance.** Solo vía léxica (BM25) fusionada con RRF y, si se indica, re-ranking con `BAAI/bge-reranker-v2-m3`.
**Falta la vía densa** (embeddings): requiere clave y aprobación externa explícita del piloto. Por eso este informe todavía **no** muestra el «ranking antes» (solo denso) que pide la consigna en la Fase 2.
Las consultas son de demostración y no tienen un resultado esperado fijado.

## `AT+QMTOPEN`

- Identificadores detectados: ['AT+QMTOPEN'].
- Padres rescatados por identificador exacto: 0.

| # | BM25 + RRF | + re-ranking (score) |
|---:|---|---|
| 1 | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client (0.99) |
| 2 | 6.1. Example of MQTT Operation Without SSL | 6.1. Example of MQTT Operation Without SSL (0.95) |
| 3 | 14.2. MQTT Related Commands | 2 MQTT Data Interaction (0.95) |
| 4 | 2 MQTT Data Interaction | 6.2. Example of MQTT Operation with SSL (0.94) |
| 5 | 6.2. Example of MQTT Operation with SSL | 5.1. +QMTSTAT URC to Indicate State Change in MQTT Link Lay… (0.90) |

## `¿Qué hace AT+QMTOPEN?`

- Identificadores detectados: ['AT+QMTOPEN'].
- Padres rescatados por identificador exacto: 0.

| # | BM25 + RRF | + re-ranking (score) |
|---:|---|---|
| 1 | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client (0.93) |
| 2 | 6.1. Example of MQTT Operation Without SSL | 14.2. MQTT Related Commands (0.84) |
| 3 | 14.2. MQTT Related Commands | 6.2. Example of MQTT Operation with SSL (0.83) |
| 4 | 2 MQTT Data Interaction | 6.1. Example of MQTT Operation Without SSL (0.79) |
| 5 | 6.2. Example of MQTT Operation with SSL | 2 MQTT Data Interaction (0.76) |

## `How do I open a connection to an MQTT broker?`

- Identificadores detectados: ninguno.
- Padres rescatados por identificador exacto: 0.

| # | BM25 + RRF | + re-ranking (score) |
|---:|---|---|
| 1 | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client (0.93) |
| 2 | 5.1. +QMTSTAT URC to Indicate State Change in MQTT Link Lay… | 6.1. Example of MQTT Operation Without SSL (0.80) |
| 3 | 6.1. Example of MQTT Operation Without SSL | 14.2. MQTT Related Commands (0.68) |
| 4 | 3.1.1. Definitions | 5.1. +QMTSTAT URC to Indicate State Change in MQTT Link Lay… (0.54) |
| 5 | 3.3.3. AT+QMTCLOSE Close a Network Connection for MQTT Clie… | 3.3.4. AT+QMTCONN Connect a Client to MQTT Server (0.31) |

## `cómo configuro el modo de ahorro de energía PSM`

- Identificadores detectados: ninguno.
- Padres rescatados por identificador exacto: 0.

| # | BM25 + RRF | + re-ranking (score) |
|---:|---|---|
| 1 | 3.1. Wake Up from PSM with PSM_EINT | 9.4. AT+CPSMS Power Saving Mode Setting (0.86) |
| 2 | 3 Wake Up from PSM | 2.3.1. AT+CPSMS Power Saving Mode Setting (0.76) |
| 3 | 3.2. Wake Up from PSM with AT Commands | 2.3.2. AT+QPSMS Extended Power Saving Mode Setting (0.76) |
| 4 | 3.3. Automatically Wake Up from PSM When T3412 Timer Expires | 1 Introduction (0.58) |
| 5 | 1 Introduction | 3.1. Wake Up from PSM with PSM_EINT (0.09) |

## `What must be configured before AT+QMTOPEN to use SSL?`

- Identificadores detectados: ['AT+QMTOPEN'].
- Padres rescatados por identificador exacto: 0.

| # | BM25 + RRF | + re-ranking (score) |
|---:|---|---|
| 1 | 3.3.1. AT+QMTCFG Configure Optional Parameters of MQTT (par… | 6.1. Example of MQTT Operation Without SSL (0.86) |
| 2 | 6.1. Example of MQTT Operation Without SSL | 6.2. Example of MQTT Operation with SSL (0.82) |
| 3 | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client | 3.3.2. AT+QMTOPEN Open a Network Connection for MQTT Client (0.23) |
| 4 | 6.2. Example of MQTT Operation with SSL | 3.3.1. AT+QMTCFG Configure Optional Parameters of MQTT (par… (0.15) |
| 5 | 2.3.1. AT+QHTTPCFG Configure Parameters for HTTP(S) Server | 2.3.1. AT+QHTTPCFG Configure Parameters for HTTP(S) Server (0.12) |

## Lectura honesta

- Con un comando exacto en la consulta, la sección que lo define queda primera con BM25 y con re-ranking.
- Las consultas en español contra manuales en inglés dependen de la vía densa: los términos no coinciden de forma léxica. El re-ranking corrige parte del orden, pero solo sobre candidatos que BM25 ya trajo.
- Los scores del re-ranking no son probabilidades ni se comparan entre consultas.
