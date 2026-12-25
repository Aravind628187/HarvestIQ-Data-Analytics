"""Register an untouched monthly Agmarknet export in a private seasonal catalog."""
import argparse
from datetime import datetime,timezone
import csv
import hashlib
import json
from pathlib import Path

from harvestiq.contracts import PERIODS
from harvestiq.market import import_market


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv',type=Path,required=True)
    parser.add_argument('--month',required=True)
    parser.add_argument('--catalog',type=Path,default=Path('private/market_catalog.json'))
    args=parser.parse_args()
    if args.month not in [p.replace('_','-') for p in PERIODS]:
        parser.error('Month must be December 2025–November 2026')
    source=args.csv.resolve();root=args.catalog.resolve().parent
    if not source.is_relative_to(root):
        parser.error('Keep the export under the private catalog directory')
    catalog=json.loads(args.catalog.read_text()) if args.catalog.exists() else {'months':[]}
    if any(item['month']==args.month for item in catalog['months']):
        parser.error('Month already registered; review its source/sidecar before replacing it')
    template=Path(__file__).resolve().parents[1]/'config/agmarknet_report.example.json'
    config=json.loads(template.read_text())
    with source.open(encoding='utf-8-sig',newline='') as handle:
        title=[value.strip() for value in next(csv.reader(handle)) if value.strip()]
    if len(title)!=1:
        parser.error('Expected one native title record before the header')
    config.update(source_file=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  received_at=datetime.now(timezone.utc).isoformat(),report_title=title[0])
    # Use the established crosswalk wording so all imported months share one policy.
    if catalog['months']:
        old=json.loads((root/catalog['months'][0]['config']).read_text())
        config.update(benchmark_varieties=old.get('benchmark_varieties',{}),
                      benchmark_assumption=old.get('benchmark_assumption',''))
    directory=root/'market_configs';directory.mkdir(parents=True,exist_ok=True)
    sidecar=directory/(args.month+'.json')
    if sidecar.exists():
        parser.error('Sidecar already exists; refusing to overwrite acquisition metadata')
    sidecar.write_text(json.dumps(config,indent=2)+'\n')
    try:
        import_market(source,sidecar,args.month)
    except Exception:
        sidecar.unlink()
        raise SystemExit('Report validation failed; no catalog entry was added. Source remains unchanged.') from None
    catalog['months'].append(dict(month=args.month,csv=source.relative_to(root).as_posix(),
                                 config=sidecar.relative_to(root).as_posix()))
    catalog['months'].sort(key=lambda item:item['month'])
    args.catalog.write_text(json.dumps(catalog,indent=2)+'\n')
    print('Verified monthly export registered; original bytes unchanged. Rebuild the pipeline to publish.')


if __name__=='__main__':main()
