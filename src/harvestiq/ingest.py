"""Read exact bytes once; never mutate sources or emit raw values in errors."""
import csv
import hashlib
import io
from pathlib import Path

import pandas as pd

from .contracts import COLUMNS, FILES, RAW_SCHEMA


class ContractError(ValueError):
    """Safe, bounded input contract error without private source values."""


def read_ledgers(directory: Path):
    expected = set(FILES)
    actual = {p.name for p in directory.glob("YCS_ledger_*.csv")}
    if actual != expected:
        raise ContractError("Expected exactly twelve monthly ledger filenames (Dec 2025–Nov 2026)")
    rows, manifests = [], []
    for filename in FILES:
        payload = (directory / filename).read_bytes()
        checksum = hashlib.sha256(payload).hexdigest()
        try:
            reader = csv.reader(io.StringIO(payload.decode("utf-8-sig")), strict=True)
            if next(reader, None) != COLUMNS:
                raise ContractError("Ledger header/order differs from the 18-column contract")
            values = list(reader)
            if not values or any(len(row) != len(COLUMNS) for row in values):
                raise ContractError("Ledger is empty or has a malformed record width")
            frame = pd.DataFrame(values, columns=COLUMNS, dtype=str)
            RAW_SCHEMA.validate(frame)
        except (UnicodeError, csv.Error) as exc:
            raise ContractError("Ledger must be valid UTF-8 CSV") from exc
        except ContractError:
            raise
        except Exception:
            raise ContractError("Ledger failed raw string schema validation") from None
        period = filename.removeprefix("YCS_ledger_").removesuffix(".csv").replace("_", "-")
        for ordinal, record in enumerate(frame.to_dict("records"), 1):
            rows.append({"raw": record, "source_row_id": f"{checksum}:{ordinal}",
                         "file_id": checksum, "row_no": ordinal, "period": period})
        manifests.append({"file_id": checksum, "filename": filename, "period": period,
                          "sha256": checksum, "raw_count": len(values)})
    return rows, manifests
