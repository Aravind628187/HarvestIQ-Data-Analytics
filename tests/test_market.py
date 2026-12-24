import csv
import hashlib
import json

import duckdb
import pytest

from harvestiq.ingest import ContractError
from harvestiq.market import FIELDS, import_market
from harvestiq.pipeline import build
from conftest import write_csv

KEY = b'synthetic-test-key-only-32-bytes!!'


def market_files(tmp_path, rows=None, **changes):
    # Deliberately synthetic: these are not real market observations.
    if rows is None:
        rows = [dict(date='2026-03-05',market='Agra synthetic',variety='Pukhraj synthetic',
                     price_min='100',price_modal='180',price_max='250',arrivals='7'),
                dict(date='2026-03-05',market='Farrukhabad synthetic',variety='Pukhraj synthetic',
                     price_min='90',price_modal='170',price_max='240',arrivals='5')]
    path = tmp_path/'synthetic_market.csv'
    with path.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    metadata = dict(commodity='Potato',source='Agmarknet',source_url='https://agmarknet.gov.in/synthetic-test-only',
                    downloaded_at='2026-12-24T10:00:00+05:30',
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),price_unit='INR/quintal',
                    arrivals_unit='tonne',arrivals_grain='market-variety-day',
                    columns={f:f for f in FIELDS},
                    markets={'Agra synthetic':dict(canonical='Agra',source_market_id='SYNTH-A'),
                             'Farrukhabad synthetic':dict(canonical='Farrukhabad',source_market_id='SYNTH-F')},
                    varieties={'Pukhraj synthetic':'Pukhraj'})
    metadata.update(changes)
    config = tmp_path/'market.json'
    config.write_text(json.dumps(metadata))
    return path, config


def test_market_import_units_provenance(tmp_path):
    path,config = market_files(tmp_path)
    records,metadata = import_market(path,config,'2026-03')
    assert records[0]['arrivals_qtl'] == 70
    assert records[0]['price_modal'] == 180
    assert records[0]['source_row_no'] == 1
    assert metadata['status'] == 'IMPORTED'


@pytest.mark.parametrize('changes', [dict(sha256='wrong'),dict(price_unit='INR/kg'),
    dict(arrivals_unit='unknown'),dict(arrivals_grain='market-day'),
    dict(downloaded_at='2026-12-24'),dict(source='unknown'),dict(commodity='Onion'),dict(source_url='https://example.org/fake')])
def test_reject_metadata(tmp_path,changes):
    path,config = market_files(tmp_path,**changes)
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


@pytest.mark.parametrize('change', [dict(price_min='190'),dict(price_max='160'),dict(price_modal='0'),
                                  dict(price_modal='NaN'),dict(arrivals='-1'),dict(date='2026-03-42'),
                                  dict(variety='unknown source series')])
def test_reject_market_values(tmp_path,change):
    row = dict(date='2026-03-05',market='Agra synthetic',variety='Pukhraj synthetic',
               price_min='100',price_modal='180',price_max='250',arrivals='7')
    path,config = market_files(tmp_path,[{**row,**change}])
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_duplicate_market_series_rejected(tmp_path):
    path,config = market_files(tmp_path)
    with path.open() as f: rows=list(csv.DictReader(f))
    path,config=market_files(tmp_path,rows+[rows[0]])
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_missing_market_values_remain_null(tmp_path):
    path,config = market_files(tmp_path)
    with path.open() as f: rows=list(csv.DictReader(f))
    rows[0].update(price_modal='',arrivals='')
    path,config=market_files(tmp_path,rows)
    records,_=import_market(path,config,'2026-03')
    assert records[0]['price_modal'] is None and records[0]['arrivals_qtl'] is None


def test_exact_market_join_and_direct_sale(season,tmp_path,raw):
    path,config = market_files(tmp_path)
    purchase = {**raw,'TXN_NO':'BUY-SYNTH'}
    sale = {**raw,'TXN_NO':'SALE-SYNTH','TYPE':'Sale','MARKET':'Direct','GRADE':'Gulla'}
    unknown = {**sale,'TXN_NO':'VAR-SYNTH','VARIETY':'Safed'}
    missing_date = {**sale,'TXN_NO':'DATE-SYNTH','TXN_DATE':'2026-03-06'}
    unsupported = {**sale,'TXN_NO':'MARKET-SYNTH','MARKET':'Azadpur'}
    write_csv(season/'YCS_ledger_2026_03.csv',[purchase,sale,unknown,missing_date,unsupported])
    out = build(season,tmp_path/'out',KEY,path,config)
    with duckdb.connect(str(out/'harvestiq.duckdb'),read_only=True) as con:
        rows=con.execute("SELECT txn_type,benchmark_market,match_status,grade_reference,modal_difference FROM v_market_comparison WHERE txn_date='2026-03-05' ORDER BY txn_type,match_status").fetchall()
        assert rows[0][:3] == ('purchase','Agra','MATCHED')
        assert float(rows[0][4]) == 20
        direct=next(r for r in rows if r[0]=='sale' and r[2]=='MATCHED')
        assert direct[1] == 'Agra' and float(direct[3]) == 250
        statuses=dict(con.execute('SELECT match_status,count(*) FROM v_market_comparison GROUP BY 1').fetchall())
        assert statuses['MATCHED']==2
        assert statuses['UNMATCHED_VARIETY']==1
        assert statuses['MISSING_MARKET_DATE']==1
        assert statuses['UNSUPPORTED_MARKET']==1
        assert con.execute('SELECT count(*) FROM v_market_gaps WHERE NOT missing_price').fetchone()[0]==2
        assert con.execute('SELECT count(*) FROM fact_transaction').fetchone()[0]==con.execute('SELECT count(*) FROM v_market_comparison').fetchone()[0]


def test_partial_import_failure_leaves_previous_version(season,tmp_path):
    output=tmp_path/'out'
    build(season,output,KEY)
    current=(output/'CURRENT').read_bytes()
    path,config=market_files(tmp_path,sha256='mismatch')
    with pytest.raises(ContractError): build(season,output,KEY,path,config)
    assert (output/'CURRENT').read_bytes()==current


def test_native_market_date_format(tmp_path):
    row=dict(date='05/03/2026',market='Agra synthetic',variety='Pukhraj synthetic',
             price_min='100',price_modal='180',price_max='250',arrivals='7')
    path,config=market_files(tmp_path,[row],date_format='%d/%m/%Y')
    records,_=import_market(path,config,'2026-03')
    assert str(records[0]['trade_date'])=='2026-03-05'


def titled_market(tmp_path, *, numeric='1,250.50', **changes):
    """Synthetic replica of the export shape; no actual market observations."""
    rows=[dict(date='2026-03-05',market='Agra APMC',variety='Other',
               price_min='900.00',price_modal=numeric,price_max='1,500.00',arrivals='1,234.50'),
          dict(date='2026-03-05',market='Farukhabad APMC',variety='Other',
               price_min='900.00',price_modal=numeric,price_max='1,500.00',arrivals='1,234.50')]
    path,config=market_files(tmp_path,rows)
    payload=path.read_bytes()
    path.write_bytes(b',,,Synthetic daily report,,,,\n'+payload)
    metadata=json.loads(config.read_text())
    metadata.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),skip_rows=1,
        report_title='Synthetic daily report',thousands_separator=',',
        markets={'Agra APMC':dict(canonical='Agra',source_market_id='Agra APMC'),
                 'Farukhabad APMC':dict(canonical='Farrukhabad',source_market_id='Farukhabad APMC')},
        varieties={'Other':'Other'})
    metadata.update(changes)
    config.write_text(json.dumps(metadata))
    return path,config


def test_report_title_thousands_and_tonnes(tmp_path):
    path,config=titled_market(tmp_path)
    rows,provenance=import_market(path,config,'2026-03')
    assert rows[0]['price_modal']==1250.50
    assert rows[0]['arrivals_qtl']==12345
    assert {r['market_key'] for r in rows}=={'Agra','Farrukhabad'}
    assert all(r['source_variety']=='Other' and r['variety']=='Other' for r in rows)
    assert [r['source_row_no'] for r in rows]==[1,2]
    assert provenance['source_record_count']==2
    assert '2026-03-27' in provenance['missing_dates']['Agra']


@pytest.mark.parametrize('number',['1,00','1,2,345','12,34.50','1,234,56'])
def test_malformed_thousands_are_rejected(tmp_path,number):
    path,config=titled_market(tmp_path,numeric=number)
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_report_title_is_checked(tmp_path):
    path,config=titled_market(tmp_path,report_title='Different title')
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_manual_receipt_does_not_invent_download_time(tmp_path):
    path,config=titled_market(tmp_path,acquisition_method='manual_export_user_verified',
        downloaded_at=None,received_at='2026-12-24T12:00:00+05:30',download_timestamp_status='not_provided')
    _,provenance=import_market(path,config,'2026-03')
    assert provenance['downloaded_at'] is None
    assert provenance['received_at']=='2026-12-24T12:00:00+05:30'


def test_other_series_requires_opt_in_and_does_not_duplicate_arrivals(season,tmp_path,raw):
    path,config=titled_market(tmp_path)
    initial=build(season,tmp_path/'exact',KEY,path,config)
    with duckdb.connect(str(initial/'harvestiq.duckdb'),read_only=True) as con:
        assert con.execute("SELECT match_status FROM v_market_comparison WHERE txn_date='2026-03-05'").fetchone()[0]=='UNMATCHED_VARIETY'
    metadata=json.loads(config.read_text())
    metadata.update(benchmark_varieties={'Pukhraj':'Other','Safed':'Other'},
                    benchmark_assumption='Synthetic test: indicative Other benchmark, not variety equivalence.')
    config.write_text(json.dumps(metadata))
    write_csv(season/'YCS_ledger_2026_03.csv',[
        {**raw,'TXN_NO':'SYNTH-P','VARIETY':'Pukhraj'},
        {**raw,'TXN_NO':'SYNTH-S','VARIETY':'Safed','TYPE':'Sale','MARKET':'Direct'},
        {**raw,'TXN_NO':'SYNTH-MISS','TXN_DATE':'2026-03-27'},
        {**raw,'TXN_NO':'SYNTH-UNKNOWN','VARIETY':'unverified'}])
    out=build(season,tmp_path/'opt-in',KEY,path,config)
    with duckdb.connect(str(out/'harvestiq.duckdb'),read_only=True) as con:
        assert con.execute('SELECT count(*) FROM fact_market_daily').fetchone()[0]==2
        assert float(con.execute('SELECT sum(arrivals_qtl) FROM fact_market_daily').fetchone()[0])==24690
        matched=con.execute("SELECT reference_variety,benchmark_mapping_method,benchmark_assumption FROM v_market_comparison WHERE match_status='MATCHED'").fetchall()
        assert len(matched)==2
        assert all(r==('Other','ASSUMED_OTHER_BENCHMARK',metadata['benchmark_assumption']) for r in matched)
        assert con.execute("SELECT count(*) FROM v_market_comparison WHERE match_status='MISSING_MARKET_DATE'").fetchone()[0]==1
        assert con.execute("SELECT count(*) FROM v_market_comparison WHERE match_status='UNMATCHED_VARIETY'").fetchone()[0]==1


def test_benchmark_mapping_requires_assumption(tmp_path):
    path,config=titled_market(tmp_path,benchmark_varieties={'Pukhraj':'Other'})
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_native_row_units_cannot_contradict_sidecar(tmp_path):
    path,config=market_files(tmp_path)
    with path.open() as handle: rows=list(csv.DictReader(handle))
    for row in rows: row['unit']='INR/kg'
    with path.open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(FIELDS)+['unit'])
        writer.writeheader();writer.writerows(rows)
    metadata=json.loads(config.read_text());metadata['columns']['price_unit']='unit'
    metadata.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source_price_unit='INR/quintal')
    config.write_text(json.dumps(metadata))
    with pytest.raises(ContractError): import_market(path,config,'2026-03')


def test_specific_variety_precedes_generic_reference(season,tmp_path):
    path,config=market_files(tmp_path)
    with path.open() as handle: rows=list(csv.DictReader(handle))
    rows.append({**rows[0],'variety':'Other','price_modal':'150'})
    path,config=market_files(tmp_path,rows)
    metadata=json.loads(config.read_text());metadata['varieties']['Other']='Other'
    metadata.update(benchmark_varieties={'Pukhraj':'Other'},benchmark_assumption='Synthetic generic fallback.')
    config.write_text(json.dumps(metadata))
    out=build(season,tmp_path/'out',KEY,path,config)
    with duckdb.connect(str(out/'harvestiq.duckdb'),read_only=True) as con:
        row=con.execute("SELECT reference_variety,benchmark_mapping_method,price_modal FROM v_market_comparison WHERE txn_date='2026-03-05'").fetchone()
        assert row[:2]==('Pukhraj','EXACT_VARIETY')
        assert float(row[2])==180
