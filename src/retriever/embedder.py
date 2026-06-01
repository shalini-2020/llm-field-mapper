"""Embed field chunks for vector indexing and retrieval."""

from __future__ import annotations

import logging

from src.bedrock_client import BedrockClient
from src.config_loader import load_config
from src.models import FieldRecord

logger = logging.getLogger(__name__)


class Embedder:
    """Generates dense vectors for field text using Amazon Titan via Bedrock."""

    def __init__(self, bedrock: BedrockClient | None = None) -> None:
        self._bedrock = bedrock or BedrockClient()
        cfg = load_config()["opensearch"]
        self.embedding_dim = int(cfg.get("embedding_dim", 1536))

    def embed_text(self, text: str) -> list[float]:
        vector = self._bedrock.embed(text)
        if len(vector) != self.embedding_dim:
            logger.warning(
                "Embedding dimension %d != configured %d",
                len(vector),
                self.embedding_dim,
            )
        return vector

    def embed_field(self, field: FieldRecord) -> list[float]:
        text = self._field_text(field)
        return self.embed_text(text)

    @staticmethod
    def _field_text(field: FieldRecord) -> str:
        parts = [
            field.field_name,
            field.data_type,
            field.description,
            field.constraints,
            field.chunk_text,
        ]
        return " | ".join(p for p in parts if p)
