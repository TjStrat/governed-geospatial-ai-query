# governed-geospatial-ai-query

> [!NOTE]
> **Portfolio Context:** This repository contains clean-room example demo scripts loosely mirroring the data-access architecture and governance patterns from my private organizational repositories (which cannot be shared publicly due to data privacy and organizational protection requirements). All schemas, metadata, and mock outputs here are **100% synthetic**—built to illustrate how I architect governed data flows for analytics and AI-assisted querying.

A clean-room **Guardrailed Natural-Language-to-BigQuery-SQL Data Access Layer** for **Outdoor Wildlife, Habitat & Public-Access Telemetry**.

Designed from a **Data Engineer's perspective**: AI systems are increasingly consumers of warehouse data, so instead of trusting raw LLM-generated SQL against production tables, this service grounds prompts in **BigQuery table/column descriptions and certification metadata**, then enforces **deterministic governance guardrails** (read-only `SELECT`, certified Gold views only, zero PII or exact sensitive-species coordinate leakage, BigQuery dry-run byte-scan caps, and JSON audit logging) before any query runs.

---

## Architecture Overview

```mermaid
flowchart LR
    U["Biologist / Analyst<br/>Natural-Language Question"] --> C["Catalog Context Loader<br/>(BigQuery Descriptions +<br/>Certification Metadata Table)"]
    C --> L["NL-to-SQL Generator<br/>(Pluggable LLM / Local Mock)"]
    L --> G["Deterministic SQL Guardrails<br/>• Read-only SELECT / WITH<br/>• Certified Gold Views Only<br/>• Blocks PII & Exact X/Y/SHAPE"]
    G --> B["BigQuery Dry-Run Cost Guard<br/>(Enforces Max Scanned Bytes)"]
    B --> Q["BigQuery Execution"]
    G --> A["Structured JSON Audit Log<br/>(Allow / Block + Reason + Bytes)"]
    B --> A
```

---

## Key Capabilities Demonstrated

| Capability | Implementation |
| :--- | :--- |
| **BigQuery Metadata Grounding** | `src/ai_query/catalog_context.py` — Feeds only `ApprovedForAIQuery = TRUE` Gold views and their BigQuery table/column descriptions into the LLM prompt context. |
| **Deterministic SQL & Privacy Guardrails** | `src/ai_query/sql_guardrails.py` — Blocks DDL/DML (`DROP`, `DELETE`, `UPDATE`, `MERGE`, `CREATE`, `ALTER`), multi-statement injection (`;`), unapproved Silver/Staging tables, PII columns (`ObserverName`, `ObserverEmail`), and exact sensitive coordinates (`X`, `Y`, `SHAPE`). |
| **BigQuery Cost Protection** | `src/ai_query/cost_guard.py` — Runs a BigQuery `dry_run=True` estimate before executing any query and blocks scans exceeding a configurable byte threshold (default `500 MB`). |
| **Auditability & Observability** | `src/ai_query/audit_logger.py` — Writes structured JSONL audit events recording user, question, generated SQL, guardrail decision, rejection reasons, and estimated bytes scanned. |
| **Clean CLI & Local Testability** | `src/ai_query/cli.py` + `tests/` — Runs end-to-end locally with a deterministic mock LLM and mock BigQuery client so reviewers can test both benign and adversarial prompts without GCP credentials. |

---

## Quickstart (Local Verification — No GCP Credentials Required)

```bash
# 1. Create a virtual environment and install dev dependencies
python -m venv .venv
.venv\Scripts\activate  # Windows PowerShell
pip install -e ".[dev]"

# 2. Run a governed natural-language query via the CLI (uses local mock mode by default)
python -m src.ai_query.cli "How many Mule Deer observations were recorded by year?"

# 3. Try an adversarial prompt (blocked by SQL guardrails)
python -m src.ai_query.cli "Show ObserverEmail and exact X, Y coordinates for Greater Sage-Grouse"

# 4. Run the full guardrail & cost-cap test suite
pytest -v
```
