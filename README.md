# Ask Prozorro

A chat agent that answers questions about Ukrainian public procurement in Ukrainian or English. It queries tables built from the open Prozorro API and shows the SQL and source or example tenders behind its answers.

UCU Big Data final project, Track 2 (AI Agent). Team Snusik: Yuliana Hrynda, Ostap Mnykh, Yulian Zaiats, Mykhailo Brytan.

## Submission documentation

- [Executive summary](docs/executive-summary.md)
- [Technical architecture](docs/technical-architecture.md)
- [Analysis and Track 2 evaluation report](docs/analysis-report.md)
- [Data product guide](docs/data-product-guide.md)
- [References and data sources](docs/references.md)

## What it covers

| Data | Scope | Questions it can answer |
|---|---|---|
| National | Approximately 7.45 million tenders created in Ukraine from 1 January 2025 in the project snapshot | Counts, buyers, regions, procedures, contract values |
| Detailed | Approximately 75,200 tenders of Lviv oblast buyers in the project snapshot, excluding direct contract reports | Suppliers, categories (CPV), bids, topic search |

The app header shows the counts and creation dates in the connected workspace. The agent explains when a question falls outside its coverage.

## How it works

```
Prozorro API
  ├─ change feed (all tenders, 1000 per page) ─┐
  └─ full documents (Lviv oblast) ─────────────┤
                                               ▼
              landing volume → bronze → silver → gold → quality checks
                                                  │
                                                  ├─ SQL warehouse ──┐
                                                  └─ vector index ───┤
                                                                     ▼
                                                   agent (tool calling) → chat app
```

| Step | Code | Result |
|---|---|---|
| Ingest | `src/ask_prozorro/feed.py`, `details.py` | One compressed JSON file per day. Personal contact fields are removed before saving |
| Bronze | `notebooks/02_bronze.py` | Raw JSON loaded incrementally with Auto Loader |
| Silver | `notebooks/03_silver.py` | Typed tables with the latest version of each tender |
| Gold | `notebooks/04_gold.py` | `tenders_ua`, `tenders_lviv`, `wins_lviv`, `cpv`, `search_docs` |
| Quality | `notebooks/05_quality.py` | Nine checks. The job stops if one fails |
| Index | `notebooks/06_index.py` | Embeddings for new or changed texts, then a Vector Search sync |
| Agent | `src/ask_prozorro/agent.py` | Two tools: `run_sql` and `search_tenders` |
| App | `src/app.py`, `src/static/index.html` | FastAPI chat on Databricks Apps |

The SQL tool checks that model-written SQL is a single read query and restricts table access to `tenders_ua`, `tenders_lviv`, `wins_lviv`, and `cpv`. The app grant script provides read access to the gold schema and model volume.

### Data decisions

- A supplier "wins" only when the contract is signed (`active` or `terminated`). Awards can stay active after their contract is cancelled.
- Buyers located in Kyiv city are often registered under Kyiv oblast. They are moved to `м. Київ`.
- Roadworks are found by category code and title (`is_roadwork`), because most are filed under a generic construction code. In a sample of 60 matches one was wrong.
- Only UAH contracts are summed. About 900 contracts use other currencies.
- Contracts above 10 billion UAH are flagged but kept, because the ones we found are mostly natural gas purchases by one buyer.

## Run it

Use Python 3.12, the Databricks CLI, and a workspace with Unity Catalog, serverless compute, Databricks Apps, AI Search (Vector Search), and access to the serving endpoints in [the app configuration](resources/chat.app.yml). The commands below use Bash and the bundle defaults of catalog `workspace` and prefix `prozorro`. The bundle looks up a warehouse named `Serverless Starter Warehouse`. If your workspace uses another warehouse, pass `--var "warehouse_id=<warehouse-id>"` to the bundle commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
export PYTHONPATH=src PYTHONUTF8=1
python -m pytest tests

databricks auth login --host "https://<workspace>" --profile ask-prozorro
export DATABRICKS_CONFIG_PROFILE=ask-prozorro
databricks vector-search-endpoints create-endpoint ask-prozorro STANDARD
databricks bundle validate
databricks bundle deploy
```

Create the AI Search endpoint once per workspace. If it already exists, reuse it. On Windows, use a Bash environment for the whole setup, or set `$env:PYTHONPATH = 'src'` and `$env:PYTHONUTF8 = '1'` in PowerShell for local Python commands. If Python cannot find the Kyiv timezone on Windows, install `tzdata` in the virtual environment.

Load the history once. The feed dates are Kyiv modification dates and the end boundary is exclusive. The example below requests days through 9 December 2026. Both crawlers skip finished partitions, so they can be restarted.

```bash
databricks schemas create prozorro_bronze workspace
databricks volumes create workspace prozorro_bronze landing MANAGED
python -m ask_prozorro.feed --start 2025-01-01 --end 2026-12-10 --out data/feed
python -m ask_prozorro.details --feed data/feed --out data/details
python scripts/upload_landing.py
```

Reuse the landing schema and volume if they already exist. Build the tables and index, then start the app. The first index build embeds every text and took over an hour on the project’s serverless compute. Run `databricks bundle summary` to find the deployed app name and use the same warehouse ID that the app resource uses.

```bash
databricks bundle run ask_prozorro_pipeline --params skip_ingest=true
python scripts/grant_app.py "<app-name>" "<warehouse-id>"
databricks bundle run ask_prozorro
```

Open the app from Databricks Apps or find its URL with `databricks apps get "<app-name>"`. Without `skip_ingest=true`, the job also downloads completed days after the latest feed partition. The daily 05:00 Europe/Kyiv schedule is defined and paused.

## Evaluation

```bash
export DATABRICKS_WAREHOUSE_ID="<warehouse-id>"
python evaluation/run_agent.py
python evaluation/run_retrieval.py --documents 1000 --queries 100
```

Run these commands in the same authenticated shell after the job builds the gold tables and index. The retrieval comparison also needs the Qwen3 Embedding 0.6B and Llama 3.3 70B serving endpoints. Rerunning the same model or sample size can overwrite its result file. See the [analysis report](docs/analysis-report.md#reproducing-the-evaluation) for what the evaluation measures.

### Agent answers

The set has 76 questions in Ukrainian and English. Expected values come from reference SQL that the agent never sees. Search questions pass when at least 70% of the first eight titles match the topic. The six questions the agent should decline were graded by reading the answers.

| Group | Questions | First attempt | Final run |
|---|---|---|---|
| National counts, money, rankings, table choice | 26 | 26 | 26 |
| Lviv categories, suppliers, competition | 22 | 21 | 22 |
| Should decline | 6 | 5 | 6 |
| Informal wording | 10 | 8 | 10 |
| Topic search | 10 | 10 | 9 |
| Roadworks (added later) | 2 | 2 | 2 |
| **Total** | **76** | **72** | **75** |

How to read these numbers:

- The first attempt is the fairer estimate, because we fixed the agent after reading its mistakes. It combines several runs, since groups were added over time.
- The model is not fully stable. A full run between the two columns scored 73 of 76 and broke three questions that had passed before. We now reject wrong category filters in code instead of relying on the prompt.
- Many questions name the exact CPV code or procedure, which makes them easier than real ones.
- A test set only catches errors its author thought of. Our reference SQL and the agent both looked for roadworks under CPV 45233, so the tests passed while the answer was wrong. Most buyers use the generic code 45230000-8. Checking a suspicious answer by hand raised the number of Lviv roadworks tenders from about 120 to 1,141 and the top supplier's 2025 contracts from 8 to 120.

The remaining miss is a search for hospital beds that also returned medical gowns. The median answer took 6.8 seconds and 90% took about 10 seconds or less. The slowest took 68 seconds while waiting for the model rate limit. The app switches to a second model in that case; the evaluation does not.

### Retrieval

We compared 15 setups on 1,000 tenders with 100 generated search requests, half in each language. Recall@10 is the share of requests where the original tender is in the top ten.

| Setup | Ukrainian | English |
|---|---|---|
| Keywords only, title + category | 0.50 | 0.06 |
| E5 + keywords, title | 0.54 | 0.22 |
| **E5 + keywords, title + category (used)** | **0.66** | **0.26** |
| E5 + keywords, title + category + items | 0.64 | 0.38 |
| Qwen3 + keywords, title + category + items | 0.68 | 0.54 |

Qwen3 scored highest, but its hosted endpoint handled about 215 texts per minute in our workspace, or nearly six hours for the full index. E5 is close on Ukrainian requests and runs on a CPU. The agent writes its search text in Ukrainian, which avoids the weak English results. With 50 requests per language, differences of a few points are not meaningful. The comparison uses our own keyword scoring, so the deployed hybrid index may rank slightly differently.

Full results are in `evaluation/results/`.

## Limitations

- Supplier and category answers exist only for Lviv oblast and exclude direct contract reports, which are most tenders by count.
- The OCP Data Registry offers no bulk file for Prozorro, so history comes from the API. That is why the window is two years and the details cover one oblast.
- The history crawl ran over several hours while tenders kept changing. A tender modified during the crawl is picked up by the next daily run.
- Some tenders are hidden or incomplete for security reasons during the war.
- The hosted models allow about two calls per second, so the app suits a demo, not many users at once.

## Use of AI assistants

The team used Claude Code (Anthropic) as a development tool. We set the topic, goals and scope and directed the work. We used Claude Code to write the code, tests, evaluation set and this README, and to run the pipeline and the evaluation.

OpenAI Codex helped prepare the final submission documentation from the repository and the team's saved evaluation results.

Inside the product, the agent uses hosted open-weight models. Llama 3.3 70B generated the search requests for the retrieval comparison.

## Sources

- [Prozorro public API](https://public-api.prozorro.gov.ua/api/2.5/tenders) and its [documentation](https://prozorro-api-docs.readthedocs.io)
- [OCP Data Registry: Prozorro](https://data.open-contracting.org/en/publication/154)
- CPV (DK 021:2015) codes and names as published in tender items
- [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), MIT license
