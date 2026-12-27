# Analytical contract and assumptions

## Source and grain
The [inventory](../outputs/inventory.json) gives bytes, rows, inferred types and missing counts. The archive supplies README.md, questions.md, six CSVs and one JSON. No separate data dictionary or promo ledger was supplied. The external question text and bundled Markdown have identical SHA-256. The source archive fingerprint lives in src/ingestion.py.

```mermaid
erDiagram
  CUSTOMERS ||--|| ASSIGNMENTS : assigned
  CUSTOMERS ||--o{ ORDERS : buys
  STORES ||--o{ ORDERS : fulfills
  RIDERS ||--o{ ORDERS : carries
  RATES ||--o{ ORDERS : prices
  ORDERS ||--o{ REFUND_EVENTS : credited
  STORES ||--o{ CALENDAR : schedules
  CALENDAR o|--o{ ORDERS : night_only
```

| File and key | Field meanings |
|---|---|
| orders.csv, raw file row | order_id identifies a business event after deduplication. customer_id, rider_id and store_id reference dimensions. city is the submitted label. created_at and source_system encode the wall clock. status is DELIVERED, CANCELLED or REFUNDED. is_test identifies QA traffic. |
| orders.csv, value and timing | gmv is signed INR. discount and delivery_fee are recorded INR per event. promo_code is SAVE15, NIGHT15 or blank. No funding split is observed. promised_minutes and delivered_minutes are minutes, with delivery duration blank on cancellations and refunds. |
| customers.csv, customer_id | City and signup_date. All 42,000 customers signed up by the first observed date. Tenure uses days since signup at launch. |
| stores.csv, store_id | City and night_enabled. There are 28 stores, four enabled in each city. No separate start or end dates. |
| riders.csv, rider_id | 240 distinct riders. City validates geography. It does not determine compensation. |
| experiment_assignment.csv, customer_id | experiment_group is control or free_delivery. assigned_at is the same launch date for every customer. Time within date is unavailable. |
| cost_rider_by_hour.csv, hour | rider_cost_per_order in INR for the local placement hour, 0 through 23. |
| cost_sheet.json, one policy | gross_margin_on_goods = 0.22, packaging_cost_per_order = 7 and night_store_cost_per_store_per_night_inr = 2,300. The notes define net revenue. |

## Raw to clean
1. Preserve source rows. Before any removal count all Z stamps. All match legacy_pos. The app writes local timestamps without offsets. Reject malformed strings, silent fallback and unexpected sources. The fixed local release spans 3 Aug through 22 Nov 2026 for deliveries. Pre-launch covers 56 days, post covers the next 56. Night means [00:00,04:00) IST. Launch is inclusive on 28 Sep. Monday starts each week.
2. Validate the store dimension against customers and riders for non-test rows. [Aliases](../outputs/aliases.csv) include Bombay, Bangalore, BLR, Gurgaon and Hyd. The second clock implementation adds 330 minutes only to UTC. A real example maps 2026-11-04T18:32:24Z to 2026-11-05 00:02:24 IST and Bangalore to Bengaluru. Bombay at 2026-09-28T19:39:02Z maps to Mumbai on 29 Sep at 01:09:02. Local evidence in data/processed/examples.csv omits IDs.
3. The [audit](../outputs/audit.csv) presents an equivalent sequential decomposition. The actual election of one representative per ID happens after normalization. All business fields then agree. 340,249 raw rows less 1,133 identical extras and 2,569 other repeated IDs leave 336,547 events. Remove 900 test events, 8,661 non-test cancellations and 10,005 credit events from order counts. Result 316,981. Of 917 raw test rows, 17 were duplicate extras. The test customer falls outside the genuine customer dimension. Q10 counts every repeated event including refund copies. See [status totals](../outputs/quality.csv). Across corrections and exclusions [overlap](../outputs/overlap.csv) records unique flagged rows and IDs. A UTC stamp alone is a conversion, not evidence of corruption.
4. Credits have distinct IDs ending -R. Match to the ID without that terminal suffix. Check same customer and store, negative sign, complete coverage and cumulative refund at most gross. Deduplicate credits first. All 10,005 unique credits match, including 66 full and 9,939 partial refunds. Group by parent even though this release has one distinct credit per refunded sale. A new suffix convention would require a new parser. A missing credit implies zero, and the original order supplies the date. Later unobserved refunds may bias the last days.
5. No delivered order has missing timing. Durations must be positive and at most 24 hours as a sanity guard. A violation fails this build for review. The comparison counts equality. Promo absence is legitimate. [Promo totals](../outputs/promos.csv) show no reason to estimate discounts again. [Service sensitivity](../outputs/promises.csv) uses a common clock alongside Q5.

## Accounting and allocations
The [KPI dictionary](../outputs/metrics.csv) defines post as 28 Sep to 22 Nov inclusive. Gross GMV excludes separate fee revenue. Net GMV deducts linked credits. The supplied margin formula applies 22% after the recorded discount and adds delivery fees once. Reversing goods margin on refunds is a sensitivity. Neither net GMV nor revenue is profit. The costs omit broader overhead and alternative uses of store capacity.

Generate all enabled stores crossed with the 56 dates. The full expense is ₹2,060,800. Each active store-date spreads ₹2,300 evenly over delivered night orders. Idle expense belongs to its city and week. For display only, split any idle amount equally over four hours and two arms. Q6 and Q7 subtract calendar totals directly. There were zero empty store-nights, so the isolated fixture matters. Per-user allocated CM describes shares of operating spend for this release. It cannot identify the cost of changing the experiment. If future nights are empty, their unassigned expense must be reported separately from user allocations.

Filtered CM uses the original shares. Recomputing a full shift within each hour would multiply costs. Break-even uses whole shifts and average pre-store contribution. The fee and discount controls change effective INR per order. At constant mix an extra rupee of fee adds one rupee to margin, a rupee of discount costs ₹0.22. Neither demand elasticity nor capacity expansion is modeled. Reject finite break-even when the denominator is nonpositive.

## Statistics and planning
- Treat the assignment as randomized per the brief. Check uniqueness, coverage, assignment date, 50/50 Pearson sample-ratio test, standardized differences (free minus control divided by pooled root mean variance), prior orders, tenure, city and baseline engagement. A zero observed fee confirms a transaction outcome only. No session impressions. Shared couriers could cause interference.
- Primary estimand is eight-week night orders per assigned customer. Estimated effects subtract control from treatment. Include never-buyers. Welch inference uses sample variance of user outcomes divided by arm size. For ratios use each user's (numerator minus arm ratio times denominator) divided by mean denominator, then the same variance calculation. This accounts for within-customer clustering. Per-order outcomes describe changing mixes. Allocation-based intervals condition on realized cost shares. The user bootstrap samples each arm with replacement, seed 20260928, 2,000 draws. No claim of preregistration. Other intervals are exploratory and unadjusted. Require replication for policy decisions across many outcomes.
- Novelty compares user-level differences between half-period averages. This preserves serial dependence within users and estimates a treatment-by-period interaction. A fall can reflect calendar changes, interference or novelty. Weekly pointwise intervals do not jointly cover the trajectory at 95%.
- Day spillover compares randomized assignment in equal post windows and checks change from pre. The buyer regression adjusts for baseline count, tenure, city and arm with heteroskedasticity-robust HC3 errors. One record per customer. No parallel-trends claim. First night cohort cells count distinct active customers divided by cohort size in each week. Cohort entry guarantees activity. Unobserved later weeks stay blank.
- [Forecast](../outputs/scores.csv) uses three Sunday origins after 14, 21 and 28 days. The 28-day horizon is fixed. All candidates train separately in each city. Sum city predictions before selecting by network MAE. MAE averages absolute errors, RMSE takes the square root of mean squared error, WAPE divides total absolute error by actual demand. Score ties near the leader are economically small. Daily planning bands use each series' own 90th percentile absolute residual and need not sum. The flat last-day forecast depends heavily on 22 November. No independent held-out month remains. Refit with new weeks, a policy indicator and holiday data when available.
- Ask the data accepts a finite vocabulary. No external LLM or API request occurs. Seven allowlisted SELECT templates see only registered aggregate columns in a temporary DuckDB session with external access disabled. Five metric families return validated rows and their local SQL. Input is capped at 180 characters. Query results are limited to 30 rows and an interrupt timer runs for four seconds. Matching uses complete normalized phrases. Unsupported scopes are rejected. Unlisted paraphrases can be refused. Check the displayed scope and SQL before use.


## Fee decision and robustness

[Policy replay](../outputs/city_policy.csv) starts from all assigned customers including zero orders. For each city multiply the arm mean of night contribution before store costs by the total number assigned in that city, then deduct the full calendar once. Predicted orders use the corresponding arm mean. Divide projected contribution by predicted volume for paid_unit. Sum cities for the network, then recalculate its ratio. Saving compares all paid to observed, before rounding. Rounding the two displayed losses separately can differ by ₹1.

The paid 95% limits use 4,000 percentile bootstrap resamples within each city's control group (sorted customers, seed 20260928). Sum corresponding draws before network quantiles. These pointwise limits describe sampling under fixed city size, costs, capacity and eight-week behaviour. They exclude rollout risk, selection of cities and spillovers. The randomized contrast is free minus paid per assigned user. Extrapolating one arm to the entire city adds assumptions.

Frequency is the analytical focus from Q12. No preregistration is claimed. For the ten outcomes in effects.csv, a Bonferroni sensitivity multiplies each p-value by ten, capped at one. Secondary all-day pre-store CM has adjusted p = 0.204 and is suggestive. Night pre-store CM remains strong. Weekly estimates and baseline comparisons are descriptive. Tenure SMD −0.026 (p = 0.009) is small. Week 8 lift of −0.029% cannot establish permanent convergence.

[Store comparison](../outputs/day_stores.csv) averages each store's daytime percentage change across two equal windows. Enabled stores grew 0.99% versus 0.35% elsewhere. The Welch gap is 0.64 points [−0.85, 2.13] assuming independent stores. Local shocks and nonrandom selection can confound this. Ever buying at night happens after treatment, so its adjusted association is descriptive. Use assignment to study waiver spillover.

[Forecast sensitivity](../outputs/forecast_sensitivity.csv) scores separate 14-day horizons after days 28, 35 and 42. Network MAE is 15.7, 11.0 and 14.5 for the rolling mean and 21.9, 11.0 and 14.9 for Last day. These overlapping observations also inform the original selection. There is no holdout or calibrated coverage. Forecasts assume the existing fee mix.

## Publication boundary

Only derived tables and code are required for the app. The supplied release has no explicit raw redistribution grant. The filterable cube aggregates by hour band with at least seven deliveries. Hourly results pool all weeks and arms with at least 30 deliveries. Buyer groups have at least seven customers. No order, rider or customer keys, precise timestamps or individual histories are distributed. Small counts may still arise in submetrics. These checks offer no formal privacy guarantee.
