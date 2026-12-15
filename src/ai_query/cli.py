"""
CLI Entrypoint for Governed Natural-Language BigQuery Analytics.

Runs end-to-end in local mock mode by default so reviewers can inspect the
full metadata-grounding -> SQL guardrail -> dry-run cost cap -> audit log flow
without needing live GCP credentials.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from src.ai_query.audit_logger import log_audit_event
from src.ai_query.catalog_context import format_catalog_prompt_context
from src.ai_query.cost_guard import DEFAULT_MAX_BYTES, check_query_cost
from src.ai_query.nl_to_sql import DeterministicMockGenerator, SQLGenerator
from src.ai_query.sql_guardrails import validate_sql


class _MockDryRunJob:
    def __init__(self, total_bytes_processed: int) -> None:
        self.total_bytes_processed = total_bytes_processed

    def result(self) -> list[dict[str, Any]]:
        return [
            {
                "SpeciesName": "Mule Deer",
                "ObservationYear": 2025,
                "ObservationCount": 142,
                "AvgMaskedLon": -111.5421,
                "AvgMaskedLat": 40.6184,
            }
        ]


class MockBigQueryClient:
    """Lightweight offline BigQuery client for reproducible local CLI runs."""

    def __init__(self, simulated_bytes: int = 12 * 1024 * 1024) -> None:
        self.simulated_bytes = simulated_bytes

    def query(self, sql: str, job_config: Any = None) -> _MockDryRunJob:
        return _MockDryRunJob(total_bytes_processed=self.simulated_bytes)


def run_governed_query(
    question: str,
    user: str = "local-analyst",
    generator: SQLGenerator | None = None,
    bq_client: Any | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    audit_log_path: Path = Path("logs/query_audit.jsonl"),
) -> dict[str, Any]:
    gen = generator or DeterministicMockGenerator()
    client = bq_client or MockBigQueryClient()

    catalog_ctx = format_catalog_prompt_context()
    generated_sql = gen.generate_sql(question, catalog_ctx)

    guardrail = validate_sql(generated_sql)
    if not guardrail.allowed:
        log_audit_event(
            log_path=audit_log_path,
            user=user,
            question=question,
            generated_sql=generated_sql,
            decision="BLOCKED",
            reasons=guardrail.violations,
        )
        return {
            "status": "BLOCKED",
            "stage": "sql_guardrails",
            "sql": generated_sql,
            "violations": guardrail.violations,
        }

    cost = check_query_cost(client, generated_sql, max_bytes=max_bytes)
    if not cost.allowed:
        log_audit_event(
            log_path=audit_log_path,
            user=user,
            question=question,
            generated_sql=generated_sql,
            decision="BLOCKED",
            reasons=[cost.message],
            estimated_bytes=cost.bytes_processed,
        )
        return {
            "status": "BLOCKED",
            "stage": "cost_guard",
            "sql": generated_sql,
            "violations": [cost.message],
            "estimated_bytes": cost.bytes_processed,
        }

    rows = [dict(r) for r in client.query(generated_sql).result()]
    log_audit_event(
        log_path=audit_log_path,
        user=user,
        question=question,
        generated_sql=generated_sql,
        decision="ALLOWED",
        reasons=[],
        estimated_bytes=cost.bytes_processed,
    )
    return {
        "status": "ALLOWED",
        "sql": generated_sql,
        "estimated_bytes": cost.bytes_processed,
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a governed NL-to-BigQuery-SQL query.")
    parser.add_argument("question", help="Natural-language analytics question.")
    parser.add_argument("--user", default="local-analyst", help="Requesting user identifier.")
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=DEFAULT_MAX_BYTES,
        help="Maximum allowed dry-run scan bytes.",
    )
    args = parser.parse_args()

    result = run_governed_query(
        question=args.question,
        user=args.user,
        max_bytes=args.max_bytes,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
