# Release 1.0 implementation notes

This feature extends the verified First Slice without replacing the original ingestion contracts or 122 baseline tests. Development authorization was communicated for 24 December 2026 at 18:23 IST. Final release acceptance is pending.

## Added

- Shared high-precision storage model, anniversary shrink and calendar-day chamber charges; reference scenarios and split invariance tests.
- Deterministic FIFO, same-chamber preference, explicit unresolved demand/write-offs, complete physical and cost trace, monthly stock and retained/disposal basis.
- Realized profitability and original-bag/qtl metrics without double counting acquisition/loss; March→September cohort.
- As-of farmer/buyer payment analysis and outstanding report with unknown status, no invented partial receipt.
- Seasonal market catalog, exact manual download steps and validation helper; original single-file import remains supported.
- Nine-page responsive Streamlit/Plotly dashboard, deidentified CSV downloads and shared estimate calculator.
- Private six-page findings/report generation, updated design, decisions, traceability, UAT and walkthrough script.
- Docker localhost dashboard service, synthetic AppTest smoke tests and CI dashboard health check.
- Repeatable native Chrome QA with private timing/status evidence; write-off and disposal detail panels honor date/dimension filters.

## Changed

The model rule version identifies the added analytics and source code. PyArrow is pinned to 26.0.1 to satisfy Streamlit's dependency constraint; typed-Parquet/integrity tests are retained. The seasonal run requests all 12 months and explicitly identifies missing exports instead of treating other months as outside the requested scope. Existing First Slice source counts/classifications are unchanged.

## Known limitations

Only March real market data is currently supplied. True opening inventory, precise chamber transfers, buyer aliases and partial receipts are unavailable. Quantity-derived bag equivalents, FIFO matches, Other/FAQ benchmarks and loss allocation are analytical estimates requiring client review. Original download timestamp/exact URL and numeric APMC IDs are absent from the March export and remain explicitly unknown/label-based. No public deployment, ML, forecasting, rental stock, loans or weekly R19 chart is included.
