# Arquitectura

> Pendiente de completar. Fuente de referencia: `md/AGENTE PARA VER.md` (propuesta de AGENTS.md).

## Pipeline de la preentrega (flujo fijo)

recuperar (denso + BM25) → fusionar (RRF) → recuperar padres → reordenar (cross-encoder) → seleccionar contexto → generar o abstenerse.

Sin agente ni SQL operativo en esta etapa.
