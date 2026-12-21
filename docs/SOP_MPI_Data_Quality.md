# SOP: MPI Patient Demographic Data Quality

| Item | Detail |
|---|---|
| Purpose | Keep one accurate record per patient across all source systems |
| Scope | Patient demographic records sent to the MPI by registration, hospital, clinic and lab systems |
| Owner | MPI Data Steward |
| Frequency | Daily DQ run; review queue worked within 2 business days |

## 1. Daily data-quality run
1. Load new source records into `stg_patient`. Never edit raw data.
2. Run `sql/03_dq_checks.sql`. Each failure creates a row in `dq_exception` with status **Open**.
3. Assign each exception to its owner: source Registration team, Integration Team, or MPI Data Steward.
4. Records failing **Critical** rules (DQ003 future DOB, DQ009 test patient) or with no name are **held back from matching**.

## 2. Matching
1. Standardise names (accents, case, transliteration), ID, phone, gender and DOB.
2. Score candidate pairs: 65 or above auto-merges, 45-64 goes to the **manual review queue**, below 45 is not linked.
3. Never auto-merge when the IDs conflict. This is enforced by the -25 ID weight.
4. Threshold changes need evidence from `src/threshold_sweep.py` on **both** datasets and change-control approval.

## 3. Manual review (data steward)
1. Compare the pair field by field. `score_detail` shows why it scored the way it did.
2. Verify against an ID document or contact the source facility if needed.
3. **Accept**: merge, keeping the lower MPI ID. **Reject**: mark as a non-match so it is not re-queued.
4. Every decision is written to `mpi_audit_log` with the steward ID and reason.

## 4. Unmerge (suspected overlay)
1. Triggers: a clinician or facility reports wrong history, a defect from testing, or a DQ010 alert.
2. Run `unmerge(record_id, steward, reason)`. A new MPI ID is created, both golden records are rebuilt, and the previous MPI ID is logged.
3. Notify affected facilities so downstream systems (EHR, lab, billing) update their links.
4. Raise a defect with its root cause. Fix the rule or threshold under change control.

## 5. Exception follow-up
| Age | Action |
|---|---|
| 0-7 days | Owner fixes at source |
| 8-30 days | Steward reminder to owner |
| 30+ days | Escalate in the weekly data governance meeting as a risk |

Close an exception only after the corrected record is received **and** passes the rule on the next run.

## 6. Privacy and security
- Use synthetic or masked data in development and test environments (this project uses Synthea).
- Give access to identifiable data only on a need-to-know basis. Export reports at aggregate level.
- Never send patient identifiers by email or chat. Refer to the source_record_id or MPI ID instead.
