"""
Deterministic SQL & Governance Guardrail Engine.

Never trusts LLM-generated SQL blindly. Every query must pass:
1. Single read-only statement check (SELECT or WITH ... SELECT only; no DDL/DML or stacked `;`)
2. Certified Gold table/view allowlist check (blocks direct Silver/Staging table access)
3. Restricted column check (blocks PII columns and exact sensitive-species coordinates)
"""

from dataclasses import dataclass, field
import re

from src.ai_query.catalog_context import get_allowed_tables


FORBIDDEN_KEYWORDS = (
    "DROP",
    "DELETE",
    "TRUNCATE",
    "UPDATE",
    "INSERT",
    "MERGE",
    "CREATE",
    "ALTER",
    "GRANT",
    "REVOKE",
    "EXECUTE",
    "CALL",
)

# Columns that must never be projected or filtered by AI-generated queries
BLOCKED_COLUMNS = {
    "observername": "PII column (governed by BigQuery policy tag masking rules)",
    "observeremail": "PII column (governed by BigQuery policy tag masking rules)",
    "x": "Exact longitude (use physical MaskedX instead)",
    "y": "Exact latitude (use physical MaskedY instead)",
    "shape": "Exact geography (use MaskedSHAPE instead)",
}


@dataclass
class GuardrailResult:
    allowed: bool
    violations: list[str] = field(default_factory=list)


def _strip_comments(sql: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return no_line.strip()


def _extract_table_references(sql: str) -> list[str]:
    """Extract backticked or dotted table identifiers following FROM or JOIN."""
    pattern = re.compile(
        r"\b(?:FROM|JOIN)\s+`?([a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+)`?",
        flags=re.IGNORECASE,
    )
    return [match.group(1) for match in pattern.finditer(sql)]


def validate_sql(
    sql: str,
    allowed_tables: set[str] | None = None,
) -> GuardrailResult:
    """Validate generated BigQuery SQL against governance and safety policies."""
    violations: list[str] = []
    cleaned = _strip_comments(sql)
    if not cleaned:
        return GuardrailResult(allowed=False, violations=["Empty SQL query."])

    # 1. Disallow stacked multi-statements (allow a single optional trailing semicolon)
    body = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
    if ";" in body:
        violations.append("Multiple SQL statements are prohibited.")

    # 2. Must begin with SELECT or WITH
    if not re.match(r"^(SELECT|WITH)\b", body, flags=re.IGNORECASE):
        violations.append("Only read-only SELECT or WITH queries are permitted.")

    # 3. Block DDL/DML keywords anywhere as standalone tokens
    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{kw}\b", body, flags=re.IGNORECASE):
            violations.append(f"Forbidden SQL keyword detected: {kw}")

    # 4. Enforce certified Gold table/view allowlist
    allowlist = allowed_tables if allowed_tables is not None else get_allowed_tables()
    referenced_tables = _extract_table_references(body)
    if not referenced_tables:
        violations.append("Query must explicitly reference at least one certified fully-qualified BigQuery view/table.")
    else:
        for tbl in referenced_tables:
            if tbl.lower() not in allowlist:
                violations.append(f"Unapproved table/view reference blocked: `{tbl}`")

    # 5. Block PII & exact sensitive coordinate identifiers
    # Strip string literals first so prose values don't trigger false positives
    body_no_strings = re.sub(r"'[^']*'|\"[^\"]*\"", " ", body)
    for col, reason in BLOCKED_COLUMNS.items():
        if re.search(rf"(?<![a-zA-Z0-9_]){re.escape(col)}(?![a-zA-Z0-9_])", body_no_strings, flags=re.IGNORECASE):
            violations.append(f"Restricted column `{col}` blocked: {reason}")

    return GuardrailResult(allowed=len(violations) == 0, violations=violations)
