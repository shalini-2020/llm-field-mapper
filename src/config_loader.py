"""Load configuration from YAML files and environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    def load_dotenv(*_args, **_kwargs) -> bool:
        return False

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    load_dotenv(PROJECT_ROOT / ".env")
    config_path = CONFIG_DIR / "config.yaml"
    with config_path.open(encoding="utf-8") as f:
        config: dict[str, Any] = yaml.safe_load(f) or {}

    env_overrides: dict[str, Any] = {
        "bedrock": {
            "model_id": os.getenv("BEDROCK_MODEL_ID"),
            "region": os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_REGION"),
        },
        "opensearch": {
            "endpoint": os.getenv("OPENSEARCH_ENDPOINT"),
            "index_name": os.getenv("OPENSEARCH_INDEX"),
            "username": os.getenv("OPENSEARCH_USERNAME"),
            "password": os.getenv("OPENSEARCH_PASSWORD"),
        },
        "s3": {
            "bucket": os.getenv("S3_BUCKET"),
            "prefix": os.getenv("S3_PREFIX"),
        },
        "database": {
            "type": os.getenv("DATABASE_TYPE"),
            "table_name": os.getenv("DYNAMODB_TABLE"),
            "postgres_url": os.getenv("POSTGRES_URL"),
        },
    }
    for section, values in env_overrides.items():
        cleaned = {k: v for k, v in values.items() if v}
        if cleaned:
            config[section] = _deep_merge(config.get(section, {}), cleaned)
    return config


@lru_cache(maxsize=1)
def load_prompts() -> dict[str, str]:
    prompts_path = CONFIG_DIR / "prompts.yaml"
    with prompts_path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return {k: str(v).strip() for k, v in data.items() if isinstance(v, str)}
