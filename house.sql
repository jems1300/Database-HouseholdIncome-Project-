-- Drop tables if restarting
DROP TABLE IF EXISTS household_barrier_log;
DROP TABLE IF EXISTS opportunity_resources;
DROP TABLE IF EXISTS households;
DROP TABLE IF EXISTS income_brackets;
DROP TABLE IF EXISTS neighborhood_benchmarks;

CREATE TABLE IF NOT EXISTS neighborhood_benchmarks (
  zip TEXT PRIMARY KEY,
  area_average_income REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS income_brackets (
  bracket_id INTEGER PRIMARY KEY AUTOINCREMENT,
  bracket_name TEXT NOT NULL,
  min_income REAL NOT NULL,
  max_income REAL NOT NULL,
  is_median_threshold BOOLEAN DEFAULT 0
);

CREATE TABLE IF NOT EXISTS households (
  household_id INTEGER PRIMARY KEY AUTOINCREMENT,
  bracket_id INTEGER,
  zip TEXT,
  annual_income REAL NOT NULL,
  household_size INTEGER NOT NULL,
  credit_score INTEGER NOT NULL,
  FOREIGN KEY (bracket_id) REFERENCES income_brackets(bracket_id),
  FOREIGN KEY (zip) REFERENCES neighborhood_benchmarks(zip)
);

CREATE TABLE IF NOT EXISTS opportunity_resources (
  opportunity_id INTEGER PRIMARY KEY AUTOINCREMENT,
  resource_name TEXT NOT NULL,
  category TEXT NOT NULL,
  zip TEXT,
  income_cutoff REAL NOT NULL,
  min_credit_score INTEGER NOT NULL,
  barrier_description TEXT NOT NULL,
  FOREIGN KEY (zip) REFERENCES neighborhood_benchmarks(zip)
);

CREATE TABLE IF NOT EXISTS household_barrier_log (
  log_id INTEGER PRIMARY KEY AUTOINCREMENT,
  household_id INTEGER,
  opportunity_id INTEGER,
  access_status TEXT NOT NULL,
  date_recorded TEXT,
  notes TEXT,
  FOREIGN KEY (household_id) REFERENCES households(household_id),
  FOREIGN KEY (opportunity_id) REFERENCES opportunity_resources(opportunity_id)
);

-- 1. NEIGHBORHOOD BENCHMARKS (6 ZIP Codes)
INSERT INTO neighborhood_benchmarks (zip, area_average_income) VALUES
  ('78207', 35200.0),
  ('78201', 43800.0),
  ('78242', 52400.0),
  ('78240', 61500.0),
  ('78250', 76200.0),
  ('78215', 88500.0);

-- 2. INCOME BRACKETS (4 Tiers)
INSERT INTO income_brackets (bracket_name, min_income, max_income, is_median_threshold) VALUES
  ('Deep Poverty / Very Low', 0.0, 29999.0, 0),
  ('Low Income', 30000.0, 49999.0, 0),
  ('Near Median (Threshold Tier)', 50000.0, 68000.0, 1),
  ('Above Median', 68001.0, 250000.0, 0);

-- 3. HOUSEHOLDS (15 Diverse Sample Families)
INSERT INTO households (bracket_id, zip, annual_income, household_size, credit_score) VALUES
  (1, '78207', 22400.0, 3, 560),
  (1, '78207', 27800.0, 4, 635),
  (1, '78201', 29100.0, 2, 595),
  (2, '78207', 34500.0, 5, 610),
  (2, '78242', 39200.0, 3, 660),
  (2, '78201', 42500.0, 4, 585),
  (2, '78242', 48900.0, 4, 640),
  (3, '78240', 51200.0, 5, 650),
  (3, '78201', 53400.0, 4, 615),
  (3, '78240', 58900.0, 3, 690),
  (3, '78250', 63500.0, 5, 625),
  (3, '78240', 67200.0, 2, 710),
  (4, '78250', 74000.0, 4, 630),
  (4, '78215', 85500.0, 3, 745),
  (4, '78215', 112000.0, 2, 780);


-- 4. OPPORTUNITY RESOURCES (6 Programs)
INSERT INTO opportunity_resources (
  resource_name, category, zip, income_cutoff, min_credit_score, barrier_description
) VALUES
  ('Emergency Rental Relief', 'Housing', '78207', 40000.0, 580, 'Strict $40k flat cap ignores household size'),
  ('First-Time Homebuyer Down Payment Grant', 'Housing', '78240', 60000.0, 640, 'Rigid $60k median cap + 640 credit floor excludes working families'),
  ('Early Childhood Care Subsidy', 'Education', '78201', 50000.0, 300, 'Hard cliff at $50k penalizes families earning just above threshold'),
  ('Trade Certification Voucher', 'Career', '78242', 55000.0, 300, 'Excludes near-median households seeking career mobility'),
  ('Small Business Loan', 'Financial', '78250', 70000.0, 660, 'High 660 credit score requirement blocks otherwise eligible applicants'),
  ('Neighborhood Solar & Weatherization Rebate', 'Sustainability', '78215', 80000.0, 620, 'Geographic concentration favors higher-income ZIP codes');

-- 5. HOUSEHOLD BARRIER LOG (20 Records)
CREATE TABLE IF NOT EXISTS household_barrier_log (
  log_id INTEGER PRIMARY KEY AUTOINCREMENT,
  household_id INTEGER,
  opportunity_id INTEGER,
  access_status TEXT NOT NULL,
  FOREIGN KEY (household_id) REFERENCES households(household_id),
  FOREIGN KEY (opportunity_id) REFERENCES opportunity_resources(opportunity_id)
);

-- All that we're really missing is the CRUDS 

INSERT INTO household_barrier_log (household_id, opportunity_id, access_status) VALUES
  (1, 1, 'Blocked'),
  (2, 1, 'Eligible'),
  (6, 1, 'Blocked'),
  (7, 3, 'Eligible'),
  (8, 3, 'Blocked'),
  (9, 2, 'Blocked'),
  (10, 2, 'Waitlisted'),
  (12, 5, 'Eligible');
  
INSERT INTO household_barrier_log (household_id, opportunity_id, access_status)
VALUES (8, 2, 'Eligible');

SELECT * FROM household_barrier_log;

UPDATE household_barrier_log
SET access_status = 'Eligible'
WHERE log_id = 7;

UPDATE household_barrier_log
SET access_status = 'Eligible'
WHERE log_id = 7; 

DELETE FROM household_barrier_log
WHERE log_id = 7;
