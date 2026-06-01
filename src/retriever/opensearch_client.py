"""OpenSearch client for vector indexing and hybrid search."""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any

from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

from src.config_loader import load_config
from src.models import DataLineage, FieldRecord, RetrievedChunk
from src.retriever.embedder import Embedder

logger = logging.getLogger(__name__)

_INDEX_BODY = {
    "settings": {
        "index": {
            "knn": True,
            "number_of_shards": 1,
            "number_of_replicas": 1,
        }
    },
    "mappings": {
        "properties": {
            "field_name": {"type": "keyword"},
            "field_name_text": {"type": "text"},
            "data_type": {"type": "keyword"},
            "description": {"type": "text"},
            "chunk_text": {"type": "text"},
            "role": {"type": "keyword"},
            "source_file": {"type": "keyword"},
            "embedding": {
                "type": "knn_vector",
                "dimension": 1536,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "nmslib",
                },
            },
            "lineage": {"type": "object", "enabled": True},
        }
    },
}


class OpenSearchClient:
    """Manages field chunk indexing and hybrid retrieval in OpenSearch."""

    def __init__(self, embedder: Embedder | None = None) -> None:
        cfg = load_config()["opensearch"]
        self.endpoint = cfg.get("endpoint", "").rstrip("/")
        self.index_name = cfg.get("index_name", "field-mapping-index")
        self.embedding_dim = int(cfg.get("embedding_dim", 1536))
        self.hybrid_weight = float(cfg.get("hybrid_search_weight", 0.7))
        self._embedder = embedder or Embedder()
        self._client = self._build_client(cfg)

    def _build_client(self, cfg: dict[str, Any]) -> OpenSearch:
        host = self.endpoint.replace("https://", "").replace("http://", "")
        username = cfg.get("username") or os.getenv("OPENSEARCH_USERNAME")
        password = cfg.get("password") or os.getenv("OPENSEARCH_PASSWORD")

        if username and password:
            return OpenSearch(
                hosts=[{"host": host, "port": 443}],
                http_auth=(username, password),
                use_ssl=True,
                verify_certs=True,
                connection_class=RequestsHttpConnection,
            )

        import boto3

        session = boto3.Session()
        credentials = session.get_credentials()
        region = load_config()["bedrock"].get("region", "us-east-1")
        auth = AWS4Auth(
            credentials.access_key,
            credentials.secret_key,
            region,
            "es",
            session_token=credentials.token,
        )
        return OpenSearch(
            hosts=[{"host": host, "port": 443}],
            http_auth=auth,
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
        )

    def ensure_index(self) -> None:
        if self._client.indices.exists(index=self.index_name):
            return
        body = dict(_INDEX_BODY)
        body["mappings"]["properties"]["embedding"]["dimension"] = self.embedding_dim
        self._client.indices.create(index=self.index_name, body=body)
        logger.info("Created OpenSearch index: %s", self.index_name)

    def index_fields(
        self,
        source_fields: list[FieldRecord],
        target_fields: list[FieldRecord],
    ) -> int:
        """Index source and target fields with embeddings and lineage."""
        self.ensure_index()
        count = 0
        for role, fields in (("source", source_fields), ("target", target_fields)):
            for field in fields:
                doc_id = self._index_one(field, role=role)
                if doc_id:
                    count += 1
        self._client.indices.refresh(index=self.index_name)
        logger.info("Indexed %d field documents", count)
        return count

    def _index_one(self, field: FieldRecord, role: str) -> str | None:
        if not field.field_name:
            return None
        doc_id = str(uuid.uuid4())
        embedding = self._embedder.embed_field(field)
        body = {
            "field_name": field.field_name,
            "field_name_text": field.field_name,
            "data_type": field.data_type,
            "description": field.description,
            "chunk_text": field.chunk_text or field.description,
            "role": role,
            "source_file": field.source_file,
            "embedding": embedding,
            "lineage": field.lineage.to_dict() if field.lineage else {},
        }
        self._client.index(index=self.index_name, id=doc_id, body=body)
        return doc_id

    def hybrid_search(
        self,
        query_text: str,
        role: str | None = None,
        size: int = 5,
    ) -> list[RetrievedChunk]:
        """Combine k-NN vector search with BM25 keyword search."""
        query_vector = self._embedder.embed_text(query_text)
        knn_query: dict[str, Any] = {
            "size": size,
            "query": {
                "bool": {
                    "should": [
                        {
                            "knn": {
                                "embedding": {
                                    "vector": query_vector,
                                    "k": size,
                                }
                            }
                        },
                        {
                            "multi_match": {
                                "query": query_text,
                                "fields": [
                                    "field_name_text^3",
                                    "description^2",
                                    "chunk_text",
                                ],
                                "type": "best_fields",
                            }
                        },
                    ],
                    "minimum_should_match": 1,
                }
            },
        }
        if role:
            knn_query["query"]["bool"]["filter"] = [{"term": {"role": role}}]

        response = self._client.search(index=self.index_name, body=knn_query)
        return self._parse_hits(response, role=role or "")

    def _parse_hits(self, response: dict[str, Any], role: str) -> list[RetrievedChunk]:
        chunks: list[RetrievedChunk] = []
        for hit in response.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            lineage_data = src.get("lineage") or {}
            lineage = DataLineage(
                source_document=lineage_data.get("source_document", src.get("source_file", "")),
                page=lineage_data.get("page"),
                chunk_id=hit.get("_id"),
                chunk_text=src.get("chunk_text"),
                field_context=src.get("field_name"),
            )
            chunks.append(
                RetrievedChunk(
                    field_name=src.get("field_name", ""),
                    text=src.get("chunk_text", ""),
                    score=float(hit.get("_score", 0.0)),
                    document_id=hit.get("_id", ""),
                    lineage=lineage,
                    role=role or src.get("role", ""),
                )
            )
        return chunks
