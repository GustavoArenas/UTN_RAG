# ADR 0002: Embeddings locales multilingües como medición provisoria

- **Estado:** Propuesto (pendiente de aprobación de los cuatro integrantes)
- **Responsable:** Integrante 1
- **Fase de la consigna:** Fase 2 (recuperación), pre-entrega

## Contexto

`AGENTS.md` §3 y §7 fijan Gemini (`gemini-embedding-001`, 768 dimensiones) con Pinecone. Hoy eso no se puede ejecutar:

- No hay clave de Gemini ni cuenta de Pinecone disponibles.
- El piloto de `config/corpus.yaml` está en `approved_local`. `AGENTS.md` §6.2 dice que ese estado no permite enviar texto ni vectores a la nube.

Sin vía densa no se puede mostrar el «ranking antes» que pide la consigna (Fase 2), ni medir qué aporta BM25 frente a la búsqueda solo densa. Además, los manuales están en inglés y los usuarios preguntan en español, así que hace falta un modelo multilingüe.

## Decisión

1. Agregar un adaptador de embeddings **local**, `SentenceTransformerEmbedder`, con `BAAI/bge-m3` (multilingüe, 1024 dimensiones, corre en CPU). Cumple la misma interfaz `EmbeddingProvider` que usaría Gemini.
2. Usarlo **solo para medir y demostrar** la Fase 2. No se modifica `config/rag.yaml`: el proveedor acordado sigue siendo Gemini.
3. Cada índice denso guarda una huella (`embedding_fingerprint`: proveedor, modelo, dimensión, normalización y versión del texto embebido). Un índice de otro modelo se rechaza al cargarlo; no se mezclan espacios vectoriales (`AGENTS.md` §7).
4. Un texto más largo que el máximo del modelo se rechaza: no se acepta un vector de un texto truncado.

## Alternativas consideradas

- **Esperar la clave de Gemini.** Respeta el acuerdo, pero bloquea la Fase 2 sin fecha.
- **Enviar el piloto a Gemini.** Descartada: el piloto no tiene aprobación externa.
- **Embeddings en inglés** (por ejemplo `all-MiniLM`). Más livianos, pero fallan con consultas en español.

## Consecuencias

- Los resultados de la vía densa de este informe son de `bge-m3`. **No predicen** los de `gemini-embedding-001`; hay que repetir la medición cuando se use Gemini.
- Si el equipo decide quedarse con un perfil local completo, hay que reindexar, evaluar con RAGAS y actualizar `config/rag.yaml` (`AGENTS.md` §6.2 pide un ADR y una evaluación comparable).
- La descarga del modelo (~2,3 GB) y los vectores son datos locales: `data/staging/` está fuera de Git.
