"""
LLM-Powered Intelligent Field Mapping System
Entry point for end-to-end pipeline execution
Author: Shalini Sivasamy
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from src.config_loader import PROJECT_ROOT, load_config
from src.extractor.field_parser import FieldParser
from src.extractor.pdf_extractor import PDFExtractor
from src.extractor.structured_extractor import StructuredExtractor
from src.mapper.llm_mapper import LLMMapper
from src.output.db_writer import DBWriter
from src.output.excel_writer import ExcelWriter
from src.output.s3_uploader import S3Uploader
from src.retriever.batch_retriever import BatchRetriever
from src.retriever.opensearch_client import OpenSearchClient
from src.validator.audit_logger import AuditLogger
from src.validator.conflict_detector import ConflictDetector
from src.validator.user_input_handler import UserInputHandler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="LLM-Powered Intelligent Field Mapping System",
    )
    parser.add_argument("--source", required=True, help="Path to source schema file")
    parser.add_argument("--target", required=True, help="Path to target schema file")
    parser.add_argument(
        "--context",
        required=False,
        help="Path to business context/glossary file",
    )
    parser.add_argument("--output", required=True, help="Output directory path")
    parser.add_argument(
        "--skip-human-review",
        action="store_true",
        help="Skip human review step (not recommended for production)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run extraction only without Bedrock mapping or OpenSearch",
    )
    return parser.parse_args()


def extract_fields(path: Path):
    """Route file to structured or unstructured extractor."""
    unstructured = {".pdf", ".doc", ".docx", ".txt"}
    if path.suffix.lower() in unstructured:
        return PDFExtractor().extract(path)
    return StructuredExtractor().extract(path)


def load_context(context_path: str | None) -> str:
    if not context_path:
        return ""
    path = Path(context_path)
    if not path.exists():
        raise FileNotFoundError(f"Context file not found: {path}")
    return path.read_text(encoding="utf-8", errors="replace")


def main() -> int:
    args = parse_args()
    audit = AuditLogger()
    db = DBWriter()
    job_id = audit.job_id

    logger.info("Starting LLM Field Mapping pipeline (job_id=%s)", job_id)
    audit.log("pipeline_start", {"source": args.source, "target": args.target})
    db.save_job_start(
        job_id,
        {"source": args.source, "target": args.target, "context": args.context},
    )

    source_path = Path(args.source)
    target_path = Path(args.target)
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)

    # Step 1: Field Extraction
    logger.info("Step 1: Extracting fields from source and target files")
    source_fields = extract_fields(source_path)
    target_fields = extract_fields(target_path)

    parser = FieldParser()
    for field in source_fields + target_fields:
        issues = parser.validate(field)
        if issues:
            logger.warning("Field validation issues for %s: %s", field.field_name, issues)

    logger.info(
        "Extracted %d source fields, %d target fields",
        len(source_fields),
        len(target_fields),
    )
    audit.log(
        "extraction_complete",
        {"source_count": len(source_fields), "target_count": len(target_fields)},
    )
    db.save_extractions(job_id, source_fields, target_fields)

    # Persist raw extraction snapshot locally
    extraction_snapshot = output_path / "extraction_snapshot.json"
    extraction_snapshot.write_text(
        json.dumps(
            {
                "source": [f.to_dict() for f in source_fields],
                "target": [f.to_dict() for f in target_fields],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    S3Uploader().upload_extractions(extraction_snapshot)

    if args.dry_run:
        logger.info("Dry run complete after extraction")
        print(f"\nDry run complete. Extraction snapshot: {extraction_snapshot}")
        return 0

    # Step 2: Initial LLM Mapping
    logger.info("Step 2: Running initial LLM mapping pass")
    context = load_context(args.context)
    mapper = LLMMapper()
    initial_mappings = mapper.initial_map(source_fields, target_fields, context=context)
    audit.log("initial_mapping_complete", {"mapping_count": len(initial_mappings)})
    db.save_initial_mappings(job_id, initial_mappings)

    # Step 3: Human Review
    if not args.skip_human_review:
        logger.info("Step 3: Human review of initial mappings")
        confirmed_mappings = UserInputHandler().review(initial_mappings)
        audit.log("human_review_complete", {"confirmed": len(confirmed_mappings)})
    else:
        confirmed_mappings = initial_mappings
        logger.warning(
            "Skipping human review — not recommended for regulated environments"
        )

    conflicts = ConflictDetector().detect(confirmed_mappings)
    if conflicts:
        audit.log("conflicts_detected", {"conflicts": conflicts})

    # Step 4: Vector DB Indexing
    logger.info("Step 4: Indexing fields and chunks in OpenSearch")
    os_client = OpenSearchClient()
    indexed = os_client.index_fields(source_fields, target_fields)
    audit.log("vector_index_complete", {"indexed_documents": indexed})

    # Step 5: Final LLM Mapping
    logger.info("Step 5: Running final LLM mapping with hybrid retrieval and context")
    retriever = BatchRetriever(os_client)
    final_mappings = mapper.final_map(
        confirmed_mappings=confirmed_mappings,
        retriever=retriever,
        source_fields=source_fields,
        target_fields=target_fields,
        context=context,
    )
    audit.log("final_mapping_complete", {"final_count": len(final_mappings)})
    db.save_final_mappings(job_id, final_mappings)

    # Step 6: Output
    logger.info("Step 6: Saving mapping output")
    cfg = load_config()
    excel_name = cfg.get("output", {}).get("excel_filename", "field_mapping_output.xlsx")
    excel_path = output_path / excel_name
    ExcelWriter().write(final_mappings, excel_path)

    s3_uri = S3Uploader().upload(excel_path)
    audit.log("output_complete", {"excel_path": str(excel_path), "s3_uri": s3_uri})

    review_count = sum(1 for m in final_mappings if m.confidence_level.value == "low")
    print(f"\nMapping complete. Output saved to: {excel_path}")
    print(f"Total mappings: {len(final_mappings)}")
    print(f"Low-confidence (review recommended): {review_count}")
    print(f"Audit log: {audit.get_log_path()}")
    if s3_uri:
        print(f"S3 location: {s3_uri}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
        sys.exit(130)
    except Exception as exc:
        logger.exception("Pipeline failed: %s", exc)
        sys.exit(1)
