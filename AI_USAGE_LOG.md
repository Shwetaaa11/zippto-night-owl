# AI decisions | Codex, GPT-6
Assistant activity only. Shweta's own review and oral defense are pending.

| Task | Generated decision | Check and correction | Outcome |
|---|---|---|---|
| Discovery | Fetch v1.1 from the brief | First curl failed with DNS error 6. Retried with network access. Both question copies had SHA-256 beginning 18212757. | No substitute input. |
| Normalize | Store geography and IST before ID comparison | 1,133 exact extras alone would miss 2,569. Compared all normalized fields and checked non-test rider and customer cities. | Keep one per event ID only after agreement. |
| SQL example extraction | I generated `n.ist::varchar[:10]`. | DuckDB 1.4.3 raised ParserException at the colon. Replaced it with `left(cast(n.ist as varchar),10)`. Rebuilt and checked date crossings in local examples.csv. | The 18:32:24Z case became 00:02:24 next day. |
| **Wrong resource assumption** | I generated one query grouping distinct buyers across 36 combinations of rollups and assumed the 1 GB build limit would suffice. | DuckDB reported OutOfMemoryException at 953.6 MiB used. I changed src/build.py export to process one grouping at a time. The same memory cap now completes. Repeat rates must use the matching scope, never sums across slices. | Verify against direct counts in the local test suite. |
| Accounting | Use the JSON note literally, then a refund sensitivity | Compared raw pandas calculations including all enabled dates with SQL calendar spend. | Q6 uses 22% of gross less discount, plus fees. Refund-adjusted margin is supplemental. |
| Experiment | Compare assigned customers and linearize basket ratios | Checked arm counts, zero orders, fee consistency and a second interval by resampling users. | Use variable margin for incremental economics. Allocations are descriptive. |
| Forecast | Evaluate five simple models at common cutoffs | Compared network MAE, WAPE and RMSE after city aggregation. | Preserve the winning baseline even if a trend model sounds more sophisticated. |
| Service interpretation | Check the same ten-minute threshold alongside Q5 | Night orders have a 15-minute promise and day orders have 10. The common-clock rate drops to 28.35% at night. | Keep official adherence and supplemental speed visibly separate. |
| Browser QA | Test downloads with an automated browser | Edge exited during launch. Chrome worked. The forecast button was hidden when the test tried to click it. The test now opens the expander first and waits for charts to appear. | All seven local pages and three exports exercised. No public pass claimed. |
| Release | Inspect tracked paths, aggregate schemas and PDF text | Clean Git export passed dashboard and report tests without raw files. Compared the ZIP contents with the tracked set and screened common credential patterns. | Keep individual records private. Review one-order aggregate cells against any additional publication terms. |
