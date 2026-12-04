# Benchmark v2: topology-requiring targets (final report F7)

Generator: `scripts/make_benchmark_v2.py` (rules in its docstring): v1's generator functions unchanged (floors,
eligibility, 5 % hit-rate calibration), only B and C targets, each accepted only after a built-in reachability
check (od_ts808 must not reach it by corner grid, 2000 full-range samples per block, generator pool, single-block
designs from existing benchmark runs, and local search; C targets: no single block reaches it). Quotas: B 7, C 8.
Run: `python -m scripts.make_benchmark_v2 --seed 1203 --samples 2000 --workers 2`, started 2026-12-03 00:42 -08:00.

## Pre-registered stopping rule (recorded 2026-12-03 01:01 -08:00, before any target was found)

Recorded while the generation run was still in phase 2 (reachability evidence): no candidate target had been
tried, and no `benchmarks/v2*.yaml` existed.

If phase 3 reaches the attempt limit (`--max-attempts`, 6000) without filling the C quota (or the B quota):
- no check is loosened (reachability evidence, local search, floors, eligibility, calibration, quotas stay as run);
- the attempt limit is not extended and the generator is not re-run with another seed or settings;
- the targets found are frozen as they are: all B targets plus whatever C targets were found, even if that is
  fewer than 7 B + 8 C (the generator writes `benchmarks/v2.yaml` in that case too, exit code 2);
- the attempt counts per category and the rejection counts (generation statistics in the v2.yaml header and
  `benchmarks/v2_report.md`) are reported as a finding: how rare targets that need a topology change are under
  these rules.

## Result (generation finished 2026-12-03 01:27 -08:00, 2727 s)

Both quotas were filled (B 7, C 8) after 621 of at most 6000 attempts, so the stopping rule above did not apply.
The first target was accepted at 1856 s (01:12:57 -08:00), after the rule was recorded (01:01:26). The rule was
recorded in this file and LOG.md before the result but committed only with the result (commit order is not
evidence here; the generation log timestamps are).

Frozen files: `benchmarks/v2.yaml` (targets, evidence, reachability; header with seed 1203 and the SHA-256 of the
three generator scripts), `benchmarks/v2_solutions.yaml` (hidden: read only by the oracle runner and analysis),
`benchmarks/v2_report.md`. Generation statistics (v2.yaml header): attempts 621; DC/simulation failure 125; too
quiet 236; calibration capped 157; od_ts808 at defaults passes 4; rejected as reachable on od_ts808: by the
generator pool 56, by the grid/uniform/run evidence 19, by local search 5; category already full 4; local-search
simulations 3007.

| Id | Cat. | Solution chain | Metrics | od_ts808 local search: sims, best score (0 = pass) | Other single blocks that pass |
|---|---|---|---|---|---|
| G01 | B | dist_distplus | gain, THD, peak level, out_pk | 60, 0.0102 | dist_distplus |
| G02 | B | dist_distplus → od_ts808 | gain, THD, peak level, even/odd | 51, 0.2306 | dist_distplus |
| G03 | B | fuzz_ff_si | gain, peak level, even/odd, out_pk | 125, 0.0943 | dist_distplus, fuzz_ff_si |
| G04 | B | fuzz_ff_si | gain, peak level, even/odd, out_pk | 156, 0.8687 | fuzz_ff_si |
| G05 | B | fuzz_ff_si | gain, peak level, even/odd, out_pk | 235, 0.0317 | fuzz_ff_si |
| G06 | B | dist_distplus → od_ts808 | gain, THD, peak level | 53, 0.1954 | dist_distplus |
| G07 | B | fuzz_ff_si → od_ts808 | gain, peak level, even/odd, out_pk | 123, 0.1732 | fuzz_ff_si |
| G08 | C | dist_distplus → od_ts808 | gain, THD, even/odd, out_pk | 51, 0.1895 | none |
| G09 | C | od_ts808 → dist_distplus | gain, peak freq, peak level | 114, 0.2583 | none |
| G10 | C | dist_distplus → od_ts808 | gain, THD, peak level, even/odd | 51, 0.1853 | none |
| G11 | C | dist_distplus → od_ts808 | gain, THD, out_pk | 51, 0.0811 | none |
| G12 | C | od_ts808 → dist_distplus | gain, THD, peak freq, peak level | 118, 0.3499 | none |
| G13 | C | od_ts808 → dist_distplus | gain, THD, peak level | 53, 0.2508 | none |
| G14 | C | od_ts808 → dist_distplus | gain, THD, peak freq, peak level | 114, 0.3672 | none |
| G15 | C | dist_distplus → od_ts808 | gain, THD, even/odd, out_pk | 51, 0.1220 | none |

Notes and limitations:
- All 8 C targets use the od_ts808 + dist_distplus pair (both orders); none involves fuzz_ff_si.
- "Not reachable on od_ts808" is evidence from a finite search, not a proof: the local search stops at a local
  optimum (here 51-235 simulations over its 3 starts), and G01 (best od_ts808 score 0.010) and G05 (0.032) are near misses.
  A method that solves them on od_ts808 alone would show that the check missed a design; such cases are reported,
  not removed.
- Windows were widened by the v1 calibration (factors 2.6-4.0), as in v1.

## Run plan (pre-registered 2026-12-03 17:02 -0800, before any method run on v2)

No run on v2 existed when this was recorded (no runs/bench/v2 folder).

| Method | Targets | Repeats | Runs |
|---|---|---|---|
| random_catalog, full knob range | v2 (15) | 20 seeds (1-20) | 300 |
| random_fixed_topology, full knob range | v2 | 20 seeds | 300 |
| random_fixed_topology_oracle, full knob range | v2 | 20 seeds | 300 |
| one_shot_llm | v2 + targeted set (G21, G22, G24, H5 of v1) | 5 | 75 + 20 |
| agent (frozen agent) | v2 | 5 | 75 |
| baseline_fixed_topology (fixed-topology agent) | v2 | **3** | **45** |

Change from the first plan (5 repeats for every LLM method), decided by the reviewer before any run: the
fixed-topology agent uses 3 repeats, because od_ts808, its locked chain, cannot reach these targets by construction
(reachability check above). Agent and one-shot keep 5 repeats. Order: random baselines first (no LLM); the LLM
batches only after the session-2 human review, in the order one-shot, agent, fixed-topology agent; the reviewer
confirms each usage gate.
