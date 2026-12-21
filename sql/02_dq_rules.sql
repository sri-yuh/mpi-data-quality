-- 02_dq_rules.sql | Rule catalogue (governance reference)
INSERT INTO dq_rule VALUES
('DQ001','First name missing','Completeness','High','First name is NULL or blank','Registration'),
('DQ002','Last name missing','Completeness','High','Last name is NULL or blank','Registration'),
('DQ003','DOB in the future','Validity','Critical','Date of birth later than today','Registration'),
('DQ004','DOB implausible','Validity','High','Date of birth before 1900 (age > 125)','Registration'),
('DQ005','Invalid gender code','Validity','Medium','Gender not in (M, F) after standardisation','Registration'),
('DQ006','National ID missing','Completeness','Medium','National ID is NULL or blank','Registration'),
('DQ007','National ID bad format','Validity','High','National ID does not have the expected number of digits','Registration'),
('DQ008','Phone invalid','Validity','Low','Phone is not 8 digits after removing country code / symbols','Registration'),
('DQ009','Test / placeholder patient','Validity','Critical','Name looks like a test or dummy record','IT - Integration'),
('DQ010','Duplicate national ID, different person','Uniqueness','Critical','Same national ID on records with different birth year and gender','MPI Data Steward'),
('DQ011','Untrimmed / non-standard case','Consistency','Low','Leading/trailing spaces or all upper/lower case names','IT - Integration'),
('DQ012','National ID / DOB year mismatch','Consistency','Medium','Digits 2-3 of ID do not match birth year','Registration');
