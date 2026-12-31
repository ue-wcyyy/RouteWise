# CVRPTW formulation (as implemented)

## Sets and data
- Nodes N = {0, 1..n}; 0 is the depot, C = N \ {0} the customers. Vehicles K = {1..m}.
- d_ij: Euclidean distance; travel time t_ij = d_ij (unit speed).
- q_i demand, [e_i, l_i] window for the start of service, s_i service time (s_0 = 0).
- Q vehicle capacity; [e_0, l_0] depot horizon.

## Variables
- x_ijk = 1 if vehicle k drives from i to j, else 0.
- T_ik: time vehicle k starts service at i.

## Objective
    minimise  sum_k sum_i sum_j d_ij x_ijk

## Constraints
1. Each customer is visited once:      sum_k sum_j x_ijk = 1                  for i in C
2. A used vehicle leaves and returns:  sum_j x_0jk = sum_i x_i0k <= 1         for k in K
3. Flow conservation:                  sum_i x_ihk = sum_j x_hjk              for h in C, k in K
4. Capacity:                           sum_i q_i sum_j x_ijk <= Q             for k in K
5. Time propagation:                   x_ijk = 1  =>  T_jk >= T_ik + s_i + t_ij   (j in C)
   with T_0k = e_0
6. Time windows:                       e_i <= T_ik <= l_i                     for i in C
7. Return within the horizon:          x_i0k = 1  =>  T_ik + s_i + t_i0 <= l_0

Waiting before e_i is allowed. Positive travel or service times in (5) rule out subtours.

## How each method treats it
| Method | Approach | Hard constraints | If it cannot satisfy them |
| --- | --- | --- | --- |
| B1 | angular zones + nearest neighbour | capacity | serves customers late |
| H1 | Clarke-Wright + 2-opt / or-opt | capacity, windows, horizon (fleet repaired after) | validator reports the violation |
| S1 | OR-Tools guided local search | all | leaves customers unserved (large penalty) |

## Simplifications
- Distance only: no lateness term (windows are hard in H1 and S1) and no workload-balance term.
- No driver break and no mixed fleet; the shift is the depot horizon.
- Vehicle count is capped by the fleet but not minimised, while the SINTEF best-known solutions
  minimise vehicles first and distance second. A negative distance gap with more vehicles is
  therefore not an improvement on the best-known solution.
