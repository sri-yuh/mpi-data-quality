# Master Patient Index (MPI) Data Quality & Deduplication Engine

An end-to-end **MPI data-quality** project using **SQL, Python and Power BI**, run on **public synthetic patient data from Synthea (MITRE)**. The pipeline:

- validates and cleanses patient demographics with repeatable **SQL data-quality checks**
- logs every failure in an **exception log** (owner, status, root cause, corrective action)
- finds duplicate patients with **patient matching**: blocking, then fuzzy/probabilistic scoring
- builds one **golden record** per patient with **survivorship rules** and field-level lineage
- supports data-steward **merge / unmerge** with a full **audit trail**
- measures accuracy against ground truth and records every mistake in a **defect log** with root cause
- exports tables for a **Power BI** data-quality dashboard

> No real patient data is used. Synthea data is synthetic and free to use (Apache-2.0).

---

## Data sources

| Dataset | Source | Role in the project |
|---|---|---|
| **Synthea** (main) | [Synthea, The MITRE Corporation](https://synthetichealth.github.io/synthea/) (Apache-2.0); 100-patient sample CSV download, `patients.csv` = 1,171 patients | Realistic patient demographics. Synthea has one clean record per patient, so `src/load_public_data.py` simulates each patient registering at 1-4 facilities and applies documented error rules (typos, missing SSN, day/month swaps, moved address, test records, invalid values). Ground truth = Synthea patient `Id`. |
| **Stress test** | `src/generate_data.py` (this repo) | Qatar-style demographics (Arabic name transliterations, 11-digit ID, +974 phones) **plus hard twins**: same surname, DOB, phone and address with no ID. Synthea has no such cases, so this dataset tests overlay (false-merge) prevention. |
| FEBRL 3 (optional) | ANU / NSW Health benchmark via [`recordlinkage`](https://github.com/J535D165/recordlinkage) | Record-linkage research benchmark. `pip install recordlinkage`, then `python src/load_public_data.py febrl`. |

**Citation:** Walonoski J. et al. *Synthea: An approach, method, and software mechanism for generating synthetic patients and the synthetic electronic health care record.* JAMIA 25(3), 2018.

---

## Results

### Synthea (2,214 source records, 1,171 real patients, 5 source systems)
| Metric | Engine only | After simulated steward review* |
|---|---|---|
| Match precision | 100% | **100%** |
| Match recall | 79.7% | **97.0%** |
| False merges (overlays) | 0 | 0 |
| Pairs sent to manual review | 278 | 278 accepted |
| DQ exceptions raised | 341 | |

### Stress test (2,875 records, 1,552 people, including twins)
| Metric | Engine only | After simulated steward review* |
|---|---|---|
| Match precision | 98.9% | **100%** |
| Match recall | 90.1% | **96.1%** |
| False merges (overlays) | 20 pair links | **0** (12 records unmerged) |

\*The steward review is simulated: decisions come from the ground truth, so these figures are a best case that assumes every review is correct. The engine-only column is the measured matching performance.

### Threshold tuning (`src/threshold_sweep.py`)
| Auto-merge threshold | Synthea recall | Synthea false links | Stress-test recall | Stress-test false links |
|---|---|---|---|---|
| 50 | 96.9% | 0 | 95.4% | 20 |
| 60 | 91.8% | 0 | 93.7% | 20 |
| **65 (chosen)** | 79.7% | 0 | 90.1% | 20 |
| 75 | 76.2% | 0 | 76.9% | 0 |

**Decision:** On Synthea alone, a lower threshold looks safe. It isn't, because Synthea contains no twins or shared-household records. On the stress test, lowering the threshold to 45 nearly doubles false merges (20 to 38 links). On the stress test, 70 would halve false links (20 to 10) and 75 would remove them, at the cost of recall (87.9% and 76.9%). The threshold is currently **65**, a trade-off that favours recall and accepts those 20 false links until the twin rule is added, with a **45-64 manual-review band**. Recall is recovered by human review, not by riskier auto-merging. The remaining 20 false links all come from one pattern (twins with no ID), and a rule change for that is proposed in `docs/Root_Cause_Analysis.md`.

Why Synthea's engine-only recall is lower: Synthea has **no phone numbers**, so a duplicate that is missing its SSN can score at most 60. That is below auto-merge, so it goes to review by design.

---

## How it works
```
patients.csv (Synthea) -> load_public_data.py (simulate multi-facility registrations + errors)
        |
[1] Staging (SQLite) -> [2] SQL DQ checks (12 rules) -> dq_exception log
        |
[3] Standardise: accents (José -> Jose), trim, proper-case, transliteration map,
    "Al-" prefix, phone (+974/00974), valid gender & DOB, ID length check
        |
[4] Blocking: ID | surname Soundex + birth year | first name + DOB | phone | address
        |
[5] Scoring:  ID +35 / -25 (1-digit typo +15)   DOB +20 (swap +12, 1-day +10) / -15
              names Jaro-Winkler +15 .. -10      gender +5 / -10   phone +10   address +5
        |
[6] >= 65 AUTO_MERGE | 45-64 MANUAL_REVIEW | < 45 NON_MATCH
        |
[7] Union-find clustering -> MPI ID -> survivorship golden record (+ lineage)
        |
[8] Evaluate vs ground truth -> defect log -> steward unmerge + review queue -> audit log
        |
[9] CSV exports for Power BI + output/run_report_<dataset>.md
```

### Survivorship rules
| Field | Rule |
|---|---|
| First / last name | Most trusted source (National Register > Hospital > Clinic > Lab), then most recent. Placeholder names never survive. |
| DOB, gender | Most frequent valid value; tie broken by source trust |
| National ID / SSN | Valid value from most trusted source |
| Phone, address | Most recently updated record |

### Data-quality rules
| ID | Rule | Dimension | Severity |
|---|---|---|---|
| DQ001-002 | First / last name missing | Completeness | High |
| DQ003 | DOB in the future | Validity | Critical |
| DQ004 | DOB before 1900 | Validity | High |
| DQ005 | Invalid gender code | Validity | Medium |
| DQ006 | National ID missing | Completeness | Medium |
| DQ007 | National ID wrong length / non-digits | Validity | High |
| DQ008 | Phone invalid (not applicable to Synthea) | Validity | Low |
| DQ009 | Test / placeholder patient | Validity | Critical |
| DQ010 | Same ID on clearly different people | Uniqueness | Critical |
| DQ011 | Untrimmed / non-standard case | Consistency | Low |
| DQ012 | ID birth-year digits vs DOB (Qatar-style ID only) | Consistency | Medium |

---

## Run it
```bash
pip install -r requirements.txt
# put Synthea patients.csv in data/external/synthea/
python src/load_public_data.py synthea
python src/mpi_pipeline.py --dataset synthea
python src/threshold_sweep.py --dataset synthea

python src/generate_data.py                 # stress-test dataset
python src/mpi_pipeline.py --dataset synthetic
python -m pytest -q                         # 20 tests
```
Outputs: `output/run_report_<dataset>.md`, `output/mpi_<dataset>.db` (SQLite, query it with `sql/04_profiling_and_duplicates.sql`), `powerbi/data/<dataset>/*.csv`.

## Repository structure
```
src/   load_public_data.py, generate_data.py, matching.py, survivorship.py,
       mpi_store.py, mpi_pipeline.py, threshold_sweep.py
sql/   01_schema, 02_dq_rules, 03_dq_checks, 04_profiling_and_duplicates, 05_dq_kpis
tests/ 20 pytest cases (TC-01..TC-20)
docs/  SOP_MPI_Data_Quality.md, Test_Cases_and_Traceability.md, Root_Cause_Analysis.md
powerbi/ Dashboard_Build_Guide.md + data/<dataset>/ CSVs
```

## Design notes and limitations
- **False merges are treated as worse than missed duplicates.** An overlay mixes two patients' clinical histories, which is a safety risk.
- **Raw data is never overwritten.** Every merge and unmerge is logged with the previous MPI ID, so any change can be reversed.
- **Simulated parts (stated honestly):** the duplicate registrations and errors are generated from Synthea patients using documented rules, not observed in a real hospital. The steward review decisions use ground truth in place of a human check. The exception statuses and dates are simulated to feed the dashboard.
- The SQL is ANSI-style and runs on SQLite. Comments show the PostgreSQL and SQL Server equivalents where syntax differs.
