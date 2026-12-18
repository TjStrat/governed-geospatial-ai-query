# Data Governance Strategy & Architecture Decision Log (AI Data Access)

This decision log documents why and how AI-assisted natural-language querying is constrained over geospatial and wildlife BigQuery datasets.

---

## Decision 01 — Ground Prompts Directly in BigQuery Metadata & Certification Tables
- **Context**: Duplicating schemas in external YAML files quickly drifts from production BigQuery tables.
- **Decision**: Ground LLM prompts directly from BigQuery table/column `OPTIONS(description=...)` and `governance_meta.dataset_certification_metadata`, filtering strictly to `ApprovedForAIQuery = TRUE`.
- **Rationale**: Single source of truth. When data stewards update a column description or revoke AI eligibility in BigQuery, the agentic query layer inherits the change immediately.

## Decision 02 — Deterministic SQL Guardrails Over Prompt-Only Instructions
- **Context**: Prompt instructions ("please don't query PII or run DROP TABLE") are probabilistic and cannot be trusted as a security boundary.
- **Decision**: Enforce a deterministic Python validation layer (`src/ai_query/sql_guardrails.py`) on every generated query before it touches BigQuery:
  1. Single read-only `SELECT` / `WITH` statement only (blocks DDL/DML and stacked statements).
  2. Referenced tables/views must appear in the certified Gold allowlist (`public_access_gold.*`, `habitat_rasters.gcs_habitat_rasters_object_table`).
  3. Explicitly blocks PII columns (`ObserverName`, `ObserverEmail`) and exact coordinate columns (`X`, `Y`, `SHAPE`), guiding queries to physical `MaskedX`, `MaskedY`, and `MaskedSHAPE`.
- **Rationale**: Defense-in-depth alongside BigQuery IAM and Policy Tags. Even if an LLM hallucinates a column or a user attempts prompt injection, the query is blocked deterministically and logged.

## Decision 03 — Mandatory BigQuery Dry-Run Cost Cap
- **Context**: Natural-language queries against multi-million-row occurrence tables can accidentally trigger expensive full-table scans if date partition filters are omitted.
- **Decision**: Execute `QueryJobConfig(dry_run=True, use_query_cache=False)` before running any query and reject queries whose `total_bytes_processed` exceeds the configured cap (default `500 MB`).
- **Rationale**: Predictable cloud spend with actionable feedback telling users to add a date (`ObservationDate`) or species (`SpeciesName`) filter.
