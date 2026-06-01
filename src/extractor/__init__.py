"""Field extraction from structured and unstructured schema documents."""

from src.extractor.field_parser import FieldParser
from src.extractor.structured_extractor import StructuredExtractor

__all__ = ["PDFExtractor", "StructuredExtractor", "FieldParser"]


def __getattr__(name: str):
    if name == "PDFExtractor":
        from src.extractor.pdf_extractor import PDFExtractor

        return PDFExtractor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
