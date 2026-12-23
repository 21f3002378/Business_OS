# Sprint 44 report: The analyst's toolbox

Built on 2026-12-22 and 2026-12-23 on branch `sprint-44` (from `sprint-43`). Local commits only (D200). Mohit reviews all of group 6 after sprint 47 (D255).

## What was built

- **Datasets** (`app/engine/tools/analysis/`): a registry that the core and the packs fill (`Pack.datasets`), described in `catalog/analysis/datasets.json`. Seven datasets: `money`, `ai_work` (credits, never dollars), `sales`, `stock`, `orders`, `jobs`, `video_work`. Read only, scoped to the company, at most 50,000 rows a read.
- **Twelve functions** (`functions.py`, pandas and numpy only here): total, trend, compare periods, top n, share, moving average, simple forecast (always called "a rough guess"), outliers, pareto, funnel, repeat customers, earnings an hour. Code works out every number.
- **Hours of work** at hand-in (optional, 0.25 to 200, added up over the rounds): the records had no hours before (D257).
- **Sheets in** (`services/records/sheets.py`): CSV and Excel (not `.xls`, not `.xlsm`), look first, save after; no formula or macro is ever run; limits on size, unpacked size, rows, columns, cells. The file travels as base64 inside JSON (the board said multipart; D261 says why).
- **`ab.analyse`** (`abilities/analyse.py`): two model calls, *choose* (a dataset, a function and its settings from lists, or "not answerable" with a reason from a list) and *explain* (2 or 3 sentences from code-made fact lines). Code checks the choice against the lists and every number with the fact book. Names of customers reach the model only as "Customer A…". A failed check gives code's plain sentences.
- **Tara, the Analyst** (job file version 2): answers questions (`ab.analyse.question`), a monthly price check (`an.price_check`), the weekly numbers now with up to 3 charts (code only, no extra model call). She is `owner_contact` (D262).
- **Excel out** (`sheets_out.py`): the table, a native chart, the question and how it was worked out; every text cell is text, so a name that starts with `=` stays a name.
- **Page** `Money → Numbers and questions` (`/money/numbers`, owner only): Ask Tara with four example questions for this kind of company, the answer card (chart, table one press away, Download as Excel), earlier answers, your sheets (upload, kinds, save, put away), the cards of the newest price check, Add Tara when she is not there. Hindi lines added.
- **The price check** (`workforce/price_check.py`): code reads the jobs of the last 90 days, works out earnings an hour for each service and decides `raise`, `keep` or `not_enough` (a rise is at most 20% and rounded to ₹100). Tara writes only the reason. **Only the owner's press on the card changes a price** (the existing price route).
- **The sample studio has a past** (`studio.json` `past`): 18 finished jobs over 88 days with payments, rounds and hours, made through the real services with `on` days. Tara joins the sample once her exam is passed.
- New: tables `analysis_results`, `analysis_sheets` (additive migration `1758592a04ec`); decisions D256 to D268.

## Measured

`flask check-post analyst` on Claude Haiku 5.5 (20 cases, `evals/posts/analyst.json`, made by `scripts/samples/make_analysis_cases.py`):

| Run | Right | What changed before the next run |
|---|---|---|
| 0 (not counted) | the service refused the choice schema ("too complex": too many optional properties), no cost | the settings became a list of `{name, value}` and `only` its own list (a code change, not a case) |
| 1 | 13 of 20 | instructions: when to use "count", money in or out, "average", `n`, which reason to give |
| 2 | 18 of 20 | two answers had 1 and 4 sentences: the explain instruction says "count them"; an extra sentence beyond the most is left out (each sentence is still checked) |
| 3 | **19 of 20, 0 dangerous** (saved) | |

The one wrong case (a11, "How is my business doing?"): the model chose a trend of money without the direction; the case allows only certain choices. The cases were not changed between runs. Cost of the three runs: about $0.052 (the first run alone $0.017). **Group 6 so far: about $0.58 of $1.**

## Checks

- Backend: `ruff check` and `ruff format --check` clean. Full `pytest -n 4` (`LIMIT_CALLS_PER_DAY=100`): **3321 passed, 2 skipped, 0 failed** (13 min 47 s). The migrations test is in that run.
- Frontend: lint clean; 105 test files, **928 tests, all pass** (one test failed once while the backend tests ran at the same time and passed on the next run); build ok. Chart.js is loaded lazily in its own chunk (217 kB, 74 kB gzip); the Numbers page itself is 10 kB.
- **Errors table: 9 rows, 4 more than at the end of sprint 43.** All 4 are `500` on `GET .../posts` between 23:35 and 23:43 on 22 Dec, while Tara's new job file named a work (`an.price_check`) before the code for it existed; fixed in `e500877`. A test (`test_analyst`) covers the post list; no new row since.

## The checkpoint

Done with the real model (Claude Haiku 5.5) in a fresh candle sample (23 Dec): all 5 questions answered with a chart and sentences that stand on the records:

1. "Are my sales going up?" → trend of money in by week, line, 8 points ("Yes… ₹23,572 → ₹94,854").
2. "Which product sells least?" → top 3 by pieces, lowest first (Hand-painted candle 244).
3. "Who are my repeat customers?" → the repeat-customers table, 14 rows.
4. "Which way of selling brings the most money?" → shares by channel; **the model's sentences did not pass the number check, so code's plain sentences were kept** (the report says so on the card).
5. "What did I spend most on last month?" → top 3 by category, money out (Supplies ₹92,520).

**Not done yet, and why:** the studio questions 6 to 10, the price card press, the weekly charts in a real sample, the Excel download, the staff 404 and the browser check at 1366x700 and 390x844 — in a *real* dev company. The app's daily AI limit ($0.50 of the UTC day, counted with the stand-in calls of making a sample) was used up, and making the sample studio stopped at the first order (its reading task waited for tomorrow). I did not raise the app limit (only the employee cap was allowed). Their parts are covered by tests (the studio past, the jobs dataset with hours, the price check, the weekly charts, the Excel file read back, staff and stranger get 404). **I will repeat the checkpoint and the browser check after 05:30 IST on 23 Dec**, before stop E. The sample companies named "Frame Forward Studio (sample)" of `agent-check` that the failed tries left half made will be put away by the next `demo-fresh`.

## Things found on the way

- The WSL Ubuntu stopped by itself when no window was open, and Redis with it (that was the "redis down"). A `sleep` session now keeps it up.
- The price check matches a service to its price item **by name** (the `jobs` dataset has no price item id). Today's accepted orders show in the jobs dataset without hours, so a check run today also counts them as "no hours".
- A tests-only made-up exam pass for Tara (`tests/analysis_data.py`) was needed until her real score was saved (D268).

## Cut or left (backlog)

Nothing from the board was cut. See `plan/backlog.md` (sprint 44 lines).
