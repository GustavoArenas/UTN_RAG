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
pip install -e ".[dev]"
copy .env.example .env   # completar las claves; .env no se sube a Git
pytest
```

Los manuales, las bases locales y las claves no se versionan.
