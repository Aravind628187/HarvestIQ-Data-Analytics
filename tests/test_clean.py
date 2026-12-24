import json
from datetime import date

import pytest

from harvestiq.clean import clean_rows
from harvestiq.contracts import parse_date
from conftest import wrap

KEY = b'synthetic-test-key-only-32-bytes!!'


def run(raw):
    audit, facts = clean_rows([wrap(raw)], KEY)
    return audit[0], facts


@pytest.mark.parametrize('text', ['2026-03-05','05-03-2026','05/03/26','5-Mar-26'])
def test_explicit_dates(text):
    assert parse_date(text) == date(2026,3,5)


@pytest.mark.parametrize('text', ['2026-02-30','2026-01-42','','03/05/2026'])
def test_invalid_dates(text):
    assert parse_date(text) is None


@pytest.mark.parametrize('kind,expected', [('PUR','purchase'),('Kharid','purchase'),('Purchase','purchase'),
                                         ('Sale','sale'),('Bikri','sale'),('Nikasi-Sale','sale')])
def test_transaction_types(raw, kind, expected):
    _, facts = run({**raw, 'TYPE': kind})
    assert facts[0]['txn_type'] == expected


@pytest.mark.parametrize('unit,qty', [('Bags','20'),('Kg','1000'),('Qtl','10')])
def test_units(raw, unit, qty):
    _, facts = run({**raw, 'QTY':qty, 'UNIT':unit})
    assert facts[0]['qty_qtl'] == 10
    assert facts[0]['bags_equiv'] == 20


@pytest.mark.parametrize('rate,expected', [('99','9900'),('100','100'),('8.17','817')])
def test_rate_threshold(raw, rate, expected):
    audit, facts = run({**raw, 'RATE':rate})
    assert facts[0]['rate_qtl'] == float(expected)
    assert ('RATE_KG_TO_QTL' in json.loads(audit['reason_codes'])) == (float(rate)<100)


@pytest.mark.parametrize('field,value,reason', [
    ('TXN_NO','','MISSING_TXN_ID'), ('TXN_DATE','2026-02-30','INVALID_TXN_DATE'),
    ('TXN_DATE','2026-04-01','OUT_OF_MONTH'),('TYPE','other','UNKNOWN_TXN_TYPE'),
    ('TYPE','test','TEST_ROW'),('REMARKS','dummy record','TEST_ROW'),
    ('UNIT','crate','UNKNOWN_UNIT'),('QTY','-1','INVALID_QUANTITY'),
    ('QTY','NaN','INVALID_QUANTITY'),('QTY','0','INVALID_QUANTITY'),
    ('RATE','inf','INVALID_RATE'),('AMOUNT','nonsense','INVALID_AMOUNT')])
def test_quarantine(raw, field, value, reason):
    audit, facts = run({**raw, field:value})
    assert facts == []
    assert audit['disposition'] == 'excluded'
    assert reason in json.loads(audit['exclusion_codes'])


@pytest.mark.parametrize('field,value,reason', [
    ('BAGS','19','BAGS_MISMATCH'),('BAGS','0','INVALID_BAGS'),
    ('AMOUNT','2021','AMOUNT_VARIANCE_GT_1PCT'),('CHAMBER','','UNKNOWN_CHAMBER'),
    ('PAY_DATE','','MISSING_PAYMENT_DATE'),('PAY_DATE','2026-01-42','INVALID_PAYMENT_DATE'),
    ('PAY_DATE','2026-03-01','PAYMENT_BEFORE_TXN'),('VARIETY','3797?','VARIETY_3797_UNCERTAIN'),
    ('VARIETY','nonsense','UNKNOWN_VARIETY'),('GRADE','Seed size','UNKNOWN_GRADE'),
    ('PARTY_CODE','','MISSING_PARTY_CODE'),('MARKET','Azadpur','UNSUPPORTED_MARKET'),
    ('REMARKS','loan adjusted','LOAN_ADJUSTED'),('REMARKS','chamber 2 shifted','CHAMBER_SHIFT'),
    ('REMARKS','sprouting','UNQUANTIFIED_SPROUTING'),('REMARKS','private free text','UNPARSED_REMARKS')])
def test_material_flags(raw, field, value, reason):
    audit, facts = run({**raw, field:value})
    assert len(facts) == 1
    assert audit['disposition'] == 'used_flagged'
    assert reason in json.loads(audit['material_codes'])


def test_amount_preserved_tolerance_and_quantity_precedence(raw):
    audit, facts = run({**raw,'AMOUNT':'2020','BAGS':'99'})
    assert 'AMOUNT_VARIANCE_GT_1PCT' not in json.loads(audit['material_codes'])
    assert facts[0]['amount_inr'] == 2020
    assert facts[0]['expected_amount_inr'] == 2000
    assert facts[0]['qty_qtl'] == 10


@pytest.mark.parametrize('value', ['IV','Chamber IV','4'])
def test_chamber_four(raw, value):
    assert run({**raw,'CHAMBER':value})[1][0]['chamber_key'] == 4


@pytest.mark.parametrize('value,canonical', [('Agra Mandi','Agra'),('AGRA','Agra'),
                                           ('Farrukhabad','Farrukhabad'),('Direct','Direct')])
def test_market_aliases(raw, value, canonical):
    assert run({**raw,'MARKET':value})[1][0]['market_key'] == canonical


def test_3797_token_and_family(raw):
    fact = run({**raw, 'VARIETY':'3797?'})[1][0]
    assert (fact['variety'],fact['variety_token']) == ('Chipsona','3797')


def test_writeoff_is_bags_only(raw):
    fact = run({**raw, 'REMARKS':'rotten 3 bags'})[1][0]
    assert fact['written_off_bags'] == 3
    assert fact['qty_qtl'] == 10


def test_payment_unknown_not_invented(raw):
    fact = run({**raw, 'PAY_DATE':'2026-03-01'})[1][0]
    assert fact['payment_delay_days'] is None
    assert run(raw)[1][0]['payment_delay_days'] == 1
    assert run({**raw,'PAY_DATE':''})[1][0]['pay_date'] is None


def test_duplicate_first_then_conflicting_groups(raw):
    rows = [wrap(raw,1),wrap(raw,2),wrap({**raw,'AMOUNT':'9999'},3)]
    audit, facts = clean_rows(rows, KEY)
    assert not facts
    assert [json.loads(r['exclusion_codes']) for r in audit] == [
        ['CONFLICTING_TXN_ID'],['EXACT_DUPLICATE'],['CONFLICTING_TXN_ID']]


def test_duplicates_keep_first_and_privacy(raw):
    audit, facts = clean_rows([wrap(raw,1),wrap(raw,2)],KEY)
    assert audit[0]['disposition'] == 'used_unflagged'
    assert audit[1]['disposition'] == 'excluded'
    serialized = json.dumps([audit,facts],default=str)
    for field in ['PARTY_NAME','MOBILE','VILLAGE','PARTY_CODE','TXN_NO']:
        assert raw[field] not in serialized
    assert clean_rows([wrap(raw)],KEY)[1] == facts
    assert clean_rows([wrap(raw)],b'another-synthetic-key-32-bytes!!!')[1] != facts


@pytest.mark.parametrize('value,expected', [('Big','Gulla'),('Bada','Gulla'),('Large','Gulla'),
    ('Gola','Medium'),('Mid','Medium'),('Kirri','Kirri'),('Small','Kirri'),('Chhatta','Kirri')])
def test_grade_normalization(raw,value,expected):
    assert run({**raw,'GRADE':value})[1][0]['grade']==expected


@pytest.mark.parametrize('value,expected', [('Kufri Pukhraj','Pukhraj'),('PUKHRAJ','Pukhraj'),
    ('Kufri Bahar','Bahar'),('Bahar','Bahar'),('Safed','Safed'),('CHIPSONA-1','Chipsona'),
    ('Kufri Chipsona','Chipsona'),('3797','Chipsona')])
def test_variety_normalization(raw,value,expected):
    assert run({**raw,'VARIETY':value})[1][0]['variety']==expected
