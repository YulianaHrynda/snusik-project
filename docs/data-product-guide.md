# Ask Prozorro data product guide

## Open the app

Open **Ask Prozorro** in Databricks Apps using the workspace link shared by the deployment owner. For a new workspace, follow the setup in the README. The header shows how many national and detailed Lviv tenders are loaded and the earliest and latest tender creation dates. Check the ending date before asking about a recent period. [Deployment instructions](../README.md#run-it)

Click a sample question or type your own into **Ask a question** and select **Ask**. The agent answers in Ukrainian or English. Follow-up questions can use recent conversation turns. Reload the page to start with an empty conversation.

## Choose a question

| What you want to know | Example question | Available coverage |
|---|---|---|
| National or regional counts | How many tenders did Lviv oblast buyers announce in 2026, by procedure type? | National feed, with direct contract reports |
| Signed contract totals | Which five regions had the highest signed UAH contract value for tenders created in 2025? | National feed, with direct contract reports |
| Supplier ranking | Який постачальник має найбільше підписаних контрактів на ремонт доріг за тендерами, оголошеними у 2025 році замовниками Львівської області? Вкажи код. | Detailed Lviv tenders, excluding direct contract reports |
| Examples on a topic | Знайди тендери про укриття у школах. | Searchable Lviv detail titles and categories |

Specify the buyer region, year, and any procedure restriction that matters. If the time period matters for a supplier ranking, specify whether it refers to when the tender was created or when the award was made. For example, `created_year` and `award_year` select different cohorts in the supplier table.

## Check an answer

1. Expand **SQL and results** when present. Read the filters for year, buyer region, procedure, or CPV, and compare the returned rows with the answer text. For a national or all-procedure total, the relevant table is `tenders_ua`. For supplier wins in the detail data, it is `wins_lviv`.
2. Expand **Source and example tenders** when present. Open the tender codes to inspect the original Prozorro records. For aggregates, the links may be sample records from the filter. For search, review the linked titles and records for relevance.
3. Read money figures according to the measure. Expected tender value is the buyer’s estimate. Signed contract value sums covered UAH contracts in qualifying statuses. Topic search returns a ranked list of examples.

## Demo and troubleshooting

For a short walkthrough, start with the national procedure breakdown, open its SQL and rows, then ask the Ukrainian roadworks supplier question. On the final evaluation snapshot, supplier **42844920** led that 2025 tender cohort with **120** qualifying contracts. Next, try the school shelter search and open a result. End with a question about road repair suppliers in Odesa oblast to show how the agent handles a request outside the detailed coverage. [Recorded answers and sources](../evaluation/results/agent_databricks-gpt-oss-120b.json)

If the app reports an upstream error, retry after a short wait. For persistent failures, the deployment owner can check app logs, warehouse access, the model endpoints, the gold model volume, and search index readiness. If a topic search returns broad matches, include the procurement term in Ukrainian or add a year. To establish a count, ask a separate question with a structured category or other explicit filter.
