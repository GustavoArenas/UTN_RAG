# Tecnología y comandos

## Stack (propuesta de AGENTS.md, versiones sin fijar)

Python 3.11+, Pydantic, PyYAML, `google-genai` (`gemini-embedding-001`, 768 dims), Pinecone o Chroma, SQLite (`sqlite3`), PyMuPDF/pdfplumber, `langchain-text-splitters`, `rank-bm25`, `BAAI/bge-reranker-v2-m3`, RAGAS, pytest.

No agregar frameworks ni bases nuevas sin acuerdo. Verificar versiones y APIs antes de fijarlas.

## Estructura

- `src/jarvis/contracts.py`: contratos compartidos. No cambiar firmas sin avisar; afecta a todos.
- `src/jarvis/settings.py` + `config/rag.yaml`: única fuente de configuración. No repetir modelo, top-k ni umbrales en el código.
- Módulos: `ingestion/`, `retrieval/`, `database/`, `pipeline/`, `evaluation/`, `ui/`. `agent/` es solo para la entrega final.
- `prompts/answer.md`: prompt runtime de Gemini. No es para instrucciones de desarrollo.
- `data/manuals/`: PDF fuente. `data/staging/` y `data/manifests/`: locales, ignorados por Git.

## Comandos (Windows, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,rag]"
pytest
```

El repo está en OneDrive. Preferir crear el entorno virtual fuera de OneDrive (por ejemplo en `$env:TEMP` o `C:\dev`) para no sincronizar miles de archivos.

## Convenciones

- Type hints en interfaces públicas, `pathlib`, UTF-8, timestamps en UTC.
- No hacer conexiones de red ni cargar modelos al importar un módulo.
- Los SDK externos (Gemini, Pinecone, RAGAS) van en adaptadores; el resto del código usa los tipos de `contracts.py`.
- Cada cambio funcional lleva su prueba en `tests/unit/` o `tests/integration/`.
