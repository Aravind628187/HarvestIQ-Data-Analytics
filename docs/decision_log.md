# HarvestIQ Release 1.0 decision log

Client: Yamuna Cold Storage and Agro Pvt. Ltd. | Team No. 32

All four supplied PDFs and all twelve original monthly CSVs have been reviewed. The user's approval instructions supersede older draft/pending labels in the supplied design and change proposal. The user reports that the client authorized remaining Release 1.0 development on 24 December 2026 at 18:23 IST. The former First Slice development restriction is superseded. Final UAT and production acceptance remain separate.

## Client-approved rules — 24 December 2026

- Each original bag weighs 50 kg.
- Chamber cost is ₹28 per bag per month throughout actual holding duration.
- Weight loss is 1% monthly for the first four months and 1.5% thereafter, calculated on remaining weight.
- Partial months are prorated by holding days.
- Written-off bags come from ledger remarks and reduce bag count, not the weight-loss rate.
- Stock is tracked from purchase month to sale month.
- The dashboard and future calculator must share the same calculation function.
- The profit calculator change request is approved for Release 1.0.
- Weekly arrivals comparison chart R19 is deferred to Release 2.0.
- Direct sales compare with Agra on the sale date, as confirmed in the supplied design clarification.

The actual holding-duration charge and ledger-based write-off rules supersede conflicting earlier BRD language. Dashboard, deterministic FIFO inventory, storage economics, payments and the approved scenario calculator are authorized. Weekly arrivals comparison R19, rental stock, loan analysis, machine learning and forecasting remain excluded.

## Observed contracts and implemented first-slice choices

These describe the reviewed sources and current provisional implementation; they are not new client approvals.

- Twelve UTF-8 monthly CSVs, December 2025–November 2026, use the same ordered 18-column contract. The pipeline verifies this each run; unsupported schema changes stop publication.
- Dates use the design's four explicit formats, with a transaction-month check. Impossible dates are never repaired by inference.
- The earliest exact row survives in fixed file/row order. All distinct rows in a conflicting transaction-ID group are quarantined after duplicate copies are removed.
- QTY/UNIT governs provisional quintals; supplied BAGS discrepancies remain material flags. Ledger AMOUNT is preserved, with >1% deviation from expected amount flagged.
- Unknown chambers and grades remain explicit Unknown values. Missing or invalid payment dates never establish a receipt or confirmed unpaid balance.
- Canonical ledger variety/grade/market mappings follow the supplied design. Unknown values are flagged. HMAC keys derive role-specific opaque identifiers from party codes; missing codes stay unresolved, and names/phones are not used to guess identities.
- The user-supplied March report is integrated: exact Agra APMC → Agra and Farukhabad APMC → Farrukhabad; prices remain INR/quintal, metric-tonne arrivals multiply by 10. The title record is skipped by code and originals remain unchanged. CEDA census IDs are never substituted for native APMC identifiers.
- The official Agmarknet commodity directory identifies Potato as ID 24, arrivals in Tonne and prices per Quintal; its state directory identifies Uttar Pradesh as ID 34. These metadata observations do not establish daily data availability or exact market IDs.
- Docker uses the host UID/GID for restricted input/key access. Inputs remain read-only and key permissions stay 0600; files are not made world-readable to make containers work.

See `validation_rules.md` for reason codes and tolerances, and `market_sources.md` for acquisition evidence.

## Unresolved assumptions and dependencies — not client-approved

- Numeric APMC IDs are absent from the received export; preserve exact native APMC labels as source identifiers rather than invent IDs. Other/FAQ does not establish ledger variety/grade equivalence; client acceptance of the indicative common benchmark remains pending.
- Automated source access was blocked by token/CAPTCHA/API-key requirements; the user has now supplied the manually downloaded March export. That acquisition blocker is resolved. No authentication was bypassed.
- Buyer aliases beyond identical party codes, missing-party resolution and retention/access policies require client agreement. Preserve flags for review rather than infer identities.
- Commercial acceptance of provisional quantities, amount variances and unknown chamber/payment cases requires review of the private quality reports.
- True opening inventory remains unknown because no earlier history is available. The model starts with zero observed opening stock, explicitly labels the unknown true opening balance, and reports unmatched demand rather than inventing stock.
- Future calculation details include partial-month denominator, day inclusion, shrink proration, write-off timing and allocation/cost basis. The approved rates and scope above do not resolve every implementation assumption. The implemented choices are documented below for client/UAT review; they do not assert that each modeling detail was individually approved.

## Release 1.0 authorization

Approval communicated by the user: client Director, 24 December 2026, 18:23 IST (Asia/Kolkata). Remaining Release 1.0 development may proceed on reviewed feature branches. This supersedes the previous First Slice restriction, not the scope exclusions or security controls. Final UAT, client acceptance, and any production access remain pending; private data must not be deployed to a publicly accessible server.

## Supplied market export and benchmark assumption

The user supplied the native March report and requested documentation of its Other benchmark assumption. The explicit run crosswalk uses the same-date market Potato/Other/FAQ series as an indicative common reference for Pukhraj, Chipsona, Bahar and Safed. Preserve Other in the daily fact, flag each such comparison as `ASSUMED_OTHER_BENCHMARK`, prefer an exact source variety if present, and never duplicate arrivals. This is an implementation assumption pending client first-slice review, not a client-approved claim of variety or grade equivalence. Grade max/modal/min references remain indicative price-range proxies, not observed prices for the ledger grade.

Observed gaps are Agra 27 March 2026 and Farrukhabad 4 March 2026; no missing record is generated. The original download timestamp and exact download URL were not supplied, so provenance records them as unknown, with a separate receipt time and identified official reporting form. Full checksum/source label/ordinal lineage is retained.


## Implemented modeling choices requiring review

- FIFO matches exact known canonical variety and grade, preferring the same known chamber, then purchase date and numeric source ordinal. Same-day purchases precede sales because intraday time is absent. Cross-chamber fallback and unknown chambers are explicitly flagged; chamber transfers are not invented from ambiguous remarks.
- Bag counts are physical-equivalent estimates derived from QTY/UNIT at 50 kg per original bag; inconsistent BAGS values are not promoted to trusted inventory. Fractional bag equivalents are permitted. Partial sales withdraw the corresponding fraction of the remaining physical bags.
- Shrink uses purchase-anniversary months (original-day clipping at month ends). Within each anniversary month, linear loss proration uses actual elapsed days divided by that interval’s days. A retained-factor ratio makes results independent of event splitting. The first four months use 1%, subsequent months 1.5%.
- Chamber cost uses calendar-month active days divided by calendar-month days at INR 28 per bag. Both intervals are start-inclusive/end-exclusive. Unsold lots accrue through the final source day (30 November 2026, inclusive); charges stop at the next midnight for the analysis snapshot.
- Purchase-row explicit rotten-bag remarks affect that newly received lot. Sale-row remarks write off eligible FIFO bags immediately before sale. Requested write-offs exceeding eligible stock are capped and separately reported; unquantified sprouting is never converted to fabricated bags.
- Loss/write-off acquisition components stay attributable to remaining stock until sale. Each sale consumes a proportional full acquisition/storage basis once. A completely written-off lot’s remaining acquisition/storage becomes disposal expense. Retained stock keeps unallocated basis; this is an estimated analytical attribution, not certified accounting valuation.
- Gross modeled realized result includes matched sale proceeds minus full attributable acquisition and disposal acquisition. Net further deducts allocated/disposal chamber cost. Loss component values are disclosed, not subtracted twice. Profit per original bag includes original bag basis consumed by sales and disposals; per sold quintal is null when no sold quantity exists.
- Missing/invalid/future payment dates do not establish confirmed unpaid balances. Valid full-payment dates are a ledger-recorded paid proxy as of the selected date, subject to Munim confirmation. Partial receipts cannot be derived.
- The scenario calculator assumes optional write-offs immediately before its sale date. It calls the identical storage/write-off functions as historical analytics; no price forecast is computed.
- Full-season source coverage is requested, but only March 2026 was supplied. The catalog enumerates all 12 months and all missing daily observations for both markets. Eleven monthly exports remain an external data dependency; no observations are fabricated.
