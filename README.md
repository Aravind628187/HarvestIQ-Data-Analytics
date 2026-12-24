# HarvestIQ Release 1.0 — First Slice

Yamuna Cold Storage and Agro Pvt. Ltd. · Team No. 32

Python ingestion, validation, row reconciliation and private typed Parquet/DuckDB storage for December 2025–November 2026. Includes a strict one-month public-market import interface and exact-date comparisons. Curated rows are provisional where flagged. This slice does not implement a dashboard, stock allocation, profitability calculator or forecasting.

## macOS setup

Install Python 3.11+ and Docker Desktop. From the repository root:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
pytest
```

Place the original twelve `YCS_ledger_YYYY_MM.csv` files in `private/` without editing them. Keep all client documents there too. The input directory must have the exact twelve expected ledger filenames. UTF-8 (optional BOM), comma delimiter, exact header order and 18 fields per record are required. The run fails before publication on a broken file contract.

Create the private HMAC key once; keep it backed up privately. Reusing it keeps pseudonymous identifiers stable. Never rotate it merely to rebuild data.

```sh
harvestiq --init-key
harvestiq
```

If the key already exists, do not run `--init-key` again; it has been initialized for the current local review. Fresh clones need their own client-authorized key. Missing party codes remain unresolved, with a flag and null party key; no identity is guessed from a name or phone number.

## Docker execution

Start Docker Desktop with `open /Applications/Docker.app` and wait until `docker info` succeeds. On a fresh macOS machine, install the Apple Silicon or Intel Docker Desktop package from https://docs.docker.com/desktop/setup/install/mac-install/ first, launch it, and complete its first-run setup. Create `private/output` and initialize the key before running the container. Inputs are mounted read-only; only the output mount is writable. Docker build context is allowlisted and contains no client data or key.

```sh
mkdir -p private/output
export HARVESTIQ_UID="$(id -u)"
export HARVESTIQ_GID="$(id -g)"
docker info
docker compose run --build --rm test
docker compose run --build --rm pipeline
```

The pipeline service runs synthetic tests before ingesting. The image defaults to UID 10001. The pipeline Compose service uses `HARVESTIQ_UID`/`HARVESTIQ_GID` to match the host owner; export them as above on macOS and Linux so 0700 private directories and 0600 keys remain readable without weakening permissions. The output directory must be writable by that owner. Both services use a read-only root filesystem and temporary `/tmp`. The Docker base image uses the maintained Python 3.11 slim tag; Python dependencies are exactly pinned in `requirements.lock`.

## Public market import

The supplied March 2026 Agmarknet report is integrated and verified. The native report has a title row before its header, comma-grouped numbers, prices in INR/quintal and arrivals in metric tonnes. The adapter skips the configured title record, validates the row units, and converts arrivals ×10. Original bytes stay unchanged in `private/`.

The current local sidecar is `private/market_import.json`. To reproduce the native run:

```sh
harvestiq --market-month 2026-03 \
  --market-csv 'private/Daily Price Arrival Report-01-03-2026 to 31-03-2026 for Uttar Pradesh.csv' \
  --market-config private/market_import.json
```

To run the full test-and-ingest service with the same report:

```sh
export HARVESTIQ_UID="$(id -u)"
export HARVESTIQ_GID="$(id -g)"
export HARVESTIQ_MARKET_CSV='/inputs/Daily Price Arrival Report-01-03-2026 to 31-03-2026 for Uttar Pradesh.csv'
export HARVESTIQ_MARKET_CONFIG='/inputs/market_import.json'
docker compose run --build --rm pipeline
```

Those environment variables are optional paths, not credentials. The CLI also accepts `HARVESTIQ_MARKET_CSV` and `HARVESTIQ_MARKET_CONFIG`; use host paths for a native invocation and `/inputs/` paths for Compose. With neither supplied, the fallback deliberately publishes no market observations and reports unavailable benchmarks; use the commands above to reproduce the integrated slice.

For a new native report, copy `config/agmarknet_report.example.json` to a private sidecar and fill the actual checksum and acquisition metadata. The generic `config/market_import.example.json` still supports ordinary header-first CSVs. No real data or private acquisition metadata is embedded in those templates. An unknown original download timestamp remains null for an explicitly user-supplied manual export; receipt time is recorded separately, not invented as download time.

Agra APMC maps to Agra; Farukhabad APMC maps to Farrukhabad. The native `Other` variety and FAQ grade are retained. An explicit sidecar crosswalk uses that same-date `Other` series as an **indicative common benchmark** for the four canonical ledger families. Every such comparison is labeled `ASSUMED_OTHER_BENCHMARK`, with source lineage and assumption text. It does not establish variety/grade equivalence. Exact variety references take priority when available. Source arrival rows are never copied across ledger varieties.

See [market provenance and verified coverage](docs/market_sources.md). Missing dates remain absent; no previous-day substitution or filling is used. Invalid units/prices, malformed comma grouping, checksum changes, duplicate daily source keys and undocumented generic mapping stop publication. Other source grains/formats still require a reviewed adapter based on actual source evidence.

## Outputs and repeatability

Read `private/output/CURRENT`; its relative path identifies the published version. All outputs are ignored and confidential. Versions contain:

- Nine required constrained DuckDB tables and corresponding typed Parquet datasets, plus an explicit benchmark crosswalk.
- `row_audit.parquet`: checksum + logical row ordinal, disposition and nonexclusive reason codes; no original PII.
- `reconciliation.md` / `.json`: file-wise balancing counts and exclusion breakdown.
- `data_quality.md` / `.json`: material issues, corrections and coverage limitations.
- `v_market_comparison.parquet`: every used transaction, benchmark and match/unmatched reason.
- `v_market_gaps.parquet`: every date for both markets in the requested month, with separate missing price/arrival indicators.
- `market_quality.json`: source row accounting, separate price/arrival coverage, date gaps, join statuses and mapping method counts.
- `market_benchmark_mapping.parquet`: opt-in Other crosswalk and assumption.
- `market_provenance.json` and `run.json`: source metadata, run ID, rule version and logical hashes.

For independent source count/checksum verification, run `python scripts/verify_run.py private private/output`.

The pipeline writes a staging directory, checks constraints/reconciliation, and publishes a version and replaces `CURRENT` only on success. A failed run preserves the last successful version. Do not run concurrent writers against the same output directory. No server or public endpoint is created. Downstream clients should open the database read-only.

Identical input bytes, key, market metadata, packaged Python/SQL code and rule version yield the same run ID and logical table hashes. Ingestion execution timestamps are recorded but excluded from logical equality. Rebuilding an existing version verifies its logical hashes. Keep immutable versions; do not edit their files. Bump `RULES_VERSION` for semantic code changes.

## Rules and review

[Validation rules](docs/validation_rules.md), [database/SQL design](docs/database.md), [decision log](docs/decision_log.md), and [first-slice status](FIRST_SLICE_STATUS.md) describe handling and limitations. Preliminary counts are comparison evidence, never pipeline constants or acceptance shortcuts. Automated tests use synthetic data only and do not require the client files, credentials or network access.

## Confidentiality and Git

Never add client CSVs/PDFs, original party identifiers, keys, credentials, generated reports, Parquet or private databases to Git. `.gitignore` and the CI repository guard reject sensitive file classes/runtime locations; Docker uses a separate context allowlist. No real data is uploaded as a CI artifact. Review `git diff --cached` before committing and run:

```sh
python scripts/check_repository.py
python scripts/security_review.py
git status --short --ignored
```

The guard detects file classes and paths. The local security review additionally checks every private file is ignored and scans Git candidates/current tables for actual source names, phones and known key bytes; the literal TEST name placeholder is excluded to avoid matching test commands. It writes sanitized evidence to `private/security_review.json`. This is not a general PII detector. Keep source review and reports local. Publish only sanitized source after explicit authorization and final staged-content review. Use reviewed pull requests for subsequent changes according to the supplied BRD; the user has explicitly authorized the initial First Slice source publication to `main`. Stop at this slice pending client first-slice approval.
