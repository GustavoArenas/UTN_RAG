# Proyecto: JARVIS UTN

- Asistente de conocimiento técnico (RAG) sobre manuales de telecomunicaciones (Quectel BC660K-GL/BC950K-GL, NB-IoT) para la EFI del curso "Desarrollo Avanzado de Aplicaciones con LLMs (RAG y Agentes)".
- Equipo de 4 integrantes. Acuerdo completo de trabajo: `AGENTS.md` en la raíz (propuesta, pendiente de aprobación).
- Conversar y documentar en español. Código, identificadores y nombres de tablas en inglés.

## Etapa actual: PRE-ENTREGA

Consigna: `consignas/pre-entrega.md`. Tiene prioridad sobre cualquier diseño anterior.

Pipeline fijo: recuperar (denso + BM25) → fusionar (RRF) → recuperar padres → reordenar → seleccionar contexto → generar o abstenerse.

Las 4 fases a demostrar en el informe (máximo 6 páginas):
1. Parent-Document Retrieval: mostrar documento, hijo, padre y lo enviado a generar.
2. Identificador exacto (por ejemplo `AT+QMTOPEN`): ranking antes y después de BM25 o filtro, más re-ranking.
3. Límites: una pregunta con respuesta en dos secciones, y una pregunta de estado que responde "no figura".
4. RAGAS: faithfulness y answer relevancy.

## Fuera de alcance en la pre-entrega

Agente, LangGraph, Function Calling, SQL consultado por el modelo, Query Rewrite, Multi-Query y HyDE. Son de la entrega final (`consignas/entrega-final.md`). No implementarlos aunque parezcan útiles.

## Decisiones pendientes

- Base vectorial: Pinecone (según AGENTS.md) o Chroma local. Cambiar requiere un ADR en `docs/decisions/`.
- Lista definitiva de PDF del piloto (5 a 10).
- API key de Gemini disponible.
