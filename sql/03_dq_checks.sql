-- =====================================================================
-- 03_dq_checks.sql  |  Repeatable validation checks on RAW staging data
-- Each block returns failing records; the pipeline loads them into dq_exception.
-- Bind parameters: :run_date, :id_len (11 Qatar-style, 9 SSN, 7 Febrl)
-- =====================================================================
SELECT 'DQ001' AS rule_id, source_record_id, source_system, 'first_name' AS field_name, first_name AS bad_value
FROM stg_patient WHERE first_name IS NULL OR TRIM(first_name) = ''
UNION ALL
SELECT 'DQ002', source_record_id, source_system, 'last_name', last_name
FROM stg_patient WHERE last_name IS NULL OR TRIM(last_name) = ''
UNION ALL
SELECT 'DQ003', source_record_id, source_system, 'dob', dob
FROM stg_patient WHERE DATE(dob) > DATE(:run_date)
UNION ALL
SELECT 'DQ004', source_record_id, source_system, 'dob', dob
FROM stg_patient WHERE DATE(dob) < DATE('1900-01-01')
UNION ALL
SELECT 'DQ005', source_record_id, source_system, 'gender', gender
FROM stg_patient WHERE UPPER(TRIM(COALESCE(gender,''))) NOT IN ('M','F','MALE','FEMALE')
UNION ALL
SELECT 'DQ006', source_record_id, source_system, 'national_id', national_id
FROM stg_patient WHERE national_id IS NULL OR TRIM(national_id) = ''
UNION ALL
SELECT 'DQ007', source_record_id, source_system, 'national_id', national_id
FROM stg_patient
WHERE national_id IS NOT NULL AND TRIM(national_id) <> ''
  AND (LENGTH(TRIM(national_id)) <> :id_len OR TRIM(national_id) GLOB '*[^0-9]*')
  -- SQL Server: national_id LIKE '%[^0-9]%' ; PostgreSQL: national_id !~ '^[0-9]+$'
UNION ALL
SELECT 'DQ008', source_record_id, source_system, 'phone', phone
FROM (SELECT *, REPLACE(REPLACE(REPLACE(REPLACE(COALESCE(phone,''),'+',''),' ',''),'-',''),'(','') AS p FROM stg_patient) t
WHERE NOT (LENGTH(p) = 8 OR (LENGTH(p) = 11 AND SUBSTR(p,1,3) = '974') OR (LENGTH(p) = 13 AND SUBSTR(p,1,5) = '00974'))
UNION ALL
SELECT 'DQ009', source_record_id, source_system, 'first_name', first_name || ' ' || last_name
FROM stg_patient
WHERE UPPER(TRIM(first_name)) IN ('TEST','DUMMY','UNKNOWN','XXX','BABY')
   OR UPPER(TRIM(last_name))  IN ('TEST','PATIENT','DUMMY','UNKNOWN')
UNION ALL
SELECT 'DQ010', s.source_record_id, s.source_system, 'national_id', s.national_id
FROM stg_patient s
JOIN (SELECT TRIM(national_id) AS nid FROM stg_patient
      WHERE national_id IS NOT NULL AND TRIM(national_id) <> ''
      GROUP BY TRIM(national_id)
      HAVING COUNT(DISTINCT SUBSTR(dob,1,4)) > 1 AND COUNT(DISTINCT UPPER(TRIM(gender))) > 1) d
  ON TRIM(s.national_id) = d.nid
UNION ALL
SELECT 'DQ011', source_record_id, source_system, 'first_name', first_name
FROM stg_patient
WHERE first_name <> TRIM(first_name) OR last_name <> TRIM(last_name)
   OR (LENGTH(TRIM(first_name)) > 3 AND (first_name = UPPER(first_name) OR first_name = LOWER(first_name)))
UNION ALL
SELECT 'DQ012', source_record_id, source_system, 'national_id', national_id || ' / ' || dob
FROM stg_patient
WHERE LENGTH(TRIM(national_id)) = 11
  AND SUBSTR(TRIM(national_id),2,2) <> SUBSTR(dob,3,2)
  AND DATE(dob) BETWEEN DATE('1900-01-01') AND DATE(:run_date);
