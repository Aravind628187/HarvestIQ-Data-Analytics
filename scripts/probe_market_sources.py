"""Record official public-source responses without credentials or CAPTCHA bypass.

This is acquisition evidence, not a market import. Successful directory/HTML
responses must never be represented as verified daily prices or arrivals.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HEADERS = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json,text/html'}


def requests_for(month):
    year, mm = map(int, month.split('-'))
    import calendar
    body = dict(state_id=9, commodity_id=24, district_id=0, calculation_type='d',
                start_date=f'{year:04}-{mm:02}-01',
                end_date=f'{year:04}-{mm:02}-{calendar.monthrange(year,mm)[1]}')
    return [
        ('agmarknet_commodities', 'https://api.agmarknet.gov.in/v1/commodities?page_size=500', None),
        ('agmarknet_states', 'https://api.agmarknet.gov.in/v1/location/state?page=4', None),
        ('agmarknet_month', 'https://api.agmarknet.gov.in/v1/prices-and-arrivals/date-wise/specific-commodity'
         f'?year={year}&month={mm}&includeExcel=false&stateId=34&commodityId=24', None),
        ('ceda_commodities', 'https://api.ceda.ashoka.edu.in/v1/agmarknet/commodities', None),
        ('ceda_prices', 'https://agmarknet.ceda.ashoka.edu.in/api/prices', body),
        ('ceda_arrivals', 'https://agmarknet.ceda.ashoka.edu.in/api/quantities', body),
    ]


def probe(job, directory):
    name, url, body = job
    stamp = datetime.now(timezone.utc).isoformat()
    receipt = dict(name=name, url=url, requested_at=stamp, method='POST' if body else 'GET',
                   request_body=body, request_headers=HEADERS)
    request = Request(url, data=json.dumps(body).encode() if body else None,
                      headers={**HEADERS, **({'Content-Type':'application/json'} if body else {})})
    try:
        with urlopen(request, timeout=40) as response:
            payload, status = response.read(), response.status
    except HTTPError as error:
        payload, status = error.read(), error.code
    except (URLError, TimeoutError):
        return {**receipt, 'result':'NETWORK_ERROR'}
    raw = directory/f'{name}.response'
    raw.write_bytes(payload)
    receipt.update(http_status=status, response_file=raw.name, bytes=len(payload),
                   sha256=hashlib.sha256(payload).hexdigest())
    try:
        parsed = json.loads(payload)
        receipt['response_code'] = parsed.get('code')
        if isinstance(parsed.get('data'), list):
            receipt['data_rows'] = len(parsed['data'])
    except (ValueError, AttributeError):
        pass
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--month',default='2026-03')
    parser.add_argument('--output',type=Path,default=Path('private/market_sources/probe'))
    args=parser.parse_args()
    jobs=requests_for(args.month)
    args.output.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        receipts=list(pool.map(lambda job:probe(job,args.output),jobs))
    (args.output/'receipts.json').write_text(json.dumps({
        'month':args.month,'status':'ACQUISITION_PROBE_ONLY_NOT_MARKET_DATA',
        'note':'State and commodity IDs are distinct from CEDA census IDs; verify native market IDs before importing.',
        'requests':receipts},indent=2)+'\n')
    for record in receipts:
        print(record['name'],record.get('http_status',record.get('result')),
              record.get('response_code') or '',record.get('data_rows',''))
    print('Responses and checksums saved privately. No market observations imported.')


if __name__=='__main__':
    main()
