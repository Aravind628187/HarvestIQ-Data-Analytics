"""Explicit source contract and finite canonical vocabularies."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandera.pandas as pa

COLUMNS = (
    "TXN_NO TXN_DATE TYPE PARTY_CODE PARTY_NAME MOBILE VILLAGE VARIETY GRADE "
    "QTY UNIT RATE AMOUNT MARKET PAY_DATE REMARKS CHAMBER BAGS"
).split()
PERIODS = ("2025_12",) + tuple(f"2026_{m:02}" for m in range(1, 12))
FILES = tuple(f"YCS_ledger_{p}.csv" for p in PERIODS)
RAW_SCHEMA = pa.DataFrameSchema(
    {c: pa.Column(str, nullable=False) for c in COLUMNS}, strict=True, ordered=True
)
TYPES = {"kharid": "purchase", "purchase": "purchase", "pur": "purchase",
         "bikri": "sale", "sale": "sale", "nikasi-sale": "sale"}
VARIETIES = {"3797": "Chipsona", "3797?": "Chipsona", "chipsona": "Chipsona",
             "kufri chipsona": "Chipsona", "chipsona-1": "Chipsona",
             "pukhraj": "Pukhraj", "kufri pukhraj": "Pukhraj",
             "bahar": "Bahar", "kufri bahar": "Bahar", "safed": "Safed"}
GRADES = {**dict.fromkeys(("gulla", "big", "bada", "large"), "Gulla"),
          **dict.fromkeys(("medium", "gola", "mid"), "Medium"),
          **dict.fromkeys(("kirri", "small", "chhatta"), "Kirri")}
MARKETS = {"": "Gate", "gate": "Gate", "agra": "Agra", "agra mandi": "Agra",
           "farrukhabad": "Farrukhabad", "direct": "Direct", "azadpur": "Azadpur"}
CHAMBERS = {"1": 1, "2": 2, "3": 3, "4": 4, "ch-2": 2, "iv": 4,
            "chamber iv": 4, "chamber 4": 4}
FACT_SCHEMA = pa.DataFrameSchema({
    "source_row_id": pa.Column(str, unique=True),
    "txn_type": pa.Column(str, pa.Check.isin(["purchase", "sale"])),
    "qty_qtl": pa.Column(float, pa.Check.gt(0)),
    "rate_qtl": pa.Column(float, pa.Check.gt(0)),
    "amount_inr": pa.Column(float, pa.Check.gt(0)),
    "chamber_key": pa.Column(int, pa.Check.isin(range(5))),
}, strict=False)


def parse_date(value: str):
    """Explicit day-first formats only; impossible dates never auto-correct."""
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d-%b-%y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def number(value: str) -> Decimal | None:
    try:
        n = Decimal(value.strip())
        return n if n.is_finite() and n > 0 else None
    except InvalidOperation:
        return None
