CREATE VIEW v_allocation_detail AS
SELECT a.*, l.purchase_date,l.purchase_source_row_id,l.chamber_key,l.variety,l.grade,
 p.material_codes AS purchase_material_codes,s.material_codes AS sale_material_codes,
 a.net_profit/NULLIF(a.qty_sold_qtl,0) AS profit_per_qtl,
 a.net_profit/NULLIF(a.original_bags,0) AS profit_per_original_bag
FROM fact_lot_allocation a JOIN fact_lot l USING(lot_id)
 JOIN fact_transaction p ON p.txn_key=l.lot_id JOIN fact_transaction s ON s.txn_key=a.sale_txn_key;

CREATE VIEW v_march_september_cohort AS
SELECT * FROM v_allocation_detail
WHERE extract(month FROM purchase_date)=3 AND extract(month FROM sale_date)=9;

CREATE VIEW v_transaction_monthly AS
SELECT date_trunc('month',txn_date)::DATE AS month,txn_type,chamber_key,variety,grade,
 sum(qty_qtl) AS qty_qtl,sum(amount_inr) AS ledger_value,
 sum(qty_qtl*rate_qtl)/NULLIF(sum(qty_qtl),0) AS weighted_rate,count(*) AS rows
FROM fact_transaction GROUP BY ALL;

CREATE VIEW v_monthly_stock AS
WITH groups AS (SELECT DISTINCT chamber_key,variety,grade FROM fact_lot),
 months AS (SELECT DISTINCT month_start AS month FROM dim_calendar),
 closing AS (
 SELECT s.month,l.chamber_key,l.variety,l.grade,sum(s.qty_qtl) AS closing_qtl,sum(s.bags) AS closing_bags,
 sum(s.acquisition_basis) AS acquisition_basis,sum(s.chamber_cost) AS carried_chamber_cost
 FROM fact_lot_snapshot s JOIN fact_lot l USING(lot_id) GROUP BY ALL
), flows AS (
 SELECT date_trunc('month',m.event_date)::DATE AS month,l.chamber_key,l.variety,l.grade,
 sum(CASE WHEN m.kind='PURCHASE' THEN m.bags_delta ELSE 0 END) AS in_bags,
 -sum(CASE WHEN m.kind='SALE' THEN m.bags_delta ELSE 0 END) AS out_bags,
 -sum(CASE WHEN m.kind='WRITEOFF' THEN m.bags_delta ELSE 0 END) AS written_off_bags,
 sum(CASE WHEN m.kind='PURCHASE' THEN m.qty_delta ELSE 0 END) AS in_qtl,
 -sum(CASE WHEN m.kind='SALE' THEN m.qty_delta ELSE 0 END) AS out_qtl,
 -sum(CASE WHEN m.kind='WRITEOFF' THEN m.qty_delta ELSE 0 END) AS written_off_qtl,
 -sum(CASE WHEN m.kind='STORAGE' THEN m.qty_delta ELSE 0 END) AS weight_loss_qtl,
 sum(m.chamber_cost) AS chamber_cost
 FROM fact_stock_movement m JOIN fact_lot l USING(lot_id) GROUP BY ALL
)
SELECT months.month,(months.month+INTERVAL 1 MONTH-INTERVAL 1 DAY)::DATE AS as_of_date,g.*,
 coalesce(p.closing_bags,0) AS opening_bags,coalesce(f.in_bags,0) AS in_bags,
 coalesce(f.out_bags,0) AS out_bags,coalesce(f.written_off_bags,0) AS written_off_bags,
 coalesce(c.closing_bags,0) AS closing_bags,
 coalesce(p.closing_qtl,0) AS opening_qtl,coalesce(f.in_qtl,0) AS in_qtl,
 coalesce(f.out_qtl,0) AS out_qtl,coalesce(f.written_off_qtl,0) AS written_off_qtl,
 coalesce(f.weight_loss_qtl,0) AS weight_loss_qtl,coalesce(c.closing_qtl,0) AS closing_qtl,
 coalesce(f.chamber_cost,0) AS chamber_cost,coalesce(c.acquisition_basis,0) AS acquisition_basis,
 coalesce(c.carried_chamber_cost,0) AS carried_chamber_cost
FROM months CROSS JOIN groups g
LEFT JOIN closing c ON c.month=months.month AND c.chamber_key=g.chamber_key AND c.variety=g.variety AND c.grade=g.grade
LEFT JOIN closing p ON p.month=(months.month-INTERVAL 1 MONTH)::DATE AND p.chamber_key=g.chamber_key AND p.variety=g.variety AND p.grade=g.grade
LEFT JOIN flows f ON f.month=months.month AND f.chamber_key=g.chamber_key AND f.variety=g.variety AND f.grade=g.grade;

CREATE VIEW v_payment_analysis AS
SELECT *,CASE WHEN pay_date IS NULL THEN 'UNKNOWN_PAYMENT_STATUS'
 WHEN pay_date<txn_date THEN 'INVALID_PAYMENT_CHRONOLOGY'
 ELSE 'PAYMENT_DATE_RECORDED' END AS payment_status,
 CASE WHEN pay_date>=txn_date THEN date_diff('day',txn_date,pay_date) END AS valid_delay_days
FROM fact_transaction;

-- Paired averages use only identical matched rows, not all actuals vs partial benchmark coverage.
CREATE VIEW v_market_monthly AS
SELECT date_trunc('month',txn_date)::DATE AS month,txn_type,benchmark_market,variety,grade,
 count(*) AS total_rows,count(*) FILTER(WHERE match_status='MATCHED') AS matched_rows,
 sum(qty_qtl) FILTER(WHERE match_status='MATCHED') AS matched_qtl,
 sum(rate_qtl*qty_qtl) FILTER(WHERE match_status='MATCHED')/
 NULLIF(sum(qty_qtl) FILTER(WHERE match_status='MATCHED'),0) AS matched_actual_rate,
 sum(price_modal*qty_qtl) FILTER(WHERE match_status='MATCHED')/
 NULLIF(sum(qty_qtl) FILTER(WHERE match_status='MATCHED'),0) AS matched_modal_rate,
 sum(rate_qtl*qty_qtl) FILTER(WHERE grade_match_status='MATCHED')/
 NULLIF(sum(qty_qtl) FILTER(WHERE grade_match_status='MATCHED'),0) AS grade_actual_rate,
 sum(grade_reference*qty_qtl) FILTER(WHERE grade_match_status='MATCHED')/
 NULLIF(sum(qty_qtl) FILTER(WHERE grade_match_status='MATCHED'),0) AS grade_reference_rate
FROM v_market_comparison GROUP BY ALL;


-- Realization events include complete write-off disposals once, not only matched sales.
CREATE VIEW v_profitability_events AS
SELECT allocation_id AS event_id,'SALE' AS event_kind,sale_date,chamber_key,variety,grade,
 qty_sold_qtl,original_bags,sale_revenue,sold_weight_cost,weight_loss_cost,writeoff_cost,
 acquisition_cost,chamber_cost,gross_profit,net_profit
FROM v_allocation_detail
UNION ALL
SELECT d.disposal_id,'DISPOSAL',d.event_date,l.chamber_key,l.variety,l.grade,
 0::DECIMAL(24,10),d.original_bags,0::DECIMAL(28,10),0::DECIMAL(28,10),d.loss_cost,d.writeoff_cost,
 d.acquisition_cost,d.chamber_cost,-d.acquisition_cost,-d.acquisition_cost-d.chamber_cost
FROM fact_disposal d JOIN fact_lot l USING(lot_id);
