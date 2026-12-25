"""Fail-closed import interface for unedited public market CSV exports.

A sidecar maps native column names and declares units/provenance. No price
series is inferred, forward-filled, averaged across varieties or fabricated.
"""
import calendar
import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from .contracts import VARIETIES, parse_date
from .ingest import ContractError

def market_number(value: str, thousands: bool = False):
    """Parse commas only as correctly grouped thousands, never decimal commas."""
    if not value:
        return None
    if ',' in value:
        if not thousands or not re.fullmatch(r'[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?', value):
            raise ValueError('Invalid thousands grouping')
        value = value.replace(',', '')
    return Decimal(value)


def benchmark_mappings(metadata):
    """Opt-in crosswalk; preserve Other in the source fact, never copy arrivals."""
    mapping = metadata.get('benchmark_varieties', {})
    assumption = metadata.get('benchmark_assumption', '')
    if not isinstance(mapping, dict) or not isinstance(assumption, str) or (mapping and not assumption.strip()):
        raise ValueError('Explicit benchmark mapping needs a documented assumption')
    if any(k not in set(VARIETIES.values()) or v != 'Other' for k,v in mapping.items()):
        raise ValueError('Unsupported benchmark mapping')
    return [{'ledger_variety': k, 'source_variety': v, 'assumption': assumption}
            for k,v in sorted(mapping.items())]


FIELDS = ("date", "market", "variety", "price_min", "price_modal", "price_max", "arrivals")


def import_market(path: Path | None, config: Path | None, month: str):
    if path is None and config is None:
        return [], {"status": "BLOCKED_NO_VERIFIED_DOWNLOAD", "month": month}
    if path is None or config is None:
        raise ContractError("Market import needs both CSV and provenance sidecar")
    try:
        metadata = json.loads(config.read_text())
        payload = path.read_bytes()
        checksum = hashlib.sha256(payload).hexdigest()
        source = metadata["source"]
        if metadata["commodity"] != "Potato" or source not in ("Agmarknet", "CEDA", "data.gov.in"):
            raise ValueError
        host = urlparse(metadata["source_url"]).hostname or ""
        if not any(host == d or host.endswith("." + d) for d in
                   ("agmarknet.gov.in", "agmarknet.nic.in", "ceda.ashoka.edu.in", "data.gov.in")):
            raise ValueError
        if metadata["sha256"] != checksum:
            raise ValueError
        if metadata.get('acquisition_method') == 'manual_export_user_verified' and metadata.get('downloaded_at') is None:
            # Receipt time is not misrepresented as an unknown download time.
            received = datetime.fromisoformat(metadata['received_at'])
            if received.tzinfo is None or metadata.get('download_timestamp_status') != 'not_provided':
                raise ValueError
        else:
            downloaded = datetime.fromisoformat(metadata["downloaded_at"])
            if downloaded.tzinfo is None:
                raise ValueError
        benchmark_mappings(metadata)
        if metadata["price_unit"] != "INR/quintal":
            raise ValueError
        arrival_factor = {"quintal": Decimal(1), "tonne": Decimal(10)}[metadata["arrivals_unit"]]
        if metadata["arrivals_grain"] != "market-variety-day":
            raise ValueError
        mappings = metadata["columns"]
        stream = io.StringIO(payload.decode("utf-8-sig"), newline='')
        skip_rows = metadata.get('skip_rows', 0)
        if type(skip_rows) is not int or skip_rows not in (0, 1):
            raise ValueError
        if skip_rows:
            title = next(csv.reader(stream, strict=True), [])
            expected_title = metadata.get('report_title')
            if expected_title and [v.strip() for v in title if v.strip()] != [expected_title]:
                raise ValueError
        reader = csv.DictReader(stream, strict=True)
        if len(reader.fieldnames or []) != len(set(reader.fieldnames or [])):
            raise ValueError
        if any(mappings[f] not in (reader.fieldnames or []) for f in FIELDS):
            raise ValueError
        records, seen = [], set()
        source_count = 0
        for ordinal, raw in enumerate(reader, 1):
            source_count += 1
            if None in raw or any(v is None for v in raw.values()):
                raise ValueError
            get = lambda f: raw[mappings[f]].strip()
            if any(raw[column].strip() != expected for column, expected in metadata.get('row_filters', {}).items()):
                continue
            date_format = metadata.get("date_format")
            if date_format is not None:
                if date_format not in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d/%m/%Y", "%d-%b-%y"):
                    raise ValueError
                day = datetime.strptime(get("date"), date_format).date()
            else:
                day = parse_date(get("date"))
            if "commodity" in mappings and get("commodity").lower() != "potato":
                continue
            if day is None:
                raise ValueError
            # Adapter targets only the declared month and explicitly mapped APMCs.
            if day.strftime("%Y-%m") != month or get("market") not in metadata["markets"]:
                continue
            market = metadata["markets"][get("market")]
            if market["canonical"] not in ("Agra", "Farrukhabad"):
                raise ValueError
            variety = metadata["varieties"][get("variety")]
            if variety not in set(VARIETIES.values()) | {"Potato", "Other"}:
                raise ValueError
            for field, expected in (('price_unit', 'source_price_unit'), ('arrivals_unit', 'source_arrivals_unit')):
                if field in mappings and get(field) != metadata[expected]:
                    raise ValueError
            if 'grade' in mappings and get('grade') not in metadata.get('source_grades', []):
                raise ValueError
            nums = [market_number(get(f), metadata.get('thousands_separator') == ',') for f in
                    ("price_min", "price_modal", "price_max", "arrivals")]
            lo, modal, hi, arrivals = nums
            if any(n is not None and not n.is_finite() for n in nums):
                raise ValueError
            if any(n is not None and n <= 0 for n in (lo, modal, hi)):
                raise ValueError
            if ((lo is not None and modal is not None and lo > modal)
                or (modal is not None and hi is not None and modal > hi)
                or (lo is not None and hi is not None and lo > hi)
                or (arrivals is not None and arrivals < 0)):
                raise ValueError
            identity = (market["canonical"], variety, day)
            if identity in seen:
                raise ValueError  # grade fan-out/conflicting source series requires resolution
            seen.add(identity)
            records.append({"market_key": identity[0], "variety": variety, "trade_date": day,
                            "price_min": lo, "price_modal": modal, "price_max": hi,
                            "arrivals_qtl": arrivals*arrival_factor if arrivals is not None else None,
                            "source_id": checksum, "source_row_no": ordinal,
                            "source_market_id": str(market["source_market_id"]),
                            "source_variety": get('variety'),
                            "source_grade": get('grade') if 'grade' in mappings else None})
        if not records:
            raise ValueError
        return records, {**metadata, "status": "IMPORTED", "month": month,
                         "imported_rows": len(records), 'source_record_count': source_count,
                         'skipped_records': source_count-len(records),
                         'missing_dates': {m: [str(d) for d in month_days(month)
                           if (m,d) not in {(r['market_key'],r['trade_date']) for r in records}]
                           for m in ('Agra','Farrukhabad')}}
    except (ValueError, KeyError, TypeError, UnicodeError, csv.Error, InvalidOperation):
        raise ContractError("Market import failed schema, provenance, unit, uniqueness or price validation") from None


def month_days(month: str):
    year, mm = map(int, month.split("-"))
    return [date(year, mm, day) for day in range(1, calendar.monthrange(year, mm)[1]+1)]


def import_market_catalog(catalog: Path):
    """Import supplied months; enumerate every missing seasonal date explicitly."""
    from .contracts import PERIODS
    try:
        document=json.loads(catalog.read_text())
        expected=[p.replace('_','-') for p in PERIODS]
        rows,files,seen=[],[],set()
        mappings=None
        for item in sorted(document['months'],key=lambda item:item['month']):
            month=item['month']
            if month not in expected or month in seen:
                raise ValueError('Duplicate or out-of-season market month')
            seen.add(month)
            csv_path=catalog.parent/item['csv']
            config_path=catalog.parent/item['config']
            records,metadata=import_market(csv_path,config_path,month)
            crosswalk=(metadata.get('benchmark_varieties',{}),metadata.get('benchmark_assumption',''))
            if mappings is not None and crosswalk!=mappings:
                raise ValueError('Benchmark assumptions differ across monthly imports')
            mappings=crosswalk
            rows.extend(records);files.append(metadata)
        if not files:
            raise ValueError('Empty market catalog')
        return rows,dict(status='IMPORTED' if len(seen)==len(expected) else 'IMPORTED_PARTIAL_SEASON',
            requested_months=expected,imported_months=sorted(seen),missing_months=sorted(set(expected)-seen),
            files=files,source_record_count=sum(f['source_record_count'] for f in files),
            imported_rows=len(rows),skipped_records=sum(f['skipped_records'] for f in files),
            benchmark_varieties=mappings[0],benchmark_assumption=mappings[1],
            missing_dates={market:[str(day) for month in expected for day in month_days(month)
                if (market,day) not in {(r['market_key'],r['trade_date']) for r in rows}]
                for market in ('Agra','Farrukhabad')})
    except (ValueError,KeyError,TypeError):
        raise ContractError('Market catalog failed period, source or benchmark contract') from None
