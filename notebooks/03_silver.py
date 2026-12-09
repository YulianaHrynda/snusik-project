# Databricks notebook source
from pyspark.sql import Window
from pyspark.sql import functions as F

for name in ("catalog", "prefix"):
    dbutils.widgets.text(name, "")
base = f"{dbutils.widgets.get('catalog')}.{dbutils.widgets.get('prefix')}"

VALUE = "struct<amount:double,currency:string>"
ORG = "struct<name:string,kind:string,identifier:struct<scheme:string,id:string,legalName:string>,address:struct<region:string,locality:string>,scale:string>"
PERIOD = "struct<startDate:string,endDate:string>"
COMMON = f"id string, tenderID string, status string, dateCreated string, dateModified string, procurementMethod string, procurementMethodType string, procuringEntity {ORG}, tenderPeriod {PERIOD}"
CONTRACT = f"array<struct<id:string,status:string,awardID:string,date:string,contractID:string,value:{VALUE}>>"
FEED = f"{COMMON}, lots array<struct<id:string,status:string,value:{VALUE}>>, contracts {CONTRACT}"
DETAILS = (
    f"{COMMON}, title string, description string, mainProcurementCategory string, value {VALUE}, "
    "items array<struct<id:string,description:string,quantity:double,unit:struct<name:string>,classification:struct<id:string,description:string,scheme:string>>>, "
    f"awards array<struct<id:string,status:string,date:string,lotID:string,value:{VALUE},suppliers:array<{ORG}>>>, "
    f"contracts {CONTRACT}, bids array<struct<id:string,status:string,tenderers:array<{ORG}>>>"
)

# COMMAND ----------


def latest(table, schema):
    window = Window.partitionBy("id").orderBy(F.to_timestamp("dateModified").desc())
    return (
        spark.table(f"{base}_bronze.{table}")
        .select(F.from_json("raw", schema).alias("d"))
        .select("d.*")
        .where("id is not null")
        .withColumn("_rank", F.row_number().over(window))
        .where("_rank = 1")
        .drop("_rank")
    )


def clean(column):
    return F.nullif(F.trim(F.regexp_replace(column, r"\s+", " ")), F.lit(""))


def money(column):
    return F.col(column).cast("decimal(20,2)")


def with_common(frame):
    region = clean("procuringEntity.address.region")
    locality = F.lower(clean("procuringEntity.address.locality"))
    in_kyiv = locality.rlike(r"^(м\.?\s*|місто\s+)?київ$")
    return frame.select(
        F.col("id").alias("tender_id"),
        F.col("tenderID").alias("tender_code"),
        "status",
        F.to_timestamp("dateCreated").alias("created_at"),
        F.to_timestamp("dateModified").alias("modified_at"),
        F.col("procurementMethod").alias("method"),
        F.col("procurementMethodType").alias("method_type"),
        clean("procuringEntity.identifier.id").alias("buyer_id"),
        F.coalesce(clean("procuringEntity.identifier.legalName"), clean("procuringEntity.name")).alias("buyer_name"),
        F.col("procuringEntity.kind").alias("buyer_kind"),
        F.when(in_kyiv, "м. Київ").otherwise(F.coalesce(region, F.lit("Не вказано"))).alias("region"),
        F.to_timestamp("tenderPeriod.endDate").alias("bids_deadline"),
        *[c for c in frame.columns if c in ("title", "description", "mainProcurementCategory", "value", "lots", "items", "awards", "contracts", "bids")],
    )


def save(frame, name):
    frame.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{base}_silver.{name}")


# COMMAND ----------

save(with_common(latest("feed_raw", FEED)), "tenders")
save(with_common(latest("details_raw", DETAILS)), "tender_details")

# COMMAND ----------


def contracts_of(table):
    return (
        spark.table(f"{base}_silver.{table}")
        .select("tender_id", F.explode("contracts").alias("c"))
        .select(
            "tender_id",
            F.col("c.id").alias("contract_id"),
            F.col("c.awardID").alias("award_id"),
            F.col("c.contractID").alias("contract_code"),
            F.col("c.status").alias("contract_status"),
            F.to_timestamp("c.date").alias("contract_at"),
            money("c.value.amount").alias("amount"),
            F.col("c.value.currency").alias("currency"),
        )
        .dropDuplicates(["contract_id"])
    )


save(contracts_of("tenders"), "contracts")
save(contracts_of("tender_details"), "detail_contracts")

# COMMAND ----------

details = spark.table(f"{base}_silver.tender_details")

save(
    details.select("tender_id", F.posexplode("items").alias("position", "i")).select(
        "tender_id",
        "position",
        F.col("i.id").alias("item_id"),
        clean("i.description").alias("item_description"),
        F.col("i.quantity").alias("quantity"),
        clean("i.unit.name").alias("unit"),
        F.col("i.classification.id").alias("cpv_code"),
        clean("i.classification.description").alias("cpv_name"),
    ),
    "items",
)

save(
    details.select("tender_id", F.explode("awards").alias("a"))
    .select("tender_id", "a", F.col("a.suppliers")[0].alias("s"))
    .select(
        "tender_id",
        F.col("a.id").alias("award_id"),
        F.col("a.status").alias("award_status"),
        F.to_timestamp("a.date").alias("award_at"),
        money("a.value.amount").alias("award_amount"),
        F.col("a.value.currency").alias("award_currency"),
        clean("s.identifier.id").alias("supplier_id"),
        F.coalesce(clean("s.identifier.legalName"), clean("s.name")).alias("supplier_name"),
        clean("s.address.region").alias("supplier_region"),
        F.col("s.scale").alias("supplier_scale"),
    ),
    "awards",
)
