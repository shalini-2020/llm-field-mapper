"""Shared data models for the field mapping pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class DataLineage:
    """Traceability metadata for a field or chunk."""

    source_document: str
    page: int | None = None
    chunk_id: str | None = None
    chunk_text: str | None = None
    field_context: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class FieldRecord:
    """Normalized schema field extracted from source or target documents."""

    field_name: str
    data_type: str = "string"
    description: str = ""
    constraints: str = ""
    source_file: str = ""
    chunk_text: str = ""
    lineage: DataLineage | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def display_text(self) -> str:
        parts = [self.field_name]
        if self.data_type:
            parts.append(f"type={self.data_type}")
        if self.description:
            parts.append(self.description)
        if self.constraints:
            parts.append(f"constraints={self.constraints}")
        return " | ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "field_name": self.field_name,
            "data_type": self.data_type,
            "description": self.description,
            "constraints": self.constraints,
            "source_file": self.source_file,
            "chunk_text": self.chunk_text,
        }
        if self.lineage:
            d["lineage"] = self.lineage.to_dict()
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any], source_file: str = "") -> FieldRecord:
        lineage_data = data.get("lineage")
        lineage = DataLineage(**lineage_data) if isinstance(lineage_data, dict) else None
        return cls(
            field_name=str(data.get("field_name", "")).strip(),
            data_type=str(data.get("data_type", "string")).strip(),
            description=str(data.get("description", "")).strip(),
            constraints=str(data.get("constraints", "")).strip(),
            source_file=source_file or str(data.get("source_file", "")),
            chunk_text=str(data.get("chunk_text", data.get("description", ""))).strip(),
            lineage=lineage,
            raw=dict(data),
        )


@dataclass
class MappingRecord:
    """A single source-to-target field mapping with audit metadata."""

    source_field: str
    target_field: str
    confidence: float
    confidence_level: ConfidenceLevel
    rationale: str
    transformation: str = ""
    reviewer: str = "System"
    data_lineage: DataLineage | None = None
    status: str = "mapped"  # mapped | unmapped | ambiguous
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "source_field": self.source_field,
            "target_field": self.target_field,
            "confidence": self.confidence,
            "confidence_level": self.confidence_level.value,
            "rationale": self.rationale,
            "transformation": self.transformation,
            "reviewer": self.reviewer,
            "status": self.status,
        }
        if self.data_lineage:
            d["data_lineage"] = self.data_lineage.to_dict()
        return d

    @classmethod
    def from_llm_dict(cls, data: dict[str, Any], default_reviewer: str = "System") -> MappingRecord:
        from src.mapper.confidence_scorer import ConfidenceScorer

        conf_raw = data.get("confidence", data.get("confidence_score", 0.5))
        if isinstance(conf_raw, str):
            level = ConfidenceLevel(conf_raw.lower())
            score = {"high": 0.9, "medium": 0.75, "low": 0.5}.get(level.value, 0.5)
        else:
            score = float(conf_raw)
            level = ConfidenceScorer().classify(score)

        lineage_data = data.get("data_lineage")
        lineage: DataLineage | None = None
        if isinstance(lineage_data, dict):
            lineage = DataLineage(
                source_document=str(lineage_data.get("source_document", "")),
                page=lineage_data.get("page"),
                chunk_id=str(lineage_data.get("chunk_id", "")) or None,
                chunk_text=lineage_data.get("chunk_text"),
                field_context=lineage_data.get("field_context"),
            )
        elif isinstance(lineage_data, str):
            lineage = DataLineage(source_document=lineage_data)

        target = str(data.get("target_field", data.get("best_match", "UNMAPPED")))
        status = "mapped"
        if target.upper() in ("UNMAPPED", "NONE", ""):
            status = "unmapped"
        if data.get("ambiguous") or data.get("status") == "ambiguous":
            status = "ambiguous"

        return cls(
            source_field=str(data.get("source_field", "")),
            target_field=target,
            confidence=score,
            confidence_level=level if isinstance(conf_raw, str) else ConfidenceLevel.LOW,
            rationale=str(data.get("rationale", "")),
            transformation=str(data.get("transformation", "")),
            reviewer=str(data.get("reviewer", default_reviewer)),
            data_lineage=lineage,
            status=status,
            raw=dict(data),
        )


@dataclass
class RetrievedChunk:
    """Chunk returned from hybrid OpenSearch retrieval."""

    field_name: str
    text: str
    score: float
    document_id: str
    lineage: DataLineage | None = None
    role: str = "source"  # source | target | context
