-- =====================================================================
-- 04_profiling_and_duplicates.sql  |  Data interrogation queries
-- Run against output/mpi.db (or your own database) to explore a feed.
-- =====================================================================

-- 1) Field completeness by source system (% populated)
SELECT source_system, COUNT(*) AS records,
       ROUND(100.0 * SUM(CASE WHEN TRIM(COALESCE(first_name,'')) <> '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS first_name_pct,
       ROUND(100.0 * SUM(CASE WHEN TRIM(COALESCE(national_id,'')) <> '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS national_id_pct,
       ROUND(100.0 * SUM(CASE WHEN TRIM(COALESCE(address_street,'')) <> '' THEN 1 ELSE 0 END) / COUNT(*), 1) AS address_pct
FROM stg_patient GROUP BY source_system ORDER BY source_system;

-- 2) Exact duplicates on national ID
SELECT national_id, COUNT(*) AS record_count, GROUP_CONCAT(source_record_id, ', ') AS records  -- SQL Server: STRING_AGG
FROM std_patient WHERE national_id IS NOT NULL
GROUP BY national_id HAVING COUNT(*) > 1 ORDER BY record_count DESC;

-- 3) Potential duplicates WITHOUT a shared ID: same name key + DOB + gender
SELECT first_name_key, last_name_key, dob, gender, COUNT(*) AS record_count
FROM std_patient GROUP BY first_name_key, last_name_key, dob, gender
HAVING COUNT(*) > 1 ORDER BY record_count DESC;

-- 4) Day/month swap candidates (common data-entry error)
SELECT a.source_record_id AS rec_a, b.source_record_id AS rec_b, a.dob AS dob_a, b.dob AS dob_b
FROM std_patient a
JOIN std_patient b
  ON a.source_record_id < b.source_record_id
 AND a.last_soundex = b.last_soundex AND a.first_name_key = b.first_name_key
 AND STRFTIME('%Y', a.dob) = STRFTIME('%Y', b.dob)
 AND STRFTIME('%m', a.dob) = STRFTIME('%d', b.dob)
 AND STRFTIME('%d', a.dob) = STRFTIME('%m', b.dob)
 AND a.dob <> b.dob;

-- 5) Rank records inside each MPI cluster (window function) - survivorship review
SELECT c.mpi_id, s.source_record_id, s.source_system, s.trust_rank, s.last_updated,
       ROW_NUMBER() OVER (PARTITION BY c.mpi_id ORDER BY s.trust_rank, s.last_updated DESC) AS survivor_rank
FROM mpi_crosswalk c JOIN std_patient s ON s.source_record_id = c.source_record_id;

-- 6) Duplicate rate per source
WITH cluster_size AS (SELECT mpi_id, COUNT(*) AS n FROM mpi_crosswalk GROUP BY mpi_id)
SELECT s.source_system, COUNT(*) AS records,
       SUM(CASE WHEN cs.n > 1 THEN 1 ELSE 0 END) AS records_in_duplicate_clusters,
       ROUND(100.0 * SUM(CASE WHEN cs.n > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS duplicate_pct
FROM std_patient s
JOIN mpi_crosswalk c ON c.source_record_id = s.source_record_id
JOIN cluster_size cs ON cs.mpi_id = c.mpi_id
GROUP BY s.source_system;
