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
