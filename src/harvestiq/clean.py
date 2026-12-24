"""Deterministic normalization, nonexclusive issues and single row disposition."""
from collections import Counter
from decimal import Decimal
import hashlib
import hmac
import json
import re

import pandas as pd

from .contracts import (CHAMBERS, COLUMNS, FACT_SCHEMA, GRADES, MARKETS,
                        TYPES, VARIETIES, number, parse_date)


def opaque(key: bytes, namespace: str, value: str) -> str:
    return hmac.new(key, f"{namespace}:{value}".encode(), hashlib.sha256).hexdigest()


def clean_rows(rows: list[dict], key: bytes):
    """Exact duplicate copies are removed before conflicting-ID groups are held."""
    seen, distinct, duplicates = set(), [], set()
    for row in rows:
        signature = tuple(row["raw"][c] for c in COLUMNS)
        if signature in seen:
            duplicates.add(row["source_row_id"])
        else:
            seen.add(signature)
            distinct.append(row)
    counts = Counter(row["raw"]["TXN_NO"].strip() for row in distinct)
    audit, facts = [], []
    for row in rows:
        raw = row["raw"]
        material, corrections, fatal = [], [], []
        get = lambda field: raw[field].strip()
        sid = row["source_row_id"]
        if sid in duplicates:
            fatal.append("EXACT_DUPLICATE")
        elif counts[get("TXN_NO")] > 1:
            fatal.append("CONFLICTING_TXN_ID")
        if not get("TXN_NO"):
            fatal.append("MISSING_TXN_ID")
        date = parse_date(get("TXN_DATE"))
        if date is None:
            fatal.append("INVALID_TXN_DATE")
        elif date.strftime("%Y-%m") != row["period"]:
            fatal.append("OUT_OF_MONTH")
        kind = TYPES.get(get("TYPE").lower())
        if kind is None:
            fatal.append("UNKNOWN_TXN_TYPE")
        else:
            corrections.append("TYPE_NORMALIZED")
        if re.search(r"\b(dummy|test)\b", get("TYPE") + " " + get("REMARKS"), re.I):
            fatal.append("TEST_ROW")
        qty, rate, amount = (number(get(c)) for c in ("QTY", "RATE", "AMOUNT"))
        unit = get("UNIT").lower()
        factor = {"bags": Decimal("0.5"), "kg": Decimal("0.01"), "qtl": Decimal(1)}.get(unit)
        if factor is None:
            fatal.append("UNKNOWN_UNIT")
        if qty is None:
            fatal.append("INVALID_QUANTITY")
        if rate is None:
            fatal.append("INVALID_RATE")
        if amount is None:
            fatal.append("INVALID_AMOUNT")
        qtl = qty * factor if qty is not None and factor is not None else None
        if unit in ("bags", "kg"):
            corrections.append("QUANTITY_TO_QTL")
        if rate is not None and rate < 100:
            rate *= 100
            corrections.append("RATE_KG_TO_QTL")
        bags = number(get("BAGS"))
        if get("BAGS") and bags is None:
            material.append("INVALID_BAGS")
        elif bags is not None and qtl is not None and abs(bags - 2*qtl) > Decimal("0.001"):
            material.append("BAGS_MISMATCH")
        if all(v is not None for v in (qtl, rate, amount)):
            expected = qtl * rate
            if abs(amount - expected) > expected * Decimal("0.01"):
                material.append("AMOUNT_VARIANCE_GT_1PCT")
        variety = VARIETIES.get(get("VARIETY").lower(), "Unknown")
        if variety == "Unknown":
            material.append("UNKNOWN_VARIETY")
        else:
            corrections.append("VARIETY_NORMALIZED")
        token = "3797" if get("VARIETY") in ("3797", "3797?") else None
        if get("VARIETY") == "3797?":
            material.append("VARIETY_3797_UNCERTAIN")
        grade = GRADES.get(get("GRADE").lower(), "Unknown")
        if grade == "Unknown":
            material.append("UNKNOWN_GRADE")
        else:
            corrections.append("GRADE_NORMALIZED")
        market = MARKETS.get(get("MARKET").lower(), "Unknown")
        if market in ("Azadpur", "Unknown"):
            material.append("UNSUPPORTED_MARKET")
        corrections.append("MARKET_NORMALIZED")
        chamber = CHAMBERS.get(get("CHAMBER").lower(), 0)
        if chamber == 0:
            material.append("UNKNOWN_CHAMBER")
        elif get("CHAMBER") != str(chamber):
            corrections.append("CHAMBER_NORMALIZED")
        pay = parse_date(get("PAY_DATE"))
        if pay is None:
            material.append("MISSING_PAYMENT_DATE" if not get("PAY_DATE") else "INVALID_PAYMENT_DATE")
        elif date is not None and pay < date:
            material.append("PAYMENT_BEFORE_TXN")
        code = get("PARTY_CODE")
        if not code:
            material.append("MISSING_PARTY_CODE")
        party = opaque(key, kind or "unknown", code) if code else None
        remarks = get("REMARKS").lower()
        written = re.fullmatch(r"rotten\s+(\d+)\s+bags", remarks)
        writeoff = int(written.group(1)) if written else 0
        known = ("", "loan adjusted", "chamber 2 shifted", "sprouting")
        if remarks == "loan adjusted":
            material.append("LOAN_ADJUSTED")
        elif remarks == "chamber 2 shifted":
            material.append("CHAMBER_SHIFT")
        elif remarks == "sprouting":
            material.append("UNQUANTIFIED_SPROUTING")
        elif not written and remarks not in known:
            material.append("UNPARSED_REMARKS")
        if written:
            corrections.append("WRITEOFF_BAGS_PARSED")
        issues = sorted(set(material + corrections + fatal))
        audit.append({"source_row_id": sid, "file_id": row["file_id"], "row_no": row["row_no"],
                      "disposition": "excluded" if fatal else "used_flagged" if material else "used_unflagged",
                      "reason_codes": json.dumps(issues), "material_codes": json.dumps(sorted(set(material))),
                      "exclusion_codes": json.dumps(sorted(set(fatal)))})
        if fatal:
            continue
        facts.append({"txn_key": opaque(key, "transaction", get("TXN_NO")), "source_row_id": sid,
                      "txn_date": date, "txn_type": kind,
                      "farmer_key": party if kind == "purchase" else None,
                      "buyer_key": party if kind == "sale" else None,
                      "chamber_key": chamber, "market_key": market, "variety": variety,
                      "variety_token": token, "grade": grade,
                      "qty_qtl": float(qtl), "bags_equiv": float(qtl*2),
                      "ledger_bags": float(bags) if bags else None,
                      "rate_qtl": float(rate), "amount_inr": float(amount),
                      "expected_amount_inr": float(qtl*rate), "pay_date": pay,
                      "payment_delay_days": (pay-date).days if pay and pay >= date else None,
                      "written_off_bags": writeoff, "material_codes": json.dumps(sorted(set(material)))})
    if facts:
        FACT_SCHEMA.validate(pd.DataFrame(facts))
    return audit, facts
