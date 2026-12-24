"""Fail CI if confidential file classes/runtime paths have entered the index."""
from pathlib import PurePosixPath
import subprocess
import sys

PRIVATE_DIRS = {'private','data','inputs','outputs','reports','confidential','raw_client',
                'curated','private_staging','.aws','.secrets'}
PRIVATE_SUFFIXES = {'.csv','.tsv','.pdf','.xlsx','.xls','.doc','.docx','.duckdb','.db',
                    '.sqlite','.sqlite3','.parquet','.arrow','.feather','.pem','.key',
                    '.zip','.tar','.gz','.pkl','.pickle','.jsonl','.ods','.pptx','.token'}


def forbidden(name):
    path = PurePosixPath(name)
    return (bool(set(path.parts) & PRIVATE_DIRS) or path.suffix.lower() in PRIVATE_SUFFIXES
            or path.name.startswith('.env') and path.name != '.env.example'
            or path.name in ('.harvestiq_key', '.ceda_api_key')
            or '.duckdb' in path.name or path.name.lower().startswith(('credentials','secrets')))


def main():
    files = subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z']).decode().split('\0')
    if any(forbidden(name) for name in files if name):
        print('Repository guard failed: private file classes or runtime paths are tracked. Remove them from the index.')
        return 1
    print('Repository guard passed: no private file classes/runtime paths tracked.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
