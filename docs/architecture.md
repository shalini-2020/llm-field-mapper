# Architecture

## Pipeline Overview

The system implements a six-step pipeline orchestrated by `main.py`:

1. **Field Extraction** — `StructuredExtractor` (JSON/XLSX/CSV) or `PDFExtractor` (PDF/DOC/TXT via Bedrock Claude)
2. **Initial LLM Mapping** — `LLMMapper.initial_map()` using `initial_mapping_prompt`
3. **Human Review** — `UserInputHandler` with `ConflictDetector` pre-checks
4. **Vector Indexing** — `OpenSearchClient.index_fields()` with `Embedder` (Titan embeddings)
5. **Final LLM Mapping** — `BatchRetriever` hybrid search + `LLMMapper.final_map()`
6. **Output** — `ExcelWriter`, `S3Uploader`, `DBWriter`, `AuditLogger`

## Components

| Package | Responsibility |
|---------|----------------|
| `src/extractor` | Ingest schemas, normalize to `FieldRecord` |
| `src/mapper` | Bedrock Claude prompts and mapping logic |
| `src/retriever` | OpenSearch k-NN + BM25 hybrid retrieval |
| `src/validator` | Human confirmation, conflicts, audit trail |
| `src/output` | Excel, S3, DynamoDB/PostgreSQL persistence |

## Data Models

- `FieldRecord` — extracted schema field with lineage
- `MappingRecord` — source→target mapping with confidence and rationale
- `RetrievedChunk` — OpenSearch hit with score and lineage

## AWS Integration

- **Bedrock Runtime** — Claude Sonnet 4.5 for extraction and mapping; Titan for embeddings
- **OpenSearch** — vector index with IAM or basic auth
- **S3** — artifact storage for extractions and final Excel output
- **DynamoDB** — job-scoped mapping records (optional PostgreSQL)

## Configuration

All settings flow from `config/config.yaml` with environment overrides via `.env`.
