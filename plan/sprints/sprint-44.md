# Sprint 44: The analyst's toolbox (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D195, D201).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it. Mohit's findings from stop D come first.
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-44`, from `sprint-43` (or `main` after stop D). Local commits only (D200).
**Goal:** the people who manage get what Excel and charts give a human:
- data from the company's records and from uploaded sheets;
- tested pandas and numpy functions that the Analyst chooses from lists;
- charts on the page, and Excel in and out.

The AI never writes code (D122).
**Checkpoint:**
- In the sample candle company and the sample studio, 10 owner questions are each answered with the right dataset, function and settings, with every number checked. Examples: "which service earns most per hour?", "are sales going up?", "who are my repeat customers?", "which product sells least?".
- A chart and a 2 or 3 sentence answer for each.
- One uploaded Excel sheet becomes a dataset and is used in an answer.
- A downloaded Excel file opens with a real chart in it.
- The price check gives a card for each service.
- The `analyse` kind of work passes 19 of 20.

## Tasks (to write out)

1. **Dependencies:** `pandas`, `numpy` (BSD-3) and `openpyxl` (MIT), with notices (D193).
2. **Datasets** (`app/engine/tools/analysis/datasets.py`): packs register them, as they register key numbers. Each one:
   - is read-only and scoped to the company;
   - has typed columns and plain descriptions in `catalog/analysis/datasets.json`.

   The first set:
   - money (ledger), sales, orders, jobs (days, rounds, hours);
   - stock;
   - AI work (tasks, cost);
   - video work (minutes in and out, rounds, days);
   - uploaded tables.
3. **Functions** (`app/engine/tools/analysis/functions.py`), tested with fixed data:
   - total, trend (by day, week or month), compare periods;
   - top N, share, moving average;
   - forecast_simple (a seasonal naive or linear guess, **labelled "a rough guess"**);
   - outliers, Pareto, funnel, repeat customers, earnings an hour.

   Each returns a table, a chart spec and fact lines computed by code.
4. **The ability `ab.analyse`:**
   - the model chooses the dataset, the function and the settings from lists;
   - code runs it;
   - the model writes 2 or 3 sentences, and **every number is checked** against the fact lines (D31, the fact book).

   Exam of 20 cases, measured.
5. **Results kept:** the table `analysis_results` holds the question, the choice, the table, the chart spec, the sentences, who, and when. Additive migration.
6. **Charts:** PrimeVue Chart with `chart.js` (MIT): line, bar, donut, table. **Read the `dataviz` skill before writing chart code.** Calm design (D107).
7. **In and out:**
   - upload CSV or XLSX → a typed table (rows as JSONB, with limits on rows and columns) → a dataset;
   - download → `openpyxl` with the table and a native chart.
8. **The price check** (group 5's sprint 34): every month, for each service, the orders, average price, rounds, days and earnings an hour → a price card for the owner (D81). Tara (Leadership) writes the reason in numbers.
9. **The Analyst post** gets the toolbox:
   - its weekly numbers come with charts;
   - "Ask the Analyst" on the numbers page.
10. Hindi lines. Browser checks. Report. DuckDB goes into the backlog: "when uploads grow".
