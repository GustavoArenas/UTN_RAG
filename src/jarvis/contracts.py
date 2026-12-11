"""Contratos compartidos de JARVIS (AGENTS.md, secciones 5 y 5.1).

Archivo compartido: cualquier cambio de campos, tipos, estados o firmas requiere
un PR acordado con los consumidores afectados (y actualizar mocks y pruebas).
"""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

NonEmptyStr = Field(min_length=1)
Page = Field(ge=1)  # página física, base 1
Rank = Field(ge=1)  # los rankings empiezan en 1


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- Documentos ---------------------------------------------------------------


class Document(_Frozen):
    document_id: str = NonEmptyStr
    source: str = NonEmptyStr
    title: str = NonEmptyStr
    version: str = NonEmptyStr
    language: str | None = None
    status: str = NonEmptyStr
    content_hash: str = NonEmptyStr


class Parent(_Frozen):
    """Sección coherente de un documento. Es lo que recibe el generador."""

    parent_id: str = NonEmptyStr
    document_id: str = NonEmptyStr
    section: str = NonEmptyStr
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    text: str = NonEmptyStr
    version: str = NonEmptyStr
    token_count: int = Field(ge=0)


class Child(_Frozen):
    """Fragmento corto dentro de un padre. Es lo que se embebe y se busca."""

    child_id: str = NonEmptyStr
    parent_id: str = NonEmptyStr
    document_id: str = NonEmptyStr
    text: str = NonEmptyStr
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    position: int = Field(ge=0)
    identifiers: list[str] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


# --- Consulta -----------------------------------------------------------------


class QueryFilters(_Frozen):
    """Filtros tipados. El alcance de acceso y versión lo resuelve el servidor, no el LLM."""

    manufacturer: str | None = None
    device_models: list[str] = Field(default_factory=list)
    document_type: str | None = None
    version: str | None = None


class QueryRequest(_Frozen):
    query: str = NonEmptyStr
    filters: QueryFilters = Field(default_factory=QueryFilters)
    request_id: str = NonEmptyStr


# --- Recuperación -------------------------------------------------------------

RetrievalMethod = Literal["dense", "lexical", "fused", "exact"]


class ChildHit(_Frozen):
    child_id: str = NonEmptyStr
    parent_id: str = NonEmptyStr
    rank: int = Rank
    score: float  # los scores no se comparan entre métodos
    retrieval_method: RetrievalMethod


class ParentHit(_Frozen):
    parent_id: str = NonEmptyStr
    matched_child_ids: list[str] = Field(default_factory=list)
    fused_rank: int = Rank
    rerank_score: float | None = None
    rank: int = Rank


class RetrievalResult(_Frozen):
    """Trazas de cada etapa más los padres completos seleccionados.

    Listas vacías cuando no hay resultados; nunca valores simulados.
    """

    ranked_dense: list[ChildHit] = Field(default_factory=list)
    ranked_lexical: list[ChildHit] = Field(default_factory=list)
    ranked_fused: list[ChildHit] = Field(default_factory=list)
    ranked_parents: list[ParentHit] = Field(default_factory=list)
    selected_parent_ids: list[str] = Field(default_factory=list)
    selected_parents: list[Parent] = Field(default_factory=list)  # en orden de selección, sin repetir
    timings: dict[str, float] = Field(default_factory=dict)
    index_version: str = NonEmptyStr


# --- Respuesta ----------------------------------------------------------------

AnswerStatus = Literal["answered", "partial", "insufficient_evidence", "out_of_scope", "error"]


class Evidence(_Frozen):
    parent_id: str = NonEmptyStr
    document_id: str = NonEmptyStr
    source: str = NonEmptyStr
    section: str = NonEmptyStr
    # PDF: páginas físicas base 1. Otros formatos se definen en AGENTS.md 6.4 (SourceLocator).
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    quote: str = NonEmptyStr  # subcadena verificable del padre
    version: str = NonEmptyStr


class AnswerResult(_Frozen):
    status: AnswerStatus
    answer: str
    citations: list[Evidence] = Field(default_factory=list)
    request_id: str = NonEmptyStr
    trace_id: str = NonEmptyStr
    # Textos documentales efectivamente entregados al generador (para evaluación).
    retrieved_contexts: list[str] = Field(default_factory=list)


# --- Interfaces ---------------------------------------------------------------


class ParentRepository(Protocol):
    def get_many(self, parent_ids: list[str]) -> list[Parent]: ...


class Retriever(Protocol):
    def retrieve(self, request: QueryRequest) -> RetrievalResult: ...


class Generator(Protocol):
    def generate(self, question: str, parents: list[Parent]) -> AnswerResult: ...


class Pipeline(Protocol):
    def answer(self, request: QueryRequest) -> AnswerResult: ...
