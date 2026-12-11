"""Configuración única (AGENTS.md, secciones 2.3 y 7.2).

Lee `config/rag.yaml` y valida. Las claves se leen de variables de entorno, nunca del YAML.
No hace conexiones ni carga de modelos al importar.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "rag.yaml"


class ConfigError(Exception):
    """Configuración inválida o faltante."""


class _Section(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusConfig(_Section):
    policy_file: str
    active_snapshot: str | None = None
    require_external_approval: bool = True
    pilot_max_documents: int = Field(gt=0)


class ChunkingConfig(_Section):
    strategy: str
    parent_target_tokens: int = Field(gt=0)
    child_target_tokens: int = Field(gt=0)
    child_overlap_tokens: int = Field(ge=0)

    @model_validator(mode="after")
    def _check_sizes(self) -> ChunkingConfig:
        if self.child_overlap_tokens >= self.child_target_tokens:
            raise ValueError("child_overlap_tokens debe ser menor que child_target_tokens")
        if self.child_target_tokens > self.parent_target_tokens:
            raise ValueError("child_target_tokens no puede superar parent_target_tokens")
        return self


class EmbeddingConfig(_Section):
    provider: str
    model: str
    dimensions: int = Field(gt=0)
    normalize_l2: bool
    document_task: str
    query_task: str


class VectorStoreConfig(_Section):
    provider: str
    metric: Literal["cosine", "dotproduct", "euclidean"]


class RetrievalConfig(_Section):
    dense_top_k: int = Field(gt=0)
    lexical_top_k: int = Field(gt=0)
    bm25_k1: float = Field(gt=0)
    bm25_b: float = Field(ge=0, le=1)
    rrf_constant: int = Field(gt=0)
    rerank_candidates: int = Field(gt=0)
    max_parents: int = Field(gt=0)

    @model_validator(mode="after")
    def _check_parents(self) -> RetrievalConfig:
        if self.max_parents > self.rerank_candidates:
            raise ValueError("max_parents no puede superar rerank_candidates")
        return self


class RerankerConfig(_Section):
    model: str
    device: str


class ContextConfig(_Section):
    max_evidence_tokens: int = Field(gt=0)


class FeaturesConfig(_Section):
    query_rewrite: bool = False
    multi_query: bool = False
    hyde: bool = False
    operational_sql: bool = False
    autonomous_agent: bool = False


class Settings(_Section):
    phase: Literal["pre_delivery", "final"]
    corpus: CorpusConfig
    chunking: ChunkingConfig
    embedding: EmbeddingConfig
    vector_store: VectorStoreConfig
    retrieval: RetrievalConfig
    reranker: RerankerConfig
    context: ContextConfig
    features: FeaturesConfig

    @model_validator(mode="after")
    def _check_phase(self) -> Settings:
        # La preentrega es un pipeline fijo: sin SQL operativo ni agente autónomo.
        if self.phase == "pre_delivery" and (
            self.features.operational_sql or self.features.autonomous_agent
        ):
            raise ValueError("En pre_delivery operational_sql y autonomous_agent deben ser false")
        return self


def load_settings(path: Path | None = None) -> Settings:
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not config_path.is_file():
        raise ConfigError(f"No existe el archivo de configuración: {config_path}")
    with config_path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    try:
        return Settings.model_validate(raw)
    except ValueError as exc:  # pydantic.ValidationError hereda de ValueError
        raise ConfigError(f"Configuración inválida en {config_path}: {exc}") from exc


def get_secret(name: str) -> str:
    """Lee una clave del entorno. Nunca se registra su valor."""
    value = os.environ.get(name)
    if not value:
        raise ConfigError(f"Falta la variable de entorno {name} (ver .env.example)")
    return value
