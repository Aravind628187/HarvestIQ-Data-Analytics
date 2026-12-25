import json
from datetime import date
import duckdb
import pytest
from harvestiq.market import import_market_catalog
from harvestiq.ingest import ContractError
from harvestiq.pipeline import build
from test_market import market_files,KEY


def test_partial_catalog_enumerates_missing_months_and_days(tmp_path,season):
    source,config=market_files(tmp_path)
    catalog=tmp_path/'catalog.json'
    catalog.write_text(json.dumps({'months':[{'month':'2026-03','csv':source.name,'config':config.name}]}))
    records,provenance=import_market_catalog(catalog)
    assert len(records)==2 and len(provenance['missing_months'])==11
    assert provenance['status']=='IMPORTED_PARTIAL_SEASON'
    assert '2025-12-01' in provenance['missing_dates']['Agra']
    output=build(season,tmp_path/'out',KEY,market_catalog=catalog)
    with duckdb.connect(str(output/'harvestiq.duckdb'),read_only=True) as con:
        assert con.execute('SELECT count(*) FROM v_market_gaps').fetchone()[0]==730
        assert con.execute("SELECT match_status FROM v_market_comparison WHERE txn_date='2026-01-05'").fetchone()[0]=='MONTH_NOT_IMPORTED'
        assert con.execute("SELECT count(*) FROM fact_market_daily").fetchone()[0]==2


def test_duplicate_month_catalog_fails(tmp_path):
    source,config=market_files(tmp_path)
    entry=dict(month='2026-03',csv=source.name,config=config.name)
    catalog=tmp_path/'catalog.json';catalog.write_text(json.dumps({'months':[entry,entry]}))
    with pytest.raises(ContractError):import_market_catalog(catalog)
