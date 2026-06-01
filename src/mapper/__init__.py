"""LLM-based field mapping."""

from src.mapper.confidence_scorer import ConfidenceScorer
from src.mapper.prompt_builder import PromptBuilder

__all__ = ["LLMMapper", "PromptBuilder", "ConfidenceScorer"]


def __getattr__(name: str):
    if name == "LLMMapper":
        from src.mapper.llm_mapper import LLMMapper

        return LLMMapper
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
