"""Test cases TC-15..TC-20."""
from datetime import date, datetime
import pytest
from survivorship import build_golden_record
from mpi_store import MPIStore


def r(rid, src_rank, updated, **kw):
    base = dict(source_record_id=rid, trust_rank=src_rank, last_updated=date.fromisoformat(updated),
                first_name="Mohammed", last_name="Al-Thani", gender="M", dob=date(1995, 3, 5),
                national_id="29512345678", phone="55123456", address_street="Street 12", address_zone="Doha")
    base.update(kw)
    return base


def test_tc15_name_survives_from_most_trusted_source():
    g = build_golden_record("MPI1", [r("A", 3, "2026-06-01", first_name="Mohamed"), r("B", 1, "2024-01-01")])
    assert g["first_name"] == "Mohammed" and "first_name=B" in g["field_lineage"]

def test_tc16_phone_survives_from_most_recent_record():
    g = build_golden_record("MPI1", [r("A", 1, "2024-01-01"), r("B", 4, "2026-10-01", phone="66123456")])
    assert g["phone"] == "66123456"

def test_tc17_placeholder_name_never_survives():
    g = build_golden_record("MPI1", [r("A", 1, "2026-01-01", first_name="TEST"), r("B", 3, "2025-01-01", first_name="Sara")])
    assert g["first_name"] == "Sara"

def test_tc18_dob_majority_vote():
    g = build_golden_record("MPI1", [r("A", 1, "2026-01-01", dob=date(1995, 5, 3)),
                                     r("B", 2, "2025-01-01"), r("C", 3, "2025-01-01")])
    assert g["dob"] == date(1995, 3, 5)


def _store():
    recs = {x["source_record_id"]: x for x in [r("A", 1, "2025-01-01"), r("B", 2, "2026-01-01"),
                                               r("C", 3, "2026-02-01", first_name="Hamad")]}
    s = MPIStore(recs, datetime(2026, 12, 16))
    s.build_from_pairs([("A", "B"), ("B", "C")])
    return s

def test_tc19_unmerge_splits_record_rebuilds_golden_and_audits():
    s = _store(); old = s.crosswalk["C"]; new = s.unmerge("C", "steward", "twin")
    assert new != old and s.members(old) == ["A", "B"] and s.golden[new]["first_name"] == "Hamad"
    assert s.audit[-1]["action"] == "UNMERGE" and s.audit[-1]["previous_mpi_id"] == old

def test_tc20_merge_after_unmerge_and_single_record_guard():
    s = _store(); new = s.unmerge("C", "steward", "twin")
    s.merge(s.crosswalk["A"], new, "steward", "verified same person")
    assert len(set(s.crosswalk.values())) == 1 and s.golden[s.crosswalk["A"]]["record_count"] == 3
    s2 = _store(); s2.unmerge("C", "x", "y")
    with pytest.raises(ValueError):
        s2.unmerge("C", "x", "y")
