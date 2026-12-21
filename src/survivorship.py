"""
Survivorship: build ONE golden record from all source records in a cluster.

Field rules (documented in docs/SOP_MPI_Data_Quality.md):
  first/last name : most trusted source, then most recent update
  dob, gender     : most frequent valid value, tie -> most trusted source
  national_id     : valid value from most trusted source, then most recent
  phone, address  : most recent update (patients change phone/address)
Every surviving value keeps lineage = the source_record_id it came from.
"""
from collections import Counter


def _by_trust_then_recent(recs):
    return sorted(recs, key=lambda r: (r["trust_rank"], -r["last_updated"].toordinal()))


def _by_recent(recs):
    return sorted(recs, key=lambda r: -r["last_updated"].toordinal())


def _pick(recs, field, order, valid=lambda v: v not in (None, "")):
    for r in order(recs):
        if valid(r[field]):
            return r[field], r["source_record_id"]
    return None, None


def _most_frequent(recs, field):
    vals = [r[field] for r in recs if r[field] not in (None, "")]
    if not vals:
        return None, None
    counts = Counter(vals)
    top = max(counts.values())
    winners = {v for v, c in counts.items() if c == top}
    for r in _by_trust_then_recent(recs):  # tie-break by trust
        if r[field] in winners:
            return r[field], r["source_record_id"]
    return None, None


def build_golden_record(mpi_id: str, recs: list[dict]) -> dict:
    from matching import PLACEHOLDER_NAMES
    ok_name = lambda v: bool(v) and v.strip().upper() not in PLACEHOLDER_NAMES
    lineage, g = {}, {"mpi_id": mpi_id}
    rules = {
        "first_name": lambda: _pick(recs, "first_name", _by_trust_then_recent, ok_name),
        "last_name": lambda: _pick(recs, "last_name", _by_trust_then_recent, ok_name),
        "gender": lambda: _most_frequent(recs, "gender"),
        "dob": lambda: _most_frequent(recs, "dob"),
        "national_id": lambda: _pick(recs, "national_id", _by_trust_then_recent),
        "phone": lambda: _pick(recs, "phone", _by_recent),
        "address_street": lambda: _pick(recs, "address_street", _by_recent),
        "address_zone": lambda: _pick(recs, "address_zone", _by_recent),
    }
    for field, rule in rules.items():
        g[field], lineage[field] = rule()
    g["record_count"] = len(recs)
    g["field_lineage"] = "; ".join(f"{k}={v}" for k, v in lineage.items())
    return g
