# Data quality report location and interpretation

The generated data quality report and file-wise reconciliation are confidential output data. They are deliberately stored under ignored `private/output/versions/` rather than committed to Git. Resolve the current run using `private/output/CURRENT`.

Read `data_quality.md` for measured used/unflagged/excluded totals and material issues; `data_quality.json` adds all-row corrective/issue counts. Read `reconciliation.md` and `reconciliation.json` for every file's balanced counts and exclusion breakdown. `row_audit.parquet` provides checksum/ordinal lineage and nonexclusive reason codes for every original row, without source PII.

The actual twelve-file run independently reproduces the preliminary totals, each monthly reconciliation row and used-row material-issue counts in the supplied design. No data changes or hardcoded reference counts were used. Duplicate copies are removed before conflicting distinct-ID groups are held. Material flags are unique by row for disposition, but issue counters overlap. Missing/invalid payment dates are separate codes whose combined count matches the design's combined category. Routine corrections are audited separately and do not inflate material-flag counts.

Public market provenance is now `IMPORTED`: the user-supplied original March report was independently validated and integrated. `market_quality.json` records full source accounting, imported coverage, missing dates and market join/mapping statuses. `market_benchmark_mapping.parquet` and every assumed comparison document the indicative Other benchmark; no variety equivalence is asserted. Original source labels and checksum/ordinal lineage are preserved. Missing dates remain missing. No storage-profitability conclusion is calculated in this slice.

Read `validation_rules.md` for each rule and `FIRST_SLICE_STATUS.md` for executed tests, privacy checks, repeatability evidence and acceptance blockers. Any future change to the source bytes or rules requires a fresh run and comparison; a previous matching count is not a guarantee of data correctness.
