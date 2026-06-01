"""Direct Python extraction for JSON, XLSX, and CSV schema files."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.extractor.field_parser import FieldParser
from src.models import FieldRecord

logger = logging.getLogger(__name__)

# Common column name patterns in schema spreadsheets
_NAME_COLUMNS = {"field_name", "field", "name", "column", "column_name", "attribute"}
_TYPE_COLUMNS = {"data_type", "type", "datatype", "format"}
_DESC_COLUMNS = {"description", "desc", "business_definition", "definition", "comment"}
_CONSTRAINT_COLUMNS = {"constraints", "length", "size", "format_constraint", "precision"}


class StructuredExtractor:
    """Parse structured schema files without LLM calls."""

    def __init__(self) -> None:
        self._parser = FieldParser()

    def extract(self, path: Path | str) -> list[FieldRecord]:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Schema file not found: {path}")

        suffix = path.suffix.lower()
        if suffix == ".json":
            raw = self._extract_json(path)
        elif suffix in (".xlsx", ".xls"):
            raw = self._extract_excel(path)
        elif suffix == ".csv":
            raw = self._extract_csv(path)
        else:
            raise ValueError(f"Unsupported structured format: {suffix}")

        return self._parser.parse_many(raw, source_file=str(path))

    def _extract_json(self, path: Path) -> list[dict[str, Any]]:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [self._normalize_json_item(item) for item in data]
        if isinstance(data, dict):
            if "fields" in data and isinstance(data["fields"], list):
                return [self._normalize_json_item(item) for item in data["fields"]]
            # Flat dict: keys are field names
            return [
                self._normalize_json_item({"field_name": k, **(v if isinstance(v, dict) else {"description": str(v)})})
                for k, v in data.items()
            ]
        raise ValueError(f"Unexpected JSON structure in {path}")

    @staticmethod
    def _normalize_json_item(item: Any) -> dict[str, Any]:
        if isinstance(item, str):
            return {"field_name": item}
        if isinstance(item, dict):
            return dict(item)
        raise ValueError(f"Invalid JSON field entry: {item}")

    def _extract_excel(self, path: Path) -> list[dict[str, Any]]:
        df = pd.read_excel(path, sheet_name=0)
        return self._dataframe_to_fields(df)

    def _extract_csv(self, path: Path) -> list[dict[str, Any]]:
        df = pd.read_csv(path)
        return self._dataframe_to_fields(df)

    def _dataframe_to_fields(self, df: pd.DataFrame) -> list[dict[str, Any]]:
        df = df.dropna(how="all")
        columns = {c.lower().strip(): c for c in df.columns}

        def pick(candidates: set[str]) -> str | None:
            for cand in candidates:
                if cand in columns:
                    return columns[cand]
            return None

        name_col = pick(_NAME_COLUMNS)
        if not name_col:
            # First column is field name if no header match
            name_col = df.columns[0]

        type_col = pick(_TYPE_COLUMNS)
        desc_col = pick(_DESC_COLUMNS)
        constraint_col = pick(_CONSTRAINT_COLUMNS)

        fields: list[dict[str, Any]] = []
        for _, row in df.iterrows():
            name = str(row.get(name_col, "")).strip()
            if not name or name.lower() in ("nan", "none", ""):
                continue
            entry: dict[str, Any] = {"field_name": name}
            if type_col:
                entry["data_type"] = str(row.get(type_col, "string")).strip()
            if desc_col and pd.notna(row.get(desc_col)):
                entry["description"] = str(row.get(desc_col)).strip()
            if constraint_col and pd.notna(row.get(constraint_col)):
                entry["constraints"] = str(row.get(constraint_col)).strip()
            fields.append(entry)
        return fields
