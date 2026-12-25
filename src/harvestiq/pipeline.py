"""Build privately in staging, verify constraints, publish an immutable version."""
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import os

import duckdb

from . import RULES_VERSION
from .clean import clean_rows
from .ingest import ContractError, read_ledgers
from .market import benchmark_mappings, import_market, import_market_catalog, month_days
from .analytics import ANALYTIC_TABLES, ANALYTIC_VIEWS, validate_model
from .inventory import allocate
from .reports import make_reports

TABLES = ('ingest_manifest', 'row_audit', 'dim_farmer', 'dim_buyer', 'dim_chamber',
          'dim_market', 'dim_calendar', 'fact_transaction', 'fact_market_daily')
SQL = Path(__file__).parent / 'sql'


def insert(connection, table, records):
    if records:
        columns = list(records[0])
        # Table/column identifiers come exclusively from internal records.
        placeholders = ','.join('?' for _ in columns)
        connection.executemany(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders})",
                               [[r[c] for c in columns] for r in records])


def logical_hash(connection, table):
    # Stable logical records independent of Parquet compression or database layout.
    columns = [r[0] for r in connection.execute(f'DESCRIBE {table}').fetchall()]
    stable = [c for c in columns if c != 'ingested_at']
    data = connection.execute(f"SELECT {','.join(stable)} FROM {table} ORDER BY ALL").fetchall()
    return hashlib.sha256(json.dumps(data, default=str, separators=(',', ':')).encode()).hexdigest()


def build(source: Path, output: Path, key: bytes, market_csv: Path | None = None,
          market_config: Path | None = None, market_month: str = '2026-03',
          ingested_at: datetime | None = None, market_catalog: Path | None = None) -> Path:
    if len(key) < 32:
        raise ContractError('Pseudonymization key must contain at least 32 bytes')
    try:
        days = month_days(market_month)
    except (ValueError, TypeError):
        raise ContractError('Invalid market month; use YYYY-MM') from None
    if days[0] < date(2025,12,1) or days[-1] > date(2026,11,30):
        raise ContractError('Market month must be within the ledger season')
    rows, manifests = read_ledgers(source)
    audit, facts = clean_rows(rows, key)
    if market_catalog and (market_csv or market_config):
        raise ContractError('Choose catalog or single market source, not both')
    market, provenance = (import_market_catalog(market_catalog) if market_catalog
                          else import_market(market_csv, market_config, market_month))
    model = allocate(facts, date(2026,11,30))
    package = Path(__file__).parent
    code_files = sorted(package.glob('*.py')) + sorted((package/'sql').glob('*.sql'))
    code_hash = hashlib.sha256(b''.join(p.name.encode()+p.read_bytes() for p in code_files)).hexdigest()
    identity = {'code_sha256': code_hash, 'rules': RULES_VERSION, 'files': [m['sha256'] for m in manifests],
                'market': provenance, 'month': market_month,
                'key_fingerprint': hashlib.sha256(key).hexdigest()}
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    stamp = ingested_at or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        raise ContractError('Ingestion timestamp must include timezone')
    for manifest in manifests:
        manifest.update(rules_version=RULES_VERSION, run_id=run_id, ingested_at=stamp, status='validated')
    output.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.staging-', dir=output))
    try:
        database = staging/'harvestiq.duckdb'
        with duckdb.connect(str(database)) as con:
            con.execute('BEGIN')
            con.execute((SQL/'schema.sql').read_text())
            insert(con, 'ingest_manifest', manifests)
            insert(con, 'row_audit', audit)
            insert(con, 'dim_farmer', [{'farmer_key': k} for k in sorted({r['farmer_key'] for r in facts if r['farmer_key']})])
            insert(con, 'dim_buyer', [{'buyer_key': k} for k in sorted({r['buyer_key'] for r in facts if r['buyer_key']})])
            insert(con, 'dim_chamber', [{'chamber_key': k, 'label': f'Chamber {k}' if k else 'Unknown'} for k in range(5)])
            insert(con, 'dim_market', [{'market_key': m, 'canonical_name': m} for m in
                                      ('Agra','Farrukhabad','Azadpur','Gate','Direct','Unknown')])
            start = date(2025,12,1)
            calendar = [start+timedelta(days=i) for i in range((date(2026,11,30)-start).days+1)]
            insert(con, 'dim_calendar', [{'date': d, 'month_start': d.replace(day=1),
                                        'iso_week': d.isocalendar().week, 'year': d.year} for d in calendar])
            insert(con, 'fact_transaction', facts)
            insert(con, 'fact_market_daily', market)
            insert(con, 'market_benchmark_mapping', benchmark_mappings(provenance))
            con.execute('CREATE TABLE run_scope(month VARCHAR PRIMARY KEY, imported BOOLEAN NOT NULL)')
            requested=provenance.get('requested_months',[market_month])
            imported=provenance.get('imported_months',[market_month] if market else [])
            con.executemany('INSERT INTO run_scope VALUES (?,?)',[(m,m in imported) for m in requested])
            con.execute((SQL/'views.sql').read_text())
            if con.execute('SELECT count(*) FROM v_market_comparison').fetchone()[0] != len(facts):
                raise ContractError('Market join fan-out detected')
            bad = con.execute("""SELECT count(*) FROM row_audit a
                LEFT JOIN fact_transaction t USING(source_row_id)
                WHERE (a.disposition='excluded' AND t.source_row_id IS NOT NULL)
                   OR (a.disposition<>'excluded' AND t.source_row_id IS NULL)""").fetchone()[0]
            if bad or len(audit) != len(rows):
                raise ContractError('Audit/fact reconciliation failed')
            con.execute((SQL/'analytics_schema.sql').read_text())
            for table in ANALYTIC_TABLES:
                insert(con, table, model[table])
            con.execute((SQL/'analytics_views.sql').read_text())
            validate_model(con)
            report = make_reports(staging, manifests, audit, provenance)
            market_quality = {
                'source_records': provenance.get('source_record_count', 0),
                'imported_records': len(market), 'skipped_records': provenance.get('skipped_records', 0),
                'coverage': [dict(zip(('market','days','price_days','arrival_days'), row)) for row in con.execute(
                    'SELECT market_key,count(*),count(price_modal),count(arrivals_qtl) FROM fact_market_daily GROUP BY 1 ORDER BY 1').fetchall()],
                'missing_dates': provenance.get('missing_dates', {}),
                'match_status_counts': dict(con.execute('SELECT match_status,count(*) FROM v_market_comparison GROUP BY 1 ORDER BY 1').fetchall()),
                'mapping_method_counts': dict(con.execute('SELECT benchmark_mapping_method,count(*) FROM v_market_comparison GROUP BY 1 ORDER BY 1').fetchall()),
                'march_comparisons': [dict(zip(('type','market','status','rows'), row)) for row in con.execute(
                    "SELECT txn_type,benchmark_market,match_status,count(*) FROM v_market_comparison WHERE strftime(txn_date,'%Y-%m')=? GROUP BY 1,2,3 ORDER BY 1,2,3", [market_month]).fetchall()]
            }
            (staging/'market_quality.json').write_text(json.dumps(market_quality, indent=2)+'\n')
            hashes = {table: logical_hash(con, table) for table in TABLES + ('market_benchmark_mapping',) + ANALYTIC_TABLES}
            for table in TABLES + ('market_benchmark_mapping','v_market_comparison','v_market_gaps') + ANALYTIC_TABLES + ANALYTIC_VIEWS:
                # Export to fixed filenames in staging; source paths never enter SQL.
                destination = str(staging/f'{table}.parquet').replace("'", "''")
                con.execute(f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{destination}' (FORMAT PARQUET)")
            con.execute('COMMIT')
            con.execute('CHECKPOINT')
        from .release_reports import generate_reports
        generate_reports(staging,run_id)
        (staging/'market_provenance.json').write_text(json.dumps(provenance, indent=2)+'\n')
        (staging/'run.json').write_text(json.dumps({'run_id': run_id, 'rules_version': RULES_VERSION,
            'code_sha256': code_hash, 'market_status': provenance['status'], 'logical_hashes': hashes,
            'totals': report['totals']}, indent=2)+'\n')
        destination = output/'versions'/run_id
        destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            old = json.loads((destination/'run.json').read_text())
            if old['logical_hashes'] != hashes:
                raise ContractError('Existing run differs: bump rule-set version before publishing')
            shutil.rmtree(staging)
        else:
            staging.rename(destination)
        fd, pointer = tempfile.mkstemp(prefix='.current-', dir=output)
        with os.fdopen(fd, 'w') as handle:
            handle.write(f'versions/{run_id}\n')
        os.replace(pointer, output/'CURRENT')
        return destination
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
