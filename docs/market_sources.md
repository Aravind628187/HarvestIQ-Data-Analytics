# March 2026 Agmarknet market integration

**The manually downloaded real report is integrated and validated.** No missing observations were fabricated. This record supersedes the earlier automated-acquisition blocker; earlier HTTP/CAPTCHA probe receipts remain private historical evidence.

## Source and acquisition provenance

- Source: Government of India Agmarknet, manually downloaded and supplied by the user.
- Original filename: `Daily Price Arrival Report-01-03-2026 to 31-03-2026 for Uttar Pradesh.csv`.
- Period/state/commodity: 1–31 March 2026; Uttar Pradesh; Potato.
- Official reporting form: https://agmarknet.gov.in/datewisespeccommdodityinput. This identifies the reporting interface, not an asserted exact download URL.
- Original file SHA-256: `c4d99907ae844dfa33ff38b6a31321ca2e7f70b26efcb970b18fdc740d82fb6c`.
- Review/integration date: 24 December 2026. The original download timestamp and exact download URL were not supplied. `downloaded_at` remains null with `download_timestamp_status=not_provided`; actual workspace receipt time is recorded separately. File modification time is not presented as download time.
- Provenance basis: user-attested manual origin plus independent file structure/content/unit/checksum validation. No claim of independently authenticated server delivery is made.

Original bytes and the actual sidecar remain ignored at `private/`. The sidecar records receipt, source/checksum, title/header handling, field/unit mappings, canonical market labels and the benchmark assumption. No client input is sent to a source website, and no authentication/CAPTCHA is bypassed.

## Independently verified source reconciliation

| Check | Result |
|---|---:|
| Data records, excluding title and header | 2,691 |
| Agra APMC Potato records | 30 |
| Farukhabad APMC Potato records | 30 |
| Imported market records | 60 |
| Other source records outside the selected market/commodity scope | 2,631 |
| Exact duplicate records, whole export and selected subset | 0 |
| Invalid price/arrival records in the whole export | 0 |

Source accounting: 2,691 = 60 imported + 2,631 out of scope. Out-of-scope rows are preserved in the original file; they are not counted as invalid data. Selected daily keys are unique. Each selected observation has positive ordered minimum ≤ modal ≤ maximum prices, nonnegative arrivals, native variety Other and grade FAQ. Every imported price/arrival value was independently compared back to the original source row.

## Native import contract

Skip the first logical CSV record (the report title); the second is the header. Use the CSV parser, not physical-line splitting. The configured title is checked. Source ordinals refer to data records after title/header; source checksum plus ordinal identifies each retained source record.

Comma-grouped numeric values are parsed as thousands only when configured and correctly grouped. Prices declared in each row as `Rs./Quintal` remain INR per quintal. `Metric Tonnes` arrivals convert to quintals by multiplying by 10. Unit contradictions, bad grouping, invalid prices or duplicate daily keys stop publication. No Excel resave, manual numeric cleanup or original-file modification is needed.

| Exact native market | Canonical market | Source identifier retained |
|---|---|---|
| Agra APMC | Agra | Agra APMC |
| Farukhabad APMC | Farrukhabad | Farukhabad APMC |

The CSV has no numeric APMC IDs. Exact native labels are retained as source identifiers; no district ID or invented numeric ID is substituted. Filter exact state, Potato commodity and these two APMC labels. Nearby Agra-district markets such as Achnera are not included as Agra APMC.

## Coverage and missing dates

Both markets have 30 days with prices and arrivals. The 31-day calendar grid contains these two independently computed gaps:

- Agra: **27 March 2026**.
- Farrukhabad: **4 March 2026**.

No row is generated for either gap. No price/arrival forward-fill, previous-day substitution or inferred zero arrivals is applied. The gaps are missing reports, not assertions of a holiday or closure.

## Explicit Other benchmark assumption

Preserve the source variety **Other** and grade **FAQ** in `fact_market_daily`. The opt-in `market_benchmark_mapping` crosswalk uses the same-date market Potato/Other/FAQ series as an **indicative common benchmark** for canonical ledger Pukhraj, Chipsona, Bahar and Safed. This does not establish biological variety or grade equivalence. It is documented for client first-slice review, not represented as a client-approved equivalence.

Each such comparison exposes `benchmark_mapping_method=ASSUMED_OTHER_BENCHMARK`, assumption text, reference variety/grade and source checksum, label and ordinal. An exact source variety takes priority if one exists. Without an explicit crosswalk and nonempty assumption, Other remains unmatched to specific varieties. Unknown ledger varieties remain unmatched.

The mandatory modal comparison and Gulla/Medium/Kirri max/modal/min proxies remain separate. Those price-range references do not turn the source FAQ series into observed grade-specific prices. The daily market fact retains only the original 60 source observations: arrivals are never copied or summed across ledger varieties or transaction joins.

All purchases and Direct sales benchmark against Agra on the transaction date. Other sales keep their actual market; Azadpur stays unsupported. Transactions outside March remain outside this one-month scope. Missing market dates remain unmatched. Exact confidential transaction coverage/counts are in the ignored `market_quality.json`; no private transaction rows are copied here.

## Reproduction and evidence

Use the native and Docker commands in README with `private/market_import.json`. `config/agmarknet_report.example.json` is a public template containing field names and placeholders, not actual acquisition metadata or records. The header-first generic CSV interface is still supported.

Read `private/output/CURRENT` for the current version containing:

- `fact_market_daily.parquet`, the constrained DuckDB table and `market_provenance.json`.
- `market_benchmark_mapping.parquet` and `v_market_comparison.parquet` for explicit benchmark assumptions and lineage.
- `v_market_gaps.parquet` and `market_quality.json` for independent price/arrival coverage, date gaps, source accounting and match statuses.
- `private/market_independent_verification.json` and `private/market_join_verification.json` for independent checks of the whole export, selected observations and every matched modal/difference.

Local tests and the actual-data Docker pipeline are verified as described in `FIRST_SLICE_STATUS.md`. Full-season market acquisition, dashboards, forecasting and profitability remain outside the First Slice.

## Remaining Release 1.0 monthly downloads

The client authorized remaining Release 1.0 development at 18:23 IST on 24 December 2026. The seasonal catalog is implemented, but only March has been supplied. The following are required source downloads, not fabricated observations:

| Month | Start | End | Local availability |
|---|---|---|---|
| 2025-12 | 01-12-2025 | 31-12-2025 | Missing |
| 2026-01 | 01-01-2026 | 31-01-2026 | Missing |
| 2026-02 | 01-02-2026 | 28-02-2026 | Missing |
| 2026-03 | 01-03-2026 | 31-03-2026 | Supplied and verified |
| 2026-04 | 01-04-2026 | 30-04-2026 | Missing |
| 2026-05 | 01-05-2026 | 31-05-2026 | Missing |
| 2026-06 | 01-06-2026 | 30-06-2026 | Missing |
| 2026-07 | 01-07-2026 | 31-07-2026 | Missing |
| 2026-08 | 01-08-2026 | 31-08-2026 | Missing |
| 2026-09 | 01-09-2026 | 30-09-2026 | Missing |
| 2026-10 | 01-10-2026 | 31-10-2026 | Missing |
| 2026-11 | 01-11-2026 | 30-11-2026 | Missing |

For each missing month:

1. Open the official Agmarknet reporting form linked above in a normal browser. Select Uttar Pradesh and Potato, choose that month/year (or the exact start/end range above if the report provides dates), and complete its CAPTCHA/token flow personally.
2. Download the original daily CSV report with min/modal/max prices, arrival quantities, units, market and date fields. Preserve the full unedited report under `private/market_sources/`. Do not resave it in Excel. Keep exact Agra APMC and Farukhabad APMC labels; nearby district markets are not interchangeable.
3. Record the actual download timestamp/URL separately when available. The helper never fabricates a download time and defaults to explicit unknown plus receipt time; correct acquisition metadata may be added to the private sidecar.
4. Register the actual export (example for December):

```sh
.venv/bin/python scripts/add_market_report.py \
  --csv 'private/market_sources/YOUR_ORIGINAL_DECEMBER_FILENAME.csv' \
  --month 2025-12 --catalog private/market_catalog.json
```

The helper validates the original source with a generated private sidecar before catalog registration. It refuses duplicate months or overwriting acquisition metadata. It retains the common explicit Other benchmark assumption across months. If source format/units/labels differ, review the native export and extend the adapter rather than modifying the source.

5. Rebuild and inspect coverage:

```sh
.venv/bin/harvestiq --market-catalog private/market_catalog.json --output private/release_output
```

The seasonal run emits all 365 dates for both markets (730 market-day coverage rows). Missing months are `MONTH_NOT_IMPORTED`; absent days inside imported months are `MISSING_MARKET_DATE`. Source daily prices/arrivals are never filled. With only March, the market fact still contains the same 60 observations; coverage warnings remain visible. Complete source availability and final UAT remain dependencies for full acceptance, not blockers to implementing the rest of the approved application.
