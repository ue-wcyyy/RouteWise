# Architecture

```
benchmark files (Solomon / Gehring & Homberger, best-known values)
        │
        ▼
routewise.instances   parse .txt -> Instance (depot, customers, vehicles)
        │
        ▼
routewise.etl         add depot scenario layer, validate, write SQLite
        │
        ▼
data/routewise.db     depot · customers · orders · vehicles · distance_matrix
        │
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
