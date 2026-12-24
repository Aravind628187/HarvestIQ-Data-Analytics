import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('repository_guard',Path(__file__).parents[1]/'scripts/check_repository.py')
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def test_private_files_rejected():
    for name in ['private/anything','data/input.json','unfortunate.csv','confidential.pdf',
                 '.aws/config','.env','copied.duckdb.wal','credentials.json','export.parquet','.ceda_api_key','credential.token','archive.tar','sheet.ods']:
        assert guard.forbidden(name)
    for name in ['tests/conftest.py','README.md','config/market_import.example.json','.env.example']:
        assert not guard.forbidden(name)


def test_exact_known_private_value_detection():
    import sys
    sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
    import security_review
    assert security_review.contains_private(b'SYNTHETIC PERSON ONLY',{'synthetic person only'})
    assert security_review.contains_private(b'embedded private-test-key',set(),[b'private-test-key'])
    assert not security_review.contains_private(b'canonical Pukhraj',{'synthetic person only'})
