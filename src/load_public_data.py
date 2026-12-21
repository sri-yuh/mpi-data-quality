"""
Load PUBLIC, citable datasets into the MPI pipeline's standard format.

1) SYNTHEA (used in the published results)
   Synthetic patient generator by The MITRE Corporation (Apache-2.0).
   https://synthetichealth.github.io/synthea/  -> Downloads -> sample CSV
   Copy patients.csv to data/external/synthea/patients.csv
   Synthea has ONE clean record per patient, so this loader simulates the
   same patient registering at several facilities and applies the documented
   error rules in src/generate_data.py (corrupt / inject_invalid).
   Ground truth = Synthea's patient Id, so accuracy is measured objectively.

2) FEBRL 3 (record-linkage research benchmark with built-in duplicates)
   Australian National University (Peter Christen) with NSW Department of Health.
   Shipped in the `recordlinkage` package: https://github.com/J535D165/recordlinkage
   pip install recordlinkage   (or place dataset3.csv in data/external/febrl/)

Usage:
   python src/load_public_data.py synthea      (or febrl)
   python src/mpi_pipeline.py --dataset synthea
"""
from __future__ import annotations
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXT = DATA / "external"
SEED = 42
DUP_SOURCES = ["HOSPITAL_A", "HOSPITAL_B", "CLINIC_C", "LAB_D"]


def _save(name, rows, truth):
    rows.to_csv(DATA / f"{name}_records.csv", index=False)
    truth.to_csv(DATA / f"{name}_ground_truth.csv", index=False)
    print(f"{name}: {len(rows)} records, {truth.true_person_id.nunique()} real people -> data/{name}_records.csv")


def load_synthea() -> None:
    sys.path.insert(0, str(Path(__file__).parent))
    from generate_data import corrupt, inject_invalid
    path = EXT / "synthea" / "patients.csv"
    if not path.exists():
        sys.exit(f"Download the Synthea sample CSV and copy patients.csv to {path}")
    p = pd.read_csv(path, dtype=str, keep_default_na=False)
    rng = random.Random(SEED)
    strip_digits = lambda s: re.sub(r"\d+", "", s or "").strip()   # Synthea names look like 'Jose871'
    cities = sorted(p.CITY.unique())
    streets = sorted(p.ADDRESS.unique())
    rows, truth, rid = [], [], 1
    start = date(2023, 1, 1)
    srcs = ["NATIONAL_REG"] + DUP_SOURCES
    for r in p.to_dict("records"):
        base = {"first_name": strip_digits(r["FIRST"]), "last_name": strip_digits(r["LAST"]),
                "gender": r["GENDER"], "dob": date.fromisoformat(r["BIRTHDATE"][:10]),
                "qid": re.sub(r"\D", "", r["SSN"]) or None, "phone": None,
                "street": r["ADDRESS"], "zone": r["CITY"]}
        n = rng.choices([1, 2, 3, 4], weights=[45, 30, 17, 8])[0]
        for k, src in enumerate(rng.sample(srcs, n)):
            rec = dict(base) if k == 0 else corrupt(base, rng, zones=cities, streets=streets)
            if rng.random() < 0.04:
                rec = inject_invalid(rec, rng)
            sid = f"S{rid:06d}"
            rows.append({"source_record_id": sid, "source_system": src,
                         "local_mrn": f"{src[:3]}-{rng.randint(100000, 999999)}",
                         "first_name": rec["first_name"], "last_name": rec["last_name"], "gender": rec["gender"],
                         "dob": rec["dob"].isoformat(), "national_id": rec["qid"], "phone": None,
                         "address_street": rec["street"], "address_zone": rec["zone"],
                         "last_updated": (start + timedelta(days=rng.randrange(0, 1400))).isoformat()})
            truth.append({"source_record_id": sid, "true_person_id": r["Id"]})
            rid += 1
    rows = pd.DataFrame(rows).sample(frac=1, random_state=SEED).reset_index(drop=True)
    _save("synthea", rows, pd.DataFrame(truth))


def _iso_dob(v) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = re.sub(r"\D", "", str(v))
    if len(s) == 8:
        try:
            return date(int(s[:4]), int(s[4:6]), int(s[6:])).isoformat()
        except ValueError:
            return str(v)
    return str(v)


def load_febrl() -> None:
    try:
        from recordlinkage.datasets import load_febrl3
        df = load_febrl3().reset_index()
    except ImportError:
        path = EXT / "febrl" / "dataset3.csv"
        if not path.exists():
            sys.exit(f"pip install recordlinkage  (or place dataset3.csv at {path})")
        df = pd.read_csv(path, skipinitialspace=True, dtype=str)
    df = df.astype(object).where(df.notna(), None)
    rng, start, rows, truth = random.Random(SEED), date(2023, 1, 1), [], []
    for i, r in enumerate(df.itertuples(index=False), 1):
        m = re.match(r"rec-(\d+)-(org|dup)", str(r.rec_id).strip())
        # ASSUMPTION: Febrl has no source system; originals = national register.
        src = "NATIONAL_REG" if m.group(2) == "org" else rng.choice(DUP_SOURCES)
        rid = f"F{i:06d}"
        rows.append({"source_record_id": rid, "source_system": src, "local_mrn": r.rec_id,
                     "first_name": r.given_name, "last_name": r.surname, "gender": None,
                     "dob": _iso_dob(r.date_of_birth), "national_id": r.soc_sec_id, "phone": None,
                     "address_street": " ".join(str(x).strip() for x in (r.street_number, r.address_1) if x) or None,
                     "address_zone": r.suburb,
                     "last_updated": (start + timedelta(days=rng.randrange(0, 1400))).isoformat()})
        truth.append({"source_record_id": rid, "true_person_id": f"FEBRL-{m.group(1)}"})
    _save("febrl", pd.DataFrame(rows), pd.DataFrame(truth))


if __name__ == "__main__":
    {"febrl": load_febrl, "synthea": load_synthea}[sys.argv[1] if len(sys.argv) > 1 else "synthea"]()
