# Root Cause Analysis: Matching Defects

## DEF group 1: False merges (overlays), stress test, 20 pair links, Critical
**What happened:** Different people were auto-merged into one MPI ID.
**Pattern:** Twins or family members with the same surname, DOB, gender, phone and address, near-identical first names, and **no national ID** on one record.
**Root cause:** No penalty is applied when the ID is missing, and a shared household phone and address add points.
**Corrective actions:**
1. Immediate: the steward unmerged 12 records. Golden records were rebuilt and the audit log updated.
2. Rule change proposed: if the ID is missing on either side **and** the first-name keys are not identical, cap the score in the review band (no auto-merge).
3. Source fix: make the ID mandatory at Clinic C and Lab D registration.
**Why the threshold was not simply raised:** a threshold of 75 removes these false merges but drops recall to 76.9%. The targeted rule fixes the actual cause.
**Status:** Closed - Unmerged. Rule change pending change-control approval.

## DEF group 2: Missed duplicates, records held back by critical DQ rules (Synthea: 43), High
**Root cause:** Future DOB, test-patient names or blank names at source. These records are deliberately kept out of matching.
**Corrective action:** DQ001 / DQ003 / DQ009 exceptions assigned to source registration teams. The records rematch once corrected.

## DEF group 3: Missed duplicates in the review band (Synthea: 266), Medium
**Root cause:** Synthea has no phone field and the SSN is missing on some duplicates, so the maximum possible score (60) is below auto-merge.
**Corrective action:** The steward worked the review queue (278 accepted). Proposed: add a driver's licence or passport number as a second identifier, since Synthea provides both.

## DEF group 4: Missed duplicates with too many differences (Synthea: 7), High
**Root cause:** Typo in both names plus a moved address and an ID typo.
**Corrective action:** Proposed extra blocking key (first-name Soundex + birth year + gender). Re-test recall after the change.
