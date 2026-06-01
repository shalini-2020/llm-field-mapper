"""Vector retrieval and OpenSearch indexing."""

__all__ = ["OpenSearchClient", "Embedder", "BatchRetriever"]


def __getattr__(name: str):
    if name == "OpenSearchClient":
        from src.retriever.opensearch_client import OpenSearchClient

        return OpenSearchClient
    if name == "Embedder":
        from src.retriever.embedder import Embedder

        return Embedder
    if name == "BatchRetriever":
        from src.retriever.batch_retriever import BatchRetriever

        return BatchRetriever
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
