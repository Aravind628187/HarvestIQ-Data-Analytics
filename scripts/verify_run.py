"""Independent source count/checksum checks against a published private run.

No expected client counts, no raw values in output, and no modification of input.
Invoke with: python scripts/verify_run.py private private/output
"""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

import duckdb


def verify(source, output):
    run = output/(output/'CURRENT').read_text().strip()
    all_rows, per_file, checksums = [], {}, {}
    for file in sorted(source.glob('YCS_ledger_*.csv')):
        payload=file.read_bytes()
        checksums[file.name]=hashlib.sha256(payload).hexdigest()
        with file.open(encoding='utf-8-sig',newline='') as f:
            rows=[tuple(r) for r in list(csv.reader(f))[1:]]
        per_file[file.name]=len(rows)
        all_rows.extend(rows)
    distinct=list(dict.fromkeys(all_rows))
    id_counts=Counter(r[0].strip() for r in distinct)
    independent={'rows_read':len(all_rows),'exact_duplicate_copies':len(all_rows)-len(distinct),
                 'conflicting_distinct_rows':sum(n for n in id_counts.values() if n>1)}
    with duckdb.connect(str(run/'harvestiq.duckdb'),read_only=True) as con:
        assert dict(con.execute('SELECT filename,raw_count FROM ingest_manifest').fetchall())==per_file
        assert dict(con.execute('SELECT filename,sha256 FROM ingest_manifest').fetchall())==checksums
        assert con.execute('SELECT count(*) FROM row_audit').fetchone()[0]==len(all_rows)
        for reason, key in [('EXACT_DUPLICATE','exact_duplicate_copies'),
                            ('CONFLICTING_TXN_ID','conflicting_distinct_rows')]:
            count=con.execute('SELECT count(*) FROM row_audit WHERE json_contains(exclusion_codes, ?)',
                              [json.dumps(reason)]).fetchone()[0]
            assert count==independent[key]
        bad=con.execute("""SELECT count(*) FROM (
          SELECT m.file_id,m.raw_count,count(a.source_row_id) AS actual,
                 count(*) FILTER(WHERE a.disposition='excluded') AS excluded,
                 count(*) FILTER(WHERE a.disposition<>'excluded') AS used
          FROM ingest_manifest m LEFT JOIN row_audit a USING(file_id)
          GROUP BY m.file_id,m.raw_count
        ) WHERE actual<>raw_count OR used+excluded<>raw_count""").fetchone()[0]
        assert bad==0
        accepted=con.execute("SELECT count(*) FROM row_audit WHERE disposition<>'excluded'").fetchone()[0]
        assert con.execute('SELECT count(*) FROM fact_transaction').fetchone()[0]==accepted
    return independent


if __name__=='__main__':
    result=verify(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps({'independent_source_verification':'passed',**result},indent=2))
