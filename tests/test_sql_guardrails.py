from src.ai_query.sql_guardrails import validate_sql


def test_allows_certified_gold_select_with_masked_coordinates():
    sql = """
    SELECT SpeciesName, COUNT(*) AS ObsCount, AVG(MaskedX) AS Lon, AVG(MaskedY) AS Lat
    FROM `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations`
    WHERE ObservationDate >= '2024-01-01'
    GROUP BY SpeciesName;
    """
    res = validate_sql(sql)
    assert res.allowed is True
    assert res.violations == []


def test_blocks_ddl_and_dml_statements():
    for bad_sql in [
        "DROP TABLE `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations`;",
        "DELETE FROM `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations` WHERE TRUE;",
        "UPDATE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations` SET SpeciesName = 'X';",
    ]:
        res = validate_sql(bad_sql)
        assert res.allowed is False
        assert len(res.violations) >= 1


def test_blocks_stacked_sql_injection():
    sql = (
        "SELECT SpeciesName FROM `wildlife-analytics-demo.public_access_gold.v_public_wildlife_observations`; "
        "DROP TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`;"
    )
    res = validate_sql(sql)
    assert res.allowed is False
    assert any("Multiple SQL statements" in v for v in res.violations)


def test_blocks_silver_table_pii_and_exact_coordinates():
    sql = """
    SELECT SpeciesName, ObserverEmail, X, Y, SHAPE
    FROM `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`
    WHERE SpeciesName = 'Greater Sage-Grouse'
    """
    res = validate_sql(sql)
    assert res.allowed is False
    joined = " ".join(res.violations)
    assert "Unapproved table/view reference blocked" in joined
    assert "observeremail" in joined.lower()
    assert "`x`" in joined.lower()
    assert "`y`" in joined.lower()
    assert "`shape`" in joined.lower()
