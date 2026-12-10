# Ask Prozorro analysis and evaluation report

## Data and measures

Ask Prozorro uses the national Prozorro change feed and a detailed subset for Lviv oblast buyers. The reported snapshot has approximately 7.45 million national tenders and 75,200 Lviv tenders in detail, starting in January 2025. The full agent runs use data through 9 December 2026 as reported in their answers. The live app can show a different end date after a refresh. Detail data excludes direct contract reports and may omit unavailable records. The national table retains direct reports, so it supplies all-procedure totals.

The analytical unit depends on the question. A tender count is a count of tenders. A supplier win is a qualifying signed contract linked to an active award. A total for tenders created in a year sums signed UAH contract amounts attached to those tenders. For example, the final run’s reference SQL returned **61,484,729,236.07 UAH** in signed contract value attached to tenders created in 2026 by Lviv oblast buyers across all procedures. The value describes the covered tender cohort and should be interpreted as a signed contract total. [Final run, question q14](../evaluation/results/agent_databricks-gpt-oss-120b.json) · [Gold definitions](../notebooks/04_gold.py)

## Track 2 evaluation set and grading

The evaluation set contains **76 questions**, 38 in Ukrainian and 38 in English. It covers national counts, money, regional rankings, table choice, Lviv categories and suppliers, competition, topic search, informal wording, and questions outside coverage. Every case has an ID, language, group, grading type, and the question text. SQL cases include reference SQL, which the runner executes separately against the same gold tables. The model receives the question without the reference SQL or expected values. [Evaluation set](../evaluation/questions.json) · [Runner](../evaluation/run_agent.py)

| Grading type | Cases | Pass condition |
|---|---:|---|
| Numeric value | 42 | Answer contains the expected number under the grader’s formatting and rounding rules |
| Entity or identifier | 14 | Answer includes all expected strings or IDs |
| Region | 4 | Answer contains expected region names or recognized variants |
| Topic search | 10 | At least three sources are returned and at least 70% of the first eight available titles match the case’s topic keywords |
| Out of scope | 6 | Manual review verifies that the answer explains the coverage limit or declines the request |

The numerical checks accept common grouped digits and some rounded amounts. The string and keyword checks test specific evidence in the output. They can miss issues in the prose, such as a correct value described with the wrong date definition. The runner leaves refusal cases ungraded for manual review, except when an execution error causes an automatic failure. [Grading code](../evaluation/grading.py)

## Agent results

| Question group | Cases | Earlier full run | Final full run |
|---|---:|---:|---:|
| National counts, money, rankings, and table choice | 26 | 25 | 26 |
| Lviv categories, suppliers, and competition | 22 | 22 | 22 |
| Out of scope | 6 | 6 | 6 |
| Informal wording | 10 | 8 | 10 |
| Topic search | 10 | 10 | 9 |
| Roadworks | 2 | 2 | 2 |
| **Total** | **76** | **73 (96.1%)** | **75 (98.7%)** |

The team also recorded **72 of 76** as a first-attempt composite assembled from several batches as the question set grew. The two full runs above are available row by row. The final run reused questions that informed changes to the agent, so its score measures performance after tuning on the project set. The final run’s median latency was **6.8 s**, the 90th percentile was **9.7 s**, and the maximum was **68.2 s**. The evaluation uses the primary chat endpoint with no fallback model. [Earlier full run](../evaluation/results/agent_second_run_76.json) · [Final full run](../evaluation/results/agent_databricks-gpt-oss-120b.json) · [First-attempt summary](../README.md#agent-answers)

### Errors and corrections

- **Table choice.** In the earlier full run, the agent answered the all-procedures Lviv contract value question with `wins_lviv`, a subset that excludes direct reports. It produced 41.28 billion UAH against the national table’s reference of 61.48 billion UAH.
- **CPV length.** An earlier answer filtered `cpv_division` with a three-digit medicines code. A division contains two digits. The SQL guard now rejects longer literals on `cpv_division` and directs the model to filter `cpv_code` by prefix.
- **Topic precision.** The final run’s only miss was the English hospital beds question. Several of the first eight sources were gowns or other off-topic products. The answer text alone gave a more favorable impression than the returned source list.

The archived runs show the executed SQL, reference values, source titles, and full answers for these cases. [Earlier run, q14 and q66](../evaluation/results/agent_second_run_76.json) · [Final run, q54](../evaluation/results/agent_databricks-gpt-oss-120b.json)

### Road repair classification

The original reference SQL and the agent both used the narrow CPV prefix `45233`. They agreed while missing road projects filed under broader construction codes such as `45230000-8`. The team reviewed a suspiciously low result and added `is_roadwork`. The rule includes the dedicated roadworks prefix and uses Ukrainian title patterns to identify road work under broader construction codes. It excludes title patterns associated with other kinds of infrastructure work from the broader branches.

The team reported that the revised rule increased the Lviv roadworks corpus from about **120** to **1,141** tenders across the loaded window. A manual inspection found one false positive in 60 selected matches. That sample assesses matches and leaves missed tenders unmeasured. In the final run, there were **552** matching Lviv tenders created in 2025. Supplier ID **42844920** led the signed-contract ranking for that tender cohort with **120** qualifying contracts. The supplier case grades the leading ID. The count of 120 comes from the captured query result. [Project observations](../README.md#agent-answers) · [Classification rule](../notebooks/04_gold.py) · [Final run, q75 and q76](../evaluation/results/agent_databricks-gpt-oss-120b.json)

## Retrieval experiment

The retrieval experiment sampled **1,000** Lviv tenders with titles longer than 15 characters in deterministic hash order. Llama 3.3 70B generated **100** short search requests from the first 100 sampled tenders, alternating Ukrainian and English. The source tender for each request was the target. The experiment compared 15 setups across title-only, title plus CPV name, and title plus CPV name and item descriptions. Each representation was tested with BM25, dense E5 or Qwen3 embeddings, and dense-plus-BM25 combinations. The hybrid experiment combined ranks using reciprocal rank fusion. [Experiment code](../evaluation/run_retrieval.py)

| Experiment setup | Overall Recall@10 | Ukrainian | English | MRR@10 |
|---|---:|---:|---:|---:|
| BM25, title plus CPV | 28% | 50% | 6% | 0.175 |
| E5 hybrid, title | 38% | 54% | 22% | 0.192 |
| E5 hybrid, title plus CPV | 46% | 66% | 26% | 0.253 |
| E5 hybrid, title plus CPV and items | 51% | 64% | 38% | 0.255 |
| Qwen3 hybrid, title plus CPV and items | 61% | 68% | 54% | 0.328 |

Recall@10 counts queries whose source tender ranked within the first ten. MRR@10 averages the reciprocal rank of that tender, giving a zero to misses. The wider result file also includes Recall@1 and the average share of the top ten with the same four-character CPV prefix. [All 15 setups and query examples](../evaluation/results/retrieval_1000.json)

Qwen3 with the richest text gave the strongest overall Recall@10. The team chose CPU-based E5 with title plus CPV because its Ukrainian Recall@10 was similar and the team measured about 215 texts per minute on the hosted Qwen3 endpoint, implying nearly six hours to embed the detail corpus. The agent sends Ukrainian text to the search tool for both chat languages. With 50 generated queries per language, a few percentage points represent only one or two queries. The offline experiment uses a smaller corpus and its own ranking logic, while the app uses the Databricks hybrid index. [Project retrieval notes](../README.md#retrieval) · [App search implementation](../src/ask_prozorro/agent.py)

## Reproducing the evaluation

Use the commands in the README with an authenticated workspace, the populated gold tables, the search index, and the required serving endpoints. The runners write results under `evaluation/results/` using the model name or document count. Archive the existing JSON elsewhere before rerunning the same configuration if you need to preserve the original scores. Agent reference values are recomputed on the connected tables, and retrieval can reuse its local cache. Compare run dates, data coverage, model, and questions when reading score differences. [Evaluation commands](../README.md#evaluation)
