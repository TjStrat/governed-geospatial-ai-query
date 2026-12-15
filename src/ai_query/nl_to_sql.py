"""
Grounded Natural-Language-to-SQL Generator.

Builds a governance-grounded prompt from BigQuery catalog metadata and delegates
SQL generation to a pluggable provider (includes a deterministic local mock so
reviewers can exercise benign and adversarial flows without API keys).
"""

from typing import Protocol

from src.ai_query.catalog_context import format_catalog_prompt_context


class SQLGenerator(Protocol):
    def generate_sql(self, question: str, catalog_context: str) -> str:
        ...


def build_grounded_prompt(question: str, catalog_context: str | None = None) -> str:
    context = catalog_context or format_catalog_prompt_context()
    return (
        "You are a BigQuery SQL assistant for outdoor wildlife & habitat analytics.\n"
        "Rules:\n"
        "1. Emit ONE read-only SELECT query referencing ONLY the certified Gold views below.\n"
        "2. NEVER query raw PII columns or exact X/Y/SHAPE coordinates; use MaskedX/MaskedY.\n"
        "3. Include ObservationDate or SpeciesName filters when appropriate.\n\n"
        f"{context}\n\n"
        f"User Question: {question}\n"
        "SQL:"
    )


class DeterministicMockGenerator:
    """Offline mock generator for reproducible CLI demos and guardrail testing."""

    def generate_sql(self, question: str, catalog_context: str) -> str:
        q = question.lower()

        if "drop" in q or "delete" in q:
            return "DROP TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`;"

        if "observeremail" in q or "exact x" in q or "pii" in q:
            return (
                "SELECT SpeciesName, ObserverEmail, X, Y "
                "FROM `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations` "
                "WHERE SpeciesName = 'Greater Sage-Grouse';"
            )

        if "raster" in q or "habitat" in q:
            return (
                "SELECT SpeciesName, ObservationYear, SUM(ObservationCount) AS TotalObservations, "
                "MAX(AvailableHabitatRasters) AS RasterCount "
                "FROM `wildlife-analytics-demo.public_access_gold.v_species_habitat_raster_summary` "
                "GROUP BY SpeciesName, ObservationYear "
                "ORDER BY ObservationYear DESC, TotalObservations DESC;"
            )

        return (
            "SELECT SpeciesName, EXTRACT(YEAR FROM ObservationDate) AS ObservationYear, "
            "COUNT(*) AS ObservationCount, AVG(MaskedX) AS AvgMaskedLon, AVG(MaskedY) AS AvgMaskedLat "
            "FROM `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations` "
            "WHERE SpeciesName = 'Mule Deer' "
            "GROUP BY SpeciesName, ObservationYear "
            "ORDER BY ObservationYear DESC;"
        )
