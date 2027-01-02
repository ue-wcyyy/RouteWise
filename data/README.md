# Data

The raw benchmark instances are **not committed** (size, licensing clarity). They live under
`data/raw/` in four folders — `solomon/`, `solomon25/`, `solomon50/`, `homberger/` — and
`routewise.etl` reads all four. The best-known solutions are committed under `data/bks/`.

## Where to download

| Family | Size | Source | Place in |
| --- | --- | --- | --- |
| Solomon (1987), 100 customers | 56 instances | <https://www.sintef.no/globalassets/project/top/vrptw/solomon/solomon-100.zip> (linked from the Solomon benchmark page) | `data/raw/solomon/` (extract into `In/`) |
| Solomon (1987), 25 / 50 customers | 56 instances each, **derived** | SINTEF convention: first 25 / 50 customers of each 100-customer file | `data/raw/solomon25/`, `data/raw/solomon50/` |
| Gehring & Homberger (2002), 200 customers | 60 instances | <https://www.sintef.no/globalassets/project/top/vrptw/homberger/200/homberger_200_customer_instances.zip> (linked from the benchmark page) | `data/raw/homberger/` |
| Gehring & Homberger (2002), 400–1 000 customers | not loaded yet | <https://www.sintef.no/projectweb/top/vrptw/homberger-benchmark/> | — |

The two SINTEF pages for 25 and 50 customers state that the instances are the first 25 / 50
customers of the corresponding 100-customer file. Run

```powershell
python tools/derive_solomon_subinstances.py
```

after extracting the 100-customer files. It writes `C101_25.txt` … `RC208_50.txt` next to — not
inside — `data/raw/solomon/`. The solver command lines (`python -m routewise.h1`, `routewise.s1`,
`routewise.scenarios`, `routewise.b1`) iterate `data/raw/solomon/` only, so the default runs keep
using the original 56 instances and the earlier reports stay comparable.

## Best-known solutions

| File | Source | Rows | Columns |
| --- | --- | --- | --- |
| `data/bks/bks_solomon.csv` | 100-customers page, scraped 2026-12-21 | 56 | instance, vehicles, distance |
| `data/bks/bks_homberger.csv` | 200-customers page, scraped 2027-01-01 | 60 | instance, vehicles, distance |

Values are as published (distance to two decimals). SINTEF minimises vehicles first and distance
second, so a distance below the published value with more vehicles is not an improvement (see
`docs/formulation.md`). The derived 25 / 50-customer sets have **no** published best-known solution —
they are not independent benchmark instances — so `gap_to_bks` stays `NULL` for them.

## Text format (Solomon family)

```
<number of vehicles> <capacity>          e.g.   25 200

CUSTOMER
XCOORD  YCOORD  DEMAND  READYTIME  DUETIME  SERVICETIME
...
```

The depot is customer 0. Travel time equals Euclidean distance (unit speed), the standard benchmark
convention. The Gehring & Homberger files use the same layout with upper-case `.TXT` names
(`C1_2_1.TXT` …); `iter_instances` reads them unchanged.

## Expected folder after download and derivation

```
data/
├── bks/
│   ├── bks_solomon.csv        committed (SINTEF 100-customers table)
│   └── bks_homberger.csv      committed (SINTEF 200-customers table)
├── raw/
│   ├── solomon/In/            C101.txt ... RC208.txt (from solomon-100.zip)
│   ├── solomon25/             C101_25.txt ... RC208_25.txt (derived)
│   ├── solomon50/             C101_50.txt ... RC208_50.txt (derived)
│   ├── homberger/             C1_2_1.TXT ... RC2_2_10.TXT (from the 200 zip)
│   └── *.zip                  optional downloaded archives
└── routewise.db               created by `python -m routewise.etl` (git-ignored)
```

## Loaded on the team machine (2027-01-02)

`python -m routewise.etl` reports 284 instances: 228 benchmark instances (168 Solomon
25 / 50 / 100 + 60 Gehring & Homberger 200) plus the 56 derived depot days (`C101_DEPOT_S7` …
`RC208_DEPOT_S7`), with 26 003 customers, 7 434 vehicles, 3 518 653 distance rows, 56 scenario rows
and 116 best-known rows (56 + 60) in `data/routewise.db` (about 204 MB, git-ignored). Re-running the
ETL rebuilds the same content from `data/raw` and `data/bks`.

## Depot scenario layer — status

The scenario layer announced in the proposal is **implemented** in `routewise/depot.py` and written
by the ETL:

- Each of the 56 Solomon 100-customer bases becomes one seeded operating day (default seed 7):
  40–120 sampled orders, mixed fleet of 3–6 vans (60-parcel vans plus a 100-parcel van from four
  vans up), 8-hour shift with a 30-minute break reserved at the end, 2–4-hour windows, 5-minute
  hand-overs, demand ≈ 60 % of fleet capacity. The day is stored as regular instance rows and one
  `scenarios` row with its parameters and seed. See `routewise/depot.py` and decision D3.
- What-if runs: `routewise/scenarios.py` transforms a stored day in memory — driver absent, demand
  +20 %, travel time ±20 % — runs H1 / S1 and writes `reports/scenarios_<method>_depot.csv`. Every
  depot run links back through `runs.scenario_id`.

The raw benchmark files remain the source of truth for the models; `data/routewise.db` is a
documented mirror used for reporting and the dashboard.
