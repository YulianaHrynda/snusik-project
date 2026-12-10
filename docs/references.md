# Ask Prozorro references and data sources

## Procurement data

- **Prozorro public API v2.5.** Source of the national tender change feed and individual Lviv detail records. The project uses native tender JSON, with the `tenders` feed for discovery and the `tenders/{id}` route for details. [Public tender feed](https://public-api.prozorro.gov.ua/api/2.5/tenders) · [API documentation](https://prozorro-api-docs.readthedocs.io/en/latest/)
- **Open Contracting Partnership Data Registry.** Describes the Prozorro publication, points users to the API, and notes temporary redactions for national security. [Ukraine Prozorro dataset entry](https://data.open-contracting.org/en/publication/154)
- **Common Procurement Vocabulary (DK 021:2015).** The project reads classification codes and Ukrainian names directly from Prozorro tender items. The gold lookup uses the most frequent observed name for each code. [Silver item transformation](../notebooks/03_silver.py) · [Gold CPV lookup](../notebooks/04_gold.py)

## Platform and models

- **Databricks.** Auto Loader processes landing files, while Databricks AI Search serves the triggered Delta Sync index with self-managed embeddings. [Auto Loader](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader) · [Databricks AI Search](https://docs.databricks.com/aws/en/ai-search/ai-search)
- **Multilingual E5.** The deployed encoder is `intfloat/multilingual-e5-small`, an MIT-licensed embedding model. [Model card](https://huggingface.co/intfloat/multilingual-e5-small) · [Multilingual E5 technical report](https://arxiv.org/abs/2402.05672)
- **Hosted models for chat and retrieval experiments.** The app configuration names GPT-OSS 120B as the primary model and Qwen3.5 122B-A10B as fallback. The retrieval experiment compares Qwen3 Embedding 0.6B and E5, using Llama 3.3 70B to generate its search requests. [App resource configuration](../resources/chat.app.yml) · [Retrieval experiment](../evaluation/run_retrieval.py)

## Evaluation artifacts

- **Agent evaluation.** The question file contains prompts, categories, grading types, and reference SQL where applicable. The full-run files capture the expected values, model answers, SQL, sources, verdicts, and timing. [Question set](../evaluation/questions.json) · [Earlier full run](../evaluation/results/agent_second_run_76.json) · [Final full run](../evaluation/results/agent_databricks-gpt-oss-120b.json)
- **Retrieval evaluation.** The saved comparison contains 15 configurations, overall and language-specific metrics, and 20 example queries. [Retrieval results](../evaluation/results/retrieval_1000.json)
