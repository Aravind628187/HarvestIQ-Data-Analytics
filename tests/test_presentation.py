from decimal import Decimal
import pandas as pd
import pytest

from harvestiq.presentation import display_frame,indian_number,rupees


@pytest.mark.parametrize('value,expected',[
    (123456789,'₹12,34,56,789'),(-1234567.5,'−₹12,34,568'),
    (0,'₹0'),(None,'—'),(float('nan'),'—'),(Decimal('Infinity'),'—'),
])
def test_indian_currency(value,expected):
    assert rupees(value)==expected


def test_table_display_preserves_raw_report_values():
    source=pd.DataFrame({'sale_revenue':[Decimal('1234567.891')],
                         'qty_qtl':[Decimal('1234.567')],'variety':['Pukhraj']})
    before=source.copy(deep=True)
    formatted=display_frame(source)
    assert formatted.iloc[0,0]=='₹12,34,567.89'
    assert formatted.iloc[0,1]=='1,234.57'
    pd.testing.assert_frame_equal(source,before)
    assert indian_number(Decimal('123456.005'))=='1,23,456.01'


def test_calculator_display_includes_currency_and_units():
    raw=pd.DataFrame({'measure':['purchase_value','remaining_qtl','remaining_kg','holding_days','break_even_rate'],
                      'value':[Decimal('100000'),Decimal('0.5'),Decimal('50'),15,None]})
    display=display_frame(raw)
    assert display['Value'].tolist()==['₹1,00,000.00','0.5000 qtl','50.0000 kg','15 days','Not defined']
