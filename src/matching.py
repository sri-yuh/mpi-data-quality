"""
Patient matching: standardisation, blocking, field comparison and scoring.

Approach (similar to Fellegi-Sunter probabilistic matching):
  1. Standardise each field (accents, case, spaces, transliteration, phone format).
  2. Blocking: only compare records that share a cheap key, so we avoid
     comparing every record with every other record (n^2).
  3. Compare fields with fuzzy similarity (Jaro-Winkler, Levenshtein, Soundex).
  4. Add field weights into one score. Agreement adds, disagreement subtracts.
  5. Thresholds decide: AUTO_MERGE / MANUAL_REVIEW / NON_MATCH.
"""
from __future__ import annotations
import re
import unicodedata
from datetime import date
from itertools import combinations

# ---------- configuration (tune with test results, keep under change control) ----------
AUTO_MERGE_THRESHOLD = 65
REVIEW_THRESHOLD = 45
MAX_BLOCK_SIZE = 50  # very large blocks are skipped and reported (usually a bad key)
ID_LENGTH = 11       # 11 = Qatar-style synthetic ID, 7 = Febrl soc_sec_id, 9 = Synthea SSN (set by pipeline)

NAME_CANON = {  # transliteration / spelling variants -> one key
    "MOHAMED": "MOHAMMED", "MUHAMMAD": "MOHAMMED", "MOHAMMAD": "MOHAMMED", "MOHD": "MOHAMMED",
    "AHMAD": "AHMED", "YOUSUF": "YOUSEF", "YUSUF": "YOUSEF", "FATMA": "FATIMA", "FATHIMA": "FATIMA",
    "AYESHA": "AISHA", "AYSHA": "AISHA", "MARYAM": "MARIAM", "MIRIAM": "MARIAM",
    "NORA": "NOORA", "NOURA": "NOORA", "ABDULLA": "ABDULLAH", "HASAN": "HASSAN", "HODA": "HUDA",
}
PLACEHOLDER_NAMES = {"TEST", "DUMMY", "UNKNOWN", "XXX", "BABY", "PATIENT"}


# ---------- standardisation ----------
def strip_accents(s: str) -> str:
    """José -> Jose, Gómez -> Gomez (common cause of missed matches between systems)."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def name_key(name: str | None, is_last: bool = False) -> str:
    if not name:
        return ""
    s = re.sub(r"[^A-Z ]", " ", strip_accents(name).upper())
    s = re.sub(r"\s+", " ", s).strip()
    if is_last:
        s = re.sub(r"^AL\s?", "", s)  # Al-Thani / Al Thani / AlThani -> THANI
    s = s.replace(" ", "")
    return NAME_CANON.get(s, s)


def clean_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", str(phone))
    if digits.startswith("00974"):
        digits = digits[5:]
    elif digits.startswith("974") and len(digits) == 11:
        digits = digits[3:]
    return digits if len(digits) == 8 else None


def clean_gender(g: str | None) -> str | None:
    g = (g or "").strip().upper()
    return {"M": "M", "MALE": "M", "F": "F", "FEMALE": "F"}.get(g)


def clean_national_id(nid) -> str | None:
    if nid is None or isinstance(nid, float):
        return None
    s = re.sub(r"\D", "", str(nid))
    return s if len(s) == ID_LENGTH else None


def clean_dob(d: str | None, today: date) -> date | None:
    try:
        v = date.fromisoformat(str(d)[:10])
    except (TypeError, ValueError):
        return None
    return v if date(1900, 1, 1) <= v <= today else None


# ---------- similarity functions ----------
def soundex(s: str) -> str:
    s = re.sub(r"[^A-Z]", "", (s or "").upper())
    if not s:
        return ""
    codes = {**dict.fromkeys("BFPV", "1"), **dict.fromkeys("CGJKQSXZ", "2"), **dict.fromkeys("DT", "3"),
             "L": "4", **dict.fromkeys("MN", "5"), "R": "6"}
    out, prev = s[0], codes.get(s[0], "")
    for ch in s[1:]:
        c = codes.get(ch, "")
        if c and c != prev:
            out += c
        if ch not in "HW":
            prev = c
    return (out + "000")[:4]


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def jaro_winkler(a: str, b: str, p: float = 0.1) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    window = max(max(len(a), len(b)) // 2 - 1, 0)
    a_flags, b_flags = [False] * len(a), [False] * len(b)
    matches = 0
    for i, ch in enumerate(a):
        lo, hi = max(0, i - window), min(i + window + 1, len(b))
        for j in range(lo, hi):
            if not b_flags[j] and b[j] == ch:
                a_flags[i] = b_flags[j] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    a_m = [c for c, f in zip(a, a_flags) if f]
    b_m = [c for c, f in zip(b, b_flags) if f]
    transpositions = sum(x != y for x, y in zip(a_m, b_m)) / 2
    jaro = (matches / len(a) + matches / len(b) + (matches - transpositions) / matches) / 3
    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return jaro + prefix * p * (1 - jaro)


# ---------- field comparisons -> weights ----------
def _name_weight(a: str, b: str) -> tuple[float, str]:
    if not a or not b:
        return 0, "missing"
    sim = jaro_winkler(a, b)
    if sim >= 0.95:
        return 15, f"jw={sim:.2f}"
    if sim >= 0.88:
        return 10, f"jw={sim:.2f}"
    if sim >= 0.80:
        return 4, f"jw={sim:.2f}"
    return -10, f"jw={sim:.2f}"


def _dob_weight(a: date | None, b: date | None) -> tuple[float, str]:
    if a is None or b is None:
        return 0, "missing"
    if a == b:
        return 20, "exact"
    if a.year == b.year and a.month == b.day and a.day == b.month:
        return 12, "day/month swapped"
    if abs((a - b).days) == 1:
        return 10, "1 day apart"
    return -15, "different"


def _nid_weight(a: str | None, b: str | None) -> tuple[float, str]:
    if not a or not b:
        return 0, "missing"
    if a == b:
        return 35, "exact"
    if levenshtein(a, b) == 1:
        return 15, "1 digit diff"
    return -25, "different"


def score_pair(r1: dict, r2: dict) -> tuple[float, dict]:
    parts = {
        "national_id": _nid_weight(r1["national_id"], r2["national_id"]),
        "dob": _dob_weight(r1["dob"], r2["dob"]),
        "first_name": _name_weight(r1["first_name_key"], r2["first_name_key"]),
        "last_name": _name_weight(r1["last_name_key"], r2["last_name_key"]),
    }
    if r1["gender"] and r2["gender"]:
        parts["gender"] = (5, "same") if r1["gender"] == r2["gender"] else (-10, "different")
    else:
        parts["gender"] = (0, "missing")
    parts["phone"] = (10, "same") if r1["phone"] and r1["phone"] == r2["phone"] else (0, "no match")
    same_addr = bool(r1["address_street"]) and r1["address_zone"] == r2["address_zone"] \
        and r1["address_street"] == r2["address_street"]
    parts["address"] = (5, "same") if same_addr else (0, "no match")
    return sum(w for w, _ in parts.values()), parts


def decide(score: float) -> str:
    if score >= AUTO_MERGE_THRESHOLD:
        return "AUTO_MERGE"
    if score >= REVIEW_THRESHOLD:
        return "MANUAL_REVIEW"
    return "NON_MATCH"


# ---------- blocking ----------
def blocking_keys(r: dict) -> list[str]:
    keys = []
    if r["national_id"]:
        keys.append("NID:" + r["national_id"])
    if r["dob"] is not None:
        keys.append(f"SDX_YR:{r['last_soundex']}:{r['dob'].year}")
        keys.append(f"FN_DOB:{r['first_name_key']}:{r['dob'].isoformat()}")
    if r["phone"]:
        keys.append("PH:" + r["phone"])
    if r.get("address_street") and r.get("address_zone"):
        keys.append("ADDR:" + str(r["address_street"]).upper() + ":" + str(r["address_zone"]).upper())
    return keys


def candidate_pairs(records: list[dict]) -> tuple[set[tuple[str, str]], list[str]]:
    blocks: dict[str, list[str]] = {}
    for r in records:
        if not r["is_valid_for_match"]:
            continue
        for k in blocking_keys(r):
            blocks.setdefault(k, []).append(r["source_record_id"])
    pairs, skipped = set(), []
    for k, ids in blocks.items():
        if len(ids) > MAX_BLOCK_SIZE:
            skipped.append(f"{k} ({len(ids)} records)")
            continue
        for a, b in combinations(sorted(ids), 2):
            pairs.add((a, b))
    return pairs, skipped
