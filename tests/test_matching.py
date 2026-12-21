"""Test cases TC-01..TC-14 (see docs/Test_Cases_and_Traceability.md)."""
from datetime import date
import matching as m


def rec(**kw):
    base = dict(source_record_id="R1", national_id="29512345678", dob=date(1995, 3, 5),
                first_name_key="MOHAMMED", last_name_key="THANI", last_soundex=m.soundex("THANI"),
                gender="M", phone="55123456", address_zone="Doha", address_street="Street 12",
                is_valid_for_match=1)
    base.update(kw)
    return base


def test_tc01_transliteration_and_accents_share_one_key():
    assert {m.name_key(n) for n in ["Mohamed", "Muhammad", "MOHAMMAD", " mohd "]} == {"MOHAMMED"}
    assert m.name_key("José") == m.name_key("Jose") and m.name_key("Gómez") == "GOMEZ"

def test_tc02_al_prefix_removed_from_surname():
    assert {m.name_key(n, is_last=True) for n in ["Al-Thani", "Al Thani", "AlThani"]} == {"THANI"}

def test_tc03_phone_formats_cleaned_to_8_digits():
    for p in ["+974 5512 3456", "0097455123456", "5512-3456", "55123456"]:
        assert m.clean_phone(p) == "55123456"
    assert m.clean_phone("12345") is None

def test_tc04_invalid_dob_and_gender_rejected():
    today = date(2026, 12, 16)
    assert m.clean_dob("2027-01-01", today) is None and m.clean_dob("1890-01-01", today) is None
    assert m.clean_gender("Unknown") is None and m.clean_gender("female") == "F"

def test_tc05_soundex_known_values():
    assert m.soundex("Robert") == m.soundex("Rupert") == "R163"

def test_tc06_levenshtein():
    assert m.levenshtein("kitten", "sitting") == 3

def test_tc07_jaro_winkler_typo_scores_high():
    assert m.jaro_winkler("FATIMA", "FATIAM") > 0.9 and m.jaro_winkler("FATIMA", "OMAR") < 0.6

def test_tc08_identical_records_auto_merge():
    assert m.decide(m.score_pair(rec(), rec(source_record_id="R2"))[0]) == "AUTO_MERGE"

def test_tc09_missing_id_but_all_else_same_auto_merge():
    assert m.decide(m.score_pair(rec(), rec(source_record_id="R2", national_id=None))[0]) == "AUTO_MERGE"

def test_tc10_day_month_swap_detected():
    s, parts = m.score_pair(rec(), rec(source_record_id="R2", dob=date(1995, 5, 3)))
    assert parts["dob"][1] == "day/month swapped" and m.decide(s) == "AUTO_MERGE"

def test_tc11_sibling_same_household_not_merged():
    s, _ = m.score_pair(rec(), rec(source_record_id="R2", national_id="29598765432",
                                   first_name_key="FATIMA", gender="F", dob=date(1997, 8, 1)))
    assert m.decide(s) == "NON_MATCH"

def test_tc12_new_phone_and_address_goes_to_review_not_auto():
    s, _ = m.score_pair(rec(), rec(source_record_id="R2", national_id=None, phone="66000000",
                                   address_zone="Lusail", first_name_key="MOHAMMD"))
    assert m.decide(s) == "MANUAL_REVIEW"

def test_tc13_blocking_finds_pair_without_shared_id():
    pairs, _ = m.candidate_pairs([rec(), rec(source_record_id="R2", national_id=None, phone=None)])
    assert ("R1", "R2") in pairs

def test_tc14_records_failing_critical_rules_not_matched():
    pairs, _ = m.candidate_pairs([rec(), rec(source_record_id="R2", is_valid_for_match=0)])
    assert not pairs
