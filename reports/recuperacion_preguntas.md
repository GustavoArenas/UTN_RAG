# Recuperación con preguntas naturales (conjunto de desarrollo)

Generado por `python -m jarvis.retrieval.dev_eval report`. Local, sin marcas de tiempo.

- Preguntas en español e inglés que **no nombran el comando**, etiquetadas por título de sección (`evaluation/retrieval_dev.jsonl`). Es un conjunto de trabajo del integrante 1 y no el dataset final.
- `dev` sirve para ajustar. `test` se mira una vez, al final, para confirmar.
- Vía densa: `BAAI/bge-m3`, local y provisoria (ADR 0002). Hit@1/Hit@5: fracción de preguntas; MRR@10: promedio de 1/posición.

## Desarrollo (dev)

| variante | método | preguntas | Hit@1 | Hit@5 | MRR@10 |
|---|---|---:|---:|---:|---:|
| base (325 hijos) | denso | 18 | 0.50 | 0.78 | 0.64 |
| base (325 hijos) | bm25 | 18 | 0.17 | 0.39 | 0.25 |
| base (325 hijos) | rrf | 18 | 0.39 | 0.72 | 0.56 |
| base (325 hijos) | rrf+rerank | 18 | 0.50 | 0.83 | 0.64 |
| c100 (1119 hijos) | denso | 18 | 0.50 | 0.72 | 0.61 |
| c100 (1119 hijos) | bm25 | 18 | 0.11 | 0.33 | 0.21 |
| c100 (1119 hijos) | rrf | 18 | 0.39 | 0.78 | 0.54 |
| c150 (739 hijos) | denso | 18 | 0.44 | 0.72 | 0.60 |
| c150 (739 hijos) | bm25 | 18 | 0.06 | 0.33 | 0.17 |
| c150 (739 hijos) | rrf | 18 | 0.39 | 0.78 | 0.54 |

## Confirmación (test)

| variante | método | preguntas | Hit@1 | Hit@5 | MRR@10 |
|---|---|---:|---:|---:|---:|
| base (325 hijos) | denso | 10 | 0.80 | 1.00 | 0.90 |
| base (325 hijos) | bm25 | 10 | 0.30 | 0.40 | 0.36 |
| base (325 hijos) | rrf | 10 | 0.60 | 1.00 | 0.76 |
| base (325 hijos) | rrf+rerank | 10 | 0.60 | 1.00 | 0.74 |
| c100 (1119 hijos) | denso | 10 | 0.80 | 1.00 | 0.90 |
| c100 (1119 hijos) | bm25 | 10 | 0.30 | 0.50 | 0.38 |
| c100 (1119 hijos) | rrf | 10 | 0.80 | 1.00 | 0.90 |
| c150 (739 hijos) | denso | 10 | 0.80 | 1.00 | 0.90 |
| c150 (739 hijos) | bm25 | 10 | 0.30 | 0.50 | 0.36 |
| c150 (739 hijos) | rrf | 10 | 0.70 | 1.00 | 0.85 |

## Todas

| variante | método | preguntas | Hit@1 | Hit@5 | MRR@10 |
|---|---|---:|---:|---:|---:|
| base (325 hijos) | denso | 28 | 0.61 | 0.86 | 0.73 |
| base (325 hijos) | bm25 | 28 | 0.21 | 0.39 | 0.29 |
| base (325 hijos) | rrf | 28 | 0.46 | 0.82 | 0.63 |
| base (325 hijos) | rrf+rerank | 28 | 0.54 | 0.89 | 0.68 |
| c100 (1119 hijos) | denso | 28 | 0.61 | 0.82 | 0.71 |
| c100 (1119 hijos) | bm25 | 28 | 0.18 | 0.39 | 0.27 |
| c100 (1119 hijos) | rrf | 28 | 0.54 | 0.86 | 0.67 |
| c150 (739 hijos) | denso | 28 | 0.57 | 0.82 | 0.71 |
| c150 (739 hijos) | bm25 | 28 | 0.14 | 0.39 | 0.24 |
| c150 (739 hijos) | rrf | 28 | 0.50 | 0.86 | 0.65 |

## Preguntas que no entran al top 5 en la variante `base` (método rrf)

- `q01` (dev, es): ¿Cómo se apaga la radio del módem?
- `q07` (dev, es): ¿Cómo limito las bandas de frecuencia que usa el módulo?
- `q08` (dev, es): ¿Cómo acelero la búsqueda de red?
- `q15` (dev, es): ¿Cómo me suscribo a un tema MQTT?
- `q18` (dev, es): ¿Cómo mido la velocidad de transferencia del módulo?
