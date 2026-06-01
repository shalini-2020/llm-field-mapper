"""Batch hybrid retrieval for final mapping pass."""

from __future__ import annotations

import logging
from collections import defaultdict

from src.models import RetrievedChunk
from src.retriever.opensearch_client import OpenSearchClient

logger = logging.getLogger(__name__)


class BatchRetriever:
    """Retrieves relevant chunks for multiple fields in batch for Step 5."""

    def __init__(
        self,
        opensearch_client: OpenSearchClient,
        top_k: int = 5,
    ) -> None:
        self._os = opensearch_client
        self._top_k = top_k

    def retrieve_for_fields(
        self,
        field_names: list[str],
        role: str = "source",
    ) -> dict[str, list[RetrievedChunk]]:
        """Retrieve top-k chunks per field name."""
        results: dict[str, list[RetrievedChunk]] = defaultdict(list)
        unique_names = list(dict.fromkeys(field_names))
        logger.info("Batch retrieving context for %d fields (role=%s)", len(unique_names), role)
        for name in unique_names:
            if not name:
                continue
            chunks = self._os.hybrid_search(name, role=role, size=self._top_k)
            results[name] = chunks
        return dict(results)

    def retrieve_mapping_context(
        self,
        source_field: str,
        target_field: str,
    ) -> dict[str, list[RetrievedChunk]]:
        return {
            "source": self.retrieve_for_fields([source_field], role="source").get(
                source_field, []
            ),
            "target": self.retrieve_for_fields([target_field], role="target").get(
                target_field, []
            ),
        }
