from datetime import date
from decimal import Decimal as D
import pytest
from harvestiq.storage import add_months,advance_storage,scenario


def test_four_months_fifteen_days_reference():
    result=scenario(date(2026,2,1),date(2026,6,16),800,1200)
    assert result['chamber_cost']==D(126)
    assert result['remaining_kg'].quantize(D('0.0001'))==D('47.6696')


def test_seven_complete_months_reference():
    result=scenario(date(2026,3,1),date(2026,10,1),800,1200)
    assert result['chamber_cost']==196
    assert result['remaining_kg'].quantize(D('0.0001'))==D('45.9007')


def test_event_splits_do_not_daily_compound():
    start,end=date(2026,1,31),date(2026,7,19)
    first=advance_storage(start,start,date(2026,4,16),D(50),D(100))
    second=advance_storage(start,date(2026,4,16),end,first.remaining_qtl,D(100))
    whole=advance_storage(start,start,end,D(50),D(100))
    assert abs(second.remaining_qtl-whole.remaining_qtl)<D('1e-24')
    assert abs(first.chamber_cost+second.chamber_cost-whole.chamber_cost)<D('1e-20')
    assert add_months(date(2024,1,31),1)==date(2024,2,29)
    assert add_months(date(2024,1,31),2)==date(2024,3,31)


def test_worked_storage_example_and_no_double_count():
    r=scenario(date(2026,3,1),date(2026,4,16),800,1000,100,2)
    assert r['remaining_qtl']==D('48.26745')
    assert r['chamber_cost']==4200
    assert r['net_profit']==D('4067.45000')
    assert r['sold_weight_cost']+r['weight_loss_value']+r['written_off_value']==r['purchase_value']
    assert r['net_profit']==r['sale_revenue']-r['purchase_value']-r['chamber_cost']


@pytest.mark.parametrize('field,value',[('purchase_rate',0),('sale_rate','NaN'),('bags',-1),('written_off_bags',2)])
def test_scenario_rejects_invalid_inputs(field,value):
    values=dict(purchase_date=date(2026,3,1),sale_date=date(2026,9,1),purchase_rate=800,sale_rate=1200,bags=1)
    values[field]=value
    with pytest.raises(ValueError):scenario(**values)


def test_zero_duration_and_all_written_off():
    r=scenario(date(2026,3,1),date(2026,3,1),800,1200,1,1)
    assert r['chamber_cost']==0 and r['remaining_qtl']==0 and r['break_even_rate'] is None
