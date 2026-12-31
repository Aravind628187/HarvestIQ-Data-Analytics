import hashlib
import json
from datetime import datetime, timezone

import duckdb
import pyarrow.parquet as pq
import pytest

from harvestiq.contracts import FILES
from harvestiq.ingest import ContractError, read_ledgers
from harvestiq.pipeline import TABLES, build
from conftest import write_csv

KEY = b'synthetic-test-key-only-32-bytes!!'


def test_end_to_end_repeatability_and_parquet(season, tmp_path):
    original = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in season.iterdir()}
    a = build(season,tmp_path/'one',KEY)
    b = build(season,tmp_path/'two',KEY)
    assert a.name == b.name
    one = json.loads((a/'run.json').read_text())
    assert one == json.loads((b/'run.json').read_text())
    from harvestiq.analytics import ANALYTIC_TABLES
    assert set(ANALYTIC_TABLES)<=set(one['logical_hashes'])
    for report in ('findings.pdf','monthly_stock.csv','buyer_outstanding.csv',
                   'profitability_allocations.csv','march_september_cohort.csv'):
        assert (a/'reports'/report).read_bytes()==(b/'reports'/report).read_bytes()
    quality=(a/'data_quality.md').read_text()
    assert 'Write-offs are parsed only' not in quality
    assert 'unknown true opening stock' in quality
    assert one['totals'] == dict(rows_read=12,used_unflagged=12,used_flagged=0,rows_used=12,rows_excluded=0)
    for table in TABLES:
        assert (a/f'{table}.parquet').exists()
    assert 'decimal128' in str(pq.read_schema(a/'fact_transaction.parquet').field('qty_qtl').type)
    assert 'date32' in str(pq.read_schema(a/'fact_transaction.parquet').field('txn_date').type)
    with duckdb.connect(str(a/'harvestiq.duckdb'),read_only=True) as con:
        assert con.execute('SELECT count(*) FROM row_audit').fetchone()[0] == 12
        assert con.execute('SELECT count(*) FROM v_market_comparison').fetchone()[0] == 12
        assert con.execute('SELECT count(*) FROM v_market_gaps WHERE missing_price AND missing_arrivals').fetchone()[0] == 62
        assert con.execute("SELECT match_status FROM v_market_comparison WHERE txn_date='2026-03-05'").fetchone()[0] == 'MARKET_DATA_UNAVAILABLE'
        for table in TABLES:
            values = repr(con.execute(f'SELECT * FROM {table}').fetchall())
            assert 'Synthetic Person Only' not in values
            assert '0000000000' not in values
            assert 'Fictional Village' not in values
    assert original == {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in season.iterdir()}
    assert build(season,tmp_path/'one',KEY) == a


def test_failed_run_preserves_current(season,tmp_path):
    output = tmp_path/'out'
    build(season,output,KEY)
    pointer = (output/'CURRENT').read_bytes()
    (season/FILES[0]).write_text('bad header\nprivate text\n')
    with pytest.raises(ContractError, match='header'):
        build(season,output,KEY)
    assert (output/'CURRENT').read_bytes() == pointer
    assert not list(output.glob('.staging-*'))


@pytest.mark.parametrize('change', ['missing','extra','width','encoding','empty'])
def test_structural_failures(season, change):
    file = season/FILES[0]
    if change == 'missing': file.unlink()
    if change == 'extra': (season/'YCS_ledger_2026_12.csv').write_bytes(file.read_bytes())
    if change == 'width': file.write_text(file.read_text()+'short,row\n')
    if change == 'encoding': file.write_bytes(b'\xff\xfe')
    if change == 'empty': file.write_text(file.read_text().splitlines()[0]+'\n')
    with pytest.raises(ContractError): read_ledgers(season)


def test_actual_file_reconciliation_with_exclusions(season,tmp_path,raw):
    r = {**raw,'TXN_DATE':'2025-12-05','PAY_DATE':'2025-12-06'}
    write_csv(season/FILES[0],[r,r,{**r,'AMOUNT':'9999'}])
    directory = build(season,tmp_path/'out',KEY)
    report = json.loads((directory/'reconciliation.json').read_text())
    first = report['files'][0]
    assert (first['rows_read'],first['rows_used'],first['rows_excluded']) == (3,0,3)
    assert first['exclusion_reasons'] == {'CONFLICTING_TXN_ID':2,'EXACT_DUPLICATE':1}
    for row in report['files']:
        assert row['rows_read'] == row['rows_used'] + row['rows_excluded']


def test_invalid_key_and_month(season,tmp_path):
    with pytest.raises(ContractError): build(season,tmp_path/'out',b'short')
    with pytest.raises(ContractError): build(season,tmp_path/'out',KEY,market_month='2027-01')
    with pytest.raises(ContractError): build(season,tmp_path/'out',KEY,market_month='bad')


def test_failure_after_staging_rolls_back(season,tmp_path,monkeypatch):
    import harvestiq.pipeline as pipeline
    output=tmp_path/'out'
    build(season,output,KEY)
    current=(output/'CURRENT').read_bytes()
    def broken_report(*args):
        raise ValueError('Synthetic invariant failure')
    monkeypatch.setattr(pipeline,'make_reports',broken_report)
    with pytest.raises(ValueError,match='invariant'):
        build(season,output,KEY)
    assert (output/'CURRENT').read_bytes()==current
    assert not list(output.glob('.staging-*'))


def test_database_constraints(season,tmp_path):
    out=build(season,tmp_path/'out',KEY)
    with duckdb.connect(str(out/'harvestiq.duckdb')) as con:
        with pytest.raises(duckdb.ConstraintException):
            con.execute('INSERT INTO fact_transaction SELECT * FROM fact_transaction LIMIT 1')
        with pytest.raises(duckdb.ConstraintException):
            con.execute('UPDATE fact_transaction SET qty_qtl=-1')
        with pytest.raises(duckdb.ConstraintException):
            con.execute('UPDATE fact_transaction SET chamber_key=99')
        with pytest.raises(duckdb.ConstraintException):
            con.execute("DELETE FROM dim_calendar WHERE date='2026-03-05'")
