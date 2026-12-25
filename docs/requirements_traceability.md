# Release 1.0 requirements traceability

| Ref | Implementation / evidence | Status |
|---|---|---|
| R1 | ingest.py; exact twelve files, checksums, no source edits | Implemented and tested |
| R2 | row_audit, reconciliation reports, invariant checks | Implemented and tested |
| R3 | Pandera contracts, explicit domain checks, schema/SQL failures stop publication | Implemented and tested |
| R4 | Exact duplicates, conflicting IDs, test/dummy markers with reason codes | Implemented and tested |
| R5 | Bags/Kg/Qtl normalization and fixed original bag weight | Implemented and tested |
| R6 | Seasonal source catalog and typed daily fact | Partial data: March available; eleven exports missing |
| R7 | File provenance, calendar gap grid, missing-month reasons | Implemented; original March download timestamp/URL remain unknown |
| R8 | Native units, comma grouping and tonnes ×10; price comparisons in INR/qtl | Implemented and tested |
| R9 | Nine base tables, model tables and documented SQL | Implemented and tested |
| R10 | storage.py and SQL/AnalyticsStore shared measures | Implemented; UI formats/filters only |
| R11 | HMAC party keys, PII removal, private source/output exclusions | Implemented and tested; targeted security review |
| R12 | Agra purchase modal, matched-pair weights and separate grade reference | Implemented; limited by source coverage/Other assumption |
| R13 | Direct → Agra; supported other market by date; unsupported reasons | Implemented; limited by source coverage |
| R14 | Recorded full-payment delays and unknown/invalid/as-of statuses | Implemented; no partial receipt amounts available |
| R15 | Daily/monthly quantity-weighted trading measures | Implemented and tested |
| R16 | FIFO lots, monthly room/variety/grade stocks and unmatched quantities | Implemented; opening stock and chamber shifts unresolved |
| R17 | Compounded/prorated loss, explicit written-off bags, physical movement/basis trace | Implemented and tested; allocation assumptions disclosed |
| R18 | Full acquisition/storage attribution, realized/retained/disposal separation, cohort | Implemented and tested; estimated analytical result |
| R19 | Weekly arrivals comparison chart | Deferred to Release 2.0 by client instruction |
| R20 | Nine Streamlit pages, Plotly, filters, private downloads, calculator | Implemented; automated/browser/Docker verification recorded in status |
| R21 | Private six-page findings PDF/Markdown generated from actual SQL results | Implemented; client review pending |
| R22 | Quality, source-row reconciliation, source coverage and assumption reports | Implemented and tested |

CR-01 calculator uses the historical storage functions; reference cases are tested. Final acceptance and client-selected UAT remain pending. Farmer rental stock, loans, ML and forecasting remain excluded.
