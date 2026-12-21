-- =====================================================================
-- 01_schema.sql  |  MPI staging, standardised, and master tables
-- ANSI-style SQL; runs on SQLite (demo), PostgreSQL and SQL Server
-- with minor type changes.
-- =====================================================================
DROP TABLE IF EXISTS stg_patient;
DROP TABLE IF EXISTS std_patient;
DROP TABLE IF EXISTS dq_rule;
DROP TABLE IF EXISTS dq_exception;
DROP TABLE IF EXISTS match_pair;
DROP TABLE IF EXISTS mpi_crosswalk;
DROP TABLE IF EXISTS mpi_golden_record;
DROP TABLE IF EXISTS mpi_audit_log;

-- Raw records exactly as received from each source system (landing zone)
CREATE TABLE stg_patient (
    source_record_id  VARCHAR(20) PRIMARY KEY,
    source_system     VARCHAR(30) NOT NULL,
    local_mrn         VARCHAR(40),
    first_name        VARCHAR(100),
    last_name         VARCHAR(100),
    gender            VARCHAR(20),
    dob               VARCHAR(20),
    national_id       VARCHAR(20),
    phone             VARCHAR(30),
    address_street    VARCHAR(150),
    address_zone      VARCHAR(80),
    last_updated      VARCHAR(20)
);

-- Standardised (cleansed) copy used for matching. Raw data is never overwritten.
CREATE TABLE std_patient (
    source_record_id  VARCHAR(20) PRIMARY KEY,
    source_system     VARCHAR(30),
    trust_rank        INTEGER,
    first_name        VARCHAR(100),
    last_name         VARCHAR(100),
    first_name_key    VARCHAR(100),
    last_name_key     VARCHAR(100),
    last_soundex      VARCHAR(4),
    gender            CHAR(1),
    dob               DATE,
    national_id       VARCHAR(11),
    phone             VARCHAR(8),
    address_street    VARCHAR(150),
    address_zone      VARCHAR(80),
    last_updated      DATE,
    is_valid_for_match INTEGER
);

-- Catalogue of data-quality rules (governance: every check is documented)
CREATE TABLE dq_rule (
    rule_id       VARCHAR(10) PRIMARY KEY,
    rule_name     VARCHAR(100),
    dimension     VARCHAR(20),
    severity      VARCHAR(10),
    description   VARCHAR(300),
    owner_team    VARCHAR(50)
);

-- Exception log: one row per record per failed rule, tracked to closure
CREATE TABLE dq_exception (
    exception_id      INTEGER PRIMARY KEY,
    rule_id           VARCHAR(10),
    source_record_id  VARCHAR(20),
    source_system     VARCHAR(30),
    field_name        VARCHAR(50),
    bad_value         VARCHAR(200),
    status            VARCHAR(20),
    assigned_to       VARCHAR(50),
    opened_date       DATE,
    closed_date       DATE,
    root_cause        VARCHAR(200),
    corrective_action VARCHAR(200)
);

CREATE TABLE match_pair (
    record_id_a      VARCHAR(20),
    record_id_b      VARCHAR(20),
    total_score      REAL,
    decision         VARCHAR(20),
    score_detail     VARCHAR(400),
    steward_decision VARCHAR(20),
    PRIMARY KEY (record_id_a, record_id_b)
);

CREATE TABLE mpi_crosswalk (
    source_record_id VARCHAR(20) PRIMARY KEY,
    mpi_id           VARCHAR(20),
    linked_on        DATE,
    link_reason      VARCHAR(50)
);

CREATE TABLE mpi_golden_record (
    mpi_id         VARCHAR(20) PRIMARY KEY,
    first_name     VARCHAR(100),
    last_name      VARCHAR(100),
    gender         CHAR(1),
    dob            DATE,
    national_id    VARCHAR(11),
    phone          VARCHAR(8),
    address_street VARCHAR(150),
    address_zone   VARCHAR(80),
    record_count   INTEGER,
    field_lineage  VARCHAR(500)
);

CREATE TABLE mpi_audit_log (
    audit_id         INTEGER PRIMARY KEY,
    action           VARCHAR(20),
    mpi_id           VARCHAR(20),
    source_record_id VARCHAR(20),
    previous_mpi_id  VARCHAR(20),
    performed_by     VARCHAR(50),
    performed_at     TIMESTAMP,
    reason           VARCHAR(300)
);
