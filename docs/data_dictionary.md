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
- A **plan** is one day's assignment and sequence: a set of routes, each an ordered list of customer
  nodes starting and ending at the depot.
- A **scenario** is a what-if variant of a base instance (fleet, speed, demand, absence). Scenarios
  are stored as parameter sets, never as edited copies of the raw files.

## Tables

| Table | What one row means | Key columns |
| --- | --- | --- |
| `depot` | One benchmark instance and its depot node | `instance`, `x`, `y`, `capacity`, `vehicle_count` |
| `customers` | One customer node of an instance | `instance`, `customer_id`, `demand`, `ready_time`, `due_time`, `service_time` |
| `orders` | One delivery request for a given day | `instance`, `order_id`, `customer_id`, `day` |
| `vehicles` | One vehicle available on the day | `vehicle_id`, `capacity`, `shift_start`, `shift_end` |
| `distance_matrix` | Distance / travel time from node A to node B | `from_id`, `to_id`, `distance`, `travel_time` |
| `plans` | One computed plan by one method | `plan_id`, `method`, `seed`, `time_budget`, `feasible`, `total_distance` |
| `plan_stops` | One stop of one route, in visit order | `plan_id`, `route_id`, `seq`, `customer_id`, `arrival`, `departure`, `load_after` |
| `scenarios` | One what-if scenario definition | `scenario_id`, `base_instance`, `params_json` |
| `runs` | One execution record (reproducibility log) | `instance`, `method`, `seed`, `time_budget`, `runtime_s`, `distance`, `gap_to_bks` |
| `best_known` | Published best-known solution of one benchmark instance | `instance`, `vehicles`, `distance`, `reference` |

## Field notes

- `plans.feasible` — set from the **independent validator**, not from the solver's own claim.
- `plans.time_budget` — seconds given to S1/H1; the solver returns its best plan at the deadline.
- `runs.gap_to_bks` — `(distance − best_known) / best_known` for that instance, if a best-known value
  exists in `data/bks/bks_*.csv`; `NULL` otherwise (the derived 25 / 50-customer sets have no
  published best-known solution).
- `scenarios.params_json` — e.g. `{"fleet_delta": -1, "speed_factor": 1.2, "demand_factor": 1.2}`.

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

## Derived rules — implementation status

| Rule | Definition | Status |
| --- | --- | --- |
| Travel time | Euclidean distance at unit speed | implemented — `distance_matrix` |
| Disruption | driver absent, demand +20 %, travel time ±20 % | implemented in `routewise/scenarios.py` as in-memory instance transforms; results in `reports/scenarios_*.csv`; **not** yet stored in the `scenarios` table |
| Mixed fleet | vehicle capacities per scenario | planned — not implemented (vehicles are homogeneous, capacity = benchmark capacity) |
| Shift | shift length with break | planned — not implemented (shift = depot horizon) |

## Reproducibility

`python -m routewise.etl` rebuilds the database from `data/raw` — folders `solomon/`, `solomon25/`,
`solomon50/`, `homberger/` — plus `data/bks` idempotently. Deleting `data/routewise.db` and
re-running gives the same content (on the team machine: 228 instances, 21 800 customers, 7 200
vehicles, 3 178 828 distance rows, 116 best-known rows). The `scenarios` table is currently empty;
it is reserved for the depot scenario layer once that layer stores its rules and seeds.
