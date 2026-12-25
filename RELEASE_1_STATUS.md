# HarvestIQ Release 1.0 implementation status

Yamuna Cold Storage and Agro Pvt. Ltd. · Team No. 32 · 25 December 2026

Release candidate implementation is on `feat/release-1-analytics`. Client authorization communicated for 24 December 2026 at 18:23 IST supersedes the First Slice development restriction. Final UAT and production acceptance remain pending.

## Implemented

- Preserved existing ingestion, cleaning, privacy, reconciliation and all 122 baseline tests.
- Deterministic FIFO within known variety/grade, documented chamber preference, no future allocation, explicit unmatched demand, monthly stock and complete transaction/lot traceability.
- Shared Decimal storage model: 50 kg bags, 1% monthly remaining-weight loss for four months then 1.5%, actual-day partial periods, INR 28 bag/month charges and explicit ledger write-offs.
- Acquisition, revenue, loss/write-off cost components, chamber charges, gross/net result, bag/quintal metrics, dimensional summaries, retained basis, disposal expense and March-to-September cohort. Acquisition/loss costs are never deducted twice.
- Recorded payment delays and as-of outstanding with unknown/invalid status and no invented partial receipts.
- Seasonal market catalog/import and missing-month/date coverage; mandatory modal comparisons and indicative grade references remain separate.
- Nine Streamlit pages, Plotly, SQL filters, sanitized downloads, empty/error states and the shared estimate calculator. Write-off/disposal detail panels honor date/dimension filters.
- Private stock, outstanding, profitability/cohort, quality/reconciliation and six-page findings reports. Updated design, decisions, R1–R22 traceability, release notes, UAT, setup/deployment instructions and eight-minute walkthrough script.

## Verification

| Check | Observed result |
|---|---|
| Native automated suite | 155 passed, including original 122 tests |
| Docker automated suite | 155 passed in read-only container |
| Actual ledger reconciliation | 2,481 read = 2,404 used + 77 excluded; every file independently verified |
| Source preservation | Manifest checksums independently verified against originals |
| Actual market data | 60 March observations; eleven monthly exports missing |
| Actual model invariants | Monthly bag/weight balance, no future allocation, sale quantity/revenue closure, acquisition/storage conservation and SQL constraints pass |
| Calculator references | INR 126 / 47.6696 kg and INR 196 / 45.9007 kg pass |
| Determinism | Synthetic table hashes and report bytes agree across independent builds; actual native/container evidence remains private |
| Findings PDF | Six pages; actual text fits within page body |
| Native Chrome browser QA | All nine pages visually reviewed at 1440/390 pixels, including complete charts; zero page overflow or clipped KPI values |
| Startup samples | Final-font full-view samples: 3.121 s, 4.722 s and 9.767 s, including first chart; cold-start variability remains |
| Privacy | Repository guard and targeted source-name/phone/key scan pass; all private files ignored |
| Dependency integrity | pip check passes |

The five-second rendered-dashboard startup target is **not consistently met** across these local samples despite query consolidation, versioned in-memory caching, a monthly default chart and installed fonts. Two final-font samples met the target; one cold sample took 9.767 s. This remains an explicit performance limitation. It is not a performance guarantee for the client's laptop. Repeat with `python scripts/dashboard_smoke.py` after building the dataset; installed Chrome is required. Synthetic AppTest CI checks require no browser download.

[Implementation CI](https://github.com/Aravind628187/HarvestIQ-Data-Analytics/actions/runs/51803628301) checks commit `c414a30`; inspect the latest branch checks before merging. [Draft PR #1](https://github.com/Aravind628187/HarvestIQ-Data-Analytics/pull/1) is open for review; main remains unchanged. Historical First Slice success does not establish this release's CI status. The workflow uses synthetic data only, including Docker and localhost dashboard health checks; it uploads no client artifacts. The repository is public at verification time, so only sanitized source/documentation may be published.

## Remaining dependencies and review

1. Obtain eleven actual exports using exact date ranges and import commands in `docs/market_sources.md`. The official reporting page was inaccessible through the current web tool; manual acquisition remains an external dependency. No missing observations are fabricated.
2. Review unknown opening inventory, quantity-derived bags, same-day ordering, chamber fallback, partial-month denominators and cost attribution with client/Munim. These are disclosed assumptions, not additional client approvals.
3. Accept or revise indicative Other/FAQ benchmarks. Original March download timestamp/URL and numeric APMC IDs remain explicitly unresolved.
4. Confirm payment records/partial receipts and buyer aliases. Unknown status is not confirmed unpaid debt.
5. Complete client-selected UAT and laptop performance review. No production acceptance or remote deployment is claimed.

R19 weekly arrivals is deferred to Release 2.0. Rental stock, loans, ML and forecasting remain excluded.

## Local run

```sh
source .venv/bin/activate
harvestiq --market-catalog private/market_catalog.json --output private/release_output
HARVESTIQ_OUTPUT=private/release_output streamlit run dashboard/app.py \
  --server.address 127.0.0.1 --server.port 8501
```

Open http://127.0.0.1:8501. Fresh environment and Docker instructions are in README.md. Resolve `private/release_output/CURRENT` for confidential generated reports; they are intentionally absent from Git. No private data has been deployed publicly.

The dashboard presentation polish, aggregation semantics and private QA process are documented in [dashboard_polish.md](docs/dashboard_polish.md). Business calculations, source data and the R19 deferral remain unchanged.
