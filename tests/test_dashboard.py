from pathlib import Path
from datetime import date
import pytest
from streamlit.testing.v1 import AppTest
from harvestiq.pipeline import build

APP=Path(__file__).parents[1]/'dashboard/app.py'
KEY=b'synthetic-test-key-only-32-bytes!!'
PAGES=['Executive Overview','Data Quality and Reconciliation','Purchase and Sales Analytics',
       'Market Price Comparison','Inventory and Chamber Stock','Storage Loss and Cost Analysis',
       'Profitability Analysis','Farmer and Buyer Payment Analysis','Profit and Loss Calculator']


def test_dashboard_all_pages_and_filters(season,tmp_path,monkeypatch):
    output=tmp_path/'out';build(season,output,KEY)
    monkeypatch.setenv('HARVESTIQ_OUTPUT',str(output))
    at=AppTest.from_file(str(APP),default_timeout=15).run()
    for page in PAGES:
        at.radio(key='page').set_value(page).run()
        assert not at.exception
        assert not at.error, f'{page}: sanitized internal-error state'
    at.radio(key='page').set_value('Executive Overview').run()
    assert at.radio(key='trading_frequency').value=='Monthly'
    for grain in ('Daily','Weekly','Monthly'):
        at.radio(key='trading_frequency').set_value(grain).run()
        assert not at.exception and not at.error
    at.multiselect[2].set_value(['Safed']).run()
    assert not at.exception and not at.error


def test_dashboard_empty_state_and_invalid_calculator(tmp_path,monkeypatch):
    monkeypatch.setenv('HARVESTIQ_OUTPUT',str(tmp_path/'missing'))
    at=AppTest.from_file(str(APP),default_timeout=15).run()
    assert at.info and not at.exception
    at.radio(key='page').set_value('Profit and Loss Calculator').run()
    at.date_input(key='calc_sale').set_value(date(2026,1,1)).run()
    assert at.error and not at.exception
