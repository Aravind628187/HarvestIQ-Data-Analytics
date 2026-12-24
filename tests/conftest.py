"""Entirely synthetic fixtures, generated in temporary directories."""
import csv
from pathlib import Path

import pytest

from harvestiq.contracts import COLUMNS, FILES


@pytest.fixture
def raw():
    row = dict.fromkeys(COLUMNS, '')
    row.update(TXN_NO='SYNTH-1', TXN_DATE='2026-03-05', TYPE='Purchase',
               PARTY_CODE='FAKE-1', PARTY_NAME='Synthetic Person Only', MOBILE='0000000000',
               VILLAGE='Fictional Village', VARIETY='Pukhraj', GRADE='Medium',
               QTY='20', UNIT='Bags', RATE='200', AMOUNT='2000', CHAMBER='1',
               PAY_DATE='2026-03-06', MARKET='Gate', BAGS='20')
    return row


def write_csv(path: Path, records):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(records)


@pytest.fixture
def season(tmp_path, raw):
    source = tmp_path/'raw'
    source.mkdir()
    for index, filename in enumerate(FILES):
        period = filename[11:18].replace('_','-')
        write_csv(source/filename, [{**raw, 'TXN_NO': f'SYNTH-{index}',
                                    'TXN_DATE': f'{period}-05', 'PAY_DATE': f'{period}-06'}])
    return source


def wrap(raw, index=1):
    return {'raw': raw, 'source_row_id': f'checksum:{index}', 'file_id': 'checksum',
            'row_no': index, 'period': '2026-03'}
