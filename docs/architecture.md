# Arquitectura

> Pendiente de completar. Fuente de referencia: `AGENTS.md` (propuesta pendiente de aprobación).

## Pipeline de la preentrega (flujo fijo)

recuperar (denso + BM25) → fusionar (RRF) → recuperar padres → reordenar (cross-encoder) → seleccionar contexto → generar o abstenerse.

Sin agente ni SQL operativo en esta etapa.
