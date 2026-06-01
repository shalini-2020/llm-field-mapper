"""Tests for embedder and batch retriever."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src.models import FieldRecord, RetrievedChunk
from src.retriever.batch_retriever import BatchRetriever
from src.retriever.embedder import Embedder


class TestEmbedder(unittest.TestCase):
    @patch("src.retriever.embedder.BedrockClient")
    def test_embed_field(self, mock_bedrock_cls: MagicMock) -> None:
        mock_bedrock = mock_bedrock_cls.return_value
        mock_bedrock.embed.return_value = [0.1] * 1536
        embedder = Embedder(bedrock=mock_bedrock)
        field = FieldRecord(
            field_name="ACCT-BAL",
            description="Account balance",
            data_type="numeric",
        )
        vector = embedder.embed_field(field)
        self.assertEqual(len(vector), 1536)
        mock_bedrock.embed.assert_called_once()


class TestBatchRetriever(unittest.TestCase):
    def test_retrieve_for_fields(self) -> None:
        os_client = MagicMock()
        os_client.hybrid_search.return_value = [
            RetrievedChunk(
                field_name="ACCT-BAL",
                text="balance chunk",
                score=0.95,
                document_id="doc-1",
                role="source",
            )
        ]
        retriever = BatchRetriever(os_client, top_k=3)
        result = retriever.retrieve_for_fields(["ACCT-BAL"], role="source")
        self.assertIn("ACCT-BAL", result)
        self.assertEqual(len(result["ACCT-BAL"]), 1)


if __name__ == "__main__":
    unittest.main()
