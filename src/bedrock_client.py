"""AWS Bedrock client for Claude Sonnet and Titan embeddings."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import boto3
from botocore.config import Config
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config_loader import load_config

logger = logging.getLogger(__name__)


class BedrockClient:
    """Production Bedrock runtime wrapper with retries and JSON parsing."""

    def __init__(self) -> None:
        cfg = load_config()["bedrock"]
        self.model_id = cfg.get("model_id", "anthropic.claude-sonnet-4-5")
        self.embedding_model_id = cfg.get(
            "embedding_model_id", "amazon.titan-embed-text-v1"
        )
        self.region = cfg.get("region", "us-east-1")
        self.max_tokens = int(cfg.get("max_tokens", 4096))
        self.temperature = float(cfg.get("temperature", 0.0))

        boto_config = Config(
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=30,
            read_timeout=120,
        )
        self._runtime = boto3.client(
            "bedrock-runtime",
            region_name=self.region,
            config=boto_config,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    def invoke_claude(self, prompt: str, system: str | None = None) -> str:
        """Invoke Claude via Bedrock Messages API."""
        messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
        body: dict[str, Any] = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": messages,
        }
        if system:
            body["system"] = system

        response = self._runtime.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json",
        )
        payload = json.loads(response["body"].read())
        content_blocks = payload.get("content", [])
        texts = [b.get("text", "") for b in content_blocks if b.get("type") == "text"]
        return "\n".join(texts).strip()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    def embed(self, text: str) -> list[float]:
        """Generate embedding vector via Amazon Titan."""
        body = json.dumps({"inputText": text[:8000]})
        response = self._runtime.invoke_model(
            modelId=self.embedding_model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        payload = json.loads(response["body"].read())
        embedding = payload.get("embedding")
        if not embedding:
            raise ValueError("Bedrock embedding response missing 'embedding' field")
        return [float(x) for x in embedding]

    def invoke_json(self, prompt: str, system: str | None = None) -> Any:
        """Invoke Claude and parse JSON from the response."""
        text = self.invoke_claude(prompt, system=system)
        return self.parse_json_from_text(text)

    @staticmethod
    def parse_json_from_text(text: str) -> Any:
        """Extract JSON array or object from LLM output."""
        text = text.strip()
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if fence:
            text = fence.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        for pattern in (r"\[[\s\S]*\]", r"\{[\s\S]*\}"):
            match = re.search(pattern, text)
            if match:
                return json.loads(match.group(0))
        raise ValueError(f"Could not parse JSON from model response: {text[:500]}...")
