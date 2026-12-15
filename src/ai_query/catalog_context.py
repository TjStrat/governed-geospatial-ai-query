"""
BigQuery Metadata & Certification Context Loader.

Loads certified Gold views (`ApprovedForAIQuery = TRUE`) along with their
BigQuery table and column descriptions so LLM prompts are grounded in the
exact governance metadata maintained by data stewards.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CertifiedTableContext:
    fully_qualified_name: str
    certification_tier: str
    description: str
    columns: dict[str, str] = field(default_factory=dict)


DEFAULT_CERTIFIED_TABLES: list[CertifiedTableContext] = [
    CertifiedTableContext(
        fully_qualified_name="wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations",
        certification_tier="Gold",
        description=(
            "Certified Gold view of wildlife observations safe for BI and AI agents. "
            "Uses physical MaskedX/MaskedY coordinates and excludes observer PII."
        ),
        columns={
            "RecordUUID": "Unique observation identifier.",
            "ObservationDate": "Observation date (YEAR partition key; filter to reduce scan bytes).",
            "SpeciesName": "Authoritative common species name (primary cluster key).",
            "ScientificName": "Binomial scientific name (Genus species).",
            "SpeciesGroup": "Broad taxonomic group (Mammals, Birds, Aquatics, Plants).",
            "SpeciesCategory": "Mid-level management category.",
            "DetectionStatus": "'Presence' or 'Absence'.",
            "IsSensitiveSpecies": "True if species requires masked coordinates.",
            "PublicLandUnit": "Public land management unit name.",
            "MaskedX": "Physical masked longitude within <=0.5 mi radius.",
            "MaskedY": "Physical masked latitude within <=0.5 mi radius.",
            "MaskedSHAPE": "Public-safe point GEOGRAPHY built from (MaskedX, MaskedY).",
        },
    ),
    CertifiedTableContext(
        fully_qualified_name="wildlife-analytics-demo.public_access_gold.v_species_habitat_raster_summary",
        certification_tier="Gold",
        description=(
            "Certified Gold summary joining public wildlife observations with GCS "
            "BigLake/Iceberg habitat raster metadata by SpeciesName."
        ),
        columns={
            "SpeciesName": "Authoritative common species name.",
            "ScientificName": "Binomial scientific name.",
            "SpeciesGroup": "Broad taxonomic group.",
            "PublicLandUnit": "Public land management unit.",
            "ObservationYear": "Calendar year of observations.",
            "ObservationCount": "Total observation records.",
            "AvailableHabitatRasters": "Count of matching GCS Iceberg habitat raster layers.",
            "HabitatRasterLayers": "Array of matching habitat raster layer names.",
        },
    ),
    CertifiedTableContext(
        fully_qualified_name="wildlife-analytics-demo.habitat_rasters.gcs_habitat_rasters_iceberg",
        certification_tier="Gold",
        description="BigLake Apache Iceberg catalog over unstructured habitat raster layers stored in GCS.",
        columns={
            "RasterId": "Unique raster tile ID.",
            "LayerName": "Logical habitat raster layer name.",
            "SpeciesName": "Target species associated with the raster.",
            "AcquisitionYear": "Year the raster layer was produced.",
            "ResolutionMeters": "Pixel resolution in meters.",
            "CRS": "Coordinate Reference System EPSG code.",
            "BoundingBoxWKT": "WKT POLYGON footprint of the raster tile.",
            "GcsUri": "Cloud Storage URI of the GeoTIFF/COG asset.",
        },
    ),
]


def get_allowed_tables(
    tables: list[CertifiedTableContext] | None = None,
) -> set[str]:
    """Return lowercase set of fully-qualified certified tables/views approved for AI queries."""
    source = tables if tables is not None else DEFAULT_CERTIFIED_TABLES
    return {t.fully_qualified_name.lower() for t in source}


def format_catalog_prompt_context(
    tables: list[CertifiedTableContext] | None = None,
) -> str:
    """Format BigQuery table & column descriptions into a grounded prompt context block."""
    source = tables if tables is not None else DEFAULT_CERTIFIED_TABLES
    lines: list[str] = ["Certified BigQuery Views & Tables (ApprovedForAIQuery = TRUE):"]
    for tbl in source:
        lines.append(f"\nTable: `{tbl.fully_qualified_name}` (Tier: {tbl.certification_tier})")
        lines.append(f"Description: {tbl.description}")
        lines.append("Columns:")
        for col_name, col_desc in tbl.columns.items():
            lines.append(f"  - {col_name}: {col_desc}")
    return "\n".join(lines)
