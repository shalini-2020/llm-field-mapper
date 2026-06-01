"""Detect ambiguous or conflicting field mappings."""

from __future__ import annotations

import logging
from collections import defaultdict

from src.models import MappingRecord

logger = logging.getLogger(__name__)


class ConflictDetector:
    """Identifies one-to-many and many-to-one mapping conflicts."""

    def detect(self, mappings: list[MappingRecord]) -> list[dict]:
        conflicts: list[dict] = []
        conflicts.extend(self._many_to_one(mappings))
        conflicts.extend(self._ambiguous_status(mappings))
        conflicts.extend(self._duplicate_targets(mappings))
        if conflicts:
            logger.warning("Detected %d mapping conflicts", len(conflicts))
        return conflicts

    def _many_to_one(self, mappings: list[MappingRecord]) -> list[dict]:
        target_to_sources: dict[str, list[str]] = defaultdict(list)
        for m in mappings:
            if m.target_field and m.status == "mapped":
                target_to_sources[m.target_field].append(m.source_field)
        results = []
        for target, sources in target_to_sources.items():
            if len(sources) > 1:
                results.append(
                    {
                        "type": "many_to_one",
                        "target_field": target,
                        "source_fields": sources,
                        "message": f"Multiple source fields map to target '{target}'",
                    }
                )
        return results

    def _duplicate_targets(self, mappings: list[MappingRecord]) -> list[dict]:
        seen: dict[str, str] = {}
        results = []
        for m in mappings:
            if m.status != "mapped":
                continue
            if m.source_field in seen and seen[m.source_field] != m.target_field:
                results.append(
                    {
                        "type": "inconsistent_mapping",
                        "source_field": m.source_field,
                        "targets": [seen[m.source_field], m.target_field],
                    }
                )
            seen[m.source_field] = m.target_field
        return results

    @staticmethod
    def _ambiguous_status(mappings: list[MappingRecord]) -> list[dict]:
        return [
            {
                "type": "ambiguous",
                "source_field": m.source_field,
                "target_field": m.target_field,
                "message": m.rationale or "Flagged as ambiguous by mapper",
            }
            for m in mappings
            if m.status == "ambiguous"
        ]

    def has_blocking_conflicts(self, mappings: list[MappingRecord]) -> bool:
        conflicts = self.detect(mappings)
        return any(c["type"] in ("many_to_one", "ambiguous") for c in conflicts)
