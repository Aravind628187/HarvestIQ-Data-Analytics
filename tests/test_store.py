from datetime import date
from decimal import Decimal as D
import json
import pandas as pd
import pytest
from harvestiq.pipeline import build
from harvestiq.store import AnalyticsStore,Filters,csv_bytes,resolve_version
from conftest import write_csv

KEY=b'synthetic-test-key-only-32-bytes!!'


def test_trading_aggregation_preserves_filtered_quantity_value_and_weighted_rate(season,tmp_path,raw):
    rows=[{**raw,'TXN_NO':'synthetic-a','TXN_DATE':'2026-03-01','QTY':'2','UNIT':'Qtl','RATE':'800','AMOUNT':'1600'},
          {**raw,'TXN_NO':'synthetic-b','TXN_DATE':'2026-03-02','QTY':'6','UNIT':'Qtl','RATE':'1000','AMOUNT':'6000'},
          {**raw,'TXN_NO':'synthetic-c','TXN_DATE':'2026-03-03','QTY':'10','UNIT':'Qtl','RATE':'1200','AMOUNT':'12000'}]
    write_csv(season/'YCS_ledger_2026_03.csv',rows)
    store=AnalyticsStore(build(season,tmp_path/'out',KEY))
    filters=Filters(start=date(2026,3,1),end=date(2026,3,2),chambers=(1,))
    for grain,count in [('Daily',2),('Weekly',2),('Monthly',1)]:
        frame=store.trading(filters,grain)
        assert len(frame)==count
        assert frame.qty_qtl.sum()==8
        assert frame.ledger_value.sum()==7600
        assert (frame.weighted_rate*frame.qty_qtl).sum()/frame.qty_qtl.sum()==950
    weekly=store.trading(filters,'Weekly')
    assert weekly.txn_date.dt.date.tolist()==[date(2026,2,23),date(2026,3,2)]
    with pytest.raises(ValueError):store.trading(filters,'unsafe')
    overview=store.executive_summary(filters).iloc[0]
    assert overview.purchased_qtl==8 and overview.sold_qtl==0
    assert overview.net_profit==store.profit_summary(filters).net_profit.iloc[0]
    assert overview.allocated_qtl==store.profit_summary(filters).qty_qtl.iloc[0]
    assert overview.unmatched_rows==len(store.unmatched(filters))


def test_outstanding_never_invents_partial_receipts(season,tmp_path,raw):
    rows=[{**raw,'TXN_NO':'synthetic-paid','TYPE':'Sale','PAY_DATE':'2026-03-06'},
          {**raw,'TXN_NO':'synthetic-unknown','TYPE':'Sale','PAY_DATE':''},
          {**raw,'TXN_NO':'synthetic-invalid','TYPE':'Sale','PAY_DATE':'2026-03-01'},
          {**raw,'TXN_NO':'synthetic-future','TYPE':'Sale','PAY_DATE':'2026-04-01'}]
    write_csv(season/'YCS_ledger_2026_03.csv',rows)
    version=build(season,tmp_path/'out',KEY)
    store=AnalyticsStore(version)
    frame=store.buyer_outstanding(date(2026,3,31))
    assert len(frame)==4
    assert (frame.payment_status=='RECORDED_PAID').sum()==1
    assert frame.received.notna().sum()==1
    assert frame.due.notna().sum()==1
    assert frame.provisional_full_balance.sum()==6000
    assert store.payments(Filters(),date(2026,3,31)).query("txn_type=='sale'").valid_delay_days.notna().sum()==2
    assert resolve_version(tmp_path/'out')==version


def test_csv_formula_injection_sanitized():
    payload=csv_bytes(pd.DataFrame({'code':['=HYPERLINK("bad")','Safe'],'amount':[-3,4]})).decode('utf-8-sig')
    assert "'=HYPERLINK" in payload and '-3' in payload


def test_findings_pdf_and_model_reports(season,tmp_path):
    from pypdf import PdfReader
    version=build(season,tmp_path/'out',KEY)
    assert len(PdfReader(version/'reports/findings.pdf').pages)==6
    assert (version/'reports/monthly_stock.csv').is_file()
    exported=pd.read_csv(version/'reports/monthly_stock.csv')
    assert len(exported)==60 and {'opening_bags','out_sold_bags','closing_bags','munim_signoff_status'}<=set(exported.columns)
    store=AnalyticsStore(version)
    statement=store.stock_statement(date(2026,3,1))
    assert len(statement)==5
    assert set(statement.chamber)=={'Unknown','Chamber 1','Chamber 2','Chamber 3','Chamber 4'}
    stock=store.stock(Filters())
    assert max(abs(stock.opening_qtl+stock.in_qtl-stock.out_qtl-stock.written_off_qtl-stock.weight_loss_qtl-stock.closing_qtl))<1e-5


def test_disposal_expense_in_realized_profit(season,tmp_path,raw):
    row={**raw,'TXN_NO':'synthetic-disposal','QTY':'2','UNIT':'Bags','BAGS':'2',
         'AMOUNT':'200','REMARKS':'rotten 3 bags'}
    write_csv(season/'YCS_ledger_2026_03.csv',[row])
    version=build(season,tmp_path/'out',KEY)
    store=AnalyticsStore(version)
    frame=store.query("SELECT * FROM v_profitability_events WHERE event_kind='DISPOSAL'")
    assert len(frame)==1 and frame.net_profit.iloc[0]==-200
    assert store.profit_summary(Filters()).net_profit.iloc[0]==-200
    assert len(store.writeoffs(Filters()))==1
    assert len(store.disposals(Filters()))==1
    # Evidence panels must honor the same date/dimension selection as the chart.
    for filters in (Filters(end=date(2026,2,28)),Filters(chambers=(4,)),
                    Filters(varieties=('Safed',)),Filters(months=('2026-04',))):
        assert store.writeoffs(filters).empty
        assert store.disposals(filters).empty
