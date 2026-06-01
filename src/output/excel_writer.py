"""Write mapping results to Excel."""

from __future__ import annotations

import logging
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from src.config_loader import load_config
from src.models import MappingRecord

logger = logging.getLogger(__name__)

_HEADERS = [
    "Source Field",
    "Target Field",
    "Confidence Score",
    "Confidence Level",
    "Rationale",
    "Transformation",
    "Reviewer",
    "Status",
    "Source Document",
    "Chunk ID",
]


class ExcelWriter:
    """Exports final mappings to a formatted Excel workbook."""

    def __init__(self) -> None:
        self._cfg = load_config().get("output", {})

    def write(self, mappings: list[MappingRecord], output_path: Path | str) -> Path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        wb = Workbook()
        ws = wb.active
        ws.title = "Field Mappings"

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")

        for col, header in enumerate(_HEADERS, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill

        for row_idx, mapping in enumerate(mappings, start=2):
            lineage = mapping.data_lineage
            ws.append(
                [
                    mapping.source_field,
                    mapping.target_field,
                    round(mapping.confidence, 4),
                    mapping.confidence_level.value,
                    mapping.rationale if self._cfg.get("include_rationale", True) else "",
                    mapping.transformation,
                    mapping.reviewer,
                    mapping.status,
                    lineage.source_document if lineage and self._cfg.get("include_data_lineage") else "",
                    lineage.chunk_id if lineage and self._cfg.get("include_data_lineage") else "",
                ]
            )
            self._color_row(ws, row_idx, mapping.confidence_level.value)

        self._autosize_columns(ws)
        wb.save(path)
        logger.info("Wrote %d mappings to %s", len(mappings), path)
        return path

    @staticmethod
    def _color_row(ws, row: int, level: str) -> None:
        colors = {
            "high": "C6EFCE",
            "medium": "FFEB9C",
            "low": "FFC7CE",
        }
        fill = PatternFill(
            start_color=colors.get(level, "FFFFFF"),
            end_color=colors.get(level, "FFFFFF"),
            fill_type="solid",
        )
        for col in range(1, len(_HEADERS) + 1):
            ws.cell(row=row, column=col).fill = fill

    @staticmethod
    def _autosize_columns(ws) -> None:
        for col in range(1, ws.max_column + 1):
            letter = get_column_letter(col)
            max_len = max(
                len(str(ws.cell(row=r, column=col).value or ""))
                for r in range(1, ws.max_row + 1)
            )
            ws.column_dimensions[letter].width = min(max_len + 2, 60)
