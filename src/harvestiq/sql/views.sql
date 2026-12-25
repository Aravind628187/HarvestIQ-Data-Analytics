-- All purchases benchmark against Agra. Direct sales also benchmark against Agra.
-- Other sales retain their actual market. Exact dates only.
-- An explicitly configured Other crosswalk is indicative and labeled in every match.
-- Prefer an exact variety series when present. Never copy daily arrival rows.
CREATE VIEW v_market_comparison AS
WITH target AS (
 SELECT *, CASE WHEN txn_type='purchase' OR market_key='Direct' THEN 'Agra'
                ELSE market_key END AS benchmark_market FROM fact_transaction
), joined AS (
 SELECT t.*, m.price_modal, m.price_min, m.price_max,
  m.variety AS reference_variety, m.source_variety AS reference_source_variety,
  m.source_grade AS reference_source_grade,
  m.source_id AS reference_source_id, m.source_row_no AS reference_source_row_no,
  m.source_market_id AS reference_source_market_id,
  CASE WHEN m.source_id IS NULL THEN 'UNMATCHED'
       WHEN m.variety=t.variety THEN 'EXACT_VARIETY'
       ELSE 'ASSUMED_OTHER_BENCHMARK' END AS benchmark_mapping_method,
  CASE WHEN m.source_id IS NOT NULL AND m.variety<>t.variety THEN b.assumption END AS benchmark_assumption,
  CASE WHEN t.grade='Gulla' THEN m.price_max WHEN t.grade='Medium' THEN m.price_modal
       WHEN t.grade='Kirri' THEN m.price_min END AS grade_reference,
  CASE WHEN benchmark_market NOT IN ('Agra','Farrukhabad') THEN 'UNSUPPORTED_MARKET'
       WHEN strftime(txn_date,'%Y-%m') NOT IN (SELECT month FROM run_scope) THEN 'OUTSIDE_MARKET_MONTH'
       WHEN NOT EXISTS (SELECT 1 FROM fact_market_daily) THEN 'MARKET_DATA_UNAVAILABLE'
       WHEN strftime(txn_date,'%Y-%m') IN (SELECT month FROM run_scope WHERE NOT imported) THEN 'MONTH_NOT_IMPORTED'
       WHEN NOT EXISTS (SELECT 1 FROM fact_market_daily d WHERE d.market_key=t.benchmark_market
                        AND d.trade_date=t.txn_date) THEN 'MISSING_MARKET_DATE'
       WHEN m.source_id IS NULL THEN 'UNMATCHED_VARIETY'
       WHEN m.price_modal IS NULL THEN 'MISSING_MODAL_PRICE'
       ELSE 'MATCHED' END AS match_status
 FROM target t
 LEFT JOIN market_benchmark_mapping b ON b.ledger_variety=t.variety
 LEFT JOIN LATERAL (
   SELECT d.* FROM fact_market_daily d
   WHERE d.market_key=t.benchmark_market AND d.trade_date=t.txn_date
     AND (d.variety=t.variety OR d.variety=b.source_variety)
   ORDER BY (d.variety=t.variety) DESC LIMIT 1
 ) m ON TRUE
)
SELECT *, CASE WHEN match_status='MATCHED' THEN rate_qtl-price_modal END AS modal_difference,
 CASE WHEN match_status='MATCHED' THEN (rate_qtl-price_modal)*100/price_modal END AS modal_difference_pct,
 CASE WHEN grade='Unknown' THEN 'UNKNOWN_GRADE' WHEN grade_reference IS NULL THEN 'NO_GRADE_REFERENCE'
      ELSE 'MATCHED' END AS grade_match_status
 ,CASE WHEN grade_reference IS NOT NULL THEN rate_qtl-grade_reference END AS grade_difference,
 CASE WHEN grade_reference IS NOT NULL THEN (rate_qtl-grade_reference)*100/grade_reference END AS grade_difference_pct
FROM joined;

-- Calendar completeness; no-data does not assert a holiday or zero arrivals.
CREATE VIEW v_market_gaps AS
SELECT c.date, m.market_key,
 count(f.trade_date) AS series_rows,
 count(f.price_modal) AS price_series_rows, count(f.arrivals_qtl) AS arrival_series_rows,
 CASE WHEN count(f.price_modal)=0 THEN true ELSE false END AS missing_price,
 CASE WHEN count(f.arrivals_qtl)=0 THEN true ELSE false END AS missing_arrivals
FROM dim_calendar c CROSS JOIN dim_market m
LEFT JOIN fact_market_daily f ON f.market_key=m.market_key AND f.trade_date=c.date
WHERE strftime(c.date,'%Y-%m') IN (SELECT month FROM run_scope) AND m.market_key IN ('Agra','Farrukhabad')
GROUP BY c.date,m.market_key;
