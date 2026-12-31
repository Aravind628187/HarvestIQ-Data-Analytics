# Release 1.0 dashboard presentation polish

The agricultural green theme now has consistent page headers, navigation selection, spacing, responsive metric cards and chart framing across all nine pages. Full KPI values wrap instead of truncating; quantity and holding-period units are explicit. Indian currency grouping applies to financial KPIs, table copies, chart ticks and hover values. Downloaded CSVs preserve raw numeric precision and formula neutralization.

Plot headings sit outside Plotly and legends sit below the plot. Long legends scroll within a bounded region on small screens. Chamber colors are categorical, with a separate neutral color for unknown stock. Quality labels wrap; payment axes and table unit labels use readable names. Market charts focus on a selected supported market, while reports retain all filtered comparisons and separate modal/grade references.

Internal ledger trading volume supports Daily, Weekly and Monthly aggregation, initially Monthly. Weeks start Monday. Date, month, chamber, variety and grade filters apply to original transactions before grouping. Partial boundary periods retain only selected transactions; no empty periods are filled. This is internal trading volume, not the deferred R19 market arrivals chart.

The executive overview retrieves its existing measures in one read-only query. Dashboard query caching is bounded, in memory only, and keyed by immutable version, SQL and parameters. CURRENT is resolved again on every rerun. Formatting and display grouping do not feed inventory, storage, profitability, payment or calculator calculations. Missing market downloads and unmatched stock remain visible; absence of payment dates never establishes unpaid debt.

## Validation

- All 155 automated tests pass, including the preserved baseline and new formatting/aggregation checks.
- All nine pages reviewed in native Chrome at 1440 × 1000 and 390 × 844, including complete charts/legends. Automated checks detect zero page overflow and zero clipped KPI values.
- Actual-data daily/weekly/monthly totals and executive measure equivalence verified across five filter selections.
- Screenshots and measured evidence stay under ignored private/. No client images, data or reports are committed.
- Final-font fresh-server/browser-context full-view startup samples: 4.722 s, 9.767 s and 3.121 s. The measure includes populated executive KPIs and the first rendered chart, with Chrome already launched. The strict five-second target is not consistently met; the cold-start outlier remains a limitation, not a passed acceptance criterion.

Reproduce checks locally:

```sh
pytest
python scripts/dashboard_smoke.py --screenshots
python scripts/dashboard_smoke.py --startup-only
python scripts/security_review.py
```

Visual capture waits for completed Streamlit reruns and captures each chart separately because Streamlit uses an internal scrolling container. Do not publish the confidential screenshots or QA artifacts. No new market data is fabricated, and no public hosting or change to main is included.
