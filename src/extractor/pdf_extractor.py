"""Unstructured document extraction via Bedrock Claude (PDF, DOC, TXT)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pdfplumber
from docx import Document

from src.bedrock_client import BedrockClient
from src.config_loader import load_prompts
from src.extractor.field_parser import FieldParser
from src.mapper.prompt_builder import PromptBuilder
from src.models import FieldRecord

logger = logging.getLogger(__name__)

_MAX_CHUNK_CHARS = 12000


class PDFExtractor:
    """Extract schema fields from unstructured documents using Bedrock Claude."""

    def __init__(
        self,
        bedrock: BedrockClient | None = None,
        parser: FieldParser | None = None,
    ) -> None:
        self._bedrock = bedrock or BedrockClient()
        self._parser = parser or FieldParser()
        self._prompt_builder = PromptBuilder()

    def extract(self, path: Path | str) -> list[FieldRecord]:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Document not found: {path}")

        suffix = path.suffix.lower()
        if suffix == ".pdf":
            text, pages = self._read_pdf(path)
        elif suffix in (".doc", ".docx"):
            text, pages = self._read_docx(path)
        elif suffix == ".txt":
            text = path.read_text(encoding="utf-8", errors="replace")
            pages = [text]
        else:
            raise ValueError(f"Unsupported unstructured format: {suffix}")

        all_fields: list[dict[str, Any]] = []
        for page_num, chunk in enumerate(pages, start=1):
            if not chunk.strip():
                continue
            for sub_chunk in self._split_text(chunk):
                prompt = self._prompt_builder.build_extraction_prompt(sub_chunk)
                try:
                    result = self._bedrock.invoke_json(prompt)
                except Exception as exc:
                    logger.error("LLM extraction failed for %s page %s: %s", path, page_num, exc)
                    raise
                items = result if isinstance(result, list) else result.get("fields", [result])
                for item in items:
                    if isinstance(item, dict):
                        item.setdefault("source_file", str(path))
                        item["page"] = page_num
                        all_fields.append(item)

        return self._parser.parse_many(all_fields, source_file=str(path), default_chunk=text[:500])

    def _read_pdf(self, path: Path) -> tuple[str, list[str]]:
        pages: list[str] = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text() or "")
        return "\n\n".join(pages), pages

    def _read_docx(self, path: Path) -> tuple[str, list[str]]:
        doc = Document(path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full = "\n".join(paragraphs)
        # Treat document as single page unless section breaks found
        sections = full.split("\f") if "\f" in full else [full]
        return full, sections if len(sections) > 1 else [full]

    @staticmethod
    def _split_text(text: str, max_chars: int = _MAX_CHUNK_CHARS) -> list[str]:
        if len(text) <= max_chars:
            return [text]
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            chunks.append(text[start:end])
            start = end
        return chunks
