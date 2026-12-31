"""Publication-time model integration and accounting/inventory checks."""
from datetime import date
from .inventory import allocate

ANALYTIC_TABLES = ('fact_lot','fact_lot_allocation','fact_stock_movement','fact_lot_snapshot',
                  'fact_unmatched_sale','fact_writeoff_event','fact_disposal')
ANALYTIC_VIEWS = ('v_allocation_detail','v_march_september_cohort','v_transaction_monthly',
                  'v_monthly_stock','v_payment_analysis','v_market_monthly','v_profitability_events')


def validate_model(con) -> None:
    checks = {
        'monthly bag/weight balance': """SELECT count(*) FROM v_monthly_stock WHERE
          abs(opening_bags+in_bags-out_bags-written_off_bags-closing_bags)>0.00001 OR
          abs(opening_qtl+in_qtl-out_qtl-written_off_qtl-weight_loss_qtl-closing_qtl)>0.00001""",
        'future allocation': "SELECT count(*) FROM v_allocation_detail WHERE purchase_date>sale_date",
        'double counted cost': """SELECT count(*) FROM fact_lot_allocation WHERE
          abs(acquisition_cost-sold_weight_cost-weight_loss_cost-writeoff_cost)>0.00001 OR
          abs(allocated_buy_qtl-qty_sold_qtl-allocated_weight_loss_qtl-allocated_writeoff_qtl)>0.00001 OR
          abs(gross_profit-sale_revenue+acquisition_cost)>0.00001 OR
          abs(net_profit-gross_profit+chamber_cost)>0.00001""",
        'sale quantity/value allocation': """WITH a AS (SELECT sale_txn_key,sum(qty_sold_qtl) qty,sum(sale_revenue) revenue
          FROM fact_lot_allocation GROUP BY 1)
          SELECT count(*) FROM fact_transaction t LEFT JOIN a ON a.sale_txn_key=t.txn_key
          LEFT JOIN fact_unmatched_sale u ON u.sale_txn_key=t.txn_key
          WHERE t.txn_type='sale' AND (abs(t.qty_qtl-coalesce(a.qty,0)-coalesce(u.qty_qtl,0))>0.00001
          OR abs(t.amount_inr-coalesce(a.revenue,0)-coalesce(u.unallocated_revenue,0))>0.00001)""",
        'lot acquisition conservation': """WITH a AS (SELECT lot_id,sum(acquisition_cost) v FROM fact_lot_allocation GROUP BY 1),
          d AS (SELECT lot_id,sum(acquisition_cost) v FROM fact_disposal GROUP BY 1),
          s AS (SELECT * FROM fact_lot_snapshot QUALIFY row_number() OVER(PARTITION BY lot_id ORDER BY month DESC)=1)
          SELECT count(*) FROM fact_lot l LEFT JOIN a USING(lot_id) LEFT JOIN d USING(lot_id) LEFT JOIN s USING(lot_id)
          WHERE abs(l.purchase_value-coalesce(a.v,0)-coalesce(d.v,0)-coalesce(s.acquisition_basis,0))>0.00001""",
        'chamber cost conservation': """WITH m AS (SELECT lot_id,sum(chamber_cost) v FROM fact_stock_movement GROUP BY 1),
          a AS (SELECT lot_id,sum(chamber_cost) v FROM fact_lot_allocation GROUP BY 1),
          d AS (SELECT lot_id,sum(chamber_cost) v FROM fact_disposal GROUP BY 1),
          s AS (SELECT * FROM fact_lot_snapshot QUALIFY row_number() OVER(PARTITION BY lot_id ORDER BY month DESC)=1)
          SELECT count(*) FROM fact_lot l LEFT JOIN m USING(lot_id) LEFT JOIN a USING(lot_id)
          LEFT JOIN d USING(lot_id) LEFT JOIN s USING(lot_id)
          WHERE abs(coalesce(m.v,0)-coalesce(a.v,0)-coalesce(d.v,0)-coalesce(s.chamber_cost,0))>0.00001"""
    }
    for name, sql in checks.items():
        if con.execute(sql).fetchone()[0]:
            raise ValueError('Analytics invariant failed: '+name)
