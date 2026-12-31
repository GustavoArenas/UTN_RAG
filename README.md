# UTN_RAG: JARVIS UTN

Asistente de conocimiento técnico corporativo (RAG) para la Evaluación Final Integradora del curso *Desarrollo Avanzado de Aplicaciones con LLMs (RAG y Agentes)*.

**Estado:** esqueleto del proyecto. Todavía no hay ingesta, recuperación ni pipeline implementados.

## Documentación

- `consignas/`: condiciones de la pre-entrega y de la entrega final.
- `AGENTS.md`: acuerdo de trabajo del equipo y de sus asistentes de IA, pendiente de aprobación.
- `.kiro/steering/`: resumen de reglas que Kiro carga en cada sesión.
- `docs/`: arquitectura y decisiones (ADR).

## Estructura

```text
config/rag.yaml        configuración única del RAG
config/corpus.yaml     política y allowlist del corpus (sin contenido ni secretos)
src/jarvis/            paquete importable
  contracts.py         contratos compartidos (Pydantic + Protocol)
  settings.py          carga y valida config/rag.yaml
  ingestion/ retrieval/ database/ pipeline/ agent/ evaluation/ ui/
prompts/answer.md      prompt de generación (runtime)
data/                  manuales, staging y manifiestos (privados, ignorados por Git); fixtures sintéticos
evaluation/            dataset de evaluación
reports/               rankings, resultados e informe
tests/                 unit/ e integration/
```

## Puesta en marcha

Requiere Python 3.11 o superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,rag]"
copy .env.example .env   # completar las claves; .env no se sube a Git
pytest
```

Las claves y las bases locales no se versionan.

## Pipeline de ingesta y recuperación (local, sin claves)

Cada paso lee lo del anterior y escribe un informe en `reports/`:

```powershell
python -m jarvis.ingestion.inventory_report     # reports/inventario.md
python -m jarvis.ingestion.extraction_report    # reports/extraccion.md  (data/staging/extracted)
python -m jarvis.ingestion.chunking_report      # reports/chunking.md    (data/staging/chunks)
python -m jarvis.retrieval.ranking_report --rerank   # reports/recuperacion.md
```

El piloto está en `config/corpus.yaml` (6 PDF, aprobados solo para uso local). Enviar texto a Gemini o
Pinecone requiere una aprobación externa explícita ahí.

**Re-ranking.** `--rerank` descarga `BAAI/bge-reranker-v2-m3` (~2,3 GB) la primera vez. En redes que
bloquean el CDN de Hugging Face (error 403), definir `HF_HUB_DISABLE_XET=1` antes de ejecutarlo.
