"""
End-to-end MPI data-quality pipeline.

  raw CSV -> SQLite staging -> SQL DQ checks (exception log) -> standardise
  -> blocking + fuzzy scoring -> auto-merge / review / non-match
  -> clusters + survivorship golden records -> evaluation vs ground truth
  -> defect log with root cause -> steward unmerge + review queue
  -> CSV exports for Power BI + run report

Run:  python src/mpi_pipeline.py --dataset synthea   (or synthetic / febrl)
"""
from __future__ import annotations
import argparse
import json
import random
import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta
from itertools import combinations
from pathlib import Path

import pandas as pd

import matching as m
from mpi_store import MPIStore

ROOT = Path(__file__).resolve().parents[1]
DATA, SQL, OUT = ROOT / "data", ROOT / "sql", ROOT / "output"
RUN_DATE = date(2026, 12, 16)
RUN_TS = datetime(2026, 12, 16, 9, 0, 0)
SOURCE_TRUST = {"NATIONAL_REG": 1, "HOSPITAL_A": 2, "HOSPITAL_B": 2, "CLINIC_C": 3, "LAB_D": 4}

# skip_rules = rules that do not apply because the field does not exist in that source
PROFILES = {
    "synthetic": dict(raw="patient_records_raw.csv", truth="ground_truth.csv", id_len=11, skip_rules=[]),
    "synthea": dict(raw="synthea_records.csv", truth="synthea_ground_truth.csv", id_len=9,
                    skip_rules=["DQ008", "DQ012"]),           # no phone; SSN has no birth-year digits
    "febrl": dict(raw="febrl_records.csv", truth="febrl_ground_truth.csv", id_len=7,
                  skip_rules=["DQ005", "DQ008", "DQ011", "DQ012"]),  # no gender/phone; lower-case by design
}
PROFILE = dict(PROFILES["synthetic"], name="synthetic")

ROOT_CAUSE = {
    "DQ001": ("Mandatory field not enforced at registration", "Make first name mandatory in registration screen"),
    "DQ002": ("Mandatory field not enforced at registration", "Make last name mandatory in registration screen"),
    "DQ003": ("Free-text date entry, no future-date validation", "Add date picker and future-date block"),
    "DQ004": ("Default/placeholder date used when DOB unknown", "Use 'DOB unknown' flag instead of dummy date"),
    "DQ005": ("Source uses different gender code set", "Map source codes in ETL; reject unmapped values"),
    "DQ006": ("ID not captured for walk-in / emergency patients", "Follow-up task to capture ID at next visit"),
    "DQ007": ("ID truncated in interface (field length)", "Fix interface field length; re-send records"),
    "DQ008": ("No phone format validation", "Add 8-digit validation and country-code stripping"),
    "DQ009": ("Test records created in production", "Remove test records; restrict test accounts to UAT"),
    "DQ010": ("Possible shared / mistyped ID (overlay risk)", "Data steward review; correct ID with source"),
    "DQ011": ("Source sends untrimmed / upper-case text", "Trim and proper-case in ETL standardisation step"),
    "DQ012": ("ID or DOB keyed incorrectly", "Verify against ID card; correct at source"),
}


def run_sql_file(con, name, params=None):
    sql = (SQL / name).read_text()
    if params is not None:
        return pd.read_sql_query(sql, con, params=params)
    con.executescript(sql)


def load_staging(con) -> pd.DataFrame:
    raw = pd.read_csv(DATA / PROFILE["raw"], dtype=str, keep_default_na=False).replace({"": None})
    run_sql_file(con, "01_schema.sql")
    run_sql_file(con, "02_dq_rules.sql")
    raw.to_sql("stg_patient", con, if_exists="append", index=False)
    return raw


def build_exception_log(con) -> pd.DataFrame:
    """Run SQL checks, then SIMULATE an exception workflow (status, owner, dates) for the dashboard."""
    ex = run_sql_file(con, "03_dq_checks.sql", {"run_date": RUN_DATE.isoformat(), "id_len": PROFILE["id_len"]})
    ex = ex[~ex.rule_id.isin(PROFILE["skip_rules"])].reset_index(drop=True)
    owners = pd.read_sql_query("SELECT rule_id, owner_team FROM dq_rule", con).set_index("rule_id")["owner_team"]
    rng = random.Random(7)
    rows = []
    for i, r in enumerate(ex.itertuples(index=False), 1):
        opened = RUN_DATE - timedelta(days=rng.randint(0, 84))
        age = (RUN_DATE - opened).days
        p_closed = 0.85 if age > 30 else 0.55 if age > 7 else 0.15
        roll = rng.random()
        status = "Closed" if roll < p_closed else "In Progress" if roll < p_closed + 0.2 else "Open"
        closed = opened + timedelta(days=rng.randint(1, max(1, min(age, 25)))) if status == "Closed" else None
        team = owners[r.rule_id]
        cause, action = ROOT_CAUSE[r.rule_id]
        rows.append({"exception_id": i, "rule_id": r.rule_id, "source_record_id": r.source_record_id,
                     "source_system": r.source_system, "field_name": r.field_name,
                     "bad_value": None if pd.isna(r.bad_value) else str(r.bad_value), "status": status,
                     "assigned_to": f"{r.source_system} Registration" if team == "Registration" else team,
                     "opened_date": opened.isoformat(), "closed_date": closed.isoformat() if closed else None,
                     "root_cause": cause, "corrective_action": action})
    df = pd.DataFrame(rows, columns=["exception_id", "rule_id", "source_record_id", "source_system", "field_name",
                                     "bad_value", "status", "assigned_to", "opened_date", "closed_date",
                                     "root_cause", "corrective_action"])
    df.to_sql("dq_exception", con, if_exists="append", index=False)
    return df


def standardise(raw: pd.DataFrame, exceptions: pd.DataFrame) -> dict[str, dict]:
    critical = set(exceptions.loc[exceptions.rule_id.isin(["DQ003", "DQ009"]), "source_record_id"])
    recs = {}
    for r in raw.to_dict("records"):
        fn_raw, ln_raw = (r["first_name"] or "").strip(), (r["last_name"] or "").strip()
        fk, lk = m.name_key(fn_raw), m.name_key(ln_raw, is_last=True)
        recs[r["source_record_id"]] = {
            "source_record_id": r["source_record_id"], "source_system": r["source_system"],
            "trust_rank": SOURCE_TRUST.get(r["source_system"], 5),
            "first_name": fn_raw.title() or None, "last_name": ln_raw.title() or None,
            "first_name_key": fk, "last_name_key": lk, "last_soundex": m.soundex(m.strip_accents(lk)),
            "gender": m.clean_gender(r["gender"]), "dob": m.clean_dob(r["dob"], RUN_DATE),
            "national_id": m.clean_national_id(r["national_id"]), "phone": m.clean_phone(r["phone"]),
            "address_street": r["address_street"], "address_zone": r["address_zone"],
            "last_updated": date.fromisoformat(r["last_updated"]),
            "is_valid_for_match": int(r["source_record_id"] not in critical and bool(fk) and bool(lk)),
        }
    return recs


def run_matching(recs):
    pairs, skipped = m.candidate_pairs(list(recs.values()))
    rows = []
    for a, b in sorted(pairs):
        score, parts = m.score_pair(recs[a], recs[b])
        rows.append({"record_id_a": a, "record_id_b": b, "total_score": score, "decision": m.decide(score),
                     "score_detail": json.dumps({k: f"{w:+g} ({why})" for k, (w, why) in parts.items()})})
    return pd.DataFrame(rows, columns=["record_id_a", "record_id_b", "total_score", "decision", "score_detail"]), skipped


def _pairs_by(groups: dict[str, list[str]]):
    return {tuple(sorted(p)) for ids in groups.values() for p in combinations(ids, 2)}


def evaluate(store: MPIStore, pairs_df: pd.DataFrame, truth: dict[str, str]) -> tuple[dict, pd.DataFrame]:
    """Pairwise precision / recall of MPI clusters against hidden ground truth."""
    by_person, by_mpi = {}, {}
    for rid, pid in truth.items():
        by_person.setdefault(pid, []).append(rid)
    for rid, mid in store.crosswalk.items():
        by_mpi.setdefault(mid, []).append(rid)
    T, P = _pairs_by(by_person), _pairs_by(by_mpi)
    tp, fp, fn = len(T & P), len(P - T), len(T - P)
    review = pairs_df[pairs_df.decision == "MANUAL_REVIEW"]
    metrics = {
        "source_records": len(store.records), "true_patients": len(by_person),
        "mpi_ids_created": len(by_mpi), "candidate_pairs_scored": len(pairs_df),
        "auto_merge_pairs": int((pairs_df.decision == "AUTO_MERGE").sum()),
        "manual_review_pairs": len(review),
        "review_pairs_that_are_true_matches": int(sum(truth[a] == truth[b] for a, b in zip(review.record_id_a, review.record_id_b))),
        "true_positive_links": tp, "false_positive_links (false merges / overlays)": fp,
        "false_negative_links (missed duplicates)": fn,
        "precision": round(tp / (tp + fp), 4) if tp + fp else 0,
        "recall": round(tp / (tp + fn), 4) if tp + fn else 0,
    }
    pr, rc = metrics["precision"], metrics["recall"]
    metrics["f1"] = round(2 * pr * rc / (pr + rc), 4) if pr + rc else 0
    lookup = {(a, b): (s, d) for a, b, s, d in pairs_df[["record_id_a", "record_id_b", "total_score", "decision"]].itertuples(index=False)}
    defects = [_defect(i, "False merge", a, b, store.records, lookup) for i, (a, b) in enumerate(sorted(P - T), 1)]
    defects += [_defect(len(defects) + i, "Missed duplicate", a, b, store.records, lookup) for i, (a, b) in enumerate(sorted(T - P), 1)]
    cols = ["defect_id", "defect_type", "severity", "record_id_a", "record_id_b", "match_score", "engine_decision", "root_cause", "status"]
    return metrics, pd.DataFrame(defects, columns=cols)


def _defect(n, kind, a, b, recs, lookup):
    ra, rb = recs[a], recs[b]
    score, decision = lookup.get((a, b), (None, "NOT_COMPARED"))
    if kind == "False merge":
        if score is None:
            cause = "Transitive link through a third record"
        elif not (ra["national_id"] and rb["national_id"]):
            cause = "Same surname/DOB/address; national ID missing on one side"
        else:
            cause = "Similar names and DOB outweighed ID mismatch"
        severity = "Critical"
    else:
        if decision == "NOT_COMPARED":
            cause = ("Record held back by critical DQ rule" if not (ra["is_valid_for_match"] and rb["is_valid_for_match"])
                     else "No shared blocking key (several fields changed)")
        elif decision == "MANUAL_REVIEW":
            cause = "Score in review band - awaiting data steward decision"
        else:
            cause = "Too many field differences (typos + moved address / ID error)"
        severity = "Medium" if decision == "MANUAL_REVIEW" else "High"
    return {"defect_id": f"DEF-{n:04d}", "defect_type": kind, "severity": severity, "record_id_a": a,
            "record_id_b": b, "match_score": score, "engine_decision": decision, "root_cause": cause, "status": "Open"}


def main():
    global PROFILE
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=PROFILES, default="synthetic")
    name = ap.parse_args().dataset
    PROFILE = dict(PROFILES[name], name=name)
    m.ID_LENGTH = PROFILE["id_len"]
    OUT.mkdir(exist_ok=True)
    db = OUT / f"mpi_{name}.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)

    raw = load_staging(con)
    exceptions = build_exception_log(con)
    recs = standardise(raw, exceptions)
    pd.DataFrame(recs.values()).to_sql("std_patient", con, if_exists="append", index=False)

    pairs_df, skipped = run_matching(recs)
    store = MPIStore(recs, RUN_TS)
    store.build_from_pairs(list(pairs_df.loc[pairs_df.decision == "AUTO_MERGE", ["record_id_a", "record_id_b"]]
                                .itertuples(index=False, name=None)))

    truth = pd.read_csv(DATA / PROFILE["truth"], dtype=str).set_index("source_record_id")["true_person_id"].to_dict()
    metrics_before, defects = evaluate(store, pairs_df, truth)

    # Steward step 1: unmerge every false merge (overlay) found in testing
    fixed = 0
    for d in defects[defects.defect_type == "False merge"].itertuples():
        mid = store.crosswalk[d.record_id_a]
        if mid != store.crosswalk[d.record_id_b]:
            continue
        majority = Counter(truth[r] for r in store.members(mid)).most_common(1)[0][0]
        for rid in (d.record_id_a, d.record_id_b):
            if truth[rid] != majority and len(store.members(store.crosswalk[rid])) > 1:
                store.unmerge(rid, "data_steward_01", f"{d.defect_id}: different patient - {d.root_cause}")
                fixed += 1
    defects.loc[defects.defect_type == "False merge", "status"] = "Closed - Unmerged"

    # Steward step 2: work the MANUAL_REVIEW queue.
    # SIMULATION: a real steward checks ID documents / calls the facility;
    # here the hidden ground truth stands in for that verified decision.
    review = pairs_df[pairs_df.decision == "MANUAL_REVIEW"]
    same = [truth[a] == truth[b] for a, b in zip(review.record_id_a, review.record_id_b)]
    for (a, b), ok in zip(zip(review.record_id_a, review.record_id_b), same):
        if ok and store.crosswalk[a] != store.crosswalk[b]:
            x, y = store.crosswalk[a], store.crosswalk[b]
            store.merge(min(x, y), max(x, y), "data_steward_01", f"Review pair {a}/{b} verified as same patient")
    pairs_df["steward_decision"] = None
    pairs_df.loc[review.index, "steward_decision"] = ["ACCEPTED" if s else "REJECTED" for s in same]
    accepted, rejected = sum(same), len(same) - sum(same)
    merged_now = defects.apply(lambda d: d.defect_type == "Missed duplicate"
                               and store.crosswalk[d.record_id_a] == store.crosswalk[d.record_id_b], axis=1)
    defects.loc[merged_now, "status"] = "Closed - Merged by steward"
    metrics_after, _ = evaluate(store, pairs_df, truth)

    # Persist + exports
    pairs_df.to_sql("match_pair", con, if_exists="append", index=False)
    crosswalk = pd.DataFrame([{"source_record_id": r, "mpi_id": mid, "linked_on": RUN_DATE.isoformat(),
                               "link_reason": "auto/steward"} for r, mid in store.crosswalk.items()])
    crosswalk.to_sql("mpi_crosswalk", con, if_exists="append", index=False)
    golden = pd.DataFrame(store.golden.values())
    golden.to_sql("mpi_golden_record", con, if_exists="append", index=False)
    audit = pd.DataFrame(store.audit)
    audit.to_sql("mpi_audit_log", con, if_exists="append", index=False)
    run_sql_file(con, "05_dq_kpis.sql")

    pbi = ROOT / "powerbi" / "data" / name
    pbi.mkdir(parents=True, exist_ok=True)
    exports = {"fact_dq_exception": exceptions, "dim_dq_rule": pd.read_sql_query("SELECT * FROM dq_rule", con),
               "fact_match_pair": pairs_df, "mpi_golden_record": golden, "mpi_crosswalk": crosswalk,
               "mpi_audit_log": audit, "defect_log": defects,
               "dq_by_source": pd.read_sql_query("SELECT * FROM vw_dq_by_source", con),
               "dq_summary_by_rule": pd.read_sql_query("SELECT * FROM vw_dq_summary_by_rule", con)}
    for n, df in exports.items():
        df.to_csv(pbi / f"{n}.csv", index=False)
    pd.DataFrame([{"metric": k, "engine_only": metrics_before[k], "after_steward_review": metrics_after[k]}
                  for k in metrics_before]).to_csv(pbi / "match_metrics.csv", index=False)

    write_report(raw, exceptions, pairs_df, metrics_before, metrics_after, defects, skipped, fixed, accepted, rejected)
    con.close()
    print((OUT / f"run_report_{name}.md").read_text())


def write_report(raw, ex, pairs, mb, ma, defects, skipped, fixed, accepted, rejected):
    n = PROFILE["name"]
    lines = [f"# MPI Data Quality Run Report - dataset: {n} - {RUN_DATE}", "",
             f"- Source records loaded: **{len(raw)}** from {raw.source_system.nunique()} source systems",
             f"- Data-quality exceptions raised: **{len(ex)}** (rules not applicable to this dataset: "
             f"{', '.join(PROFILE['skip_rules']) or 'none'})",
             f"- Candidate pairs scored: **{len(pairs)}** | blocks skipped as too large: {len(skipped)}", "",
             "## Exceptions by rule", "", "| Rule | Count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(ex.groupby("rule_id").size().to_dict().items())]
    lines += ["", "## Matching results (vs hidden ground truth)", "",
              "| Metric | Engine only | After steward review |", "|---|---|---|"]
    lines += [f"| {k} | {mb[k]} | {ma[k]} |" for k in mb]
    lines += ["", "## Steward actions", "", f"- False-merge records unmerged: **{fixed}**",
              f"- Review pairs accepted (merged): **{accepted}** | rejected: **{rejected}**", "",
              f"## Defects: {len(defects)} logged", ""]
    if len(defects):
        lines += ["| Type | Root cause | Status | Count |", "|---|---|---|---|"]
        for (t, c, st), k in defects.groupby(["defect_type", "root_cause", "status"]).size().items():
            lines.append(f"| {t} | {c} | {st} | {k} |")
    (OUT / f"run_report_{n}.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
