"""Normalize and validate extracted field records."""

from __future__ import annotations

import logging
import re
from typing import Any

from src.models import DataLineage, FieldRecord

logger = logging.getLogger(__name__)

_FIELD_NAME_RE = re.compile(r"^[A-Za-z0-9_\-\.]+$")


class FieldParser:
    """Normalizes raw extraction output into canonical FieldRecord objects."""

    def parse_many(
        self,
        raw_fields: list[dict[str, Any]],
        source_file: str,
        default_chunk: str = "",
    ) -> list[FieldRecord]:
        records: list[FieldRecord] = []
        seen: set[str] = set()
        for item in raw_fields:
            record = self.parse_one(item, source_file=source_file, default_chunk=default_chunk)
            if not record.field_name:
                continue
            key = record.field_name.lower()
            if key in seen:
                logger.debug("Skipping duplicate field: %s", record.field_name)
                continue
            seen.add(key)
            records.append(record)
        logger.info("Parsed %d unique fields from %s", len(records), source_file)
        return records

    def parse_one(
        self,
        data: dict[str, Any],
        source_file: str = "",
        default_chunk: str = "",
    ) -> FieldRecord:
        record = FieldRecord.from_dict(data, source_file=source_file)
        record.field_name = self.normalize_name(record.field_name)
        record.data_type = self.normalize_type(record.data_type)
        record.description = record.description.strip()
        record.constraints = record.constraints.strip()
        if not record.chunk_text:
            record.chunk_text = default_chunk or record.description or record.field_name
        if not record.lineage:
            record.lineage = DataLineage(
                source_document=source_file,
                chunk_text=record.chunk_text,
                field_context=record.field_name,
            )
        return record

    @staticmethod
    def normalize_name(name: str) -> str:
        name = name.strip()
        name = re.sub(r"\s+", "_", name)
        return name

    @staticmethod
    def normalize_type(data_type: str) -> str:
        dt = data_type.strip().lower()
        aliases = {
            "int": "integer",
            "integer": "integer",
            "num": "numeric",
            "number": "numeric",
            "decimal": "numeric",
            "float": "numeric",
            "double": "numeric",
            "str": "string",
            "varchar": "string",
            "char": "string",
            "text": "string",
            "bool": "boolean",
            "datetime": "date",
            "timestamp": "date",
        }
        return aliases.get(dt, dt or "string")

    def validate(self, record: FieldRecord) -> list[str]:
        issues: list[str] = []
        if not record.field_name:
            issues.append("missing field_name")
        elif len(record.field_name) > 256:
            issues.append("field_name too long")
        if record.field_name and not _FIELD_NAME_RE.match(record.field_name.replace(" ", "_")):
            issues.append(f"unusual characters in field_name: {record.field_name}")
        return issues
