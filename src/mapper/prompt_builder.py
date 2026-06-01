"""Construct LLM prompts from config templates."""

from __future__ import annotations

import json
from src.config_loader import load_prompts
from src.models import FieldRecord, MappingRecord, RetrievedChunk


class PromptBuilder:
    """Builds prompts from templates in config/prompts.yaml."""

    def __init__(self) -> None:
        self._prompts = load_prompts()

    def build_extraction_prompt(self, document_content: str) -> str:
        template = self._prompts["extraction_prompt"]
        return template.format(document_content=document_content)

    def build_initial_mapping_prompt(
        self,
        source_fields: list[FieldRecord],
        target_fields: list[FieldRecord],
        context: str = "",
    ) -> str:
        template = self._prompts["initial_mapping_prompt"]
        source_json = json.dumps([f.to_dict() for f in source_fields], indent=2)
        target_json = json.dumps([f.to_dict() for f in target_fields], indent=2)
        prompt = template.format(source_fields=source_json, target_fields=target_json)
        if context:
            prompt += f"\n\nAdditional business context:\n{context}"
        prompt += (
            "\n\nRespond with ONLY a JSON array. Each element must include: "
            "source_field, target_field, confidence (0.0-1.0), rationale, transformation."
        )
        return prompt

    def build_final_mapping_prompt(
        self,
        source_fields_with_chunks: str,
        target_fields_with_chunks: str,
        context: str,
    ) -> str:
        template = self._prompts["final_mapping_prompt"]
        return template.format(
            target_fields_with_chunks=target_fields_with_chunks,
            source_fields_with_chunks=source_fields_with_chunks,
            context=context or "No additional business context provided.",
        ) + (
            "\n\nRespond with ONLY a JSON array. Each element must include: "
            "source_field, target_field, confidence (high/medium/low), rationale, "
            "transformation, data_lineage (object with source_document, chunk_id, chunk_text)."
        )

    @staticmethod
    def format_fields_with_chunks(
        fields: list[FieldRecord],
        chunks_by_field: dict[str, list[RetrievedChunk]] | None = None,
    ) -> str:
        blocks: list[dict] = []
        for field in fields:
            block: dict = field.to_dict()
            extra = chunks_by_field.get(field.field_name, []) if chunks_by_field else []
            if extra:
                block["retrieved_chunks"] = [
                    {"text": c.text, "score": c.score, "lineage": c.lineage.to_dict() if c.lineage else None}
                    for c in extra
                ]
            blocks.append(block)
        return json.dumps(blocks, indent=2)

    @staticmethod
    def format_confirmed_mappings(mappings: list[MappingRecord]) -> str:
        return json.dumps([m.to_dict() for m in mappings], indent=2)
