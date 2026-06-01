"""Upload mapping artifacts to Amazon S3."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from src.config_loader import load_config

logger = logging.getLogger(__name__)


class S3Uploader:
    """Uploads extraction and mapping output files to S3."""

    def __init__(self) -> None:
        cfg = load_config()
        self._s3_cfg = cfg.get("s3", {})
        self._bucket = self._s3_cfg.get("bucket", "")
        self._prefix = self._s3_cfg.get("prefix", "field-mappings/").rstrip("/") + "/"
        self._region = cfg.get("bedrock", {}).get("region", "us-east-1")
        self._client = boto3.client("s3", region_name=self._region)

    def upload(self, local_path: Path | str, key_suffix: str | None = None) -> str | None:
        path = Path(local_path)
        if not path.exists():
            raise FileNotFoundError(f"Cannot upload missing file: {path}")
        if not self._bucket or self._bucket.startswith("your-"):
            logger.warning("S3 bucket not configured; skipping upload for %s", path.name)
            return None

        timestamp = datetime.now(timezone.utc).strftime("%Y/%m/%d")
        key = f"{self._prefix}{timestamp}/{key_suffix or path.name}"

        try:
            self._client.upload_file(str(path), self._bucket, key)
            uri = f"s3://{self._bucket}/{key}"
            logger.info("Uploaded %s to %s", path.name, uri)
            return uri
        except ClientError as exc:
            logger.error("S3 upload failed: %s", exc)
            raise

    def upload_extractions(self, local_path: Path | str) -> str | None:
        prefix = self._s3_cfg.get("raw_extractions_prefix", "extractions/")
        path = Path(local_path)
        return self.upload(path, key_suffix=f"{prefix}{path.name}")
