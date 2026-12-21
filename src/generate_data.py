"""
Generate a SYNTHETIC patient demographics dataset for MPI testing, and hold the
error-injection rules reused by load_public_data.py for Synthea.

No real patient data is used. The script creates "true" people, then creates
several source records per person (as if they registered at different
facilities) and adds realistic errors: typos, transliteration variants,
swapped day/month, missing IDs, phone formatting, and invalid values.

A hidden ground-truth file (true_person_id) is saved separately so we can
measure matching precision and recall.
"""
import random
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

SEED = 42
N_PEOPLE = 1500
DATA_DIR = Path(__file__).resolve().parents[1] / "data"

FIRST_M = ["Mohammed", "Ahmed", "Ali", "Omar", "Khalid", "Yousef", "Hamad", "Abdullah",
           "Rahul", "Arjun", "Suresh", "John", "Michael", "Faisal", "Hassan", "Ibrahim",
           "Tariq", "Nasser", "Vikram", "Joseph", "Salman", "Rashid", "Kiran", "David"]
FIRST_F = ["Fatima", "Aisha", "Mariam", "Noora", "Sara", "Hessa", "Layla", "Priya",
           "Anjali", "Sriya", "Maria", "Grace", "Reem", "Dana", "Lulwa", "Shaikha",
           "Divya", "Anna", "Huda", "Amal", "Meera", "Rania", "Leena", "Sophia"]
LAST = ["Al-Thani", "Al-Kuwari", "Al-Marri", "Al-Sulaiti", "Al-Mannai", "Al-Hajri",
        "Al-Naimi", "Al-Emadi", "Khan", "Sharma", "Reddy", "Nair", "Fernandes",
        "Thomas", "Hassan", "Ibrahim", "Abdullah", "Mathew", "Pillai", "Rahman",
        "Al-Kaabi", "Al-Obaidli", "Menon", "Joseph", "Siddiqui", "Qureshi"]
ZONES = ["Al Rayyan", "Doha", "Al Wakrah", "Al Khor", "Umm Salal", "Al Daayen", "Lusail", "Al Shamal"]
STREETS = ["Street 12", "Street 340", "Al Waab St", "Salwa Rd", "C Ring Rd", "Al Sadd St", "Street 905"]

VARIANTS = {
    "Mohammed": ["Mohamed", "Muhammad", "Mohammad", "Mohd"],
    "Ahmed": ["Ahmad"], "Yousef": ["Yousuf", "Yusuf"], "Fatima": ["Fatma", "Fathima"],
    "Aisha": ["Ayesha", "Aysha"], "Mariam": ["Maryam", "Miriam"], "Noora": ["Nora", "Noura"],
    "Abdullah": ["Abdulla"], "Al-Thani": ["Al Thani", "AlThani"], "Al-Kuwari": ["Al Kuwari", "Kuwari"],
    "Al-Marri": ["Al Marri", "Almarri"], "Hassan": ["Hasan"], "Huda": ["Hoda"],
}

SOURCES = {"NATIONAL_REG": 1, "HOSPITAL_A": 2, "HOSPITAL_B": 2, "CLINIC_C": 3, "LAB_D": 4}


def typo(s: str, rng: random.Random) -> str:
    if not s or len(s) < 4:
        return s
    i = rng.randrange(1, len(s) - 1)
    op = rng.choice(["swap", "drop", "dup", "sub"])
    if op == "swap":
        return s[:i] + s[i + 1] + s[i] + s[i + 2:]
    if op == "drop":
        return s[:i] + s[i + 1:]
    if op == "dup":
        return s[:i] + s[i] + s[i:]
    return s[:i] + rng.choice("aeiou") + s[i + 1:]


def make_qid(dob: date, rng: random.Random) -> str:
    century = "2" if dob.year < 2000 else "3"
    return century + f"{dob.year % 100:02d}" + "".join(rng.choice("0123456789") for _ in range(8))


def make_people(rng: random.Random) -> list[dict]:
    people = []
    for pid in range(1, N_PEOPLE + 1):
        gender = rng.choice(["M", "F"])
        dob = date(1940, 1, 1) + timedelta(days=rng.randrange(0, 365 * 84))
        people.append({
            "true_person_id": f"P{pid:05d}",
            "first_name": rng.choice(FIRST_M if gender == "M" else FIRST_F),
            "last_name": rng.choice(LAST), "gender": gender, "dob": dob,
            "qid": make_qid(dob, rng),
            "phone": "".join(rng.choice("3567") if k == 0 else rng.choice("0123456789") for k in range(8)),
            "zone": rng.choice(ZONES), "street": rng.choice(STREETS),
        })
    return people


def corrupt(rec: dict, rng: random.Random, zones=ZONES, streets=STREETS) -> dict:
    """Apply 0-3 realistic data-entry problems to a duplicate record."""
    r = dict(rec)
    for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
        e = rng.choice(["variant", "typo_first", "typo_last", "dob_swap", "dob_off", "no_qid",
                        "phone_fmt", "new_phone", "case", "move", "qid_typo"])
        if e == "variant":
            for f in ("first_name", "last_name"):
                if r[f] in VARIANTS:
                    r[f] = rng.choice(VARIANTS[r[f]])
        elif e == "typo_first":
            r["first_name"] = typo(r["first_name"], rng)
        elif e == "typo_last":
            r["last_name"] = typo(r["last_name"], rng)
        elif e == "dob_swap" and r["dob"].day <= 12:
            r["dob"] = date(r["dob"].year, r["dob"].day, r["dob"].month)
        elif e == "dob_off":
            r["dob"] = r["dob"] + timedelta(days=rng.choice([-1, 1]))
        elif e == "no_qid":
            r["qid"] = None
        elif e == "qid_typo" and r["qid"]:
            i = rng.randrange(1, len(r["qid"]))
            r["qid"] = r["qid"][:i] + rng.choice("0123456789") + r["qid"][i + 1:]
        elif e == "phone_fmt" and r["phone"]:
            r["phone"] = rng.choice([f"+974 {r['phone'][:4]} {r['phone'][4:]}", f"00974{r['phone']}",
                                     f"{r['phone'][:4]}-{r['phone'][4:]}"])
        elif e == "new_phone" and r["phone"]:
            r["phone"] = "".join(rng.choice("3567") if k == 0 else rng.choice("0123456789") for k in range(8))
        elif e == "case" and r["first_name"] and r["last_name"]:
            r["first_name"] = "  " + r["first_name"].upper()
            r["last_name"] = r["last_name"].lower() + " "
        elif e == "move":
            r["zone"], r["street"] = rng.choice(zones), rng.choice(streets)
    return r


def inject_invalid(r: dict, rng: random.Random) -> dict:
    """Inject data-quality defects that the SQL validation rules must catch."""
    e = rng.choice(["future_dob", "bad_gender", "short_qid", "blank_name", "bad_phone", "old_dob", "placeholder"])
    if e == "future_dob":
        r["dob"] = date(2027, rng.randint(1, 12), rng.randint(1, 28))
    elif e == "bad_gender":
        r["gender"] = rng.choice(["X", "", "Unknown", "1"])
    elif e == "short_qid" and r["qid"]:
        r["qid"] = r["qid"][:-2]
    elif e == "blank_name":
        r["first_name"] = ""
    elif e == "bad_phone" and r["phone"]:
        r["phone"] = "12345"
    elif e == "old_dob":
        r["dob"] = date(1890, 1, 1)
    elif e == "placeholder":
        r["first_name"], r["last_name"] = "TEST", "PATIENT"
    return r


def _row(rid, src, mrn, r, start, rng):
    return {"source_record_id": f"R{rid:06d}", "source_system": src, "local_mrn": mrn,
            "first_name": r["first_name"], "last_name": r["last_name"], "gender": r["gender"],
            "dob": r["dob"].isoformat(), "national_id": r["qid"], "phone": r["phone"],
            "address_street": r["street"], "address_zone": r["zone"],
            "last_updated": (start + timedelta(days=rng.randrange(0, 1400))).isoformat(),
            "true_person_id": r["true_person_id"]}


def main() -> None:
    rng = random.Random(SEED)
    DATA_DIR.mkdir(exist_ok=True)
    people = make_people(rng)
    rows, rid, start = [], 1, date(2023, 1, 1)
    for p in people:
        n_records = rng.choices([1, 2, 3, 4], weights=[45, 30, 17, 8])[0]
        for k, src in enumerate(rng.sample(list(SOURCES), n_records)):
            r = dict(p) if k == 0 else corrupt(p, rng)
            if rng.random() < 0.04:
                r = inject_invalid(r, rng)
            rows.append(_row(rid, src, f"{src[:3]}-{rng.randint(100000, 999999)}", r, start, rng))
            rid += 1
    # Same family / same name but DIFFERENT people (false-merge prevention test)
    for _ in range(40):
        p = rng.choice(people)
        twin = dict(p, first_name=rng.choice(FIRST_M if p["gender"] == "M" else FIRST_F),
                    qid=make_qid(p["dob"], rng), true_person_id=f"T{rid:05d}")
        rows.append(_row(rid, rng.choice(list(SOURCES)), f"TWN-{rng.randint(100000, 999999)}", twin, start, rng))
        rid += 1
    # HARD twins: same surname, DOB, gender, phone and address, near-identical first name,
    # no national ID. This is the classic "overlay" risk an MPI must catch.
    for _ in range(12):
        p = rng.choice(people)
        twin = dict(p, first_name=typo(p["first_name"], rng), qid=None, true_person_id=f"H{rid:05d}")
        rows.append(_row(rid, rng.choice(["CLINIC_C", "LAB_D"]), f"TWN-{rng.randint(100000, 999999)}", twin, start, rng))
        rid += 1

    df = pd.DataFrame(rows).sample(frac=1, random_state=SEED).reset_index(drop=True)
    df.drop(columns="true_person_id").to_csv(DATA_DIR / "patient_records_raw.csv", index=False)
    df[["source_record_id", "true_person_id"]].to_csv(DATA_DIR / "ground_truth.csv", index=False)
    pd.DataFrame([{"source_system": s, "trust_rank": t} for s, t in SOURCES.items()]).to_csv(
        DATA_DIR / "source_trust.csv", index=False)
    print(f"Generated {len(df)} source records for {df.true_person_id.nunique()} real people -> {DATA_DIR}")


if __name__ == "__main__":
    main()
