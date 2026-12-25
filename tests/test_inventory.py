from datetime import date
from decimal import Decimal as D
import pytest
from harvestiq.inventory import allocate
from harvestiq.storage import scenario


def txn(key,day,kind='purchase',qty='10',amount='8000',chamber=1,grade='Medium',writeoff=0):
    return dict(txn_key=key,source_row_id='synthetic:'+key,txn_date=date.fromisoformat(day),
                txn_type=kind,qty_qtl=D(qty),amount_inr=D(amount),chamber_key=chamber,
                variety='Pukhraj',grade=grade,written_off_bags=writeoff)


def test_fifo_splits_and_never_allocates_future_stock():
    result=allocate([txn('p2','2026-03-03'),txn('s0','2026-03-01','sale'),
                     txn('p1','2026-03-02'),txn('s1','2026-03-04','sale','15','20000')],date(2026,3,31))
    assert result['fact_unmatched_sale'][0]['sale_txn_key']=='s0'
    allocations=result['fact_lot_allocation']
    assert [r['lot_id'] for r in allocations]==['p1','p2']
    assert sum(r['qty_sold_qtl'] for r in allocations)==15
    assert sum(r['sale_revenue'] for r in allocations)==20000
    assert all(r['holding_days']>=0 for r in allocations)


def test_same_chamber_preference_and_unknown_grade():
    result=allocate([txn('p1','2026-03-01',chamber=1),txn('p2','2026-03-02',chamber=2),
                     txn('s1','2026-03-03','sale','1',chamber=2),
                     txn('s2','2026-03-04','sale','1',grade='Unknown')],date(2026,3,31))
    assert result['fact_lot_allocation'][0]['lot_id']=='p2'
    assert result['fact_unmatched_sale'][0]['reason']=='UNKNOWN_VARIETY_OR_GRADE'


def test_historical_function_matches_scenario_with_writeoff():
    r=scenario(date(2026,3,1),date(2026,4,16),800,1000,100,2)
    result=allocate([txn('p','2026-03-01',qty='50',amount='40000'),
                     txn('s','2026-04-16','sale',str(r['remaining_qtl']),str(r['sale_revenue']),writeoff=2)],date(2026,4,30))
    a=result['fact_lot_allocation'][0]
    assert abs(a['net_profit']-r['net_profit'])<D('0.000001')
    assert a['acquisition_cost']==40000
    assert len(result['fact_writeoff_event'])==1
    assert result['fact_writeoff_event'][0]['applied_bags']==2


def test_writeoff_capped_and_disposal_cost_conserved():
    result=allocate([txn('p','2026-03-01',qty='1',amount='800',writeoff=3)],date(2026,3,31))
    w=result['fact_writeoff_event'][0]
    assert w['requested_bags']==3 and w['applied_bags']==2 and w['unmatched_bags']==1
    assert result['fact_disposal'][0]['acquisition_cost']==800
    assert result['fact_lot_snapshot'][0]['qty_qtl']==0


def test_determinism_and_month_boundary():
    source=[txn('p','2026-03-31'),txn('s','2026-04-01','sale','1','1000')]
    result=allocate(source,date(2026,4,30))
    assert result==allocate(list(reversed(source)),date(2026,4,30))
    march=next(r for r in result['fact_lot_snapshot'] if r['month']==date(2026,3,1))
    assert march['qty_qtl']<10 and march['bags']==20
    assert all(r['qty_qtl']>=0 and r['bags']>=0 for r in result['fact_lot_snapshot'])


def test_partial_withdrawal_reduces_future_chamber_cost():
    result=allocate([txn('p','2026-03-01',qty='50',amount='40000'),
        txn('s1','2026-04-01','sale','24.75','24750'),
        txn('s2','2026-05-01','sale','24.5025','24502.5')],date(2026,5,31))
    rows=result['fact_lot_allocation']
    assert rows[0]['chamber_cost']==1400
    assert rows[1]['chamber_cost']==2800
    assert sum(r['acquisition_cost'] for r in rows)==40000
    assert sum(r['original_bags'] for r in rows)==100


def test_same_day_tie_uses_numeric_source_ordinal():
    a=txn('p10','2026-03-01');a['source_row_id']='checksum:10'
    b=txn('p2','2026-03-01');b['source_row_id']='checksum:2'
    s=txn('s','2026-03-01','sale','1','1000')
    result=allocate([a,b,s],date(2026,3,31))
    assert result['fact_lot_allocation'][0]['lot_id']=='p2'
