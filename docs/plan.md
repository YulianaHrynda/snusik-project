# Work plan

Area owners were drawn at random. An owner is responsible for reviewing the area, finishing open items in it and presenting it. Ownership is a plan, not a record of who wrote the code.

| # | Area | Owner | Output |
|---|------|-------|--------|
| 1 | Ingestion and bronze | Mykhailo (Trix1331) | National feed crawl, detail crawl, raw Delta tables |
| 2 | Silver, gold and data quality | Ostap (ostapmn) | Clean typed tables, marts, quality checks, scheduled job |
| 3 | Search index and evaluation | Yulian (Scorpion1355) | Embeddings, retrieval comparison, 60+ question test set |
| 4 | Agent, chat app and documentation | Yuliana (YulianaHrynda) | Tool-calling agent, chat UI, report and slides |

## Order of work

1. Crawl the national feed from January 2025.
2. Crawl full documents for all competitive tenders of Lviv oblast buyers.
3. Build bronze, silver and gold tables and run quality checks.
4. Embed tender texts and build the vector index.
5. Build the agent with a read-only SQL tool and a search tool.
6. Evaluate retrieval and agent answers against ground truth.
7. Deploy the chat app, then write the report and slides.

## Changes from the proposal

- The OCP Data Registry does not offer a bulk download for Prozorro and recommends the API, so the historical backfill uses the API change feed.
- The feed has buyers, lots and contract values but no suppliers, item categories or titles. Those exist only in full documents, which are rate limited. We therefore load the feed for the whole country and full documents for one oblast.
- The window is 2025 and 2026 instead of three years, because full documents arrive at about 8 per second.
