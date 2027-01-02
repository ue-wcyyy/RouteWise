# Data dictionary

Living document. Every table, column and derived rule used by the DSS is described here so that any
member (and the instructor) can reproduce a result from `data/raw` alone.

## Conventions

- Time is measured in the same units as the benchmark files (Solomon: minutes). Travel time equals
  Euclidean distance at unit speed — the benchmark convention.
- Node `0` is the depot in every instance.
- Instance names: `C101` … `RC208` are the Solomon 100-customer instances; `C101_25` / `C101_50`
  are the derived first-25 / first-50-customer sets (SINTEF convention); `C1_2_1` … `RC2_2_10`
  are the Gehring & Homberger 200-customer instances. Names are unique inside `instance`.
- Depot-layer instances are named `<base>_DEPOT_S<seed>`, e.g. `C101_DEPOT_S7` — one derived
  operating day built from the Solomon base `C101` with seed 7 (see below).
- A **plan** is one day's assignment and sequence: a set of routes, each an ordered list of customer
  nodes starting and ending at the depot.
- A **scenario** is a what-if variant of a base instance (fleet, speed, demand, absence). Scenarios
  are stored as parameter sets in `scenarios`, never as edited copies of the raw files. The five
  what-if variants of a depot day (base, driver absent, demand +20 %, travel ±20 %) are computed in
  memory from the stored parameters and written to `reports/scenarios_<method>_depot.csv`.

## Tables

| Table | What one row means | Key columns |
| --- | --- | --- |
| `depot` | One benchmark instance and its depot node | `instance`, `x`, `y`, `capacity`, `vehicle_count` |
| `customers` | One customer node of an instance | `instance`, `customer_id`, `demand`, `ready_time`, `due_time`, `service_time` |
| `orders` | One delivery request for a given day | `instance`, `order_id`, `customer_id`, `day` |
| `vehicles` | One vehicle available on the day | `vehicle_id`, `capacity`, `shift_start`, `shift_end`, `break_minutes` |
| `distance_matrix` | Distance / travel time from node A to node B | `from_id`, `to_id`, `distance`, `travel_time` |
| `plans` | One computed plan by one method | `plan_id`, `method`, `seed`, `time_budget`, `feasible`, `total_distance` |
| `plan_stops` | One stop of one route, in visit order | `plan_id`, `route_id`, `seq`, `customer_id`, `arrival`, `departure`, `load_after` |
| `scenarios` | One what-if scenario definition | `scenario_id`, `base_instance`, `params_json` |
| `runs` | One execution record (reproducibility log) | `instance`, `method`, `seed`, `time_budget`, `runtime_s`, `distance`, `gap_to_bks` |
| `best_known` | Published best-known solution of one benchmark instance | `instance`, `vehicles`, `distance`, `reference` |

## Field notes

- `plans.feasible` — set from the **independent validator**, not from the solver's own claim.
- `plans.time_budget` — seconds given to S1/H1; the solver returns its best plan at the deadline.
- `vehicles.break_minutes` — the paid break is modelled as a block reserved **at the end** of the
  shift (`latest_return = shift_end − break_minutes`); benchmark rows have `0`.
- `runs.gap_to_bks` — `(distance − best_known) / best_known` for that instance, if a best-known value
  exists in `data/bks/bks_*.csv`; `NULL` otherwise (the derived 25 / 50-customer sets have no
  published best-known solution, nor does the depot layer).
- `runs.scenario_id` — filled automatically when `instance` is a depot-layer instance registered in
  `scenarios`, so every depot run is traceable to its day definition.
- `scenarios.params_json` — for the depot layer, e.g. `{"seed": 7, "customers": 62, "fleet": [...],
  "shift_end": 480.0, "break_minutes": 30.0, "windows_allowed": [120, 180, 240],
  "target_demand_share": 0.6, "service_minutes": 5.0, "travel": "Euclidean at unit speed"}`.

## Best-known values

- `data/bks/bks_solomon.csv` — the 56 best-known solutions published on the SINTEF TOP
  100-customers page (<https://www.sintef.no/projectweb/top/vrptw/100-customers/>), scraped on
  2026-12-21.
- `data/bks/bks_homberger.csv` — the 60 best-known solutions published on the SINTEF TOP
  200-customers page (<https://www.sintef.no/projectweb/top/vrptw/200-customers/>), scraped on
  2027-01-01.

Both files have columns instance, vehicles, distance; values are as published, distance rounded to
two decimals. Note the SINTEF convention: minimise vehicles first, distance second — so a distance
below the published value with more vehicles is not an improvement (see `docs/formulation.md`).

## Depot scenario layer (derived operating day)

`routewise/depot.py` derives one day per Solomon 100-customer base and seed (default seed 7) from the
proposal: 40–120 orders sampled from the base customers; a mixed fleet of 3–6 vans (60-parcel vans,
plus one 100-parcel van when the fleet has 4 or more); an 8-hour shift 0–480 with a 30-minute break
reserved at the end (return by 450); 2–4-hour customer windows placed around a nearest-neighbour
reference route; a uniform 5-minute hand-over; total demand ≈ 60 % of fleet capacity. Every choice
is fixed by the seed; the ETL generates the 56 depot days (`C101_DEPOT_S7` … `RC208_DEPOT_S7`) and
one `scenarios` row per day.

## Derived rules — implementation status

| Rule | Definition | Status |
| --- | --- | --- |
| Travel time | Euclidean distance at unit speed | implemented — `distance_matrix` |
| Depot day | orders, windows, demand, fleet, shift, break, seed | implemented — `routewise/depot.py`, written by the ETL, one `scenarios` row per day |
| Mixed fleet | vehicle capacities per scenario | implemented — `vehicles` rows carry a capacity per vehicle; B1/validator/metrics/H1/S1 read `Instance.vehicle_specs()`; H1 matches routes to vans largest-first, S1 uses per-vehicle capacities |
| Shift with break | 8-hour shift with a paid break | implemented — vehicles carry `shift_start`, `shift_end`, `break_minutes`; break reserved at the end of the shift (return by 450) |
| Disruption | driver absent, demand +20 %, travel ±20 % | implemented — `routewise/scenarios.py` transforms the stored day in memory; results in `reports/scenarios_<method>_depot.csv`; the `scenarios` table stores the base day definition and seeds |

## Reproducibility

`python -m routewise.etl` rebuilds the database from `data/raw` — folders `solomon/`, `solomon25/`,
`solomon50/`, `homberger/` — plus `data/bks`, then adds the 56 depot days, idempotently. Deleting
`data/routewise.db` and re-running gives the same content (on the team machine: 284 instances —
228 benchmark + 56 depot days; 26 003 customers, 7 434 vehicles, 3 518 653 distance rows, 56
scenarios, 116 best-known rows).
