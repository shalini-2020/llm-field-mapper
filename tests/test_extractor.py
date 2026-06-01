"""Tests for field extraction modules."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.extractor.field_parser import FieldParser
from src.extractor.structured_extractor import StructuredExtractor


class TestFieldParser(unittest.TestCase):
    def test_normalize_name_and_type(self) -> None:
        parser = FieldParser()
        record = parser.parse_one(
            {"field_name": "ACCT BAL", "data_type": "num"},
            source_file="test.xlsx",
        )
        self.assertEqual(record.field_name, "ACCT_BAL")
        self.assertEqual(record.data_type, "numeric")

    def test_deduplication(self) -> None:
        parser = FieldParser()
        raw = [
            {"field_name": "FIELD_A", "data_type": "string"},
            {"field_name": "field_a", "data_type": "string"},
        ]
        records = parser.parse_many(raw, source_file="test.xlsx")
        self.assertEqual(len(records), 1)


class TestStructuredExtractor(unittest.TestCase):
    def test_extract_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schema.csv"
            df = pd.DataFrame(
                {
                    "field_name": ["ACCT-BAL-AMT-CUR", "CUST-DOB-DT"],
                    "data_type": ["numeric", "date"],
                    "description": ["Current balance", "Date of birth"],
                }
            )
            df.to_csv(path, index=False)
            fields = StructuredExtractor().extract(path)
            self.assertEqual(len(fields), 2)
            self.assertEqual(fields[0].field_name, "ACCT-BAL-AMT-CUR")

    def test_extract_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schema.json"
            path.write_text(
                json.dumps(
                    [
                        {"field_name": "TXN-AMT-CR", "data_type": "numeric"},
                    ]
                ),
                encoding="utf-8",
            )
            fields = StructuredExtractor().extract(path)
            self.assertEqual(fields[0].field_name, "TXN-AMT-CR")


if __name__ == "__main__":
    unittest.main()
