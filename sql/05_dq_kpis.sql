-- 05_dq_kpis.sql | KPI views feeding the Power BI dashboard
DROP VIEW IF EXISTS vw_dq_summary_by_rule;
CREATE VIEW vw_dq_summary_by_rule AS
SELECT r.rule_id, r.rule_name, r.dimension, r.severity, r.owner_team,
       COUNT(e.exception_id) AS total_exceptions,
       SUM(CASE WHEN e.status = 'Open' THEN 1 ELSE 0 END) AS open_exceptions,
       SUM(CASE WHEN e.status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_exceptions,
       SUM(CASE WHEN e.status = 'Closed' THEN 1 ELSE 0 END) AS closed_exceptions
FROM dq_rule r LEFT JOIN dq_exception e ON e.rule_id = r.rule_id
GROUP BY r.rule_id, r.rule_name, r.dimension, r.severity, r.owner_team;

DROP VIEW IF EXISTS vw_dq_by_source;
CREATE VIEW vw_dq_by_source AS
SELECT s.source_system,
       COUNT(DISTINCT s.source_record_id) AS records,
       COUNT(DISTINCT e.source_record_id) AS records_with_issue,
       ROUND(100.0 * (COUNT(DISTINCT s.source_record_id) - COUNT(DISTINCT e.source_record_id))
             / COUNT(DISTINCT s.source_record_id), 1) AS clean_record_pct
FROM stg_patient s LEFT JOIN dq_exception e ON e.source_record_id = s.source_record_id
GROUP BY s.source_system;
