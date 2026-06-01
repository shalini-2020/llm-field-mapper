"""Score and classify mapping confidence levels."""

from __future__ import annotations

from src.config_loader import load_config
from src.models import ConfidenceLevel, MappingRecord


class ConfidenceScorer:
    """Maps numeric confidence scores to high/medium/low using configured thresholds."""

    def __init__(self) -> None:
        cfg = load_config()["confidence"]
        self.high_threshold = float(cfg.get("high_threshold", 0.85))
        self.medium_threshold = float(cfg.get("medium_threshold", 0.65))

    def classify(self, score: float) -> ConfidenceLevel:
        if score >= self.high_threshold:
            return ConfidenceLevel.HIGH
        if score >= self.medium_threshold:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW

    def apply(self, mapping: MappingRecord) -> MappingRecord:
        """Update mapping confidence level from numeric score."""
        mapping.confidence_level = self.classify(mapping.confidence)
        return mapping

    def apply_many(self, mappings: list[MappingRecord]) -> list[MappingRecord]:
        return [self.apply(m) for m in mappings]

    def needs_review(self, mapping: MappingRecord) -> bool:
        return mapping.confidence < self.medium_threshold or mapping.status in (
            "ambiguous",
            "unmapped",
        )

    def review_queue(self, mappings: list[MappingRecord]) -> list[MappingRecord]:
        return [m for m in mappings if self.needs_review(m)]
