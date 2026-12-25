"""Private aggregate reports; no original identifiers or unconstrained text."""
from collections import Counter
import json
from pathlib import Path


def make_reports(directory: Path, manifests, audit, market_metadata):
    reconciliation = []
    for manifest in manifests:
        rows = [r for r in audit if r['file_id'] == manifest['file_id']]
        counts = Counter(r['disposition'] for r in rows)
        used = counts['used_unflagged'] + counts['used_flagged']
        if len(rows) != manifest['raw_count'] or len(rows) != used + counts['excluded']:
            raise ValueError('File reconciliation failed')
        exclusions = Counter(code for r in rows for code in json.loads(r['exclusion_codes']))
        reconciliation.append({'filename': manifest['filename'], 'rows_read': len(rows),
                               'used_unflagged': counts['used_unflagged'], 'used_flagged': counts['used_flagged'],
                               'rows_used': used, 'rows_excluded': counts['excluded'],
                               'exclusion_reasons': dict(sorted(exclusions.items()))})
    totals = {k: sum(r[k] for r in reconciliation) for k in
              ('rows_read', 'used_unflagged', 'used_flagged', 'rows_used', 'rows_excluded')}
    report = {'files': reconciliation, 'totals': totals}
    (directory/'reconciliation.json').write_text(json.dumps(report, indent=2)+'\n')
    lines = ['# File-wise reconciliation', '', '| File | Read | Used unflagged | Used flagged | Used | Excluded |',
             '|---|---:|---:|---:|---:|---:|']
    for r in reconciliation:
        lines.append('| ' + ' | '.join(str(r[k]) for k in
          ('filename','rows_read','used_unflagged','used_flagged','rows_used','rows_excluded')) + ' |')
    lines.extend(['', 'Every file satisfies read = used + excluded; issue codes are nonexclusive.',
                  'Detailed per-row codes and immutable lineage are in row_audit.parquet.'])
    (directory/'reconciliation.md').write_text('\n'.join(lines)+'\n')
    issue_counts = Counter(code for r in audit for code in json.loads(r['reason_codes']))
    used_material = Counter(code for r in audit if r['disposition'] != 'excluded'
                            for code in json.loads(r['material_codes']))
    quality = {'totals': totals, 'all_row_issue_counts': dict(sorted(issue_counts.items())),
               'used_row_material_issue_counts': dict(sorted(used_material.items())),
               'market_status': market_metadata['status']}
    (directory/'data_quality.json').write_text(json.dumps(quality, indent=2)+'\n')
    (directory/'data_quality.md').write_text(
        '# Data quality\n\nProvisional curated data; flags require review.\n\n'
        + '\n'.join(f'- {k}: {v}' for k,v in totals.items())
        + '\n\n## Material issues in used rows (overlap)\n\n'
        + '\n'.join(f'- {k}: {v}' for k,v in sorted(used_material.items()))
        + '\n\nMarket status: ' + market_metadata['status']
        + '. No missing values are filled. Missing payment date means unknown payment status, not confirmed unpaid. '
        'Ledger amount is preserved; QTY/UNIT governs provisional quantity. '
        'Explicit write-off bag remarks feed the FIFO model; unquantified remarks never create losses. '
        'Inventory, loss and profitability are analytical estimates with unknown true opening stock; '
        'see the lot movements, allocations and findings report for calculation evidence.\n')
    return report
