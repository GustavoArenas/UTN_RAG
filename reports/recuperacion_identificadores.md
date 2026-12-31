# Recuperación de comandos exactos: denso vs. BM25 vs. híbrido

Generado por `python -m jarvis.retrieval.identifier_probe`.

- Casos: 97 comandos AT cuya sección los nombra en el título (etiqueta mecánica, una aproximación de relevancia).
- Vía densa: `BAAI/bge-m3`, **local y provisoria** (ADR 0002). No predice los resultados de `gemini-embedding-001`.
- Se compara hasta la posición 10. Hit@1 y Hit@5 son fracciones de casos; MRR@10 es el promedio de 1/posición (0 si no aparece).
- `rrf+rescate` agrega la intervención de identificador exacto; está etiquetada y separada del RRF.

## Consulta «<comando>»

| método | Hit@1 | Hit@5 | MRR@10 |
|---|---:|---:|---:|
| denso | 0.81 | 0.97 | 0.88 |
| bm25 | 1.00 | 1.00 | 1.00 |
| rrf | 0.97 | 1.00 | 0.98 |
| rrf+rescate | 0.97 | 1.00 | 0.98 |

## Consulta «¿Qué hace <comando>?»

| método | Hit@1 | Hit@5 | MRR@10 |
|---|---:|---:|---:|
| denso | 0.86 | 0.98 | 0.91 |
| bm25 | 1.00 | 1.00 | 1.00 |
| rrf | 0.98 | 1.00 | 0.99 |
| rrf+rescate | 0.98 | 1.00 | 0.99 |

## Comandos que el solo-denso deja atrás (pos. > 5 o ausente) y el híbrido recupera

| consulta | comando | denso | bm25 | rrf |
|---|---|---:|---:|---:|
| exacta | `AT+QCGDEFCONT` | - | 1 | 2 |
| exacta | `AT+QHTTPCFG` | - | 1 | 1 |
| exacta | `AT+QHTTPREAD` | 6 | 1 | 2 |
| pregunta | `AT+QCOAPCFG` | 6 | 1 | 1 |
| pregunta | `AT+QHTTPCFG` | 10 | 1 | 1 |

## Lectura honesta

- **Sesgo a favor de BM25.** La etiqueta es el título de la sección, y ese mismo título está dentro del texto que indexa BM25. Que BM25 llegue a 1,00 en parte lo garantiza la forma de medir; no demuestra que sea mejor en general.
- Una sección que explica un comando sin nombrarlo en el título no cuenta como relevante.
- En este corpus el denso multilingüe ya recupera bien los comandos exactos, así que la diferencia con el híbrido es chica. La ventaja del híbrido hay que medirla con preguntas que no nombran el comando.
- Son consultas de comando exacto. No miden preguntas conceptuales ni en español sin código.
- El rescate exacto puede subir el resultado por construcción: se informa por separado.
