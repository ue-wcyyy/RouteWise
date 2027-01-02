"""Paths and constants shared across the project."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
SOLOMON_DIR = DATA_RAW / "solomon"
GEHRING_DIR = DATA_RAW / "homberger"
DB_PATH = ROOT / "data" / "routewise.db"
SCHEMA_SQL = ROOT / "sql" / "schema.sql"

# Benchmark convention: node 0 is the depot, travel time = Euclidean distance at unit speed.
DEPOT_ID = 0

# Default solving budgets (seconds), from the proposal.
TIME_BUDGET_SMALL = 60      # <= 200 customers
TIME_BUDGET_LARGE = 180     # up to 1 000 customers

# Method codes used in the database and in reports.
METHODS = ("B1", "H1", "S1")

# Depot scenario layer (proposal §5): one reproducible day per seed and benchmark base.
DEPOT_SEED = 7
DEPOT_SEEDS = (7,)
