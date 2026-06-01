# LLM-Powered Intelligent Field Mapping System

> Automatically map legacy mainframe data fields to modern target system schemas using large language models — with human-in-the-loop validation, hybrid vector retrieval, and full audit traceability.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-green.svg)](https://python.org)
[![AWS Bedrock](https://img.shields.io/badge/LLM-AWS%20Bedrock%20Claude%20Sonnet-orange.svg)](https://aws.amazon.com/bedrock)
[![OpenSearch](https://img.shields.io/badge/VectorDB-OpenSearch-teal.svg)](https://opensearch.org)

---

## The Problem

Enterprise modernization projects — migrating from mainframe systems to modern platforms — require mapping thousands of legacy data fields to new target schemas. This process is:

- **Slow**: Manual mapping of large schemas takes weeks or months
- **Error-prone**: Human mappers misinterpret cryptic legacy field names (e.g. `ACCT-BAL-AMT-CUR` → `current_account_balance`)
- **Not auditable**: No structured record of mapping decisions or rationale
- **Context-blind**: Mappers lack access to business glossaries and domain context at mapping time

This system solves all four problems using a two-pass LLM architecture with hybrid vector retrieval and human-in-the-loop confirmation.

---

## Architecture

```
Context files ─────────────────────────────────────────────────────────────┐
                                                                            │
Target file ──┐                                                             ▼
              ├──► 1. Field Extraction ──► 2. LLM Mapping ──► 4. Vector DB (OpenSearch)
Source files ─┘    (Bedrock Claude           (Confirmation +      (Hybrid retrieval /
                    Sonnet 4.5)               User input)          Data lineage index)
                   PDF/DOC/TXT via LLM                                      │
                   JSON/XLSX/CSV via                                         │ Batch
                   Python script                                             │ Retriever
                         │                    ▲                             │
                         │              3. User Input                       │
                         │                                                  ▼
                         └──────────────► 5. Final LLM Mapping (Bedrock Claude Sonnet 4.5)
                                          Target fields + chunks
                                          + Source fields + chunks
                                          + Context
                                                │
                                                ▼
                                    6. Mapping Output
                                    Save to S3 / Excel / DB
```

---

## Key Features

- **Multi-format ingestion** — PDF, DOC, TXT via Bedrock Claude; JSON, XLSX, CSV via direct Python parsing
- **Two-pass LLM mapping** — initial field confirmation followed by full-context final mapping
- **Hybrid vector retrieval** — semantic + keyword search via OpenSearch for relevant field chunks
- **Data lineage tracking** — every field mapping traced back to source document and chunk
- **Human-in-the-loop** — user confirmation step before final mapping to ensure accuracy
- **Confidence scoring** — every mapping scored; low-confidence mappings flagged for review
- **Audit trail** — immutable log of every mapping decision with rationale
- **Multi-format output** — results saved to S3, Excel, and database

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM | AWS Bedrock — Claude Sonnet 4.5 |
| Vector DB | Amazon OpenSearch (with vector index) |
| Storage | Amazon S3 |
| File parsing | Python (pandas, pdfplumber, python-docx) |
| Orchestration | Python 3.10+ |
| Output | Excel (openpyxl), PostgreSQL / DynamoDB |

---

## Folder Structure

```
llm-field-mapper/
├── src/
│   ├── extractor/
│   │   ├── __init__.py
│   │   ├── pdf_extractor.py        # Bedrock Claude for PDF/DOC/TXT
│   │   ├── structured_extractor.py # Direct Python for JSON/XLSX/CSV
│   │   └── field_parser.py         # Normalizes extracted fields
│   ├── mapper/
│   │   ├── __init__.py
│   │   ├── prompt_builder.py       # Constructs LLM prompts for mapping
│   │   ├── llm_mapper.py           # Bedrock Claude mapping calls
│   │   └── confidence_scorer.py    # Scores each mapping high/med/low
│   ├── retriever/
│   │   ├── __init__.py
│   │   ├── opensearch_client.py    # OpenSearch vector index client
│   │   ├── embedder.py             # Embeds field chunks for retrieval
│   │   └── batch_retriever.py      # Hybrid retrieval for Step 5
│   ├── validator/
│   │   ├── __init__.py
│   │   ├── user_input_handler.py   # Human-in-the-loop confirmation
│   │   ├── conflict_detector.py    # Detects ambiguous mappings
│   │   └── audit_logger.py         # Immutable audit trail
│   └── output/
│       ├── __init__.py
│       ├── excel_writer.py         # Writes mapping to Excel
│       ├── s3_uploader.py          # Uploads results to S3
│       └── db_writer.py            # Persists to database
├── config/
│   ├── config.yaml                 # Model, index, bucket settings
│   └── prompts.yaml                # LLM prompt templates
├── docs/
│   ├── architecture.md             # Detailed architecture explanation
│   └── field_mapping_guide.md      # How to use the system
├── tests/
│   ├── test_extractor.py
│   ├── test_mapper.py
│   └── test_retriever.py
├── examples/
│   ├── sample_source_schema.xlsx   # Example legacy mainframe schema
│   ├── sample_target_schema.xlsx   # Example modern target schema
│   └── sample_context.txt          # Example business glossary context
├── main.py                         # Entry point — end-to-end pipeline
├── requirements.txt
├── .env.example
└── README.md
```

---

## Quick Start

### Prerequisites
- Python 3.10+
- AWS account with Bedrock access (Claude Sonnet 4.5)
- Amazon OpenSearch domain
- Amazon S3 bucket

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/llm-field-mapper.git
cd llm-field-mapper
pip install -r requirements.txt
cp .env.example .env
# Fill in your AWS credentials and OpenSearch endpoint in .env
```

### Run the pipeline

```bash
python main.py \
  --source path/to/source_schema.xlsx \
  --target path/to/target_schema.xlsx \
  --context path/to/business_glossary.txt \
  --output path/to/output/
```

### Configuration

Edit `config/config.yaml`:

```yaml
bedrock:
  model_id: anthropic.claude-sonnet-4-5
  region: us-east-1
  max_tokens: 4096

opensearch:
  endpoint: https://your-domain.us-east-1.es.amazonaws.com
  index_name: field-mapping-index
  embedding_dim: 1536

confidence:
  high_threshold: 0.85
  medium_threshold: 0.65
  # Mappings below medium_threshold go to human review queue

s3:
  bucket: your-mapping-output-bucket
  prefix: field-mappings/
```

---

## How It Works

### Step 1 — Field Extraction
Source and target files are ingested. Unstructured files (PDF, DOC, TXT) are sent to Bedrock Claude Sonnet for field extraction. Structured files (JSON, XLSX, CSV) are parsed directly via Python. All extracted fields are saved to S3 and the database with status tracking.

### Step 2 — Initial LLM Mapping
Bedrock Claude Sonnet performs an initial pass at field mapping — matching source fields to candidate target fields based on name semantics and data types. Results are stored in the database pending user confirmation.

### Step 3 — User Input
A human reviewer confirms, rejects, or corrects the initial mappings. This step is critical for regulated environments where mapping accuracy directly affects downstream data quality and compliance.

### Step 4 — Vector DB Indexing
Confirmed fields and their surrounding document chunks are embedded and indexed in OpenSearch. Data lineage metadata is preserved — every chunk knows its source document, page, and field context.

### Step 5 — Final LLM Mapping
The batch retriever pulls relevant chunks from OpenSearch using hybrid retrieval (semantic + keyword). Bedrock Claude Sonnet performs the final mapping with full context: target field definitions, source field chunks, and business context files. This produces high-accuracy, explainable mappings.

### Step 6 — Output
Final mappings are saved to Excel, S3, and the database. Each mapping record includes the source field, target field, confidence score, rationale, and audit trail.

---

## Output Format

| Source Field | Target Field | Confidence | Rationale | Reviewer |
|---|---|---|---|---|
| ACCT-BAL-AMT-CUR | current_account_balance | High | Semantic match on account balance + currency context from business glossary | System |
| CUST-DOB-DT | customer_date_of_birth | High | Direct date of birth mapping confirmed by user | Human |
| TXN-AMT-CR | credit_transaction_amount | Medium | Partial match — CR suffix indicates credit; flagged for review | Human |

---

## Use Cases

- **Mainframe to cloud migration** — COBOL/JCL schema → modern REST API or cloud database schema
- **Legacy ERP modernization** — old ERP field names → new platform data model
- **Insurance core system replacement** — legacy policy administration fields → modern platform
- **Banking core transformation** — legacy account and transaction fields → target banking platform

---

## Roadmap

- [ ] Support for COBOL copybook parsing
- [ ] Fine-tuned embedding model for financial/insurance domain terminology
- [ ] Real-time streaming mapping (no batch retriever)
- [ ] Web UI for human review queue
- [ ] Integration with Apache Atlas for data catalog lineage
- [ ] Multi-LLM support (OpenAI, Gemini, local models)

---

## Contributing

Contributions welcome. Please open an issue first to discuss what you would like to change.

---

## Citation

If you use this system in your research or work, please cite:

```
@software{llm_field_mapper,
  author = {Sivasamy, Shalini},
  title = {LLM-Powered Intelligent Field Mapping System},
  year = {2026},
  url = {https://github.com/YOUR_USERNAME/llm-field-mapper}
}
```

---

## License

Apache License 2.0 — see [LICENSE](LICENSE) for details.

---

*Built for enterprise modernization teams working with regulated data in banking, insurance, and financial services.*
