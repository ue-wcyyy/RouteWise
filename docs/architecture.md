# Architecture

```
benchmark files (Solomon / Gehring & Homberger, best-known values)
        │
        ▼
routewise.instances   parse .txt -> Instance (depot, customers, vehicles)
        │
        ▼
routewise.etl         validate, write SQLite (benchmark files + depot scenario layer)
        │
        ▼
data/routewise.db     depot · customers · orders · vehicles · distance_matrix · scenarios
        │              (currently a documented mirror: the solvers parse the raw files directly;
        │               reading the model input from SQLite is planned)
        │
        ├──▶ routewise.depot    derive depot days: 40–120 orders, mixed fleet, shift + break,
        │                       window days, seed; stored in SQLite (C101_DEPOT_S7 …)
        ├──▶ B1  baseline (today's practice)          ┐
        ├──▶ H1  own heuristic (Clarke–Wright + LS)   ├─ routewise models
        └──▶ S1  OR-Tools + CP-SAT (small instances)  ┘
        │
        ▼
routewise.validator   independent feasibility check (capacity, windows, shifts, return)
        │
        ▼
routewise.metrics     distance · vehicles · lateness · on-time % · gap-to-BKS
        │
        ├──▶ dashboard/app.py   Streamlit: KPIs, map, plan comparison, explanation panel
        └──▶ notebooks/         evaluation tables and sensitivity curves
```

## Design rules

1. **The validator never imports a solver.** Feasibility is re-derived from the instance and the
   plan; a solver's own feasibility claim is not trusted.
2. **Every method returns the same `Plan` object** (`routewise.plan`), so the three methods are
   compared on identical terms.
3. **One command rebuilds the data**: `python -m routewise.etl` is idempotent and seeded.
4. **Every run is logged** in `runs` with instance, method, seed, time budget and runtime.
5. **The planner stays in charge**: the interface recommends and explains; a human approves a plan.
6. **Derived days are reproducible**: the depot layer is fixed by seed and recorded in `scenarios`;
   solver runs on a depot day link back through `runs.scenario_id`.
