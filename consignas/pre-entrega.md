# Pre-entrega - Evaluación Final Integradora

**Curso:** Desarrollo Avanzado de Aplicaciones con LLMs (RAG y Agentes)
**Proyecto:** Agente Autónomo Corporativo
**Fuente:** `RAG - Consigna Pre entrega EFI (1).pdf`

## Objetivo

Acompañar y guiar el avance de los proyectos, para empezar a trabajar durante la cursada y evitar que toda la carga se acumule hacia el final.

## Consigna

Poner en práctica los conocimientos adquiridos hasta la clase 6 y desarrollar las siguientes fases.

### Fase 1: Memoria Corporativa (RAG)

- Implementar chunking avanzado con **Parent-Document Retrieval**.
- El **hijo** (corto) es lo que se embebe y se busca.
- El **padre** (la sección completa) es lo que recibe el modelo cuando hay coincidencia.
- La información persiste en Pinecone, Chroma, Qdrant, Weaviate o Milvus.
- El informe muestra, para una pregunta:
  - qué documento entró,
  - cuál fue el hijo,
  - cuál fue el padre,
  - qué se mandó a generar.

### Fase 2: Recuperación

- El sistema debe recuperar un **identificador exacto** (un código, un número de cláusula o un nombre propio) que la búsqueda solo densa deja atrás.
- Se muestra el **ranking antes y el ranking después** de una segunda vía, que puede ser:
  - un índice léxico fusionado con el denso, o
  - un filtro por el metadato del identificador.
- Un **re-ranking** deja primero el padre que contiene el dato.

### Fase 3: Recorrido del pipeline

- El comportamiento es un pipeline determinístico: **recuperar, reordenar y generar con el padre**.
- Hay que mostrar dos límites:
  1. Una pregunta cuyo *ground truth* vive en **dos secciones**. El informe dice qué padres hacían falta y cuáles volvieron.
  2. Una **pregunta de estado** que los documentos no responden. La respuesta dice que no figura y no completa el dato con la tabla.

### Fase 4: Validación de Calidad

- Evaluar el sistema con el framework **RAGAS**.
- Demostrar métricas automatizadas de precisión fundamentales, como **fidelidad (faithfulness)** y **relevancia de la respuesta**.

## Entregable

Un informe o Markdown (**PDF, máximo 6 páginas**) que contenga la presentación del caso y el desarrollo de las cuatro fases, e incluya:

- El código del prototipo, con los manuales, el archivo SQLite y los scripts de RAGAS.
- El enlace al repositorio público (en caso de ser necesario).
