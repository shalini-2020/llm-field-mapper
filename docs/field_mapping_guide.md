# Field Mapping Guide

## Running the Pipeline

```bash
python main.py \
  --source examples/sample_source_schema.xlsx \
  --target examples/sample_target_schema.xlsx \
  --context examples/sample_context.txt \
  --output ./output
```

### Flags

| Flag | Description |
|------|-------------|
| `--skip-human-review` | Auto-accept initial mappings (dev only) |
| `--dry-run` | Extraction only; no Bedrock or OpenSearch calls |

## Human Review (Step 3)

For each initial mapping you can:

- **Accept** — confirm the proposed target field
- **Reject** — mark as `UNMAPPED`
- **Edit** — supply a corrected target field name

## Confidence Levels

| Level | Default threshold | Action |
|-------|-------------------|--------|
| High | ≥ 0.85 | Auto-acceptable in regulated flows after spot checks |
| Medium | ≥ 0.65 | Review recommended |
| Low | < 0.65 | Mandatory human review |

## Output Artifacts

- `output/field_mapping_output.xlsx` — final mappings with color-coded confidence
- `output/extraction_snapshot.json` — raw extracted fields
- `output/audit/audit_*.jsonl` — immutable decision log
- S3 uploads when bucket is configured in `.env`

## Troubleshooting

1. **Bedrock access denied** — enable Claude Sonnet 4.5 and Titan Embed in your AWS account/region.
2. **OpenSearch connection errors** — verify endpoint, IAM role, or username/password in `.env`.
3. **S3 skipped** — placeholder bucket names in config are ignored until you set real values.
