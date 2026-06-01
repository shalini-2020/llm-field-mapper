"""Human-in-the-loop confirmation for initial mappings."""

from __future__ import annotations

import logging
import sys

from src.mapper.confidence_scorer import ConfidenceScorer
from src.models import ConfidenceLevel, MappingRecord
from src.validator.conflict_detector import ConflictDetector

logger = logging.getLogger(__name__)


class UserInputHandler:
    """Interactive CLI review for Step 3 human confirmation."""

    def __init__(
        self,
        scorer: ConfidenceScorer | None = None,
        conflict_detector: ConflictDetector | None = None,
        auto_confirm_high: bool = False,
    ) -> None:
        self._scorer = scorer or ConfidenceScorer()
        self._conflicts = conflict_detector or ConflictDetector()
        self._auto_confirm_high = auto_confirm_high

    def review(self, mappings: list[MappingRecord]) -> list[MappingRecord]:
        conflicts = self._conflicts.detect(mappings)
        if conflicts:
            logger.info("Conflicts detected before review: %d", len(conflicts))
            self._print_conflicts(conflicts)

        confirmed: list[MappingRecord] = []
        for idx, mapping in enumerate(mappings, start=1):
            if self._auto_confirm_high and mapping.confidence_level == ConfidenceLevel.HIGH:
                mapping.reviewer = "System"
                confirmed.append(mapping)
                continue

            if not sys.stdin.isatty():
                logger.warning("Non-interactive terminal; auto-confirming all mappings")
                mapping.reviewer = "System"
                confirmed.append(mapping)
                continue

            updated = self._prompt_user(idx, len(mappings), mapping)
            confirmed.append(updated)

        return confirmed

    def _prompt_user(
        self, index: int, total: int, mapping: MappingRecord
    ) -> MappingRecord:
        print("\n" + "=" * 60)
        print(f"Mapping {index}/{total}")
        print(f"  Source:  {mapping.source_field}")
        print(f"  Target:  {mapping.target_field}")
        print(f"  Confidence: {mapping.confidence_level.value} ({mapping.confidence:.2f})")
        print(f"  Rationale: {mapping.rationale}")
        if mapping.transformation:
            print(f"  Transformation: {mapping.transformation}")

        while True:
            choice = input(
                "\n[A]ccept / [R]eject / [E]dit target / [S]kip to accept all remaining high: "
            ).strip().lower()
            if choice in ("a", ""):
                mapping.reviewer = "Human"
                return mapping
            if choice == "r":
                mapping.target_field = "UNMAPPED"
                mapping.status = "unmapped"
                mapping.reviewer = "Human"
                mapping.confidence_level = ConfidenceLevel.LOW
                return mapping
            if choice == "e":
                new_target = input("Enter corrected target field name: ").strip()
                if new_target:
                    mapping.target_field = new_target
                    mapping.reviewer = "Human"
                    mapping.confidence_level = ConfidenceLevel.HIGH
                    mapping.confidence = 1.0
                return mapping
            if choice == "s":
                mapping.reviewer = "Human"
                return mapping
            print("Invalid choice. Please enter A, R, E, or S.")

    @staticmethod
    def _print_conflicts(conflicts: list[dict]) -> None:
        print("\n⚠️  Mapping conflicts detected:")
        for c in conflicts:
            print(f"  - [{c['type']}] {c.get('message', c)}")
