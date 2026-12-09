# Databricks notebook source
for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
base = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}"
silver, gold = f"{base}_silver", f"{base}_gold"

CHECKS = [
    ("feed_json_unparsed", f"SELECT count(*) FROM {base}_bronze.feed_raw WHERE get_json_object(raw, '$.id') IS NULL", 0),
    ("tenders_ua_duplicate_ids", f"SELECT count(*) - count(DISTINCT tender_id) FROM {gold}.tenders_ua", 0),
    ("tenders_lviv_duplicate_ids", f"SELECT count(*) - count(DISTINCT tender_id) FROM {gold}.tenders_lviv", 0),
    ("wins_lviv_duplicate_contracts", f"SELECT count(*) - count(DISTINCT contract_id) FROM {gold}.wins_lviv", 0),
    ("tenders_ua_missing_code_or_date", f"SELECT count(*) FROM {gold}.tenders_ua WHERE tender_code IS NULL OR created_date IS NULL", 0),
    ("wins_lviv_missing_supplier", f"SELECT count(*) FROM {gold}.wins_lviv WHERE supplier_id IS NULL", 50),
    ("negative_contract_values", f"SELECT count(*) FROM {silver}.contracts WHERE amount < 0", 0),
    ("lviv_tenders_missing_details", f"SELECT count(*) FROM {gold}.tenders_ua u LEFT ANTI JOIN {gold}.tenders_lviv l ON u.tender_id = l.tender_id WHERE u.region = 'Львівська область' AND u.method_type <> 'reporting'", 100),
    ("tenders_lviv_missing_cpv", f"SELECT count(*) FROM {gold}.tenders_lviv WHERE cpv_code IS NULL", 100),
]

# COMMAND ----------

rows = [(name, spark.sql(query).first()[0], limit) for name, query, limit in CHECKS]
results = spark.createDataFrame(rows, "check_name string, violations long, allowed long").selectExpr(
    "*", "violations <= allowed AS passed", "current_timestamp() AS checked_at"
)
results.write.mode("append").saveAsTable(f"{gold}.quality_results")
failed = [r for r in rows if r[1] > r[2]]
for row in rows:
    print(row)
if failed:
    raise AssertionError(f"Quality checks failed: {failed}")
