# HarvestIQ Release 1.0

Yamuna Cold Storage and Agro Pvt. Ltd. · Team No. 32

Private, reproducible own-account trading, FIFO inventory, storage economics, payment and market analytics. The client authorized remaining Release 1.0 development on 24 December 2026 at 18:23 IST. This extends the verified First Slice. It includes a nine-page Streamlit dashboard and an estimate-only calculator sharing the historical storage functions.

**Data limits:** twelve ledger months are available, but only March 2026 market data has been supplied. Eleven real market exports remain required. Opening inventory, chamber transfers, receipt amounts and some ledger values are uncertain. No missing observations, partial payments or inventory are invented. Other/FAQ benchmarks are explicitly indicative. R19 weekly arrivals, rental stock, loans, ML and forecasting are excluded.

## macOS setup

Use Python 3.11+ in a fresh virtual environment:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
pytest
```

Dependencies are pinned, including Streamlit/Plotly/ReportLab. PyArrow is 26.0.1 for compatibility with the installed Streamlit constraint; existing typed-Parquet tests remain in the suite. Playwright is a QA dependency; CI AppTest tests do not download or require a browser. Native browser QA can use an installed Chrome.

## Private inputs and seasonal market catalog

Keep all original CSVs/PDFs under ignored `private/`. Do not edit originals. Twelve exact `YCS_ledger_YYYY_MM.csv` filenames are required (December 2025–November 2026). On a new authorized installation, create a persistent private key once:

```sh
harvestiq --init-key
```

The current workspace already has its key; do not overwrite or rotate it for a rebuild. Keep it backed up privately. No names/phones/villages are used to guess party identities.

The current `private/market_catalog.json` references the verified original March report and `private/market_import.json`. A new workspace can register its manually obtained report using:

```sh
python scripts/add_market_report.py \
  --csv 'private/Daily Price Arrival Report-01-03-2026 to 31-03-2026 for Uttar Pradesh.csv' \
  --month 2026-03 --catalog private/market_catalog.json
```

Do not register an already cataloged month again. [Market source instructions](docs/market_sources.md) give exact dates and commands for the eleven missing months. A catalog file is private runtime configuration; a public placeholder template is in `config/`. The existing single-CSV `--market-csv ... --market-config ... --market-month ...` interface is retained, but the seasonal catalog is recommended for Release 1.0.

## Build and launch locally

```sh
harvestiq --market-catalog private/market_catalog.json --output private/release_output
HARVESTIQ_OUTPUT=private/release_output streamlit run dashboard/app.py \
  --server.address 127.0.0.1 --server.port 8501
```

Open **http://127.0.0.1:8501**. The server binds locally; no public hosting is configured. If no dataset is published, the app shows an empty state and still provides the calculator. Use the calculator's full holding dates; optional scenario write-offs are assumed immediately before sale.

Pages: Executive Overview; Data Quality and Reconciliation; Purchase and Sales Analytics; Market Price Comparison; Inventory and Chamber Stock; Storage Loss and Cost Analysis; Profitability Analysis; Farmer and Buyer Payment Analysis; Profit and Loss Calculator.

Filters apply in parameterized SQL. Trading chamber is the recorded transaction chamber; stock/profit chamber is the originating purchase lot. Stock snapshots are complete month-end positions within the selected dates. Payment reports use an explicit as-of date and show received/due only where the full payment is recorded; unknown balance estimates remain separate. Downloads are deidentified but financially confidential and must remain private.

The polished interface uses full Indian currency grouping, explicit quantity units and responsive metric cards. Internal trading volume offers Daily, Weekly and Monthly views (Monthly initially); weeks begin Monday and filters apply before aggregation. This control does not add the deferred R19 market arrivals chart. Market charts can focus on one supported market while the comparison report retains all filtered markets. Table formatting changes display copies only; CSV downloads retain original numeric precision and formula neutralization.

Read-only dashboard queries use a bounded in-memory cache keyed by immutable dataset version, SQL and filter parameters. Resolving `CURRENT` on each rerun prevents a newly published version from using an earlier version's cached results. No cache is persisted or sent to an external service. Fonts use installed Arial with a sans-serif fallback.

## Docker execution

Install/start Docker Desktop from [Docker's macOS instructions](https://docs.docker.com/desktop/setup/install/mac-install/) and wait until `docker info` succeeds. No source data is included in the image.

```sh
mkdir -p private/release_output
export HARVESTIQ_UID="$(id -u)"
export HARVESTIQ_GID="$(id -g)"
export HARVESTIQ_MARKET_CATALOG=/inputs/market_catalog.json
unset HARVESTIQ_MARKET_CSV HARVESTIQ_MARKET_CONFIG

docker compose run --build --rm test
docker compose run --build --rm pipeline
docker compose up --build dashboard
```

Open **http://127.0.0.1:8501**. Host UID/GID permits access to restricted 0700 private directories/0600 keys without weakening permissions. Pipeline inputs are read-only; only the output volume is persistently writable. The dashboard mounts only curated output read-only and publishes its port on host loopback. Containers use a read-only root filesystem and temporary `/tmp`.

Stop with `docker compose down`. Do not map dashboard ports to `0.0.0.0` on the host or expose private data through a public tunnel. Any remote client deployment requires separately reviewed authentication, private network/reverse-proxy access, TLS and retention; no public deployment was performed.

## Outputs and reports

`private/release_output/CURRENT` identifies the immutable version under `versions/`. A failed schema, model invariant or report run preserves the previous pointer. Use one writer per output directory. The dashboard resolves a completed version read-only; source/rule/key fingerprints identify the run.

Each version includes the original nine typed base tables plus the benchmark crosswalk and seven analytical tables, SQL views, Parquet, DuckDB, source provenance, quality/reconciliation and market coverage. `reports/` contains monthly stock, buyer outstanding, payment analysis, lot profitability and March→September cohort CSVs, plus **six-page findings.pdf** and findings.md. Prepared-by/sign-off roles remain pending manual confirmation.

The model checks monthly bag/weight balances, no future allocation, nonnegative snapshots, sale quantity/revenue closure, acquisition/storage cost conservation and no double loss deductions. Decimal calculations retain controlled precision; UI/chart floats are display only. Identical sources/config/key/code produce identical logical hashes and deterministic report PDF bytes, excluding operational ingestion timestamps.

```sh
python scripts/verify_run.py private private/release_output
python scripts/security_review.py
python scripts/check_repository.py
python scripts/dashboard_smoke.py
```

For private visual review, `python scripts/dashboard_smoke.py --screenshots` captures every page and chart at desktop/mobile sizes under ignored `private/dashboard_visual_qa/`. Do not commit or upload these financial screenshots. `--startup-only` measures a fresh server/browser context through populated executive KPIs and the first rendered chart; it saves separate private timing evidence.

The local security review prefers the current Release 1.0 output if present and checks all private files are ignored. It scans source names/phones and known key bytes, but is not a general PII detector. Source audit and financial outputs remain private.

## Review and documentation

- [Implementation status](RELEASE_1_STATUS.md) and [release notes](docs/release_notes.md)
- [Updated design](docs/design_release_1.md), [decision log](docs/decision_log.md), [source validation](docs/validation_rules.md)
- [R1–R22 traceability](docs/requirements_traceability.md), [UAT checklist](docs/uat_checklist.md)
- [Market provenance and missing downloads](docs/market_sources.md), [security review](docs/security_review.md)
- [Eight-minute walkthrough script](docs/walkthrough_script.md)

Historical First Slice evidence remains in FIRST_SLICE_STATUS.md. Client authorization superseded its former development restriction; final UAT/production acceptance and remaining source acquisition are still pending.

## Git and confidentiality

Use reviewed feature branches and pull requests. Never commit confidential CSVs/PDFs, credentials, personal information, private databases, generated reports, screenshots or runtime sidecars. `.gitignore`, CI path/type guard and Docker context exclusions are complementary controls. Review staged blob contents before publishing. GitHub Actions uses synthetic fixtures only, runs Python and Docker tests and a localhost dashboard smoke check, and uploads no client artifacts.
