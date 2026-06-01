"""Persist mapping jobs and results to DynamoDB or PostgreSQL."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError

from src.config_loader import load_config
from src.models import FieldRecord, MappingRecord

logger = logging.getLogger(__name__)


class DBWriter:
    """Writes extraction and mapping records to configured database backend."""

    def __init__(self) -> None:
        cfg = load_config()["database"]
        self.db_type = (cfg.get("type") or "dynamodb").lower()
        self.table_name = cfg.get("table_name", "field_mapping_jobs")
        self.postgres_url = cfg.get("postgres_url")
        self._region = load_config()["bedrock"].get("region", "us-east-1")

        if self.db_type == "dynamodb":
            self._dynamo = boto3.resource("dynamodb", region_name=self._region)
            self._table = self._dynamo.Table(self.table_name)
        else:
            self._dynamo = None
            self._table = None

    def save_job_start(self, job_id: str, metadata: dict[str, Any]) -> None:
        self._write(
            {
                "job_id": job_id,
                "record_type": "job",
                "status": "started",
                "metadata": metadata,
                "created_at": self._now(),
            }
        )

    def save_extractions(
        self,
        job_id: str,
        source_fields: list[FieldRecord],
        target_fields: list[FieldRecord],
    ) -> None:
        self._write(
            {
                "job_id": job_id,
                "record_type": "extraction",
                "status": "complete",
                "source_fields": [f.to_dict() for f in source_fields],
                "target_fields": [f.to_dict() for f in target_fields],
                "source_count": len(source_fields),
                "target_count": len(target_fields),
                "created_at": self._now(),
            }
        )

    def save_initial_mappings(self, job_id: str, mappings: list[MappingRecord]) -> None:
        self._write(
            {
                "job_id": job_id,
                "record_type": "initial_mapping",
                "status": "pending_review",
                "mappings": [m.to_dict() for m in mappings],
                "mapping_count": len(mappings),
                "created_at": self._now(),
            }
        )

    def save_final_mappings(self, job_id: str, mappings: list[MappingRecord]) -> None:
        self._write(
            {
                "job_id": job_id,
                "record_type": "final_mapping",
                "status": "complete",
                "mappings": [m.to_dict() for m in mappings],
                "mapping_count": len(mappings),
                "created_at": self._now(),
            }
        )

    def _write(self, item: dict[str, Any]) -> None:
        if self.db_type == "dynamodb":
            self._write_dynamodb(item)
        elif self.db_type == "postgresql":
            self._write_postgres(item)
        else:
            logger.warning("Unknown database type '%s'; skipping persist", self.db_type)

    def _write_dynamodb(self, item: dict[str, Any]) -> None:
        if not self._table:
            return
        if self._table.name.startswith("your-") or not self._table_name_configured():
            logger.warning("DynamoDB table not configured; skipping persist")
            return
        record = dict(item)
        record["id"] = str(uuid4())
        # DynamoDB requires numeric types handled; store nested dicts as JSON strings for simplicity
        record = self._serialize_for_dynamo(record)
        try:
            self._table.put_item(Item=record)
        except ClientError as exc:
            logger.error("DynamoDB write failed: %s", exc)
            raise

    def _write_postgres(self, item: dict[str, Any]) -> None:
        if not self.postgres_url:
            logger.warning("PostgreSQL URL not configured; skipping persist")
            return
        try:
            import psycopg2
            from psycopg2.extras import Json
        except ImportError as exc:
            raise ImportError("Install psycopg2-binary for PostgreSQL support") from exc

        conn = psycopg2.connect(self.postgres_url)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS field_mapping_jobs (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        job_id TEXT NOT NULL,
                        record_type TEXT NOT NULL,
                        status TEXT,
                        payload JSONB NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT NOW()
                    )
                    """
                )
                cur.execute(
                    """
                    INSERT INTO field_mapping_jobs (job_id, record_type, status, payload)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        item.get("job_id"),
                        item.get("record_type"),
                        item.get("status"),
                        Json(item),
                    ),
                )
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _serialize_for_dynamo(item: dict[str, Any]) -> dict[str, Any]:
        """Convert floats and nested structures for DynamoDB compatibility."""
        result: dict[str, Any] = {}
        for key, value in item.items():
            if isinstance(value, float):
                result[key] = str(value)
            elif isinstance(value, (dict, list)):
                result[key] = json.dumps(value, default=str)
            else:
                result[key] = value
        return result

    def _table_name_configured(self) -> bool:
        return bool(self.table_name) and "your-" not in self.table_name

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()
