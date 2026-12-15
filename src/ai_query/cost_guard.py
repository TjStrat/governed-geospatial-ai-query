"""
BigQuery Dry-Run Cost Guard.

Estimates bytes scanned via `QueryJobConfig(dry_run=True, use_query_cache=False)`
before executing any AI-generated query, blocking runaway full-table scans.
"""

from dataclasses import dataclass
from typing import Any

from google.cloud import bigquery


DEFAULT_MAX_BYTES = 500 * 1024 * 1024  # 500 MB default cap


@dataclass
class CostEstimate:
    allowed: bool
    bytes_processed: int
    max_bytes: int
    message: str


def check_query_cost(
    client: Any,
    sql: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> CostEstimate:
    """Run a BigQuery dry-run estimate and enforce the per-query byte-scan cap."""
    job_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    dry_run_job = client.query(sql, job_config=job_config)
    bytes_processed = int(dry_run_job.total_bytes_processed or 0)

    if bytes_processed > max_bytes:
        mb_est = bytes_processed / (1024 * 1024)
        mb_cap = max_bytes / (1024 * 1024)
        return CostEstimate(
            allowed=False,
            bytes_processed=bytes_processed,
            max_bytes=max_bytes,
            message=(
                f"Query blocked by cost guard: estimated {mb_est:.1f} MB exceeds "
                f"limit of {mb_cap:.1f} MB. Add an ObservationDate or SpeciesName filter."
            ),
        )

    return CostEstimate(
        allowed=True,
        bytes_processed=bytes_processed,
        max_bytes=max_bytes,
        message=f"Dry-run estimate OK: {bytes_processed:,} bytes.",
    )
