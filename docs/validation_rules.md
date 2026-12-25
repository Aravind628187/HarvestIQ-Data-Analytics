# First-slice validation rules

The review used all four supplied PDFs and all twelve CSVs. Later user instructions supersede the older approval labels and seasonal charge language in the supplied design/BRD. Remaining Release 1.0 development was authorized at 18:23 IST on 24 December 2026; source-cleaning contracts remain unchanged. These handling rules implement the supplied design provisionally and were established in `first-slice-2` and carried into `release-1-model-1`; ambiguous commercial assumptions remain recorded in the decision log.

## File and row contract

Read exact UTF-8 bytes once per file (optional BOM), compute SHA-256, enforce the expected twelve monthly filenames and exact ordered 18-column header. Reject missing/extra ledger periods, empty files, malformed CSV record widths, decoding errors and failed Pandera raw string schemas. Read source values as strings. No source files are edited. Logical data row ordinal starts at 1, excluding the header; a multiline quoted record still counts as one row.

Detect exact equality over all 18 original string fields across the season, before trimming or normalization. Keep the earliest record in fixed filename/record order. Subsequent copies receive `EXACT_DUPLICATE`. Group remaining distinct rows by trimmed transaction ID; hold every row in a nonidentical collision group with `CONFLICTING_TXN_ID`. A repeated identical copy of a conflicting record remains classified as an exact duplicate. Every original row has one disposition; reasons overlap and must not be summed as excluded row totals.

Rows with missing transaction ID, impossible transaction date, out-of-month date, unknown transaction type/unit, nonpositive/nonfinite/invalid quantity/rate/amount or test/dummy markers in type/remarks are excluded. Exclusion codes are explicit. File/schema failures and failed database invariants stop publication; quarantined business rows are included in reconciliation.

## Normalization and material issues

- Dates: ISO, DD-MM-YYYY, DD/MM/YY, D-Mon-YY only. No inferred day/month swaps or impossible-date repairs.
- Kharid/Purchase/PUR → purchase; Bikri/Sale/Nikasi-Sale → sale.
- Bags ×0.5, Kg ÷100, Qtl unchanged. QTY/UNIT takes provisional precedence. Optional BAGS must be positive when present and is compared against 2×qtl with 0.001-bag tolerance. A mismatch or invalid supplied count is material; missing optional BAGS is not.
- Rate below 100 ×100, otherwise unchanged, in INR/qtl. Preserve ledger AMOUNT and store independently recomputed expected amount. Flag an absolute difference greater than 1% of expected amount. Do not overwrite money to force consistency.
- Pukhraj/Kufri Pukhraj and Bahar/Kufri Bahar normalize; Safed remains. 3797, Chipsona, Kufri Chipsona and CHIPSONA-1 share the Chipsona family. `3797?` produces `VARIETY_3797_UNCERTAIN`, with a safe `3797` token retained. Unknown varieties remain Unknown and flagged.
- Gulla/Big/Bada/Large → Gulla; Medium/Gola/Mid → Medium; Kirri/Small/Chhatta → Kirri. Seed size and unknown grades are flagged; do not infer a size mapping.
- Agra/AGRA/Agra Mandi → Agra; Farrukhabad, Azadpur, Gate and Direct remain distinct. Blank ledger market maps provisionally to Gate. Azadpur/unknown markets are material unsupported-market issues; purchases still benchmark against Agra as required.
- Ch-2 → 2; IV/Chamber IV → 4. Missing/unknown chamber → key 0 and a material flag. Shift remarks flag ambiguity; they never override the recorded chamber.
- Missing or invalid payment date flags the row; invalid dates become null. A valid date before the transaction is preserved but flagged and has null delay. Missing dates mean unknown payment status; no receipt, unpaid balance or partial payment is invented.
- Missing party code is material and yields a null party key. HMAC-SHA256 uses a persistent private key and role namespace for supplied codes; aliases are not guessed using names or phones. Original transaction IDs are also HMACed.
- Exact `rotten N bags` remarks produce a write-off bag count only. No stock is deducted in this slice. Sprouting, chamber shifts, loan-adjusted and unparsed remarks are material flags. Free text is dropped from curated tables; no loan calculation is implemented.

Routine type/unit/rate/variety/grade/market/chamber normalization and explicit write-off parsing have correction codes. They do not make a row materially flagged by themselves. Every excluded/flagged row has codes; used rows retain correction codes too. `reason_codes` is the union of correction, material and exclusion codes. `material_codes` and `exclusion_codes` allow independent unique-row counting.

## Reconciliation and quality reporting

For each file: read = used + excluded; used = used unflagged + used flagged. The audit count equals the manifest count, and accepted audit records are in one-to-one correspondence with fact rows. PK/FK, positivity, DECIMAL types, bags equivalence, calendar completeness and no market join fan-out are checked before publication. Reports separately count issues on all source rows and material issues on used rows, since these answer different questions.

The preliminary figures are never used in implementation or test assertions on confidential input. The independently generated local reports reproduce the supplied totals and each monthly preliminary row. No data was altered to achieve this. Synthetic tests validate general behavior and failures, not the client's reference counts.


## Native March market report

Skip exactly one configured report-title record, validate that title, and use the next record as the header. Retain the full-file checksum and original data-row ordinal for each selected source record. Parse comma-grouped thousands only when configured and correctly grouped; malformed values are rejected. Per-row price/arrival units must match the declared native units. Filter exact state, Potato commodity and native APMC labels; other markets/commodities are accounted for as skipped, not erroneous observations.

Agra APMC → Agra and Farukhabad APMC → Farrukhabad. Keep Other and FAQ in source columns and Other as the market series key. Prices remain INR/qtl; arrivals in metric tonnes multiply by 10. Each market-variety-date key must be unique, prices positive/ordered, arrivals nonnegative. Missing dates are enumerated independently from data without filling.

An optional, documented crosswalk may use Other as an indicative common benchmark for the four ledger variety families. It is never inferred without sidecar configuration. Exact varieties take priority. Every assumed comparison has a mapping method/assumption and source checksum/ordinal/label; unknown ledger varieties remain unmatched. This comparative assumption does not change ledger material-flag dispositions or biological variety identity. The market fact stays at original daily source grain, so arrivals are not multiplied by the number of ledger varieties/transactions.

Manual exports with no supplied download timestamp explicitly record `downloaded_at=null` and separate actual receipt time, along with user-attested origin and the official reporting-form URL. No filesystem timestamp is misrepresented as download time.
