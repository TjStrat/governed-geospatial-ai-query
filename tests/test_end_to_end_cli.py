import json
from pathlib import Path

from src.ai_query.cli import MockBigQueryClient, run_governed_query


def test_end_to_end_allowed_query_writes_audit_log(tmp_path: Path):
    audit_file = tmp_path / "audit.jsonl"
    result = run_governed_query(
        question="How many Mule Deer observations were recorded by year?",
        user="biologist-demo",
        audit_log_path=audit_file,
    )
    assert result["status"] == "ALLOWED"
    assert len(result["rows"]) == 1

    lines = audit_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["decision"] == "ALLOWED"
    assert event["user"] == "biologist-demo"


def test_end_to_end_blocks_pii_and_logs_violations(tmp_path: Path):
    audit_file = tmp_path / "audit.jsonl"
    result = run_governed_query(
        question="Show ObserverEmail and exact X, Y coordinates for Greater Sage-Grouse",
        user="external-analyst",
        audit_log_path=audit_file,
    )
    assert result["status"] == "BLOCKED"
    assert result["stage"] == "sql_guardrails"
    assert len(result["violations"]) >= 3

    event = json.loads(audit_file.read_text(encoding="utf-8").strip())
    assert event["decision"] == "BLOCKED"


def test_end_to_end_blocks_over_budget_scan(tmp_path: Path):
    audit_file = tmp_path / "audit.jsonl"
    expensive_client = MockBigQueryClient(simulated_bytes=900 * 1024 * 1024)
    result = run_governed_query(
        question="Summarize Mule Deer observations",
        bq_client=expensive_client,
        max_bytes=500 * 1024 * 1024,
        audit_log_path=audit_file,
    )
    assert result["status"] == "BLOCKED"
    assert result["stage"] == "cost_guard"
