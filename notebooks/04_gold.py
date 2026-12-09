# Databricks notebook source
for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
base = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}"
silver, gold = f"{base}_silver", f"{base}_gold"
KYIV = "from_utc_timestamp({}, 'Europe/Kyiv')"
SIGNED = "contract_status IN ('active', 'terminated')"
NOT_COMPETITIVE = "('reporting', 'negotiation', 'negotiation.quick')"

# COMMAND ----------

spark.conf.set("spark.sql.session.timeZone", "UTC")

spark.sql(f"""
CREATE OR REPLACE TABLE {gold}.tenders_ua AS
WITH signed AS (
  SELECT tender_id,
         count(*) AS contract_count,
         sum(CASE WHEN currency = 'UAH' THEN amount END) AS contract_value_uah,
         max(amount) AS max_contract_amount
  FROM {silver}.contracts WHERE {SIGNED} GROUP BY tender_id
)
SELECT t.tender_id, t.tender_code,
       to_date({KYIV.format('t.created_at')}) AS created_date,
       year({KYIV.format('t.created_at')}) AS created_year,
       t.status, t.method_type,
       t.method_type NOT IN {NOT_COMPETITIVE} AS is_competitive,
       t.buyer_id, t.buyer_name, t.buyer_kind, t.region,
       coalesce(s.contract_count, 0) AS contract_count,
       s.contract_value_uah,
       coalesce(s.max_contract_amount > 10000000000, false) AS is_value_suspect
FROM {silver}.tenders t LEFT JOIN signed s USING (tender_id)
WHERE t.created_at >= '2024-12-31T22:00:00Z'
""")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {gold}.tenders_lviv AS
WITH main_item AS (
  SELECT tender_id, min_by(cpv_code, position) AS cpv_code, min_by(cpv_name, position) AS cpv_name,
         count(*) AS item_count,
         array_join(slice(array_distinct(transform(array_sort(collect_list(struct(position, item_description))), x -> x.item_description)), 1, 15), '; ') AS items_text
  FROM {silver}.items GROUP BY tender_id
)
SELECT t.tender_id, t.tender_code,
       to_date({KYIV.format('t.created_at')}) AS created_date,
       year({KYIV.format('t.created_at')}) AS created_year,
       t.status, t.method_type,
       t.method_type NOT IN {NOT_COMPETITIVE} AS is_competitive,
       t.mainProcurementCategory AS category,
       nullif(trim(regexp_replace(t.title, '\\\\s+', ' ')), '') AS title,
       nullif(trim(regexp_replace(t.description, '\\\\s+', ' ')), '') AS description,
       i.items_text, i.item_count, i.cpv_code, i.cpv_name, left(i.cpv_code, 2) AS cpv_division,
       t.buyer_id, t.buyer_name,
       CASE WHEN t.value.currency = 'UAH' THEN CAST(t.value.amount AS DECIMAL(20,2)) END AS expected_value_uah,
       coalesce(size(filter(t.bids, b -> b.status = 'active')), 0) AS active_bids,
       concat('https://prozorro.gov.ua/tender/', t.tender_code) AS url
FROM {silver}.tender_details t LEFT JOIN main_item i USING (tender_id)
WHERE t.created_at >= '2024-12-31T22:00:00Z'
""")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {gold}.wins_lviv AS
WITH names AS (
  SELECT supplier_id, max_by(supplier_name, award_at) AS supplier_name FROM {silver}.awards GROUP BY supplier_id
)
SELECT c.contract_id, c.contract_code, t.tender_id, t.tender_code, t.title, t.cpv_code, t.cpv_name, t.cpv_division,
       t.buyer_id, t.buyer_name, t.method_type, t.is_competitive, t.created_year,
       to_date({KYIV.format('a.award_at')}) AS award_date,
       year({KYIV.format('a.award_at')}) AS award_year,
       a.supplier_id, coalesce(n.supplier_name, a.supplier_name) AS supplier_name, a.supplier_region, a.supplier_scale,
       CASE WHEN c.currency = 'UAH' THEN c.amount END AS contract_value_uah,
       t.url
FROM {silver}.detail_contracts c
JOIN {silver}.awards a ON a.award_id = c.award_id AND a.tender_id = c.tender_id
JOIN {gold}.tenders_lviv t ON t.tender_id = c.tender_id
LEFT JOIN names n ON n.supplier_id = a.supplier_id
WHERE c.{SIGNED} AND a.award_status = 'active'
""")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE TABLE {gold}.cpv AS
SELECT cpv_code, mode(cpv_name) AS cpv_name, left(cpv_code, 2) AS cpv_division, count(DISTINCT tender_id) AS tender_count
FROM {silver}.items WHERE cpv_code IS NOT NULL GROUP BY cpv_code
""")

# COMMAND ----------

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {gold}.search_docs (
  tender_id STRING NOT NULL, tender_code STRING, title STRING, buyer_name STRING, cpv_code STRING, cpv_name STRING,
  cpv_division STRING, created_year INT, expected_value_uah DOUBLE, url STRING, content STRING
) TBLPROPERTIES (delta.enableChangeDataFeed = true)
""")
spark.sql(f"""
MERGE INTO {gold}.search_docs d
USING (
  SELECT tender_id, tender_code, title, buyer_name, cpv_code, cpv_name, cpv_division, created_year,
         CAST(expected_value_uah AS DOUBLE) AS expected_value_uah, url,
         left(concat_ws('\\n', title, cpv_name, left(items_text, 700), left(description, 500)), 1800) AS content
  FROM {gold}.tenders_lviv WHERE title IS NOT NULL
) s ON d.tender_id = s.tender_id
WHEN MATCHED AND (d.content <> s.content OR NOT d.expected_value_uah <=> s.expected_value_uah) THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
WHEN NOT MATCHED BY SOURCE THEN DELETE
""")
