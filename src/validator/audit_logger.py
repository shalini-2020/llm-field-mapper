"""Immutable audit trail for mapping decisions."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.config_loader import PROJECT_ROOT

logger = logging.getLogger(__name__)


class AuditLogger:
    """Append-only JSON-lines audit log for compliance traceability."""

    def __init__(self, log_dir: Path | None = None) -> None:
        self._log_dir = log_dir or (PROJECT_ROOT / "output" / "audit")
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._job_id = str(uuid4())
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self._log_path = self._log_dir / f"audit_{timestamp}_{self._job_id[:8]}.jsonl"

    @property
    def job_id(self) -> str:
        return self._job_id

    def get_log_path(self) -> Path:
        return self._log_path

    def log(self, event: str, payload: dict[str, Any] | None = None) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "job_id": self._job_id,
            "event": event,
            "payload": payload or {},
        }
        with self._log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, default=str) + "\n")
        logger.debug("Audit: %s", event)
