# Power BI Dashboard: MPI Data Quality Monitor

Run the pipeline first. Tables are in `powerbi/data/synthea/` (or `synthetic/`).

## 1. Load data
Get Data, then Text/CSV, and load each file. In Power Query, set `opened_date`, `closed_date`, `dob` and `performed_at` to Date.

## 2. Model (star schema)
| Table | Type | Relationship |
|---|---|---|
| fact_dq_exception | Fact | rule_id -> dim_dq_rule[rule_id] |
| dim_dq_rule | Dimension | |
| fact_match_pair | Fact | standalone |
| mpi_crosswalk | Bridge | mpi_id -> mpi_golden_record[mpi_id] |
| mpi_golden_record | Dimension | |
| mpi_audit_log | Fact | mpi_id -> mpi_golden_record[mpi_id] |
| defect_log, match_metrics, dq_by_source | Summary | standalone |
| DimDate | Calendar | DimDate[Date] -> fact_dq_exception[opened_date] |

```DAX
DimDate = CALENDAR(DATE(2026,9,1), DATE(2026,12,31))
```
Add the columns `Week = "W" & WEEKNUM(DimDate[Date])` and `Month = FORMAT(DimDate[Date],"MMM yyyy")`.

## 3. DAX measures
```DAX
Total Exceptions  = COUNTROWS(fact_dq_exception)
Open Exceptions   = CALCULATE([Total Exceptions], fact_dq_exception[status] IN {"Open","In Progress"})
Closed Exceptions = CALCULATE([Total Exceptions], fact_dq_exception[status] = "Closed")
Closure Rate %    = DIVIDE([Closed Exceptions], [Total Exceptions])
Critical Open     = CALCULATE([Open Exceptions], dim_dq_rule[severity] = "Critical")
Avg Days to Close =
AVERAGEX(FILTER(fact_dq_exception, NOT ISBLANK(fact_dq_exception[closed_date])),
         DATEDIFF(fact_dq_exception[opened_date], fact_dq_exception[closed_date], DAY))
Source Records    = COUNTROWS(mpi_crosswalk)
MPI Patients      = DISTINCTCOUNT(mpi_crosswalk[mpi_id])
Duplicate Rate %  = DIVIDE([Source Records] - [MPI Patients], [Source Records])
Review Queue      = CALCULATE(COUNTROWS(fact_match_pair), fact_match_pair[decision] = "MANUAL_REVIEW")
Unmerges          = CALCULATE(COUNTROWS(mpi_audit_log), mpi_audit_log[action] = "UNMERGE")
Open Defects      = CALCULATE(COUNTROWS(defect_log), defect_log[status] = "Open")
```
Calculated column on fact_dq_exception:
```DAX
Age Bucket =
VAR d = DATEDIFF(fact_dq_exception[opened_date], COALESCE(fact_dq_exception[closed_date], DATE(2026,12,16)), DAY)
RETURN SWITCH(TRUE(), d <= 7, "0-7 days", d <= 30, "8-30 days", "30+ days")
```

## 4. Pages
1. **DQ Overview:** cards (Total, Open, Critical Open, Closure Rate %, Avg Days to Close); exception trend by week, split by status; bar chart by rule coloured by severity; matrix of source_system x dimension; slicers.
2. **Exception Follow-up:** table of open exceptions with owner, root cause and corrective action; bar chart of open exceptions by assigned_to; donut chart by Age Bucket.
3. **Matching & MPI:** cards (Source Records, MPI Patients, Duplicate Rate %, Review Queue, Unmerges); column chart of pairs by decision; histogram of total_score (bins of 5) with the 45 and 65 thresholds marked; match_metrics table; open defects.
4. **Audit Trail:** mpi_audit_log table with an action slicer.

Save screenshots into `powerbi/screenshots/` and add them to the README.
