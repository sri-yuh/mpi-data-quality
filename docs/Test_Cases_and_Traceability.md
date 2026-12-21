# Test Cases and Requirements Traceability

## Requirements
| Req ID | Requirement |
|---|---|
| REQ-01 | Standardise names, ID, phone, gender and DOB before matching |
| REQ-02 | Detect duplicate patients even when the national ID / SSN is missing |
| REQ-03 | Detect common data-entry errors (typos, day/month swap, transliteration, accents) |
| REQ-04 | Never auto-merge different people (prevent overlays) |
| REQ-05 | Send uncertain pairs to manual review |
| REQ-06 | Build a golden record using documented survivorship rules |
| REQ-07 | Support merge and unmerge with a full audit trail |
| REQ-08 | Keep records failing critical DQ rules out of matching |

## Unit tests (pytest)
| Test | Description | Requirement | Result |
|---|---|---|---|
| TC-01 | Transliteration variants and accents share one key | REQ-01, REQ-03 | Pass |
| TC-02 | "Al-" prefix removed from surname | REQ-01 | Pass |
| TC-03 | Phone formats cleaned to 8 digits | REQ-01 | Pass |
| TC-04 | Future / pre-1900 DOB and bad gender rejected | REQ-01 | Pass |
| TC-05 | Soundex correct | REQ-03 | Pass |
| TC-06 | Levenshtein correct | REQ-03 | Pass |
| TC-07 | Jaro-Winkler high for typo, low for different name | REQ-03 | Pass |
| TC-08 | Identical records auto-merge | REQ-02 | Pass |
| TC-09 | Missing ID, everything else same: auto-merge | REQ-02 | Pass |
| TC-10 | Day/month swap detected | REQ-03 | Pass |
| TC-11 | Sibling in the same household not merged | REQ-04 | Pass |
| TC-12 | New phone + address + typo goes to review | REQ-05 | Pass |
| TC-13 | Blocking finds pair without shared ID | REQ-02 | Pass |
| TC-14 | Critical-DQ records not matched | REQ-08 | Pass |
| TC-15 | Name survives from most trusted source | REQ-06 | Pass |
| TC-16 | Phone survives from most recent record | REQ-06 | Pass |
| TC-17 | Placeholder name never survives | REQ-06 | Pass |
| TC-18 | DOB majority vote | REQ-06 | Pass |
| TC-19 | Unmerge splits record, rebuilds golden record, writes audit row | REQ-07 | Pass |
| TC-20 | Merge after unmerge; single-record unmerge blocked | REQ-07 | Pass |

## System tests (end to end)
| Test | Acceptance criterion | Synthea | Stress test | Result |
|---|---|---|---|---|
| ST-01 | Precision after review = 100% | 100% | 100% | Pass |
| ST-02 | Recall after review >= 90% | 97.0% | 96.1% | Pass |
| ST-03 | Every merge/unmerge has an audit row | Yes | Yes | Pass |
| ST-04 | Every false merge / missed duplicate is in defect_log with a root cause | Yes | Yes | Pass |
| ST-05 | Engine-only false merges = 0 | 0 | 20 links | **Fail: DEF group 1 raised** |
