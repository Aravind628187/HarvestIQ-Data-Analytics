# Database and transformations

This documents the original source layer; Release 1.0 extends it with the model tables/views in design_release_1.md. DDL and transformations are shipped as package resources in `src/harvestiq/sql/` so installed packages and Docker execute the same SQL.

| Object | Grain / key | Integrity and purpose |
|---|---|---|
| ingest_manifest | Source file SHA-256 | Unique file and period, row count, rules, run and ingestion timestamp |
| row_audit | SHA-256 + 1-based logical CSV record ordinal | One disposition per original row, FK to manifest, JSON arrays of issue/material/exclusion codes |
| dim_farmer | HMAC farmer key | Code-derived pseudonym only; no name, mobile, village or original code |
| dim_buyer | HMAC buyer key | Code-derived pseudonym only; alias merging is unresolved |
| dim_chamber | Integer 0–4 | 0 explicitly means Unknown |
| dim_market | Canonical label | Agra, Farrukhabad, Azadpur, Gate, Direct, Unknown |
| dim_calendar | DATE | Every day in the fixed ledger season, month start and ISO week |
| fact_transaction | HMAC transaction ID | Unique audit row FK; date, dimension FKs; positive DECIMAL quantity/rate/amount; ledger amount and expected amount separate |
| fact_market_daily | Market + canonical variety + DATE | Source checksum, native market ID and row number; nullable prices/arrivals; ordered positive prices and nonnegative arrivals |
| market_benchmark_mapping | Canonical ledger variety | Explicit Other reference and documented assumption; auxiliary, run-specific crosswalk |
| run_scope | Requested market month | Internal singleton configuration used by SQL views |

`schema.sql` creates constrained DuckDB tables. The Python normalization layer is the sole source of canonical quantities and rates; SQL consumes those values, rather than maintaining a second rule implementation. The tables are inserted in dependency order within a transaction. Unknown party codes yield null party FKs, never a merged guessed party. Quantity-derived bags are retained separately from the optional recorded bag count. `3797` remains a safe bounded token alongside the common Chipsona family. Raw transaction numbers are HMACed, rather than retained in the first-slice fact.

`views.sql` defines `v_market_comparison` and `v_market_gaps`. Every purchase maps to Agra. Direct sales map to Agra on the sale date; other sales keep their own market. Exact dates are required. Exact canonical varieties take priority; an explicitly configured Other crosswalk can provide an indicative common benchmark, labeled on each comparison. The daily market PK prevents join fan-out. Mandatory modal comparison and grade reference (Gulla maximum, Medium modal, Kirri minimum) remain separate, including unknown-grade status. Gaps are enumerated for every day in the requested month and both markets, with price and arrival availability independent. These are reporting gaps, not assertions that the market was closed. Source Other/FAQ labels are retained in the fact and comparison lineage. The same daily arrival row serves multiple transaction comparisons without being duplicated in the market fact. `market_quality.json` records source accounting, gaps and join coverage.

After constraints and file/audit/fact counts pass, the nine required tables, auxiliary benchmark crosswalk and both views are exported in deterministic order to Parquet. DATE and DECIMAL types are retained, including for empty market data. JSON issue codes export as strings. Optional payment dates and party keys remain nullable. Ingestion timestamps are operational metadata excluded from stable logical hashes; business values are included.

Publication builds in a sibling staging directory, closes/checkpoints the database, then renames the completed version and atomically replaces the `CURRENT` pointer. A failure removes staging and preserves the previous pointer. Use one writer per output directory. An already-published run must have identical logical hashes; code changes require a new rules version. This is an atomic visibility contract, not a distributed transaction or guarantee against hardware failure. Private databases are not Git artifacts.

The subsequent Release 1.0 authorization adds allocation, stock movement, storage and profitability tables/views plus the shared calculator; see design_release_1.md.

Rule set `first-slice-2` adds native report title/comma/unit handling and the opt-in Other benchmark. Crosswalk content is included in logical hashes; ingest/run metadata still records the code fingerprint. Source market identifiers for this export are the exact native APMC labels because no numeric APMC IDs appear in it.
