"""
Structured JSONL Audit Logger for Governed AI Queries.

Records every natural-language request, generated SQL, guardrail decision,
violation reasons, and dry-run byte estimate for governance review.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path


@dataclass
class AuditEvent:
    timestamp_utc: str
    user: str
    question: str
    generated_sql: str
    decision: str  # "ALLOWED" or "BLOCKED"
    reasons: list[str]
    estimated_bytes: int | None = None


def log_audit_event(
    log_path: Path,
    user: str,
    question: str,
    generated_sql: str,
    decision: str,
    reasons: list[str],
    estimated_bytes: int | None = None,
) -> AuditEvent:
    event = AuditEvent(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        user=user,
        question=question,
        generated_sql=generated_sql,
        decision=decision,
        reasons=reasons,
        estimated_bytes=estimated_bytes,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(event)) + "\n")
    return event
