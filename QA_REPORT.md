# Validation record | Zippto v1.1
27 December 2026, Windows, Python 3.12.10. The final local suite returned **73 passed in 48.88 s**. No organizer answer key was available. The tests establish the checks below under the documented definitions.

| Test and expectation | Observed result | Status and evidence |
|---|---|---|
| Archive hash and exact question copy | Release digest matched src/ingestion.py. Question SHA-256 182127572eda790da460d73f006decd3d777f2bfa7633bf92853fa56c13bb916 for both files. | PASS, ingestion repeated against the original ZIP |
| Reconcile distinct IDs and exclusions | 340,249 − 3,702 − 900 − 8,661 − 10,005 = 316,981. No canonical ID conflict. | PASS, outputs/audit.csv and quality.csv |
| Time boundaries, alias normalization and geography | 102,224 Z stamps, 102,359 city corrections, 30,520 overlapping. Launch midnight included, 04:00 excluded. | PASS, tests/test_analysis.py and outputs/overlap.csv |
| Match every credit exactly once | ₹3,374,553.45 across 10,005 parent orders. 66 full and 9,939 partial. No duplicate parent group or orphan. | PASS, test_refund and audit checks |
| Post monetary reconciliation | Gross ₹97,003,805.44 less credits ₹1,882,781.03 gives net ₹95,121,024.41. | PASS, raw pandas totals and Q2 city sums |
| Cost completeness and conservation | 16 × 56 shifts, 10–66 deliveries each, zero idle. All allocations recover ₹2,300 per shift. Synthetic zero case preserves two ₹1,150 group totals across eight cells. | PASS, test_schedule and test_idle_fixture |
| Twelve unrounded answers | Counts, booleans and labels exact. Numbers compared at absolute tolerance 1e-7 plus relative 1e-10. All SQL files and canonical results agree. | PASS, test_answer and outputs/answers.csv |
| Assignment, resampling and intervals | Unique assigned customers, 4,420 with zero post orders. Seeded 2,000-draw interval reproduced. | PASS, test_itt and outputs/diagnostics.csv |
| Forecast ordering and reconciliation | Three 28-day backtests with no target dates before cutoff. Four cities add to 14,112. No negative predictions. | PASS, test_forecast and outputs/backtest.csv |
| Scenario and dashboard filters | ₹1 extra fee adds one rupee per delivery, nonpositive unit CM yields no target. Hyderabad, SHYD01, 00–02, W2 and control match the cube. SHYD06 nights show the empty state. | PASS, test_scenario, test_filters and tests/test_dashboard.py |
| QA matching | All 13 samples resolved. The original 11 rejection cases and 15 additional unsupported scopes return no SQL. | PASS, tests/test_analysis.py and tests/test_review.py |
| Fee replay | The raw assignment calculation matches each projected city and network result to ₹0.00001. All paid −₹368,029, all free −₹892,395. | PASS, test_policy_from_raw_assignments and test_replay_from_release_values |
| Inference | Checked weekly decay, adjusted p-values, baseline tenure, store contrast and 14-day forecast checks. | PASS, test_decisions_and_robustness |
| Presentation | 13 A4 pages. Standalone memo matches page one. Both setup scripts, all answers and 12 queries match after removing whitespace. | PASS, test_rendered_artifacts and test_memo_and_setup. Poppler inspection. |
| Local browser | Chrome loaded the overview in 10.56 seconds in one run. Seven pages reached. Four downloads, Q1, Q6, Q12, charts, question and 390 × 844 layout exercised. | PASS, docs/browser_run.txt and docs/screens. Mobile is viewport emulation. |
| Published data design | Minimum seven orders in filterable sales cells, seven buyers per buyer group and 30 orders per pooled hourly cell. Totals reconcile. | PASS, test_release_grains |
| Scope | Negative amounts display with the sign before the currency symbol. Night opens at 29,343 deliveries and −₹21.52. Arm selections disclose allocation. | PASS, test_opening_and_allocation |

## Public dashboard checks

On 27 December 2026, two fresh Chrome sessions reached the [live dashboard](https://zippto-night-owl-shwetaaa11.streamlit.app/) without sign-in. Time to first overview was 22.74 and 11.50 seconds. These are individual observations, not a service guarantee. The checks used the hosted Streamlit frame. The supplied scripts/browser_check.py targets direct local servers.

- All seven pages loaded. Plotly rendered on the five chart pages. The opening figures were 29,343 deliveries, −₹21.52 CM per order and 85.72% repeat.
- Hyderabad → SHYD01 → 00–02 IST → week 2 → control yielded 5,061 → 1,263 → 908 → 116 → 57 orders. The allocation disclosure and a no-delivery selection both appeared.
- CSV comparisons passed for the 12 answers with SQL, five city policy rows including network, 28 network forecasts and 512 selected economic rows. The answer table matched Q1, Q6 and Q12.
- The question feature rejected Delhi and returned 85.716% for the full network. Best-city results used highest margin first. Increasing volume by 10% at unchanged costs produced −₹488,584.77.
- A 390 × 844 Chrome viewport showed no document-level horizontal overflow. A physical phone was not tested.

The supplied materials have no explicit raw redistribution grant. The public project excludes source data and individual histories. See [methods](docs/METHODS.md) for the aggregation rules.

Run the README stages for local verification. [Per-test evidence](docs/test_results.csv) and the [local browser log](docs/browser_run.txt) cover the local suite.
