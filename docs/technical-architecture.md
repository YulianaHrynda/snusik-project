# Ask Prozorro technical architecture

## End-to-end flow

```mermaid
flowchart LR
    A["Prozorro change feed"] --> L["Unity Catalog landing volume"]
    A --> D["Lviv detail crawl"]
    D --> L
    L --> B["Bronze raw Delta tables"]
    B --> S["Silver typed Delta tables"]
    S --> G["Gold analytical tables"]
    G --> Q["Data quality checks"]
    Q --> V["E5 vectors and Delta Sync index"]
    G --> W["Databricks SQL warehouse"]
    V --> T["Tool-calling agent"]
    W --> T
    T --> C["FastAPI chat in Databricks Apps"]
```

## Source collection and landing

The national crawler reads the public change feed in pages of up to 1,000 records. It follows the API’s next-page URI within each day’s interval using Europe/Kyiv midnight boundaries. The feed exposes tender IDs, dates, buyers, procurement procedures, lots, and contracts. The second crawler selects buyers whose region begins with the configured Lviv prefix, excludes records with method type `reporting`, and requests tender details by ID. These detail responses provide titles, item classifications, awards, suppliers, and bids. The historical backfill uses the public API because the Open Contracting Partnership registry directs users to it for this dataset. [Prozorro API documentation](https://prozorro-api-docs.readthedocs.io/en/latest/) · [OCP Data Registry](https://data.open-contracting.org/en/publication/154)

Each crawler rate-limits requests and retries transient errors. Detail requests skip inaccessible records that return HTTP 403, 404, or 410. Before writing files, both crawlers recursively remove structured contact and signer fields. The detail crawler also drops attachment metadata and other fields the project does not query. Each day is written as gzip-compressed JSON Lines under `modified_date=YYYY-MM-DD/part.jsonl.gz`, with a temporary file renamed after the partition finishes. Reruns skip completed partitions. [Feed crawler](../src/ask_prozorro/feed.py) · [Detail crawler](../src/ask_prozorro/details.py) · [API client](../src/ask_prozorro/client.py)

## Delta transformations

**Bronze.** Auto Loader processes available files incrementally using separate schema state and checkpoints for the feed and detail inputs. Each row retains its raw JSON, modification partition, source path, and ingestion timestamp. [Bronze notebook](../notebooks/02_bronze.py) · [Auto Loader documentation](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader)

**Silver.** Spark parses JSON against explicit schemas and keeps the newest `dateModified` version per tender ID in each source. It normalizes buyer names and identifies Kyiv city from buyer locality. It also flattens contracts, items, and awards for joins, deduplicates contracts by contract ID, and represents money as fixed-point decimals. [Silver notebook](../notebooks/03_silver.py)

**Gold.** The gold build filters the tender marts to tenders created from 1 January 2025 in Kyiv time. It treats active and terminated contracts as signed and sums UAH amounts. Supplier wins also require a matching active award. The Lviv tender mart uses the first item’s CPV code to categorize a tender, while the CPV lookup counts distinct tenders across all items. The roadworks flag combines construction-related CPV codes with Ukrainian title patterns. [Gold notebook](../notebooks/04_gold.py)

| Gold table | Grain and purpose |
|---|---|
| `tenders_ua` | One row per tender nationwide, with buyer, region, procedure and signed contract measures |
| `tenders_lviv` | One row per detailed Lviv tender, with title, category, first-item CPV, expected UAH value, and active bids |
| `wins_lviv` | One row per qualifying signed contract joined to its tender and supplier award |
| `cpv` | One row per CPV code observed in detailed items, with its common name and distinct-tender count |
| `search_docs` | One row per detailed tender with a title, with search text and metadata |
| `search_vectors` | One row per indexed tender, with document metadata and its embedding |
| `quality_results` | One row per quality check per job run, with violation count, threshold, result, and timestamp |

**Quality gate.** The job writes and tests nine checks before indexing. It allows zero invalid feed rows, duplicate identifiers across the three analytical grains, missing national tender codes or dates, and negative national contract values. It allows up to 50 missing supplier IDs, 100 missing Lviv detail records under the coverage check, and 100 missing Lviv CPV codes. Exceeding any threshold fails the task and blocks the dependent index step. [Quality notebook](../notebooks/05_quality.py)

## Search and query serving

The index task embeds each document’s title, capped at 300 characters, plus its CPV name. The CPU-based multilingual E5 model produces normalized 384-dimensional vectors with separate prefixes for documents and queries. The task embeds new or changed content hashes, removes vectors for deleted search documents, and creates or refreshes a triggered Delta Sync index. It waits for a ready index with the expected number of rows. [Index notebook](../notebooks/06_index.py) · [E5 model card](https://huggingface.co/intfloat/multilingual-e5-small) · [Databricks AI Search](https://docs.databricks.com/aws/en/ai-search/ai-search)

A FastAPI endpoint forwards a question and recent conversation turns to the hosted model. The model can request `run_sql` for aggregates and rankings or `search_tenders` for topic examples. The SQL guard parses a single read query, qualifies table references, limits access to the four analytical tables, blocks selected function families, and caps returned rows at 100. The search tool combines a Ukrainian query string with its E5 embedding and can filter by creation year. The agent has an eight-step limit and returns answer text, SQL and result rows when available, source or example tender links when available, and elapsed time. [Agent](../src/ask_prozorro/agent.py) · [SQL guard](../src/ask_prozorro/guard.py) · [FastAPI app](../src/app.py)

## Deployment and refresh

The Databricks bundle defines the six-task pipeline and the chat app. The app resource grants warehouse use and serving endpoint query access. The Unity Catalog grant script provides the app principal with catalog and gold schema access, including read access to the model volume. The hosted app can use a fallback chat model if the primary endpoint is rate limited. The job has at most one concurrent run and a paused daily 05:00 Europe/Kyiv schedule. A manual run can build tables from previously uploaded landing files. [Pipeline configuration](../resources/pipeline.job.yml) · [App configuration](../resources/chat.app.yml) · [Deployment instructions](../README.md#run-it)
