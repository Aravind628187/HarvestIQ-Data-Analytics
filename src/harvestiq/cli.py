"""CLI prints only bounded status; detailed private artifacts stay on disk."""
import argparse
import os
from pathlib import Path

from .ingest import ContractError
from .pipeline import build


def main():
    parser = argparse.ArgumentParser(description='HarvestIQ Release 1.0 pipeline')
    parser.add_argument('--input', type=Path, default=Path('private'))
    parser.add_argument('--output', type=Path, default=Path('private/output'))
    parser.add_argument('--key-file', type=Path, default=Path('private/.harvestiq_key'))
    parser.add_argument('--init-key', action='store_true')
    parser.add_argument('--market-csv', type=Path, default=os.environ.get('HARVESTIQ_MARKET_CSV') or None)
    parser.add_argument('--market-config', type=Path, default=os.environ.get('HARVESTIQ_MARKET_CONFIG') or None)
    parser.add_argument('--market-catalog',type=Path,default=os.environ.get('HARVESTIQ_MARKET_CATALOG') or None)
    parser.add_argument('--market-month', default='2026-03')
    args = parser.parse_args()
    if args.init_key:
        args.key_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(args.key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as f:
                f.write(os.urandom(32))
        except FileExistsError:
            parser.exit(2, 'Key already exists; refusing to rotate identifiers.\n')
        print('Private pseudonymization key created.')
        return
    try:
        destination = build(args.input, args.output, args.key_file.read_bytes(),
                            args.market_csv, args.market_config, args.market_month, market_catalog=args.market_catalog)
    except ContractError as exc:
        parser.exit(2, f'Contract failure: {exc}\n')
    except Exception:
        # Third-party exceptions can contain row values or SQL parameters.
        parser.exit(2, 'Pipeline failed; no new dataset published. Check file access, key and input contracts.\n')
    print(f'Validated provisional analytics published. Run: {destination.name}.')
    if args.market_csv is None and args.market_catalog is None:
        print('Market integration BLOCKED: no verified public download supplied; gaps and unmatched rows recorded.')


if __name__ == '__main__':
    main()
