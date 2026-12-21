# MPI Data Quality Run Report - dataset: synthetic - 2026-12-16

- Source records loaded: **2875** from 5 source systems
- Data-quality exceptions raised: **484** (rules not applicable to this dataset: none)
- Candidate pairs scored: **25084** | blocks skipped as too large: 29

## Exceptions by rule

| Rule | Count |
|---|---|
| DQ001 | 18 |
| DQ003 | 23 |
| DQ004 | 17 |
| DQ005 | 20 |
| DQ006 | 179 |
| DQ007 | 13 |
| DQ008 | 18 |
| DQ009 | 12 |
| DQ011 | 162 |
| DQ012 | 22 |

## Matching results (vs hidden ground truth)

| Metric | Engine only | After steward review |
|---|---|---|
| source_records | 2875 | 2875 |
| true_patients | 1552 | 1552 |
| mpi_ids_created | 1644 | 1592 |
| candidate_pairs_scored | 25084 | 25084 |
| auto_merge_pairs | 1718 | 1718 |
| manual_review_pairs | 162 | 162 |
| review_pairs_that_are_true_matches | 152 | 152 |
| true_positive_links | 1747 | 1862 |
| false_positive_links (false merges / overlays) | 20 | 0 |
| false_negative_links (missed duplicates) | 191 | 76 |
| precision | 0.9887 | 1.0 |
| recall | 0.9014 | 0.9608 |
| f1 | 0.943 | 0.98 |

## Steward actions

- False-merge records unmerged: **12**
- Review pairs accepted (merged): **152** | rejected: **10**

## Defects: 211 logged

| Type | Root cause | Status | Count |
|---|---|---|---|
| False merge | Same surname/DOB/address; national ID missing on one side | Closed - Unmerged | 20 |
| Missed duplicate | No shared blocking key (several fields changed) | Closed - Merged by steward | 1 |
| Missed duplicate | Record held back by critical DQ rule | Open | 72 |
| Missed duplicate | Score in review band - awaiting data steward decision | Closed - Merged by steward | 108 |
| Missed duplicate | Too many field differences (typos + moved address / ID error) | Closed - Merged by steward | 6 |
| Missed duplicate | Too many field differences (typos + moved address / ID error) | Open | 4 |
