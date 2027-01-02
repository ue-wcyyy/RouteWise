# Decision log

Short records of project decisions that future readers (and the final report) should not have to
reconstruct from git history.

## D1 — B1 stays exactly as specified in the proposal (2026-12-27)

**Decision.** B1 keeps its proposal definition: zone-first assignment (angular sectors around the
depot) followed by nearest-neighbour sequencing, with a late stop when no remaining customer is
reachable in time. It is deterministic and is not tuned.

**Evidence.** On the 56 Solomon 100-customer instances B1 reaches a mean on-time rate of 72.2 %
and a mean distance gap to best-known of 93.6 % (range 1.9–213 %) with 21.6 vehicles on average.
Only 1 of 56 B1 plans passes the independent validator; the failures are time-window (1 556
stops) and shift-end (196 routes) violations — no capacity, missing-customer or duplicate
violations.

**Rationale.** The proposal already commits to this baseline. A naive baseline is part of the
engineering story: the DSS exists because the current process produces late stops and cannot
quantify the trade-offs. The weakness is a finding to document, not a bug to hide, and changing
the baseline after the fact would weaken the comparison.

**Consequence.** The report records this as a limitation and states how the baseline could be
improved later (time-aware zone assignment / rounds). If time allows, a strengthened variant is
reported as a separate method (e.g. B1b) next to B1 — never as a silent replacement.

## D2 — Data scope: GH 200 and derived Solomon 25 / 50 loaded, default runs stay on Solomon 100 (2027-01-01)

**Decision.** Extend the dataset to 228 instances: the 60 Gehring & Homberger 200-customer files and
the 56+56 Solomon 25 / 50-customer instances derived from the 100-customer files (first 25 / 50
customers, per the SINTEF definition). The derived sets live in `data/raw/solomon25/` and
`data/raw/solomon50/` — siblings of `data/raw/solomon/`, not inside it — and the ETL reads all four
folders. Solver command lines keep their default scope `data/raw/solomon/` (56 instances). GH
400–1 000 remain to be loaded.

**Evidence.** ETL run: 228 instances, 21 800 customers, 7 200 vehicles, 3 178 828 distance rows,
116 best-known rows (56 Solomon + 60 GH 200). A six-instance H1 sanity run on GH 200 produced
feasible plans in 0.19–1.18 s (gaps 11.4–23.9 %; one negative distance gap with 25 vehicles instead
of the published 4 — hierarchical-objective caveat). The 25 / 50 sets have no published best-known
solution.

**Rationale.** The proposal promises 25–1 000 customers and a validation against published
best-known solutions. Loading GH 200 and deriving 25 / 50 fulfils the dataset part without
disturbing the 56-instance runs and reports already produced (B1 / H1 / S1 / scenarios). Keeping the
derived sets outside `solomon/` prevents `iter_instances(raw_dir / "solomon")` from silently
changing the scope of reproduced results.

**Consequence.** `gap_to_bks` is `NULL` for the 25 / 50 sets; GH 400–1 000 still need loading; the
derived and GH 200 instances are not yet part of the default CLI sweeps (library access works).

## D3 — Depot scenario layer implemented in the ETL (2027-01-02)

**Decision.** Implement the operating layer promised in proposal §5 instead of leaving it as a
presentation example. The ETL derives one seeded day per Solomon 100-customer base
(`C101_DEPOT_S7` … `RC208_DEPOT_S7`, seed 7): 40–120 sampled orders, a mixed fleet of 3–6 vans
(60-parcel vans, plus one 100-parcel van from four vans up), an 8-hour shift 0–480 with a
30-minute break reserved at the end (latest return 450), 2–4-hour windows around a
nearest-neighbour reference route, a uniform 5-minute hand-over, and demand at about 60 % of fleet
capacity. Each day is written to `depot`/`customers`/`orders`/`vehicles`/`distance_matrix` and one
`scenarios` row. `vehicles.break_minutes` was added, with 0 for benchmark rows; benchmark instances
keep their homogeneous vehicles (synthesised from `vehicle_count`). All models read
`Instance.vehicle_specs()`. H1 solves mixed fleets twice (smallest and largest capacity), matches
routes to vans largest-first, and keeps a plan only if every route fits its assigned van; S1 uses
the per-vehicle capacities directly. Scenario runs use `--layer depot` and write
`reports/scenarios_<method>_depot.csv`; `runs.scenario_id` links every depot run to its stored day.

**Evidence.** ETL: 284 instances (228 benchmark + 56 depot days), 26 003 customers, 7 434 vehicles,
3 518 653 distance rows, 56 `scenarios` rows, 116 best-known rows. H1 base on the 56 depot days:
56/56 feasible, 100 % on-time, mean 677.7 distance units, 4.2 vans, violations 0. H1 what-if
scenarios (280 rows): base 0 violations, travel −20 % 0, travel +20 % 52 violations (26 days),
demand +20 % 14 violations (7 days), driver absent 110 violations (55 days). The remaining
violations are fleet violations where H1 cannot fit the day into the reduced/expanded fleet;
the validator reports them rather than hiding them. On the six-day S1 sample (5 s budget,
`reports/scenarios_s1_depot.csv`) base, demand +20 % and travel −20 % have zero violations;
travel +20 % misses 2 customers and driver absent misses 22 — S1 stays within the fleet by
dropping customers. Tests: 46 pass with OR-Tools installed (6 skip without it: five S1 tests
plus the S1 fleet test).

**Rationale.** The proposal and the rubric promise a real scenario layer; leaving mixed fleet,
shift with break, windows and seeds unimplemented would make the sensitivity analysis a mock-up.
Keeping the 56 benchmark instances homogeneous preserves comparability with published best-known
values, while the derived layer makes the manager's constraints binding. Seeding by
`f"{seed}:{base.name}"` gives varied, reproducible days instead of 56 identical samples.

**Consequence.** The break is modelled as a reserved end-of-shift block, not a mid-route pause;
H1 remains conservative on heterogeneous fleets and reports fleet violations where its repair
cannot find a plan within the available vans; `data/routewise.db` is still a documented mirror
(solving reads the raw files), and `scenarios` stores the base day definition, while the five
what-if variants are computed in memory from those parameters.
