-- RouteWise schema — SQLite
-- Ten tables mirror the decision pipeline:
--   instances -> customers / vehicles / distance_matrix -> plans / plan_stops -> runs
-- A "plan" is one day's assignment-and-sequence produced by one method (B1, H1 or S1).
-- See docs/data_dictionary.md for the field definitions.

PRAGMA foreign_keys = ON;

-- One benchmark instance (e.g. Solomon C101, Gehring & Homberger c1_2_1).
CREATE TABLE IF NOT EXISTS depot (
    depot_id      INTEGER NOT NULL,
    instance      TEXT    NOT NULL,
    x             REAL    NOT NULL,
    y             REAL    NOT NULL,
    time_horizon  REAL    NOT NULL,
    capacity      INTEGER NOT NULL,
    vehicle_count INTEGER NOT NULL,
    source        TEXT,
    PRIMARY KEY (instance, depot_id)
);

-- Customer nodes of an instance; node 0 is the depot.
CREATE TABLE IF NOT EXISTS customers (
    instance      TEXT    NOT NULL,
    customer_id   INTEGER NOT NULL,
    x             REAL    NOT NULL,
    y             REAL    NOT NULL,
    demand        INTEGER NOT NULL,
    ready_time    REAL    NOT NULL,
    due_time      REAL    NOT NULL,
    service_time  REAL    NOT NULL,
    PRIMARY KEY (instance, customer_id)
);

-- A day's delivery request (one row per customer served that day).
CREATE TABLE IF NOT EXISTS orders (
    instance     TEXT    NOT NULL,
    order_id     INTEGER NOT NULL,
    customer_id  INTEGER NOT NULL,
    day          TEXT    NOT NULL,
    PRIMARY KEY (instance, order_id),
    FOREIGN KEY (instance, customer_id) REFERENCES customers (instance, customer_id)
);

-- The fleet available for a day; shifts and capacities live here.
CREATE TABLE IF NOT EXISTS vehicles (
    instance     TEXT    NOT NULL,
    vehicle_id   INTEGER NOT NULL,
    capacity     INTEGER NOT NULL,
    shift_start  REAL    NOT NULL,
    shift_end    REAL    NOT NULL,
    break_minutes REAL   NOT NULL DEFAULT 0,
    PRIMARY KEY (instance, vehicle_id)
);

-- Precomputed Euclidean distances and travel times (time = distance at unit speed).
CREATE TABLE IF NOT EXISTS distance_matrix (
    instance     TEXT    NOT NULL,
    from_id      INTEGER NOT NULL,
    to_id        INTEGER NOT NULL,
    distance     REAL    NOT NULL,
    travel_time  REAL    NOT NULL,
    PRIMARY KEY (instance, from_id, to_id)
);

-- One computed plan; one row per (instance, method, seed, time budget).
CREATE TABLE IF NOT EXISTS plans (
    plan_id       TEXT    PRIMARY KEY,
    instance      TEXT    NOT NULL,
    method        TEXT    NOT NULL CHECK (method IN ('B1', 'H1', 'S1')),
    seed          INTEGER,
    time_budget   REAL,
    feasible      INTEGER NOT NULL CHECK (feasible IN (0, 1)),
    total_distance REAL,
    vehicles_used INTEGER,
    late_minutes  REAL,
    on_time_pct   REAL,
    runtime_s     REAL,
    created_at    TEXT    NOT NULL
);

-- The stops of a plan, in visit order.
CREATE TABLE IF NOT EXISTS plan_stops (
    plan_id      TEXT    NOT NULL,
    route_id     INTEGER NOT NULL,
    seq          INTEGER NOT NULL,
    customer_id  INTEGER NOT NULL,
    arrival      REAL,
    departure    REAL,
    load_after   REAL,
    PRIMARY KEY (plan_id, route_id, seq),
    FOREIGN KEY (plan_id) REFERENCES plans (plan_id) ON DELETE CASCADE
);

-- What-if settings used to re-solve a plan (fleet size, speed factor, demand, absence).
CREATE TABLE IF NOT EXISTS scenarios (
    scenario_id  TEXT    PRIMARY KEY,
    name         TEXT    NOT NULL,
    base_instance TEXT   NOT NULL,
    params_json  TEXT    NOT NULL,
    description  TEXT
);

-- One solver/evaluation execution, with everything needed to reproduce it.
CREATE TABLE IF NOT EXISTS runs (
    run_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    instance      TEXT    NOT NULL,
    method        TEXT    NOT NULL,
    seed          INTEGER,
    time_budget   REAL,
    runtime_s     REAL,
    distance      REAL,
    vehicles      INTEGER,
    gap_to_bks    REAL,
    validator_ok  INTEGER,
    scenario_id   TEXT,
    executed_at   TEXT    NOT NULL,
    FOREIGN KEY (scenario_id) REFERENCES scenarios (scenario_id)
);

-- Published best-known solutions, one row per benchmark instance. Used for gap-to-BKS.
CREATE TABLE IF NOT EXISTS best_known (
    instance    TEXT    PRIMARY KEY,
    vehicles    INTEGER,
    distance    REAL    NOT NULL,
    reference   TEXT
);
