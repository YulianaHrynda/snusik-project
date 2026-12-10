import pytest

from ask_prozorro.guard import UnsafeQuery, guard_sql, sample_sql

TABLES = {"tenders_ua", "wins_lviv"}


def check(query):
    return guard_sql(query, "workspace", "prozorro_gold", TABLES)


def test_select_is_qualified_and_limited():
    result = check("SELECT region, count(*) FROM tenders_ua GROUP BY region")
    assert "workspace.prozorro_gold.tenders_ua" in result
    assert result.endswith("LIMIT 100")


def test_cte_is_allowed():
    assert "prozorro_gold.wins_lviv" in check("WITH x AS (SELECT * FROM wins_lviv) SELECT count(*) FROM x")


@pytest.mark.parametrize(
    "query",
    [
        "DROP TABLE tenders_ua",
        "DELETE FROM tenders_ua",
        "SELECT 1; SELECT 2",
        "SELECT * FROM workspace.lab_hrynda_pn.tenders_ua",
        "SELECT * FROM system.access.audit",
        "SELECT ai_query('m', title) FROM wins_lviv",
        "SELECT * FROM read_files('/Volumes/x')",
        "SELECT secret('a', 'b')",
        "INSERT INTO tenders_ua SELECT * FROM tenders_ua",
        "SELECT * FROM json.`/Volumes/x`",
        "not sql at all",
    ],
)
def test_unsafe_queries_are_rejected(query):
    with pytest.raises(UnsafeQuery):
        check(query)


@pytest.mark.parametrize("condition", ["cpv_division = '336'", "cpv_division IN ('0931')", "cpv_division LIKE '336%'"])
def test_long_code_in_division_is_explained(condition):
    with pytest.raises(UnsafeQuery, match="cpv_code LIKE"):
        check(f"SELECT sum(contract_value_uah) FROM wins_lviv WHERE {condition}")


def test_two_digit_division_is_allowed():
    assert check("SELECT count(*) FROM wins_lviv WHERE cpv_division = '33' AND cpv_code LIKE '336%'")


def test_sample_keeps_filter_and_drops_grouping():
    sample = sample_sql("SELECT supplier_id, count(*) FROM wins_lviv WHERE is_roadwork GROUP BY 1 ORDER BY 2 DESC", TABLES)
    assert sample == "SELECT tender_code, title FROM wins_lviv WHERE is_roadwork LIMIT 5"


def test_sample_skips_nested_queries():
    assert sample_sql("SELECT count(*) FROM (SELECT * FROM wins_lviv)", TABLES) is None
