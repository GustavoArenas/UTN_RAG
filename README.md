# UTN_RAG: JARVIS UTN

Asistente de conocimiento técnico (RAG) sobre manuales de telecomunicaciones (Quectel BC660K-GL / BC950K-GL, NB-IoT). Proyecto de la Evaluación Final Integradora del curso *Desarrollo Avanzado de Aplicaciones con LLMs (RAG y Agentes)*. Equipo de 4 integrantes.

**Etapa actual: pre-entrega.** El pipeline es fijo (sin agente): recuperar, fusionar, traer padres, reordenar, seleccionar contexto, generar o abstenerse. Las condiciones están en [`consignas/pre-entrega.md`](consignas/pre-entrega.md).

## Estado

| Parte | Estado |
|---|---|
| Inventario, extracción y chunking padre/hijo de 6 manuales del piloto | Listo |
| Recuperación híbrida (BM25 + denso + RRF), expansión a padres y re-ranking | Listo, con modelos **locales** |
| Base SQLite operativa con herramientas de solo lectura (datos simulados) | Lista, no conectada al pipeline de la pre-entrega |
| Adaptador de embeddings Gemini y base vectorial (Pinecone) | **Pendiente**: faltan clave y aprobación externa |
| Generación de respuestas y abstención (`pipeline/`, `prompts/answer.md`) | **Pendiente** |
| Evaluación con RAGAS (`evaluation/`) y dataset final | **Pendiente** |
| Interfaz (`ui/`) y agente (`agent/`) | Reservados; el agente es de la entrega final |

Todavía **no se le pueden hacer preguntas a JARVIS como a un chat**: hay recuperación de evidencia, pero no generación de respuestas.

## Resultados medidos

Piloto: 6 PDF (AT Commands V1.5, MQTT V1.2, PSM V1.0, Network Searching V1.1, HTTP(S) V1.1, CoAP V1.1) → **215 padres y 325 hijos**. Vía densa con `BAAI/bge-m3` y re-ranking con `BAAI/bge-reranker-v2-m3`, ambos locales. Informes completos en [`reports/`](reports/).

| Consultas | Mejor método | Hit@1 | Hit@5 |
|---|---|---:|---:|
| 97 comandos AT exactos (`AT+QMTOPEN`) | BM25 / híbrido | 1,00 / 0,97 | 1,00 / 1,00 |
| 28 preguntas naturales sin nombrar el comando | Híbrido + re-ranking | 0,54 | 0,89 |

Lo que hay que tener presente:

- **Etiquetas aproximadas.** Una sección cuenta como correcta si su título nombra el comando, y ese título también está en el texto que indexa BM25. Eso favorece a BM25 en la primera fila.
- **Pocas preguntas.** Con 28 (18 de desarrollo, 10 de confirmación), una pregunta vale entre 0,04 y 0,10. Las diferencias chicas no son concluyentes.
- **La vía densa no es la acordada.** `AGENTS.md` fija Gemini; se usó un modelo local multilingüe como medición provisoria ([ADR 0002](docs/decisions/0002-embeddings-locales-provisorio.md)). Hay que repetir la medición con Gemini.
- **Falla conocida.** «¿Cómo se apaga la radio del módem?» no recupera la sección `AT+CFUN` (la respuesta es `AT+CFUN=4`, manual AT, págs. 111-112). Los términos no coinciden («radio» contra «RF») y el denso la deja en la posición 45 a 104 de 325. Reescritura de consulta, multi-query y HyDE quedan fuera de la pre-entrega.
- **BM25 en español.** Contra manuales en inglés aporta poco; el híbrido no supera al denso solo en preguntas naturales.

## Estructura

```text
AGENTS.md              acuerdo de trabajo del equipo y de sus asistentes de IA
config/rag.yaml        configuración única del RAG (tamaños, top-k, modelos)
config/corpus.yaml     política y lista de documentos autorizados (piloto de 6 PDF)
consignas/             condiciones de la pre-entrega y de la entrega final
docs/                  arquitectura, contratos, base de datos y decisiones (ADR)
evaluation/            preguntas de trabajo para medir la recuperación
prompts/answer.md      prompt de generación (todavía sin completar)
reports/               informes generados (inventario, extracción, chunking, recuperación)
src/jarvis/
  contracts.py         contratos compartidos (Pydantic + Protocol)
  settings.py          carga y valida config/rag.yaml
  ingestion/           inventario, extracción, chunking, almacén local de chunks
  retrieval/           BM25, denso, RRF, rescate exacto, re-ranking, evaluación
  database/            SQLite operativa y herramientas de solo lectura
  pipeline/ agent/ evaluation/ ui/    reservados
tests/                 unit/ e integration/
data/manuals/          PDF fuente (versionados por decisión del equipo)
data/staging/          extracción, chunks, índices y corridas (local, fuera de Git)
```

## Puesta en marcha

Requiere Python 3.11 o superior. En Windows, crear el entorno virtual **fuera de OneDrive** para no sincronizar miles de archivos:

```powershell
python -m venv $env:TEMP\jarvis-venv
& $env:TEMP\jarvis-venv\Scripts\Activate.ps1
pip install -e ".[dev,rag]"      # incluye PyTorch y sentence-transformers: la instalación es pesada
copy .env.example .env           # completar las claves cuando existan; .env no se sube a Git
pytest
```

`pytest` debe dar todas las pruebas en verde (1 se omite). Los tests de integración con datos reales se omiten si no existe `data/staging/`.

## Cómo ejecutar el pipeline de ingesta y recuperación

Todo corre en local, sin claves y sin enviar documentos a ningún servicio. Cada paso lee lo del anterior y deja un informe en `reports/`:

```powershell
python -m jarvis.ingestion.inventory_report            # reports/inventario.md
python -m jarvis.ingestion.extraction_report           # reports/extraccion.md   -> data/staging/extracted
python -m jarvis.ingestion.chunking_report             # reports/chunking.md     -> data/staging/chunks
python -m jarvis.retrieval.dense_build                 # índice denso local      -> data/staging/dense (~15 min en CPU)
python -m jarvis.retrieval.ranking_report --rerank     # reports/recuperacion.md
python -m jarvis.retrieval.identifier_probe            # reports/recuperacion_identificadores.md
python -m jarvis.retrieval.dev_eval run --label base --rerank
python -m jarvis.retrieval.dev_eval report             # reports/recuperacion_preguntas.md
```

- `dense_build` y `--rerank` descargan modelos de Hugging Face la primera vez (`bge-m3` ~2,3 GB y `bge-reranker-v2-m3` ~2,3 GB).
- Los informes no llevan marcas de tiempo: dos corridas sobre los mismos archivos dan el mismo texto.
- El re-ranking tarda unos 23 segundos por consulta en CPU.

## Base de datos operativa (SQLite)

Datos **simulados** de dispositivos, firmware, pruebas e incidentes, con herramientas de solo lectura. No se usa en la pre-entrega: una pregunta de estado sin respaldo en los manuales responde «no figura», aunque el dato exista en SQLite. Para reconstruirla:

```powershell
$env:PYTHONPATH = "src"; python -m jarvis.database.build --force
python -m pytest tests/unit/database -q
```

Detalle en [`docs/database/README.md`](docs/database/README.md) y en el [ADR 0001](docs/decisions/0001-modelo-operativo-sqlite.md).

## Datos, claves y privacidad

- **Claves** solo en `.env` (ignorado por Git). Nunca en código, YAML ni logs.
- **Piloto aprobado solo para uso local** (`approved_local` en `config/corpus.yaml`). Enviar texto o vectores a Gemini o Pinecone exige una aprobación externa explícita ahí, con proveedor y finalidad.
- **Los manuales de `data/manuals/` están versionados en un repositorio público** por decisión del equipo, aunque `AGENTS.md` §6.6 lo desaconseja. Incluyen archivos con «TelecomAR» en el nombre. Antes de agregar más documentos hay que revisar propiedad y confidencialidad.
- `data/staging/` (extracción, chunks, índices, modelos) no se sube a Git.

## Trabajo en equipo

Las reglas completas están en [`AGENTS.md`](AGENTS.md) (propuesta pendiente de aprobación). Responsables propuestos:

| Integrante | Módulos |
|---|---|
| 1. Ingesta y recuperación | `ingestion/`, `retrieval/` |
| 2. Datos y herramientas | `database/` |
| 3. Pipeline y agente | `pipeline/`, `agent/`, `prompts/` |
| 4. Evaluación e interfaz | `evaluation/`, `ui/`, dataset, informe |

`contracts.py`, `settings.py`, `config/rag.yaml`, `config/corpus.yaml`, `pyproject.toml` y `AGENTS.md` son **archivos compartidos**: un cambio afecta a todos y debería revisarlo otro integrante. Hoy el repositorio tiene una sola rama, `main`.

## Pendientes

1. Clave de Gemini y aprobación externa del piloto, o un ADR que adopte un perfil local completo (integrante 1 y equipo).
2. Generación de respuestas, citas y abstención (integrante 3).
3. Dataset final y evaluación con RAGAS: fidelidad y relevancia de la respuesta (integrante 4).
4. Tablas de padres e hijos en SQLite (integrante 2). Hoy los chunks se guardan en archivos JSON locales.
5. Los dos casos límite de la Fase 3: una pregunta con respuesta en dos secciones y una pregunta de estado.
6. Informe de la pre-entrega (PDF de hasta 6 páginas).

## Solución de problemas

- **Git: «detected dubious ownership».** La carpeta `.git` figura como propiedad de Administradores. Ejecutar una vez: `git config --global --add safe.directory "C:/ruta/al/repo"` (con barras `/`).
- **Hugging Face da 403 al descargar un modelo.** Definir `$env:HF_HUB_DISABLE_XET = "1"` y reintentar.
- **PowerShell muestra texto en rojo o «Se produjo un error» al pegar un script largo.** Es un fallo de PSReadLine al dibujar la línea, no del proyecto. Ejecutar `Remove-Module PSReadLine` o no pegar scripts largos.
- **Tildes como `?` o `Ã³` en la consola.** Es solo cómo se dibuja; los archivos están bien. `chcp 65001` ayuda.
