# HarvestIQ Release 1.0 — updated implementation design

Client: Yamuna Cold Storage and Agro Pvt. Ltd. · Team 32 · 24 December 2026

Remaining development authorization was communicated by the user for 18:23 IST. This design extends the verified First Slice rather than replacing its contracts, audit or typed base tables. Modeling choices below are transparent implementation assumptions, not additional client-approved business rules.

## Architecture

Original ledger/market bytes → existing Pandera/normalization/audit → constrained DuckDB base tables → Decimal FIFO/storage model → constrained analytical tables and SQL views → private deterministic Parquet/report publication → read-only Streamlit dashboard.

All source data and financial outputs remain ignored under `private/`. Atomic version publication and `CURRENT` retain the last successful dataset on failure. Code/source/key fingerprints identify each run. Private reports are generated before publication. The dashboard reads a resolved immutable version and never writes to the database or recomputes accounting logic.

## Shared storage model

`storage.py` owns anniversary boundaries, remaining-weight shrink, prorated chamber cost, write-offs and the scenario result. Historical lot advancement calls the same functions. Decimal precision is 34 internally; analytical quantity/money columns retain 10 decimal places. UI formatting/Plotly use display floats only; they do not feed accounting state.

Full holding months retain 99% for months 1–4 and 98.5% thereafter. Within an anniversary interval, retained factor is `1 - monthly_rate * elapsed_days / interval_days`. Advancing from day a to b multiplies by `factor(b)/factor(a)`, preventing extra daily compounding when sales or month boundaries split an interval. Calendar-month day fractions govern chamber charges. Date intervals are start-inclusive/end-exclusive, and month-end anniversaries clip from the original purchase day.

Calculator references: 1 February–16 June 2026 costs INR 126 and retains 47.6696 kg per original bag at four displayed decimals; 1 March–1 October costs INR 196 and retains 45.9007 kg. Optional scenario write-offs occur immediately before sale. These are estimates, not guaranteed profits or forecasts.

## FIFO and traceability

`inventory.py` orders event dates, purchases before same-day sales, then numeric source ordinal. Eligible purchases must exist by sale date and match a known variety/grade. Known same-chamber stock is preferred, followed by date/source order; cross-chamber/unknown allocations are flagged. Unknown grade/variety never forces a match.

Stock begins with zero **observed** opening inventory because no earlier history exists; true opening stock is unknown. Insufficient sales remain in `fact_unmatched_sale`, with unmatched quantity and revenue excluded from modeled profit. Physical bags are quantity-derived equivalents, not claimed certified counts. Purchases add weight/bags; shrink changes weight only; sales/write-offs reduce both. Requested explicit write-offs are applied once, capped by eligible stock; unresolved bags remain in `fact_writeoff_event`.

## Tables and measures

| Analytical object | Grain / purpose |
|---|---|
| fact_lot | One accepted purchase, source-row lineage, original quantity/bags/value and chamber/variety/grade |
| fact_lot_allocation | One sale-to-purchase split, physical sold weight, consumed original weight/bags, holding days, proceeds and cost decomposition |
| fact_stock_movement | Purchase/sale/write-off event or aggregated lot-month storage accrual; weight/bag deltas and source links |
| fact_lot_snapshot | Lot-month-end physical balances and unallocated acquisition/storage components |
| fact_unmatched_sale | One incompletely allocated sale, remaining quantity/revenue and reason |
| fact_writeoff_event | One source-row write-off request, applied/unmatched bag counts |
| fact_disposal | Remaining cost of a completely written-off lot, realized once |
| v_monthly_stock | Month × chamber × variety × grade opening, in/out/write-off/loss/closing identity |
| v_allocation_detail | Flat cost/quantity breakdown with both source-row links and source material codes |
| v_profitability_events | Matched sale realization plus complete-disposal expense; no duplicate loss deductions |
| v_march_september_cohort | March-purchase / September-sale allocation details |
| v_payment_analysis | Valid dated delay and separate unknown/invalid status |
| v_transaction_monthly / v_market_monthly | Centralized weighted measures and matched-pair market references |

Acquisition basis is split into saleable-weight, shrink and write-off components. Shrink/write-off components are part of the original cost, never additional expense on top of it. Partial sales allocate proportional full acquisition and accrued storage; retained stock carries the remainder. A full disposal realizes its remaining acquisition/storage once. Gross modeled realized result subtracts full attributable acquisition (including disposals); net also subtracts storage. Unmatched revenue has no invented cost or profit.

Before publication: validate lot/period quantity balances, bag identities, no future allocations, sale quantity/revenue closure, original acquisition conservation, storage cost conservation, uniqueness/FKs and nonnegative physical balances. No accounting identity relies on preliminary client counts.

## Market and payment coverage

The existing single-file importer is retained. A seasonal catalog adds independently verified monthly files; source checksum, date, unit, exact market label and benchmark policy remain attached. With only March supplied, the requested calendar still covers all 12 months and missing dates are explicit. `MONTH_NOT_IMPORTED` differs from a gap in an imported month. Generic Other comparisons require an explicit assumption and preserve the mandatory modal and separate grade proxy.

Valid full-payment dates by the selected as-of date are ledger-recorded paid proxies. Missing/invalid/future dates mean unknown payment status. Received/due stay null when not established; provisional full balance is explicitly separate. Partial receipts are not invented. Source farmer/buyer codes are opaque, and names/mobiles/villages/remarks never reach curated data or UI.

## Dashboard and security

Nine requested pages use `AnalyticsStore` for parameterized read-only SQL and `storage.scenario` for the calculator. Filters apply in SQL. Inventory/profit chamber means purchase-lot chamber; trading chamber means recorded transaction chamber. Month-end snapshots remain month-end positions, not fabricated daily inventory. Downloads are deidentified private financial reports and neutralize spreadsheet formulas.

Native server binds 127.0.0.1. Docker publishes only 127.0.0.1:8501 and mounts curated outputs read-only; raw files and keys are not mounted into the dashboard. Images contain code/synthetic tests only. Do not expose this application publicly; any remote deployment requires authenticated, authorized private infrastructure and a separate access review.
