"""Read-only, parameterized measure API shared by dashboard and reports."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import io

import duckdb
import pandas as pd


@dataclass(frozen=True)
class Filters:
    start: date = date(2025,12,1)
    end: date = date(2026,11,30)
    months: tuple[str,...] = ()
    chambers: tuple[int,...] = ()
    varieties: tuple[str,...] = ()
    grades: tuple[str,...] = ()


def where(filters: Filters, date_column: str) -> tuple[str,list]:
    clauses=[f'{date_column} BETWEEN ? AND ?']
    parameters:list=[filters.start,filters.end]
    for column,values in (("strftime("+date_column+",'%Y-%m')",filters.months),
                          ('chamber_key',filters.chambers),('variety',filters.varieties),('grade',filters.grades)):
        if values:
            clauses.append(column+' IN ('+','.join('?' for _ in values)+')')
            parameters.extend(values)
    return ' AND '.join(clauses),parameters


def resolve_version(root: Path) -> Path:
    base=root.resolve()
    current=(base/'CURRENT').read_text().strip()
    version=(base/current).resolve()
    if not version.is_relative_to(base/'versions') or not (version/'harvestiq.duckdb').is_file():
        raise ValueError('Published dataset pointer is invalid')
    return version


def csv_bytes(frame: pd.DataFrame) -> bytes:
    """Neutralize spreadsheet formulas while preserving numeric cells."""
    safe=frame.copy()
    for column in safe.columns:
        safe[column]=safe[column].map(lambda value: "'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')) else value)
    return safe.to_csv(index=False).encode('utf-8-sig')


class AnalyticsStore:
    def __init__(self,version: Path):
        self.version=version
        self.database=version/'harvestiq.duckdb'

    def query(self,sql: str,parameters: list | None = None) -> pd.DataFrame:
        with duckdb.connect(str(self.database),read_only=True) as con:
            return con.execute(sql,parameters or []).fetchdf()

    def transactions(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('SELECT * FROM fact_transaction WHERE '+condition+' ORDER BY txn_date,source_row_id',params)

    def trading(self,filters: Filters,frequency: str='Daily') -> pd.DataFrame:
        # Restrict the SQL fragment to this internal allowlist. Filter original
        # dates before grouping; boundary weeks/months never add unselected rows.
        grains={'Daily':'day','Weekly':'week','Monthly':'month'}
        if frequency not in grains:
            raise ValueError('Unsupported trading frequency')
        condition,params=where(filters,'txn_date')
        return self.query("SELECT date_trunc('"+grains[frequency]+"',txn_date)::DATE AS txn_date,"+'''txn_type,sum(qty_qtl) qty_qtl,sum(amount_inr) ledger_value,
          sum(qty_qtl*rate_qtl)/nullif(sum(qty_qtl),0) weighted_rate FROM fact_transaction
          WHERE '''+condition+' GROUP BY ALL ORDER BY 1,2',params)

    def trading_summary(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('''SELECT txn_type,count(*) rows,sum(qty_qtl) qty_qtl,sum(amount_inr) ledger_value,
          sum(qty_qtl*rate_qtl)/nullif(sum(qty_qtl),0) weighted_rate
          FROM fact_transaction WHERE '''+condition+' GROUP BY txn_type ORDER BY 1',params)

    def executive_summary(self,filters: Filters) -> pd.DataFrame:
        """Existing overview measures in one read-only connection/round trip."""
        transactions,trade_params=where(filters,'txn_date')
        events,event_params=where(filters,'sale_date')
        return self.query('''WITH trading AS (
          SELECT coalesce(sum(qty_qtl) FILTER(WHERE txn_type='purchase'),0) purchased_qtl,
                 coalesce(sum(qty_qtl) FILTER(WHERE txn_type='sale'),0) sold_qtl
          FROM fact_transaction WHERE '''+transactions+'''), profit AS (
          SELECT coalesce(sum(net_profit),0) net_profit,
                 coalesce(sum(qty_sold_qtl),0) allocated_qtl
          FROM v_profitability_events WHERE '''+events+'''), unmatched AS (
          SELECT count(*) unmatched_rows,coalesce(sum(u.qty_qtl),0) unmatched_qtl
          FROM fact_unmatched_sale u JOIN fact_transaction t ON u.sale_txn_key=t.txn_key
          WHERE '''+events+''') SELECT * FROM trading CROSS JOIN profit CROSS JOIN unmatched''',
          trade_params+event_params+event_params)

    def allocations(self,filters: Filters,cohort: bool=False) -> pd.DataFrame:
        condition,params=where(filters,'sale_date')
        view='v_march_september_cohort' if cohort else 'v_allocation_detail'
        return self.query('SELECT * FROM '+view+' WHERE '+condition+' ORDER BY sale_date,allocation_id',params)

    def profitability(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'sale_date')
        return self.query('''SELECT date_trunc('month',sale_date)::DATE AS month,chamber_key,variety,grade,
          sum(qty_sold_qtl) qty_qtl,sum(original_bags) original_bags,sum(sale_revenue) sale_revenue,
          sum(acquisition_cost) acquisition_cost,sum(sold_weight_cost) sold_weight_cost,
          sum(weight_loss_cost) weight_loss_cost,sum(writeoff_cost) writeoff_cost,
          sum(chamber_cost) chamber_cost,sum(gross_profit) gross_profit,sum(net_profit) net_profit,
          sum(net_profit)/nullif(sum(qty_sold_qtl),0) profit_per_qtl,
          sum(net_profit)/nullif(sum(original_bags),0) profit_per_original_bag
          FROM v_profitability_events WHERE '''+condition+' GROUP BY ALL ORDER BY 1,2,3,4',params)

    def profit_summary(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'sale_date')
        return self.query('''SELECT count(*) FILTER(WHERE event_kind='SALE') allocations,coalesce(sum(qty_sold_qtl),0) qty_qtl,
          coalesce(sum(sale_revenue),0) sale_revenue,coalesce(sum(acquisition_cost),0) acquisition_cost,
          coalesce(sum(weight_loss_cost),0) weight_loss_cost,coalesce(sum(writeoff_cost),0) writeoff_cost,
          coalesce(sum(chamber_cost),0) chamber_cost,coalesce(sum(net_profit),0) net_profit,
          sum(net_profit)/nullif(sum(qty_sold_qtl),0) profit_per_qtl,
          sum(net_profit)/nullif(sum(original_bags),0) profit_per_original_bag
          FROM v_profitability_events WHERE '''+condition,params)

    def stock(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'as_of_date')
        return self.query('SELECT * FROM v_monthly_stock WHERE '+condition+' ORDER BY month,chamber_key,variety,grade',params)

    def stock_statement(self,month: date) -> pd.DataFrame:
        return self.query('''SELECT ?::DATE AS month,c.label AS chamber,
          coalesce(sum(s.opening_bags),0) opening_bags,coalesce(sum(s.in_bags),0) in_bags,
          coalesce(sum(s.out_bags),0) out_sold_bags,coalesce(sum(s.written_off_bags),0) written_off_bags,
          coalesce(sum(s.closing_bags),0) closing_bags,coalesce(sum(s.closing_qtl),0) closing_qtl,
          coalesce(sum(s.weight_loss_qtl),0) weight_loss_qtl
          FROM dim_chamber c LEFT JOIN v_monthly_stock s ON s.chamber_key=c.chamber_key AND s.month=?
          GROUP BY c.chamber_key,c.label ORDER BY c.chamber_key''',[month,month.replace(day=1)])

    def movements(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'event_date')
        return self.query('''SELECT m.*,l.chamber_key,l.variety,l.grade FROM fact_stock_movement m
          JOIN fact_lot l USING(lot_id) WHERE '''+condition+' ORDER BY event_date,movement_id',params)

    def unmatched(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'sale_date')
        return self.query('''SELECT u.*,t.chamber_key,t.variety,t.grade FROM fact_unmatched_sale u
          JOIN fact_transaction t ON u.sale_txn_key=t.txn_key WHERE '''+condition+' ORDER BY sale_date,sale_txn_key',params)

    def unmatched_summary(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'sale_date')
        return self.query('''SELECT count(*) rows,coalesce(sum(u.qty_qtl),0) qty_qtl
          FROM fact_unmatched_sale u JOIN fact_transaction t ON u.sale_txn_key=t.txn_key
          WHERE '''+condition,params)

    def writeoffs(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'event_date')
        return self.query('''SELECT w.*,t.chamber_key,t.variety,t.grade FROM fact_writeoff_event w
          JOIN fact_transaction t USING(source_row_id) WHERE '''+condition+
          ' ORDER BY event_date,source_row_id',params)

    def disposals(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'event_date')
        return self.query('''SELECT d.*,l.chamber_key,l.variety,l.grade FROM fact_disposal d
          JOIN fact_lot l USING(lot_id) WHERE '''+condition+
          ' ORDER BY event_date,disposal_id',params)

    def market(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('SELECT * FROM v_market_comparison WHERE '+condition+' ORDER BY txn_date,txn_key',params)

    def market_daily(self,filters: Filters) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('''SELECT txn_date,txn_type,benchmark_market,
          sum(qty_qtl*rate_qtl)/nullif(sum(qty_qtl),0) actual_rate,
          sum(qty_qtl*price_modal)/nullif(sum(qty_qtl),0) modal_rate,
          sum(qty_qtl*grade_reference)/nullif(sum(qty_qtl) FILTER(WHERE grade_reference IS NOT NULL),0) grade_reference,
          sum(qty_qtl*rate_qtl) FILTER(WHERE grade_reference IS NOT NULL)/nullif(sum(qty_qtl) FILTER(WHERE grade_reference IS NOT NULL),0) grade_actual_rate,
          count(*) matched_rows FROM v_market_comparison WHERE match_status='MATCHED' AND '''+
          condition+' GROUP BY ALL ORDER BY 1,2,3',params)

    def market_gaps(self,filters: Filters) -> pd.DataFrame:
        clauses=['date BETWEEN ? AND ?'];params=[filters.start,filters.end]
        if filters.months:
            clauses.append("strftime(date,'%Y-%m') IN ("+','.join('?' for _ in filters.months)+')')
            params.extend(filters.months)
        return self.query('SELECT * FROM v_market_gaps WHERE '+' AND '.join(clauses)+' ORDER BY date,market_key',params)

    def payments(self,filters: Filters,as_of: date) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('''SELECT *,CASE WHEN pay_date>=txn_date AND pay_date<=? THEN 'RECORDED_PAID'
          WHEN pay_date<txn_date THEN 'INVALID_PAYMENT_CHRONOLOGY'
          WHEN pay_date>? THEN 'FUTURE_PAYMENT_RECORDED' ELSE 'UNKNOWN_PAYMENT_STATUS' END as_of_status
          FROM v_payment_analysis WHERE txn_date<=? AND '''+condition+' ORDER BY txn_date,txn_key',[as_of,as_of,as_of]+params)

    def buyer_outstanding(self,as_of: date,filters: Filters=Filters()) -> pd.DataFrame:
        condition,params=where(filters,'txn_date')
        return self.query('''WITH b AS (SELECT *,?::DATE as_of_date FROM fact_transaction
          WHERE txn_type='sale' AND txn_date<=? AND '''+condition+''')
          SELECT row_number() OVER(ORDER BY txn_date,txn_key) sr,
          coalesce('B-'||left(buyer_key,12),'Unresolved') buyer_code,txn_key sale_reference,
          txn_date sale_date,amount_inr amount,
          CASE WHEN pay_date BETWEEN txn_date AND as_of_date THEN amount_inr END received,
          CASE WHEN pay_date BETWEEN txn_date AND as_of_date THEN 0::DECIMAL(20,6) END due,
          CASE WHEN pay_date BETWEEN txn_date AND as_of_date THEN 0 ELSE amount_inr END provisional_full_balance,
          CASE WHEN pay_date BETWEEN txn_date AND as_of_date THEN 'RECORDED_PAID'
               ELSE 'UNKNOWN_PAYMENT_STATUS' END payment_status,as_of_date
          FROM b ORDER BY sr''',[as_of,as_of]+params)
