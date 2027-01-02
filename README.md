# RouteWise

**A model-driven decision support system for daily last-mile delivery planning.**

Decision Support Systems · Semester Project 2026-27 · University of Europe for Applied Sciences
Group **ROUTEWISE** · submission folder `DSS_Group_ROUTEWISE`

---

## What the DSS does

Every working day at 06:00 the dispatch planner of an urban parcel depot has 40–120 deliveries to
assign to 3–6 vans, in an order that respects vehicle capacity, 8-hour shifts (including a break),
2–4-hour customer time windows and depot loading limits. Today the plan is built in Excel from
postcode zones and experience.

RouteWise answers the question the planner actually asks:

> Given today's orders, vehicles and time windows, which assignment and visit order minimises travel
> cost and lateness — and how must the plan change when a driver is absent, demand rises 20 %, or
> travel times shift ±20 %?

The planner stays in charge: the tool recommends, explains which constraint binds, and allows an
override. A human approves every plan.

## Team and ownership

| Member | Course responsibility | Owns in the project |
| --- | --- | --- |
| Mohammed Parvez *(contact person)* | Decision and domain analysis | Decision statement, criteria map, requirements, literature, report §1–3, final edit |
| Weican Ye | Data and engineering | Data acquisition and dictionary, SQLite schema, distance matrices |
| Dimple | Data and engineering | ETL and preparation, independent validator, README and reproducibility |
| Aakash Reddy | Model and evaluation | CVRPTW formulation, B1/H1/S1, tests, scenario and sensitivity runs |
| Kelvin Obour Coleman | Interface and communication | Streamlit dashboard, explanation panel, usability session, report production, slides |

## Repository layout

```
RouteWise/
├── routewise/              Python package (data, models, evaluation)
│   ├── instances.py        Parser for Solomon / Gehring & Homberger instances
│   ├── depot.py            Seeded depot operating days (mixed fleet, shift + break, windows)
│   ├── plan.py             Plan data model shared by every method
│   ├── validator.py        Independent feasibility checker (no solver imports)
│   ├── b1.py               B1 — today's practice rebuilt
│   ├── h1.py               H1 — own heuristic (Clarke–Wright + 2-opt / or-opt)
│   ├── s1.py               S1 — Google OR-Tools (+ CP-SAT on small instances)
│   ├── etl.py              Raw files → SQLite, one idempotent command
│   ├── metrics.py          Distance, on-time %, lateness, gap to best-known
│   └── config.py           Paths and constants
├── sql/schema.sql          SQLite schema (10 tables, see docs/data_dictionary.md)
├── tools/                  Helper scripts (derive the Solomon 25 / 50-customer sets)
├── data/raw/               Benchmark files, not committed — see data/README.md
├── dashboard/app.py        Streamlit interface
├── notebooks/              Exploration and evaluation notebooks
├── tests/                  Unit tests (validator contract first)
├── docs/                   Proposal, slides, sprint plan, data dictionary, architecture
└── reports/                Final report, screenshots, evaluation tables
```

## Quickstart

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 1. Download the benchmark instances into data/raw/ (see data/README.md)
# 2. Derive the Solomon 25 / 50-customer sets from the 100-customer files
python tools/derive_solomon_subinstances.py
# 3. Build the database (reads solomon/, solomon25/, solomon50/, homberger/)
python -m routewise.etl
# 4. Run the baseline B1 over the 56 original Solomon 100-customer instances
python -m routewise.b1
# 5. Run S1 (OR-Tools); about 28 min at 30 s per instance
python -m routewise.s1 --budget 30
# 6. Run H1 on the 56 depot days (stored with runs.scenario_id) and their what-if scenarios
python -m routewise.depot --method H1
python -m routewise.scenarios --layer depot --method H1
# 7. Run the dashboard
streamlit run dashboard/app.py
# 8. Run the tests (standard library only; OR-Tools tests skip when it is missing)
python -m unittest discover -s tests -t .
```

The B1 / H1 / S1 / scenario command lines currently iterate `data/raw/solomon/` (the 56 original
100-customer instances). The derived 25 / 50-customer sets and the Gehring & Homberger 200 set are
loaded into the database and usable from the library; adding them to the standard CLI sweeps is
still open.

## Data

No company data is available to the team, so the decision is instantiated on two standard VRPTW
benchmark families, distributed through the SINTEF TOP library:

- **Solomon (1987)** — 56 instances, 25 / 50 / 100 customers, clustered, random and mixed geometry
  (<https://www.sintef.no/projectweb/top/vrptw/solomon-benchmark/>). All 168 are loaded; the
  25 / 50 sets are derived from the 100-customer files (`tools/derive_solomon_subinstances.py`).
- **Gehring & Homberger (2002)** — extended instances, 200–1 000 customers
  (<https://www.sintef.no/projectweb/top/vrptw/homberger-benchmark/>). The 60 instances with 200
  customers are loaded; 400–1 000 are planned.

Best-known solutions are committed under `data/bks/` (SINTEF 100- and 200-customers tables, 56 + 60
rows). On top of a benchmark instance the proposal derives a **depot scenario layer**: a mixed
fleet, shifts with a break, 2–4-hour windows and disruption events. Status on 2027-01-02: the ETL
generates 56 seeded depot days (`C101_DEPOT_S7` … `RC208_DEPOT_S7`, 40–120 orders, 3–6 vans with
60 / 100 parcel capacities, 8-hour shift, 30-minute end-of-shift break, 2–4-hour windows, demand
≈ 60 % of capacity) and stores one `scenarios` row per day. `routewise/scenarios.py` runs the what-if
variants on those days and writes `reports/scenarios_<method>_depot.csv`; every depot run links to
its scenario through `runs.scenario_id`. See `docs/decisions.md` D3 and `docs/data_dictionary.md`.

**Known limitations** (carried in the proposal and the report): Euclidean distances ignore congestion
and one-way streets; benchmark vehicles are identical, so our mixed fleet is a derived layer; demand
is static; with no real customer data, external validity rests on comparability with the literature.
We report the gap to best-known solutions and run sensitivity analyses on every derived parameter.

## Method

The model is a capacitated vehicle-routing problem with time windows (CVRPTW):
minimise α·distance + β·lateness + γ·workload imbalance, subject to one visit per customer, vehicle
capacity, time windows, shift length and subtour elimination.

Three methods are compared on the same instances:

| Code | Method | Role |
| --- | --- | --- |
| **B1** | Zone-first assignment + nearest-neighbour sequencing | today's practice, rebuilt — the yardstick |
| **H1** | Clarke–Wright savings + 2-opt / or-opt local search | our own heuristic — explainable, ours to defend |
| **S1** | Google OR-Tools guided local search; CP-SAT on small instances | strong off-the-shelf reference |

Every plan produced by any method passes the **independent validator** before it is reported.
On mixed fleets H1 solves twice (smallest and largest capacity), matches routes to vans
largest-first and keeps a plan only if every route fits its assigned van; S1 uses per-vehicle
capacities directly.

## Status

| Date | Milestone | State |
| --- | --- | --- |
| Nov 2026 | Proposal (2 pages) submitted | done — see `docs/proposal/` |
| Nov 2026 | Proposal presentation (6 + 4 min) | done — see `docs/presentation/` |
| Dec 2026 | Data, schema, validator, baseline B1 | done — 228 benchmark instances loaded (168 Solomon + 60 GH 200), 116 best-known rows |
| Jan 2027 | Depot scenario layer (P2) | done — 56 seeded depot days in the database and `scenarios`, mixed fleet / shift + break / windows, scenario CSV; 46 tests pass (all, OR-Tools installed) |
| Jan 2027 | Evaluation, report, final package | planned |
| Jan 2027 | Final demonstration | planned |

## Documentation

- `docs/proposal/` — the submitted two-page proposal (PDF + editable DOCX)
- `docs/presentation/` — mid-term slides with speaker notes
- `docs/planning/sprint_plan.md` — work plan for the Christmas break
- `docs/data_dictionary.md` — table and field definitions (living document)
- `docs/architecture.md` — how data, models and interface fit together
- `docs/decisions.md` — decision log (e.g. why B1 is kept as specified)

## Academic integrity

This is coursework. All external data, code and AI assistance are acknowledged in the AI-use
declaration submitted with the final package. Benchmarks are cited, not redistributed as our own.
