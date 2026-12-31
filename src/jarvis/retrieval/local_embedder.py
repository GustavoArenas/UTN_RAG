"""Adaptador de embeddings locales y multilingües (sentence-transformers).

PROVISORIO. El stack acordado usa Gemini (AGENTS.md 3), que requiere clave y aprobación externa del
piloto. Este adaptador permite medir la búsqueda densa sin enviar texto a ningún servicio: el modelo
se descarga una vez y corre en la CPU local. No reemplaza a `config/rag.yaml`; ver
docs/decisions/0002-embeddings-locales-provisorio.md.

Carga diferida: importar el módulo no descarga ni carga nada.
"""

from __future__ import annotations

import hashlib

from jarvis.retrieval.dense import EMBEDDING_TEXT_VERSION, EmbeddingError

DEFAULT_MODEL = "BAAI/bge-m3"


def embedding_fingerprint(provider: str, model: str, dimensions: int, normalize_l2: bool = True) -> str:
    """Identifica el espacio vectorial. Dos índices con distinta huella no se mezclan (AGENTS.md 7.1)."""
    raw = f"{provider}|{model}|{dimensions}|{normalize_l2}|text-v{EMBEDDING_TEXT_VERSION}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = DEFAULT_MODEL, device: str = "cpu", batch_size: int = 8) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbeddingError(
                "Falta sentence-transformers (extra 'rag' de pyproject)"
            ) from exc
        self._model = SentenceTransformer(model_name, device=device)
        self._batch_size = batch_size
        self.model_name = model_name
        # sentence-transformers renombró el método; se acepta el nombre nuevo y el anterior.
        get_dim = getattr(self._model, "get_embedding_dimension", None) or getattr(
            self._model, "get_sentence_embedding_dimension"
        )
        self.dimensions = int(get_dim())
        self.max_tokens = int(self._model.max_seq_length)

    @property
    def fingerprint(self) -> str:
        return embedding_fingerprint("local-sentence-transformers", self.model_name, self.dimensions)

    def _check_not_truncated(self, texts: list[str]) -> None:
        """Un vector de un texto truncado engaña: se rechaza en vez de aceptarlo en silencio."""
        tokenizer = self._model.tokenizer
        for text in texts:
            n = len(tokenizer(text, add_special_tokens=True)["input_ids"])
            if n > self.max_tokens:
                raise EmbeddingError(
                    f"Texto de {n} tokens supera el máximo del modelo ({self.max_tokens}); "
                    "hay que segmentar más chico, no truncar."
                )

    def _encode(self, texts: list[str]) -> list[list[float]]:
        self._check_not_truncated(texts)
        try:
            vectors = self._model.encode(
                texts, batch_size=self._batch_size, show_progress_bar=False,
                convert_to_numpy=True, normalize_embeddings=False,
            )
        except Exception as exc:
            raise EmbeddingError(f"Falló el modelo de embeddings: {exc}") from exc
        return [v.tolist() for v in vectors]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._encode([text])[0]
