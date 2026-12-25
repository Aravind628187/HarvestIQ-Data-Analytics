# HarvestIQ Release 1.0 — Historical First Slice verification

Yamuna Cold Storage and Agro Pvt. Ltd. · Team No. 32 · 24 December 2026

**The First Slice is implemented and verified locally and in Docker, including the supplied real March market report. This records the initial verified slice. The client subsequently authorized remaining Release 1.0 development at 18:23 IST on 24 December 2026; current implementation/approval status is in RELEASE_1_STATUS.md. Sanitized source publication to `main` is authorized after the final Git security review; the subsequent development authorization supersedes the former scope restriction.**

## Completed input review and integration

All four project PDFs and twelve original monthly ledger CSVs were reviewed. The manually downloaded Agmarknet March 2026 report has now also been reviewed, independently validated and integrated. Its source-access blocker is resolved by the supplied file; no CAPTCHA/token flow was bypassed.

The report contains 2,691 data records. Exactly 60 Potato observations are selected: 30 Agra APMC and 30 Farukhabad APMC. The other 2,631 records are out of the selected scope and remain unchanged in the original source. Independent checks found zero exact duplicates and zero invalid price/arrival rows in the entire export.

The native adapter checks/skips the title record, uses the second record as the header, parses correctly grouped numeric commas, validates native row units, retains INR/quintal prices and multiplies metric-tonne arrivals by 10. Exact labels map Agra APMC → Agra and Farukhabad APMC → Farrukhabad. Source Other/FAQ labels and checksum/ordinal lineage are preserved.

## Verified coverage and benchmark limits

Each market has 30 reported days with prices and arrivals. The independently verified missing dates are **Agra: 27 March 2026** and **Farrukhabad: 4 March 2026**. No gap was filled or turned into zero arrivals.

The explicit Other crosswalk gives an indicative same-date common benchmark for the four canonical ledger variety families. Every such comparison carries `ASSUMED_OTHER_BENCHMARK`, the assumption and reference/source lineage. Other is not renamed to a ledger variety, and daily arrivals are not duplicated across variety or transaction comparisons. Exact variety series take priority when present. This assumption still requires client first-slice review; it does not establish source/ledger variety or grade equivalence.

The market join is executed and independently checked against the original CSV for every matched modal price/difference, including Direct-sale routing to Agra. Unsupported markets, missing dates and transactions outside March remain explicitly unmatched. Confidential exact transaction match counts are in the current private `market_quality.json` and `private/market_join_verification.json`.

## Actual validation results

- **122 synthetic unit/integration tests passed locally** (`.venv/bin/pytest`). New cases cover title-row validation, comma parsing/rejection, native unit contradictions, manual receipt provenance, explicit Other opt-in, no arrival duplication, exact-variety priority and missing-date matching.
- **122 tests passed inside Docker**, followed by successful actual-ledger and actual-market ingestion through the pipeline service. Inputs/root filesystem were read-only; only ignored output storage was persistently writable. Host UID/GID matching preserved restricted source/key permissions.
- Independent ledger reconciliation still reproduces every supplied preliminary total and each monthly result. Every file satisfies read = used + excluded; every accepted audit record corresponds to exactly one transaction fact. Market integration does not change ledger material-flag classifications.
- All imported market prices/arrivals, source checksum and label/grade lineage were independently compared back to the original report. The missing date grid and every matched modal/difference were checked independently of the importer.
- Native runs into separate output directories and the Docker run reproduce logical hashes for the nine required tables plus the auxiliary benchmark crosswalk. Operational ingestion timestamps are excluded from logical equality; business values, mapping content and source/code fingerprints are included. Originals remain unchanged.
- Git exclusion/content checks and the local security review pass. Confidential inputs, acquisition sidecars, keys, generated Parquet/databases/reports and verification files remain ignored; none are committed or pushed. Tests and Docker build context use source code and synthetic fixtures only. No private runtime inputs are baked into the image.

Rule set is `first-slice-2`. Nine required typed DuckDB/Parquet tables, an explicit benchmark crosswalk, market comparison/gap views, row audit/reconciliation, private publication/rollback, source provenance and quality reports are delivered. Docker/Compose, pinned dependencies, macOS instructions and the CI workflow are included.

## Private evidence and outputs

Resolve the current version through `private/output/CURRENT`. It contains `reconciliation.md`/`.json`, `data_quality.md`/`.json`, nine required Parquet datasets, `market_benchmark_mapping.parquet`, DuckDB database, market comparison/gap datasets, `market_quality.json`, `market_provenance.json` and `run.json`.

Additional ignored evidence:

- `private/market_import.json`: actual native adapter, checksum, receipt and benchmark configuration.
- `private/market_independent_verification.json`: whole-report count/duplicate/price validation.
- `private/market_join_verification.json`: source-to-fact checks, independent comparison checks and date gaps.
- `private/rebuild_verification/`: separate repeat build with the same real report.
- `private/security_review.json`: current ignore, index/candidate-content and analytics privacy checks.
- `private/docker_verification.json`: image/runtime verification evidence.

The security scan checks known source names, phones and key bytes; the literal TEST placeholder is excluded from name matching. It is a targeted check, not a general proof against every possible form of PII.

## Remaining approvals and provenance follow-ups

1. **Superseded scope gate:** the user communicated client authorization for remaining Release 1.0 development at 18:23 IST on 24 December 2026. Indicative benchmark acceptance, flagged-row review and final UAT remain tracked in the current release status.
2. Original download timestamp and exact download URL were not supplied. They are documented as unknown; receipt time and the official reporting form are separately recorded. Numeric APMC IDs are absent from the export; exact native labels serve as identifiers. No metadata was fabricated. These are provenance follow-ups, not a claim that source acquisition is still blocked.
3. The user has authorized the initial sanitized source commit and push to `main` after security review. GitHub Actions runs the synthetic and Docker checks on push; verify the published commit’s result in GitHub Actions. Local verification is documented above; the remote run is the source of truth for CI status.
4. Earlier commercial assumptions and unavailable opening history remain documented in the decision log. No inventory or profitability conclusion is asserted.

`docs/market_sources.md` records verified source coverage and the benchmark assumption. `docs/decision_log.md` records approved rules separately from provisional choices. The historical First Slice restriction has been superseded; see RELEASE_1_STATUS.md and the decision log for current scope.
