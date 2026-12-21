# Data dictionary

Living document. Every table, column and derived rule used by the DSS is described here so that any
member (and the instructor) can reproduce a result from `data/raw` alone.

## Conventions

- Time is measured in the same units as the benchmark files (Solomon: minutes). Travel time equals
  Euclidean distance at unit speed — the benchmark convention.
- Node `0` is the depot in every instance.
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
  exists in `data/raw/bks_*.csv`.
- `scenarios.params_json` — e.g. `{"fleet_delta": -1, "speed_factor": 1.2, "demand_factor": 1.2}`.

## Derived rules (to be filled as the ETL is implemented)

| Rule | Definition | Parameter | Where stored |
| --- | --- | --- | --- |
| Mixed fleet | vehicle capacities per scenario | e.g. `60, 60, 60, 100` | `vehicles`, `scenarios` |
| Shift | shift length with break | e.g. 8 h minus 30 min | `vehicles.shift_start/end` |
| Disruption | driver absence / breakdown / +20 % demand | scenario parameters | `scenarios` |
| Travel time | Euclidean distance at unit speed | speed factor per scenario | `distance_matrix`, `scenarios` |

## Reproducibility

`python -m routewise.etl` rebuilds the database from `data/raw` idempotently and writes any derived
rule and seed into `scenarios`. Deleting `data/routewise.db` and re-running must give the same file
(except timestamps).
