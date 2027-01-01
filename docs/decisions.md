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
