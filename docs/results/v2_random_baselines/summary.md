# Benchmark v2: summary

900 finished runs from `runs\bench\v2`; methods: random_catalog, random_fixed_topology, random_fixed_topology_oracle; budget 12 sims. Success = all metrics in range (stop_reason all_pass). The oracle is not run on D or hand targets. Infrastructure errors left out (re-run): 0.

Random-method knob range: random catalog: full knob range [0, 1] with end stops; random fixed-topo: full knob range [0, 1] with end stops; oracle: full knob range [0, 1] with end stops

Code commits per method (runs): random catalog: 798d2711c0 ×300; random fixed-topo: 798d2711c0 ×300; oracle: 798d2711c0 ×300

## Full set

Success rate (successful runs / runs, 95 % Wilson interval).

| Group | random catalog | random fixed-topo | oracle |
|---|---|---|---|
| B | 21 % (30/140) [15–29] | 0 % (0/140) [0–3] | 42 % (59/140) [34–50] |
| C | 8 % (13/160) [5–13] | 0 % (0/160) [0–2] | 38 % (60/160) [30–45] |
| All | 14 % (43/300) [11–19] | 0 % (0/300) [0–1] | 40 % (119/300) [34–45] |

## Block order, full set (2-block chains)

Runs that simulated at least one 2-block chain; of those, runs that tried the same two blocks in both orders. C targets: runs that tried the solution's order vs only the reversed order (solution chain from `benchmarks/v2_solutions.yaml`).

| Method | Runs | With a 2-block chain | Both orders of a pair | C runs | C: solution order tried | C: only reversed order tried |
|---|---|---|---|---|---|---|
| random catalog | 300 | 297 | 41 | 160 | 76 | 52 |
| random fixed-topo | 300 | 0 | 0 | 160 | 0 | 0 |
| oracle | 300 | 220 | 0 | 160 | 160 | 0 |

## Details (full set)

| Method | Group | Runs | Success | Median sims to success | Median best score | Mean topology changes | Median wall s | Flagged runs | Tokens in/out | API-equivalent cost USD (no per-token billing) |
|---|---|---|---|---|---|---|---|---|---|---|
| random catalog | B | 140 | 21 % | 6.5 | 0.505 | 8.25 | 5.9 | 0 | 0/0 | 0.00 |
| random catalog | C | 160 | 8 % | 9 | 0.465 | 9.05 | 5.4 | 0 | 0/0 | 0.00 |
| random catalog | All | 300 | 14 % | 8 | 0.475 | 8.68 | 5.6 | 0 | 0/0 | 0.00 |
| random fixed-topo | B | 140 | 0 % | – | 0.878 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| random fixed-topo | C | 160 | 0 % | – | 0.644 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| random fixed-topo | All | 300 | 0 % | – | 0.771 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| oracle | B | 140 | 42 % | 8 | 0.0276 | 0.00 | 3.7 | 0 | 0/0 | 0.00 |
| oracle | C | 160 | 38 % | 6 | 0.0745 | 0.00 | 7.2 | 0 | 0/0 | 0.00 |
| oracle | All | 300 | 40 % | 7 | 0.0469 | 0.00 | 6.2 | 0 | 0/0 | 0.00 |

Median best score: per run, the lowest score among steps whose DC checks pass and whose check reported no error (a DC-failing step never counts as score 0); runs without such a step are left out of the median and counted in brackets.

## Per target (successes / runs; median sims to success)

Defaults pass = the solution's chain at default settings already passes (analysis flag).

| Target | Cat. | Subset | Defaults pass | random catalog | random fixed-topo | oracle |
|---|---|---|---|---|---|---|
| G01 | B |  | – | 4/20 (6.5) | 0/20 (–) | 9/20 (9) |
| G02 | B |  | – | 3/20 (8) | 0/20 (–) | 4/20 (6) |
| G03 | B |  | – | 7/20 (6) | 0/20 (–) | 11/20 (9) |
| G04 | B |  | – | 4/20 (6.5) | 0/20 (–) | 5/20 (5) |
| G05 | B |  | – | 5/20 (5) | 0/20 (–) | 11/20 (4) |
| G06 | B |  | – | 3/20 (7) | 0/20 (–) | 7/20 (6) |
| G07 | B |  | – | 4/20 (10) | 0/20 (–) | 12/20 (8) |
| G08 | C |  | – | 1/20 (12) | 0/20 (–) | 10/20 (8.5) |
| G09 | C |  | – | 3/20 (8) | 0/20 (–) | 9/20 (8) |
| G10 | C |  | – | 0/20 (–) | 0/20 (–) | 8/20 (5) |
| G11 | C |  | – | 1/20 (12) | 0/20 (–) | 5/20 (9) |
| G12 | C |  | – | 2/20 (10.5) | 0/20 (–) | 6/20 (6) |
| G13 | C |  | – | 2/20 (10.5) | 0/20 (–) | 8/20 (4.5) |
| G14 | C |  | – | 2/20 (10.5) | 0/20 (–) | 7/20 (4) |
| G15 | C |  | – | 2/20 (6.5) | 0/20 (–) | 7/20 (7) |
