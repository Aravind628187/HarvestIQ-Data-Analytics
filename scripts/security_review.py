"""Review Git exclusions and scan candidates/current tables for known source PII.

Reads client data locally. Never prints private values or writes them to Git.
This does not claim detection of every possible form of personal information.
"""
import csv
import json
from pathlib import Path
import subprocess

import duckdb

from check_repository import forbidden


def contains_private(payload, tokens, secrets=()):
    text=payload.decode('utf-8',errors='replace').casefold()
    return any(token in text for token in tokens) or any(secret in payload for secret in secrets)


def review(root):
    candidate_output=subprocess.check_output(['git','ls-files','--cached','--others',
                                              '--exclude-standard','-z'],cwd=root)
    candidates=[name for name in candidate_output.decode().split('\0') if name]
    if any(forbidden(name) for name in candidates):
        raise ValueError('Private file class or runtime path is a Git candidate')
    private=root/'private'
    private_files=[p.relative_to(root).as_posix() for p in private.rglob('*') if p.is_file()]
    result=subprocess.run(['git','check-ignore','--no-index','-z','--stdin'],
                          input=('\0'.join(private_files)+'\0').encode(),capture_output=True,cwd=root)
    ignored={p for p in result.stdout.decode().split('\0') if p}
    if not set(private_files)<=ignored:
        raise ValueError('A private file is not ignored')
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
    if any(name.startswith('private/') or forbidden(name) for name in tracked if name):
        raise ValueError('Confidential file classes are already in the index')
    tokens=set()
    for file in private.glob('YCS_ledger_*.csv'):
        with file.open(encoding='utf-8-sig',newline='') as handle:
            for row in csv.DictReader(handle):
                tokens.update(row[c].strip().casefold() for c in ('PARTY_NAME','MOBILE') if row[c].strip())
    # A literal TEST placeholder is not a personal name; scanning it would
    # match every test command in the repository. Keep all actual names.
    tokens.discard('test')
    secrets=[p.read_bytes() for p in (private/'.harvestiq_key',private/'.ceda_api_key') if p.is_file()]
    for name in candidates:
        path=root/name
        if path.is_file() and contains_private(path.read_bytes(),tokens,secrets):
            raise ValueError('Known private source value found in a Git candidate; values suppressed')
    output=private/('release_output' if (private/'release_output'/'CURRENT').exists() else 'output')
    run=output/(output/'CURRENT').read_text().strip()
    count=0
    with duckdb.connect(str(run/'harvestiq.duckdb'),read_only=True) as con:
        tables=[row[0] for row in con.execute('SHOW TABLES').fetchall()]
        for table in tables:
            data=con.execute(f'SELECT * FROM "{table}"').fetchall()
            if contains_private(json.dumps(data,default=str).encode(),tokens,secrets):
                raise ValueError('Known private source value in current analytics; values suppressed')
            count+=1
    return dict(status='PASSED',git_candidate_files_scanned=len(candidates),
                private_files_verified_ignored=len(private_files),
                confidential_paths_in_index=0,current_tables_and_views_scanned=count,
                source_name_phone_scan='PASSED',known_key_bytes_scan='PASSED',
                name_placeholder_policy='Literal TEST placeholder excluded; actual names retained',
                limitations='Exact known source names/phones and key bytes only; not a general PII detector.')


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    try:
        report=review(root)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    (root/'private/security_review.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Security review passed; private evidence saved to private/security_review.json. No commit or push performed.')
