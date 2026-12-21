# Data

The raw benchmark instances are **not committed** (size, licensing clarity). Download them into
`data/raw/` as described below; `routewise.etl` reads only from that folder.

## Where to download

| Family | Size | Source | Place in |
| --- | --- | --- | --- |
| Solomon (1987) | 25 / 50 / 100 customers, 56 instances | <https://www.sintef.no/projectweb/top/vrptw/solomon-benchmark/> | `data/raw/solomon/` |
| Gehring & Homberger (2002) | 200 / 400 / 600 / 800 / 1 000 customers | <https://www.sintef.no/projectweb/top/vrptw/homberger-benchmark/> | `data/raw/homberger/` |

Both pages also publish **best-known solutions**. The Solomon 100-customer table has been scraped
and committed at `data/bks/bks_solomon.csv` (columns: instance, vehicles, distance) so that
gap-to-best-known is computed from a file in the repository. Add a `bks_homberger.csv` the same way
when the extended instances are loaded.

## Text format (Solomon-family)

```
<number of vehicles> <capacity>          e.g.   25 200

CUSTOMER
XCOORD  YCOORD  DEMAND  READYTIME  DUETIME  SERVICETIME
...
```

The depot is customer 0. Travel time equals Euclidean distance (unit speed), the standard benchmark
convention. The Gehring & Homberger files use the same layout; check the column headers in each file
before parsing.

## Expected folder after download

```
data/
├── bks/
│   └── bks_solomon.csv        committed (scraped from the SINTEF table)
├── raw/
│   ├── solomon/       C101.txt ... RC208.txt (the SINTEF zip extracts into In/)
│   ├── homberger/     c1_2_1.txt ... rc2_10_5.txt
│   └── solomon-100.zip
└── routewise.db       created by `python -m routewise.etl` (git-ignored)
```

## Depot scenario layer (derived, not downloaded)

The scenario layer is computed by `routewise.etl` from a benchmark instance:

- mixed fleet — e.g. three 60-parcel vans and one 100-parcel van;
- 8-hour shifts with a break, 2–4-hour customer windows;
- disruptions — driver absence, breakdown, +20 % demand;
- every rule, parameter and random seed stored in the `scenarios` table and the data dictionary.
