# MPI Data Quality Run Report - dataset: synthea - 2026-12-16

- Source records loaded: **2214** from 5 source systems
- Data-quality exceptions raised: **341** (rules not applicable to this dataset: DQ008, DQ012)
- Candidate pairs scored: **1573** | blocks skipped as too large: 0

## Exceptions by rule

| Rule | Count |
|---|---|
| DQ001 | 15 |
| DQ003 | 6 |
| DQ004 | 12 |
| DQ005 | 15 |
| DQ006 | 132 |
| DQ007 | 5 |
| DQ009 | 14 |
| DQ010 | 3 |
| DQ011 | 139 |

## Matching results (vs hidden ground truth)

| Metric | Engine only | After steward review |
|---|---|---|
| source_records | 2214 | 2214 |
| true_patients | 1171 | 1171 |
| mpi_ids_created | 1347 | 1200 |
| candidate_pairs_scored | 1573 | 1573 |
| auto_merge_pairs | 1219 | 1219 |
| manual_review_pairs | 278 | 278 |
| review_pairs_that_are_true_matches | 278 | 278 |
| true_positive_links | 1238 | 1507 |
| false_positive_links (false merges / overlays) | 0 | 0 |
| false_negative_links (missed duplicates) | 316 | 47 |
| precision | 1.0 | 1.0 |
| recall | 0.7967 | 0.9698 |
| f1 | 0.8868 | 0.9847 |

## Steward actions

- False-merge records unmerged: **0**
- Review pairs accepted (merged): **278** | rejected: **0**

## Defects: 316 logged

| Type | Root cause | Status | Count |
|---|---|---|---|
| Missed duplicate | Record held back by critical DQ rule | Open | 43 |
| Missed duplicate | Score in review band - awaiting data steward decision | Closed - Merged by steward | 266 |
| Missed duplicate | Too many field differences (typos + moved address / ID error) | Closed - Merged by steward | 3 |
| Missed duplicate | Too many field differences (typos + moved address / ID error) | Open | 4 |
