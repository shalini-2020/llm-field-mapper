"""Tests for LLM mapping and confidence scoring."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src.mapper.confidence_scorer import ConfidenceScorer
from src.mapper.llm_mapper import LLMMapper
from src.mapper.prompt_builder import PromptBuilder
from src.models import FieldRecord, MappingRecord


class TestConfidenceScorer(unittest.TestCase):
    def test_classify_levels(self) -> None:
        scorer = ConfidenceScorer()
        self.assertEqual(scorer.classify(0.9).value, "high")
        self.assertEqual(scorer.classify(0.7).value, "medium")
        self.assertEqual(scorer.classify(0.4).value, "low")

    def test_review_queue(self) -> None:
        scorer = ConfidenceScorer()
        mappings = [
            MappingRecord(
                source_field="A",
                target_field="B",
                confidence=0.9,
                confidence_level=scorer.classify(0.9),
                rationale="ok",
            ),
            MappingRecord(
                source_field="C",
                target_field="D",
                confidence=0.4,
                confidence_level=scorer.classify(0.4),
                rationale="low",
            ),
        ]
        queue = scorer.review_queue(mappings)
        self.assertEqual(len(queue), 1)


class TestPromptBuilder(unittest.TestCase):
    def test_extraction_prompt_includes_content(self) -> None:
        builder = PromptBuilder()
        prompt = builder.build_extraction_prompt("SAMPLE DOCUMENT")
        self.assertIn("SAMPLE DOCUMENT", prompt)
        self.assertIn("field_name", prompt)


class TestLLMMapper(unittest.TestCase):
    @patch("src.mapper.llm_mapper.BedrockClient")
    def test_initial_map_parses_response(self, mock_bedrock_cls: MagicMock) -> None:
        mock_bedrock = mock_bedrock_cls.return_value
        mock_bedrock.invoke_json.return_value = [
            {
                "source_field": "ACCT-BAL-AMT-CUR",
                "target_field": "current_account_balance",
                "confidence": 0.92,
                "rationale": "Semantic match",
                "transformation": "",
            }
        ]
        mapper = LLMMapper(bedrock=mock_bedrock)
        source = [FieldRecord(field_name="ACCT-BAL-AMT-CUR", data_type="numeric")]
        target = [FieldRecord(field_name="current_account_balance", data_type="numeric")]
        mappings = mapper.initial_map(source, target)
        self.assertEqual(len(mappings), 1)
        self.assertEqual(mappings[0].target_field, "current_account_balance")
        self.assertEqual(mappings[0].confidence_level.value, "high")


if __name__ == "__main__":
    unittest.main()
