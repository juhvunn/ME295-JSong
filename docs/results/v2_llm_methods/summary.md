# Benchmark v2: summary

1095 finished runs from `runs\bench\v2`; methods: agent, baseline_fixed_topology, random_catalog, random_fixed_topology, random_fixed_topology_oracle, one_shot_llm; budget 12 sims. Success = all metrics in range (stop_reason all_pass). The oracle is not run on D or hand targets. Infrastructure errors left out (re-run): 0.

Random-method knob range: random catalog: full knob range [0, 1] with end stops; random fixed-topo: full knob range [0, 1] with end stops; oracle: full knob range [0, 1] with end stops

Code commits per method (runs): agent: 1d14c835bc ×75; agent fixed-topo: 1d14c835bc ×45; random catalog: 798d2711c0 ×300; random fixed-topo: 798d2711c0 ×300; oracle: 798d2711c0 ×300; one-shot LLM: 6b53963089 ×75

one-shot LLM: one Planner proposal from the targets alone, simulated once (budget 1 simulation, no common start step); success = that design passes every window and DC check.

## Full set

Success rate (successful runs / runs, 95 % Wilson interval).

| Group | agent | agent fixed-topo | random catalog | random fixed-topo | oracle | one-shot LLM |
|---|---|---|---|---|---|---|
| B | 94 % (33/35) [81–98] | 0 % (0/21) [0–15] | 21 % (30/140) [15–29] | 0 % (0/140) [0–3] | 42 % (59/140) [34–50] | 3 % (1/35) [1–15] |
| C | 72 % (29/40) [57–84] | 0 % (0/24) [0–14] | 8 % (13/160) [5–13] | 0 % (0/160) [0–2] | 38 % (60/160) [30–45] | 0 % (0/40) [0–9] |
| All | 83 % (62/75) [73–90] | 0 % (0/45) [0–8] | 14 % (43/300) [11–19] | 0 % (0/300) [0–1] | 40 % (119/300) [34–45] | 1 % (1/75) [0–7] |

## Block order, full set (2-block chains)

Runs that simulated at least one 2-block chain; of those, runs that tried the same two blocks in both orders. C targets: runs that tried the solution's order vs only the reversed order (solution chain from `benchmarks/v2_solutions.yaml`).

| Method | Runs | With a 2-block chain | Both orders of a pair | C runs | C: solution order tried | C: only reversed order tried |
|---|---|---|---|---|---|---|
| agent | 75 | 46 | 2 | 40 | 17 | 15 |
| agent fixed-topo | 45 | 0 | 0 | 24 | 0 | 0 |
| random catalog | 300 | 297 | 41 | 160 | 76 | 52 |
| random fixed-topo | 300 | 0 | 0 | 160 | 0 | 0 |
| oracle | 300 | 220 | 0 | 160 | 160 | 0 |
| one-shot LLM | 75 | 26 | 0 | 40 | 18 | 3 |

## Details (full set)

| Method | Group | Runs | Success | Median sims to success | Median best score | Mean topology changes | Median wall s | Flagged runs | Tokens in/out | API-equivalent cost USD (no per-token billing) |
|---|---|---|---|---|---|---|---|---|---|---|
| agent | B | 35 | 94 % | 3 | 0 | 1.49 | 20.9 | 0 | 844125/86208 | 5.10 |
| agent | C | 40 | 72 % | 6 | 0 | 2.05 | 70.7 | 0 | 2023542/271283 | 13.52 |
| agent | All | 75 | 83 % | 5 | 0 | 1.79 | 43.8 | 0 | 2867667/357491 | 18.62 |
| agent fixed-topo | B | 21 | 0 % | – | 0.532 | 0.00 | 153.4 | 0 | 2872783/305402 | 17.60 |
| agent fixed-topo | C | 24 | 0 % | – | 0.219 | 0.00 | 204.0 | 0 | 3602354/386929 | 22.15 |
| agent fixed-topo | All | 45 | 0 % | – | 0.248 | 0.00 | 195.8 | 0 | 6475137/692331 | 39.75 |
| random catalog | B | 140 | 21 % | 6.5 | 0.505 | 8.25 | 5.9 | 0 | 0/0 | 0.00 |
| random catalog | C | 160 | 8 % | 9 | 0.465 | 9.05 | 5.4 | 0 | 0/0 | 0.00 |
| random catalog | All | 300 | 14 % | 8 | 0.475 | 8.68 | 5.6 | 0 | 0/0 | 0.00 |
| random fixed-topo | B | 140 | 0 % | – | 0.878 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| random fixed-topo | C | 160 | 0 % | – | 0.644 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| random fixed-topo | All | 300 | 0 % | – | 0.771 | 0.00 | 4.8 | 0 | 0/0 | 0.00 |
| oracle | B | 140 | 42 % | 8 | 0.0276 | 0.00 | 3.7 | 0 | 0/0 | 0.00 |
| oracle | C | 160 | 38 % | 6 | 0.0745 | 0.00 | 7.2 | 0 | 0/0 | 0.00 |
| oracle | All | 300 | 40 % | 7 | 0.0469 | 0.00 | 6.2 | 0 | 0/0 | 0.00 |
| one-shot LLM | B | 35 | 3 % | 1 | 3.73 | 0.00 | 9.0 | 0 | 155077/26025 | 1.14 |
| one-shot LLM | C | 40 | 0 % | – | 1.53 | 0.00 | 13.4 | 0 | 176600/44038 | 1.59 |
| one-shot LLM | All | 75 | 1 % | 1 | 1.87 | 0.00 | 11.7 | 0 | 331677/70063 | 2.73 |

Median best score: per run, the lowest score among steps whose DC checks pass and whose check reported no error (a DC-failing step never counts as score 0); runs without such a step are left out of the median and counted in brackets.

## Solution chain tried (per target, all categories)

Per run, from the simulated candidates (solution chain from `benchmarks/v2_solutions.yaml`; blocks and order only, knob values ignored): exact = simulated the solution's chain in the solution's order at least once; other order = never exact but simulated the same blocks in another order (possible only for 2-block solutions); neither = never simulated those blocks in any order as a whole chain. First sim = the simulation (1 = first, the common start step included, as in sims_used) at which the exact chain was first simulated, over runs that did; median (min–max).

| Target | Cat. | Solution chain | Method | Runs | Exact | Other order | Neither | First sim with exact chain |
|---|---|---|---|---|---|---|---|---|
| G01 | B | dist_distplus | agent | 5 | 5 | n/a | 0 | 2 (2–2) |
| G01 | B | dist_distplus | agent fixed-topo | 3 | 0 | n/a | 3 | – |
| G01 | B | dist_distplus | random catalog | 20 | 15 | n/a | 5 | 4 (2–11) |
| G01 | B | dist_distplus | random fixed-topo | 20 | 0 | n/a | 20 | – |
| G01 | B | dist_distplus | oracle | 20 | 20 | n/a | 0 | 1 (1–1) |
| G01 | B | dist_distplus | one-shot LLM | 5 | 5 | n/a | 0 | 1 (1–1) |
| G02 | B | dist_distplus -> od_ts808 | agent | 5 | 0 | 0 | 5 | – |
| G02 | B | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G02 | B | dist_distplus -> od_ts808 | random catalog | 20 | 12 | 4 | 4 | 5 (3–11) |
| G02 | B | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G02 | B | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G02 | B | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 0 | 5 | – |
| G03 | B | fuzz_ff_si | agent | 5 | 5 | n/a | 0 | 2 (2–2) |
| G03 | B | fuzz_ff_si | agent fixed-topo | 3 | 0 | n/a | 3 | – |
| G03 | B | fuzz_ff_si | random catalog | 20 | 18 | n/a | 2 | 5 (2–12) |
| G03 | B | fuzz_ff_si | random fixed-topo | 20 | 0 | n/a | 20 | – |
| G03 | B | fuzz_ff_si | oracle | 20 | 20 | n/a | 0 | 1 (1–1) |
| G03 | B | fuzz_ff_si | one-shot LLM | 5 | 4 | n/a | 1 | 1 (1–1) |
| G04 | B | fuzz_ff_si | agent | 5 | 5 | n/a | 0 | 2 (2–2) |
| G04 | B | fuzz_ff_si | agent fixed-topo | 3 | 0 | n/a | 3 | – |
| G04 | B | fuzz_ff_si | random catalog | 20 | 19 | n/a | 1 | 5 (2–12) |
| G04 | B | fuzz_ff_si | random fixed-topo | 20 | 0 | n/a | 20 | – |
| G04 | B | fuzz_ff_si | oracle | 20 | 20 | n/a | 0 | 1 (1–1) |
| G04 | B | fuzz_ff_si | one-shot LLM | 5 | 4 | n/a | 1 | 1 (1–1) |
| G05 | B | fuzz_ff_si | agent | 5 | 5 | n/a | 0 | 2 (2–2) |
| G05 | B | fuzz_ff_si | agent fixed-topo | 3 | 0 | n/a | 3 | – |
| G05 | B | fuzz_ff_si | random catalog | 20 | 19 | n/a | 1 | 5 (2–12) |
| G05 | B | fuzz_ff_si | random fixed-topo | 20 | 0 | n/a | 20 | – |
| G05 | B | fuzz_ff_si | oracle | 20 | 20 | n/a | 0 | 1 (1–1) |
| G05 | B | fuzz_ff_si | one-shot LLM | 5 | 5 | n/a | 0 | 1 (1–1) |
| G06 | B | dist_distplus -> od_ts808 | agent | 5 | 1 | 0 | 4 | 8 (8–8) |
| G06 | B | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G06 | B | dist_distplus -> od_ts808 | random catalog | 20 | 11 | 4 | 5 | 4 (3–10) |
| G06 | B | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G06 | B | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G06 | B | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 3 | 2 | – |
| G07 | B | fuzz_ff_si -> od_ts808 | agent | 5 | 4 | 0 | 1 | 5 (5–5) |
| G07 | B | fuzz_ff_si -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G07 | B | fuzz_ff_si -> od_ts808 | random catalog | 20 | 20 | 0 | 0 | 4 (2–12) |
| G07 | B | fuzz_ff_si -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G07 | B | fuzz_ff_si -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G07 | B | fuzz_ff_si -> od_ts808 | one-shot LLM | 5 | 0 | 0 | 5 | – |
| G08 | C | dist_distplus -> od_ts808 | agent | 5 | 1 | 4 | 0 | 3 (3–3) |
| G08 | C | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G08 | C | dist_distplus -> od_ts808 | random catalog | 20 | 12 | 4 | 4 | 5 (3–11) |
| G08 | C | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G08 | C | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G08 | C | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 1 | 4 | – |
| G09 | C | od_ts808 -> dist_distplus | agent | 5 | 3 | 2 | 0 | 3 (2–5) |
| G09 | C | od_ts808 -> dist_distplus | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G09 | C | od_ts808 -> dist_distplus | random catalog | 20 | 7 | 9 | 4 | 6 (5–12) |
| G09 | C | od_ts808 -> dist_distplus | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G09 | C | od_ts808 -> dist_distplus | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G09 | C | od_ts808 -> dist_distplus | one-shot LLM | 5 | 4 | 1 | 0 | 1 (1–1) |
| G10 | C | dist_distplus -> od_ts808 | agent | 5 | 0 | 1 | 4 | – |
| G10 | C | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G10 | C | dist_distplus -> od_ts808 | random catalog | 20 | 12 | 4 | 4 | 5 (3–11) |
| G10 | C | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G10 | C | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G10 | C | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 0 | 5 | – |
| G11 | C | dist_distplus -> od_ts808 | agent | 5 | 0 | 1 | 4 | – |
| G11 | C | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G11 | C | dist_distplus -> od_ts808 | random catalog | 20 | 12 | 4 | 4 | 5 (3–11) |
| G11 | C | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G11 | C | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G11 | C | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 0 | 5 | – |
| G12 | C | od_ts808 -> dist_distplus | agent | 5 | 3 | 2 | 0 | 2 (2–2) |
| G12 | C | od_ts808 -> dist_distplus | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G12 | C | od_ts808 -> dist_distplus | random catalog | 20 | 7 | 9 | 4 | 6 (5–12) |
| G12 | C | od_ts808 -> dist_distplus | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G12 | C | od_ts808 -> dist_distplus | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G12 | C | od_ts808 -> dist_distplus | one-shot LLM | 5 | 4 | 1 | 0 | 1 (1–1) |
| G13 | C | od_ts808 -> dist_distplus | agent | 5 | 4 | 1 | 0 | 2 (2–2) |
| G13 | C | od_ts808 -> dist_distplus | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G13 | C | od_ts808 -> dist_distplus | random catalog | 20 | 7 | 9 | 4 | 6 (5–12) |
| G13 | C | od_ts808 -> dist_distplus | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G13 | C | od_ts808 -> dist_distplus | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G13 | C | od_ts808 -> dist_distplus | one-shot LLM | 5 | 5 | 0 | 0 | 1 (1–1) |
| G14 | C | od_ts808 -> dist_distplus | agent | 5 | 4 | 1 | 0 | 2 (2–2) |
| G14 | C | od_ts808 -> dist_distplus | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G14 | C | od_ts808 -> dist_distplus | random catalog | 20 | 7 | 9 | 4 | 6 (5–12) |
| G14 | C | od_ts808 -> dist_distplus | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G14 | C | od_ts808 -> dist_distplus | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G14 | C | od_ts808 -> dist_distplus | one-shot LLM | 5 | 5 | 0 | 0 | 1 (1–1) |
| G15 | C | dist_distplus -> od_ts808 | agent | 5 | 2 | 3 | 0 | 7 (5–9) |
| G15 | C | dist_distplus -> od_ts808 | agent fixed-topo | 3 | 0 | 0 | 3 | – |
| G15 | C | dist_distplus -> od_ts808 | random catalog | 20 | 12 | 4 | 4 | 5 (3–11) |
| G15 | C | dist_distplus -> od_ts808 | random fixed-topo | 20 | 0 | 0 | 20 | – |
| G15 | C | dist_distplus -> od_ts808 | oracle | 20 | 20 | 0 | 0 | 1 (1–1) |
| G15 | C | dist_distplus -> od_ts808 | one-shot LLM | 5 | 0 | 0 | 5 | – |
| pooled B | B |  | agent | 35 | 25 | 0 | 10 | 2 (2–8) |
| pooled B | B |  | agent fixed-topo | 21 | 0 | 0 | 21 | – |
| pooled B | B |  | random catalog | 140 | 114 | 8 | 18 | 5 (2–12) |
| pooled B | B |  | random fixed-topo | 140 | 0 | 0 | 140 | – |
| pooled B | B |  | oracle | 140 | 140 | 0 | 0 | 1 (1–1) |
| pooled B | B |  | one-shot LLM | 35 | 18 | 3 | 14 | 1 (1–1) |
| pooled C | C |  | agent | 40 | 17 | 15 | 8 | 2 (2–9) |
| pooled C | C |  | agent fixed-topo | 24 | 0 | 0 | 24 | – |
| pooled C | C |  | random catalog | 160 | 76 | 52 | 32 | 6 (3–12) |
| pooled C | C |  | random fixed-topo | 160 | 0 | 0 | 160 | – |
| pooled C | C |  | oracle | 160 | 160 | 0 | 0 | 1 (1–1) |
| pooled C | C |  | one-shot LLM | 40 | 18 | 3 | 19 | 1 (1–1) |
| pooled All | All |  | agent | 75 | 42 | 15 | 18 | 2 (2–9) |
| pooled All | All |  | agent fixed-topo | 45 | 0 | 0 | 45 | – |
| pooled All | All |  | random catalog | 300 | 190 | 60 | 50 | 5 (2–12) |
| pooled All | All |  | random fixed-topo | 300 | 0 | 0 | 300 | – |
| pooled All | All |  | oracle | 300 | 300 | 0 | 0 | 1 (1–1) |
| pooled All | All |  | one-shot LLM | 75 | 36 | 6 | 33 | 1 (1–1) |

## Per target (successes / runs; median sims to success)

Defaults pass = the solution's chain at default settings already passes (analysis flag).

| Target | Cat. | Subset | Defaults pass | agent | agent fixed-topo | random catalog | random fixed-topo | oracle | one-shot LLM |
|---|---|---|---|---|---|---|---|---|---|
| G01 | B |  | – | 5/5 (4) | 0/3 (–) | 4/20 (6.5) | 0/20 (–) | 9/20 (9) | 1/5 (1) |
| G02 | B |  | – | 4/5 (7.5) | 0/3 (–) | 3/20 (8) | 0/20 (–) | 4/20 (6) | 0/5 (–) |
| G03 | B |  | – | 5/5 (4) | 0/3 (–) | 7/20 (6) | 0/20 (–) | 11/20 (9) | 0/5 (–) |
| G04 | B |  | – | 5/5 (3) | 0/3 (–) | 4/20 (6.5) | 0/20 (–) | 5/20 (5) | 0/5 (–) |
| G05 | B |  | – | 5/5 (3) | 0/3 (–) | 5/20 (5) | 0/20 (–) | 11/20 (4) | 0/5 (–) |
| G06 | B |  | – | 5/5 (3) | 0/3 (–) | 3/20 (7) | 0/20 (–) | 7/20 (6) | 0/5 (–) |
| G07 | B |  | – | 4/5 (6) | 0/3 (–) | 4/20 (10) | 0/20 (–) | 12/20 (8) | 0/5 (–) |
| G08 | C |  | – | 4/5 (7) | 0/3 (–) | 1/20 (12) | 0/20 (–) | 10/20 (8.5) | 0/5 (–) |
| G09 | C |  | – | 4/5 (8) | 0/3 (–) | 3/20 (8) | 0/20 (–) | 9/20 (8) | 0/5 (–) |
| G10 | C |  | – | 4/5 (6) | 0/3 (–) | 0/20 (–) | 0/20 (–) | 8/20 (5) | 0/5 (–) |
| G11 | C |  | – | 1/5 (11) | 0/3 (–) | 1/20 (12) | 0/20 (–) | 5/20 (9) | 0/5 (–) |
| G12 | C |  | – | 4/5 (5) | 0/3 (–) | 2/20 (10.5) | 0/20 (–) | 6/20 (6) | 0/5 (–) |
| G13 | C |  | – | 5/5 (5) | 0/3 (–) | 2/20 (10.5) | 0/20 (–) | 8/20 (4.5) | 0/5 (–) |
| G14 | C |  | – | 4/5 (5) | 0/3 (–) | 2/20 (10.5) | 0/20 (–) | 7/20 (4) | 0/5 (–) |
| G15 | C |  | – | 3/5 (7) | 0/3 (–) | 2/20 (6.5) | 0/20 (–) | 7/20 (7) | 0/5 (–) |
