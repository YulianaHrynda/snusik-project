# Ask Prozorro executive summary

UCU Big Data final project · Track 2 (AI Agent)

Team Snusik · Yuliana Hrynda, Ostap Mnykh, Yulian Zaiats, Mykhailo Brytan

## Problem and product

Ukraine’s Prozorro platform publishes public procurement records. To answer even a simple question about those records, a reader needs to know which field defines a tender’s year, how buyer regions are recorded, and which contract statuses belong in a total. Ask Prozorro gives journalists, researchers, and other readers a chat interface for asking those questions in Ukrainian or English. It shows the SQL and result rows behind numerical answers and links to public tenders when examples or search results are available.

## Data and architecture

The project snapshot contains approximately **7.45 million national tenders** and **75,200 detailed tenders from Lviv oblast buyers**, with coverage beginning on 1 January 2025. National data supports counts, regional rankings, procedure breakdowns, and signed contract totals. Lviv details support supplier and category analysis, bid counts, and topic search. The detailed crawl excludes direct contract reports. The Databricks pipeline turns the API feed and detail records into analytical Delta tables and a search index. The agent uses SQL for calculations and hybrid search for finding relevant tenders. [Technical architecture](technical-architecture.md)

## Evaluation and findings

The final saved run passed **75 of 76** bilingual questions, including six manually reviewed cases where the agent should decline. An earlier full run scored **73 of 76**. The team used mistakes on the same question set to improve the agent, so these figures measure performance on the project’s evaluation set. The final run took a median of **6.8 seconds** per question. The remaining failure returned irrelevant results for hospital beds.

The roadworks analysis exposed a gap in the original reference SQL. Buyers often used a broad construction code for road projects, so a narrow CPV prefix missed many records. A revised classification combining CPV and Ukrainian title text found **552** road repair tenders created in 2025 in the Lviv detail data. A separate search experiment found that the chosen E5 configuration retrieved the target in the top ten for **66% of Ukrainian queries** and **26% of English queries**. The app sends Ukrainian search text while preserving the language of the conversation. [Analysis report](analysis-report.md)

The app’s coverage banner shows the dates available in the connected workspace. Supplier and topic results reflect the Lviv detail subset, and contract totals sum signed UAH amounts attached to tenders in the selected cohort. [Data product guide](data-product-guide.md)
