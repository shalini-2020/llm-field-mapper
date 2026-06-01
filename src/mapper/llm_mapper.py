"""Bedrock Claude mapping orchestration for initial and final passes."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from src.bedrock_client import BedrockClient
from src.mapper.confidence_scorer import ConfidenceScorer
from src.mapper.prompt_builder import PromptBuilder
from src.models import FieldRecord, MappingRecord

if TYPE_CHECKING:
    from src.retriever.batch_retriever import BatchRetriever

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You are an expert enterprise data architect. "
    "Respond only with valid JSON as requested. Be precise and auditable."
)


class LLMMapper:
    """Two-pass LLM field mapping using AWS Bedrock Claude Sonnet."""

    def __init__(
        self,
        bedrock: BedrockClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        scorer: ConfidenceScorer | None = None,
    ) -> None:
        self._bedrock = bedrock or BedrockClient()
        self._prompts = prompt_builder or PromptBuilder()
        self._scorer = scorer or ConfidenceScorer()

    def initial_map(
        self,
        source_fields: list[FieldRecord],
        target_fields: list[FieldRecord],
        context: str = "",
    ) -> list[MappingRecord]:
        """Step 2: Initial mapping pass based on field semantics and types."""
        prompt = self._prompts.build_initial_mapping_prompt(
            source_fields, target_fields, context=context
        )
        logger.info(
            "Invoking initial mapping for %d source fields", len(source_fields)
        )
        raw = self._bedrock.invoke_json(prompt, system=_SYSTEM_PROMPT)
        mappings = self._parse_mapping_response(raw, reviewer="System")
        return self._scorer.apply_many(mappings)

    def final_map(
        self,
        confirmed_mappings: list[MappingRecord],
        retriever: BatchRetriever,
        source_fields: list[FieldRecord] | None = None,
        target_fields: list[FieldRecord] | None = None,
        context: str = "",
    ) -> list[MappingRecord]:
        """Step 5: Final mapping with hybrid retrieval context."""
        source_fields = source_fields or []
        target_fields = target_fields or []

        source_chunks_map = retriever.retrieve_for_fields(
            [m.source_field for m in confirmed_mappings],
            role="source",
        )
        target_chunks_map = retriever.retrieve_for_fields(
            [f.field_name for f in target_fields] or [m.target_field for m in confirmed_mappings],
            role="target",
        )

        source_with_chunks = self._prompts.format_fields_with_chunks(
            source_fields or self._fields_from_mappings(confirmed_mappings, "source"),
            source_chunks_map,
        )
        target_with_chunks = self._prompts.format_fields_with_chunks(
            target_fields or self._fields_from_mappings(confirmed_mappings, "target"),
            target_chunks_map,
        )

        prompt = self._prompts.build_final_mapping_prompt(
            source_fields_with_chunks=source_with_chunks,
            target_fields_with_chunks=target_with_chunks,
            context=context,
        )
        logger.info("Invoking final mapping with retrieved context")
        raw = self._bedrock.invoke_json(prompt, system=_SYSTEM_PROMPT)
        mappings = self._parse_mapping_response(raw, reviewer="System")
        return self._scorer.apply_many(mappings)

    def _parse_mapping_response(
        self, raw: Any, reviewer: str = "System"
    ) -> list[MappingRecord]:
        items = raw if isinstance(raw, list) else raw.get("mappings", [raw])
        mappings: list[MappingRecord] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            mapping = MappingRecord.from_llm_dict(item, default_reviewer=reviewer)
            if isinstance(item.get("confidence"), (int, float)):
                mapping.confidence = float(item["confidence"])
                mapping.confidence_level = self._scorer.classify(mapping.confidence)
            mappings.append(mapping)
        return mappings

    @staticmethod
    def _fields_from_mappings(
        mappings: list[MappingRecord], side: str
    ) -> list[FieldRecord]:
        fields: list[FieldRecord] = []
        for m in mappings:
            name = m.source_field if side == "source" else m.target_field
            fields.append(FieldRecord(field_name=name, chunk_text=m.rationale))
        return fields
