# LR4 Task 1: why passing designs sit at knob end stops

TA question (LR3 feedback): do the target windows, or the reference circuits, limit the design space?
Candidate explanations: **generator bias** (targets made from end-stop designs), **reference-circuit range**
(the target is outside what the chain reaches away from an end stop, e.g. on a locked or wrong chain),
**LLM preference** (the LLM picks end stops it does not need).

**Source of every number:** `python -m scripts.lr4_endstops --workers 2` (2026-12-01; no LLM calls; 1,554
simulations, Checker, blocks and agent unchanged). Outputs in `results/lr4/`: `endstops.json` (all
numbers below; key named in brackets), `endstops_solutions.csv` (1a), `endstops_passing.csv` (1b),
`endstops_sensitivity.csv` / `endstops_fine.csv` (1c), `endstops_sims.json` (raw simulation results),
`endstops_stdout.txt`. `results/` is not committed; the two tables a reader needs to check this page are
copied into the repo: [lr4_endstops/design_level.csv](lr4_endstops/design_level.csv) (1b design-level
tables and the bootstrap) and [lr4_endstops/method_chain.csv](lr4_endstops/method_chain.csv) (1c method x
chain table). Intervals: 95 % Wilson unless marked bootstrap.

**Definitions.** Knob = pot parameter (`type: pot` in `block.yaml`): TS-808 drive/tone/level, Distortion+
gain/level, Fuzz Face fuzz/volume; values not set by a design are filled with the default (0.5), as
`validate.full_params` does. End stop = exactly 0 or 1. Passing design = the design that ended a
successful run (all windows met, DC checks OK); one per successful run. Proposed = every design the
method itself proposed and simulated; the benchmark's fixed start design (`od_ts808` at defaults, step
agent `router`) is excluded. Agents: batch S, commit b0044e1, plus the targeted run's H5 runs (commit
9d18848, agent code as b0044e1). Random/oracle: **full knob range [0, 1] with end stops**
(runs/bench/v1_full_knobs); they sample each knob at 0 or 1 with 10 % each. The restricted-range random
runs (0.05-0.95) cannot reach an end stop and are not used.

**Earlier figures superseded.** docs/phase3_plan.md 1d gives batch S proposal rates of 27 % (agent) and
52 % (fixed-topology agent) of knob values at 0/1, and passing-design figures 46/103 and 55/82 were quoted
during review. Neither is reproduced by any counting tried (current: 26 % and 50 % proposed, 46/107 and
55/84 passing; explicit knobs only, defaults not filled: 46/100, 55/78; distinct designs per target:
40/101, 38/63; every score-0 step: 46/116, 55/93). The definition above is used throughout.

## 1a. Hidden solutions of the generated targets

Knob values of the generator's hidden solution of each generated target (G01-G26 in
`benchmarks/v1_solutions.yaml`; its H1-H6 entries are passing pool designs listed for the hand-written
targets, not the targets' origin, and are left out):

| | Knob values | Within 0.05 of 0 or 1 | Exactly 0 or 1 |
|---|---|---|---|
| Hidden solutions, 26 generated targets | 100 | 23/100 = 23 % [16-32] | 2/100 |
| Generator sampling distribution, Beta(0.5, 0.5) rounded to 3 decimals | – | 28.9 % | – |

## 1b. Passing designs: how many use an end stop

**Primary view: designs.** Fraction of designs with at least one knob exactly at 0 or 1. All rows below:
[lr4_endstops/design_level.csv](lr4_endstops/design_level.csv).

Batch S subset targets, generated (11 targets, of which 10 run by the oracle; like with like):

| Method | Passing designs with an end stop | Targets with a pass | Proposed designs with an end stop |
|---|---|---|---|
| agent | 23/31 = 74 % [57-86] | 8 | 164/320 = 51 % [46-57] |
| random_catalog (full knob range) | 15/31 = 48 % [32-65] | 6 | 1220/2244 = 54 % [52-56] |
| fixed-topology agent | 25/28 = 89 % [73-96] | 7 | 275/305 = 90 % [86-93] |
| random_fixed_topology (full knob range) | 20/30 = 67 % [49-81] | 8 | 1125/2248 = 50 % [48-52] |
| oracle (full knob range) | 35/117 = 30 % [22-39] | 10 | 774/1352 = 57 % [55-60] |

Target-level cluster bootstrap (targets resampled with replacement, same draw for both methods, 10,000
resamples, seed 1201; `1b.bootstrap_generated_subset`), difference in passing designs with an end stop:
- agent − random_catalog: +0.26, 95 % bootstrap interval [−0.04, +0.61] (3 resamples skipped: no pass
  for one method).
- fixed-topology agent − random_fixed_topology: +0.23 [0.00, +0.38].

Hand-written targets (**the LLM rows rest on 2 targets, H4 and H5**):

| Method | Passing designs with an end stop | Targets with a pass | Proposed designs with an end stop |
|---|---|---|---|
| agent (batch S H4 + targeted H5) | 1/7 = 14 % [3-51] | 2 (H4, H5) | 9/40 = 22 % [12-38] |
| fixed-topology agent (batch S, H4) | 0/3 = 0 % [0-56] | 1 (H4) | 0/4 = 0 % [0-49] |
| random_catalog (full knob range, H1-H6) | 27/48 = 56 % [42-69] | 5 | 548/1030 = 53 % [50-56] |
| random_fixed_topology (full knob range, H1-H6) | 16/32 = 50 % [34-66] | 4 | 554/1093 = 51 % [48-54] |

All 36 targets, full-knob random methods: generated targets random_catalog 40/85 = 47 % [37-58] (22
targets), random_fixed_topology 42/94 = 45 % [35-55] (19 targets), oracle 95/289 = 33 % [28-38] (26
targets); proposed 54 %, 50 %, 54 %.

**Secondary view: knob values.** Knob values within a design are not independent, and designs cluster by
target, so these intervals look more precise than they are. Batch S subset, generated:

| Method | Passing: knob values at 0/1 | Proposed: knob values at 0/1 |
|---|---|---|
| agent | 46/107 = 43 % [34-52] | 267/1042 = 26 % [23-28] |
| random_catalog (full knob range) | 19/101 = 19 % [12-28] | 1679/7951 = 21 % [20-22] |
| fixed-topology agent | 55/84 = 65 % [55-75] | 460/915 = 50 % [47-54] |
| random_fixed_topology (full knob range) | 26/90 = 29 % [21-39] | 1342/6744 = 20 % [19-21] |
| oracle (full knob range) | 46/513 = 9 % [7-12] | 1077/5365 = 20 % [19-21] |

## 1c. Do the passing designs need their end stops?

Every distinct passing design with an end stop (237 designs; all 237 still pass when re-simulated) was
simulated with one end-stop knob at a time moved inward by 0.05, 0.1 and 0.2 (to 0.95 / 0.9 / 0.8 from 1),
the others fixed. A design **fails** at a step if any of its end-stop knobs, moved by that step, fails.
Split by method and by whether the design uses the hidden solution's chain (same blocks, same order);
a design found by several methods is counted under each (`1c.design_groups`; table:
[lr4_endstops/method_chain.csv](lr4_endstops/method_chain.csv)).

| Method | Chain | Designs (targets) | Fail at 0.95 | Fail at 0.9 | Fail at 0.8 | First failing metrics (count over end-stop knobs) |
|---|---|---|---|---|---|---|
| agent | solution chain | 11 (5) | 2/11 = 18 % [5-48] | 6/11 = 55 % [28-79] | 7/11 = 64 % [35-85] | ac_peak_db low 8, gain_1k_db low 2 |
| agent | other chain | 9 (4) | 8/9 = 89 % [56-98] | 9/9 = 100 % [70-100] | 9/9 = 100 % [70-100] | ac_peak_db low 10, gain_1k_db low 5, thd_pct low 5 |
| agent | hand-written (H5) | 1 (1) | 0/1 | 0/1 | 0/1 | – |
| fixed-topology agent | solution chain (`od_ts808`) | 3 (1) | 0/3 = 0 % [0-56] | 0/3 | 0/3 | – |
| fixed-topology agent | other chain (locked `od_ts808`) | 13 (5) | 10/13 = 77 % [50-92] | 12/13 = 92 % [67-99] | 12/13 = 92 % [67-99] | ac_peak_db low 13, thd_pct low 8, gain_1k_db low 4 |
| random/oracle sample | solution chain | 110 (21) | 27/110 = 25 % [17-33] | 45/110 = 41 % [32-50] | 77/110 = 70 % [61-78] | gain_1k_db low 45, ac_peak_db low 32, ac_peak_hz low 9 |
| random/oracle sample | other chain | 50 (19) | 27/50 = 54 % [40-67] | 32/50 = 64 % [50-76] | 37/50 = 74 % [60-84] | ac_peak_db low 29, thd_pct low 11, gain_1k_db low 4 |
| random/oracle sample | hand-written | 43 (5) | 18/43 = 42 % [28-57] | 22/43 = 51 % [37-65] | 24/43 = 56 % [41-70] | ac_peak_hz low 13, thd_pct low 13 |

Direction of the first failures: at the high end of the gain-setting knobs the measured value drops
below the window when the knob moves in, at the low end it rises above it (TS-808 drive = 1: gain_1k_db
low 19, ac_peak_db low 18 of 39 metric failures; drive = 0, tone = 0, level = 0: only "high" failures;
`1c.first_fail_by_knob`). So where a design fails, the window asks for more (or less) than the chain gives
away from the stop.

Knob-level summary (`1c.still_pass`): of 337 end-stop knobs, 235 = 70 % [65-74] still pass at 0.05 inward,
190 = 56 % [51-62] at 0.1, 131 = 39 % [34-44] at 0.2. Fine sweep of the 102 that fail at 0.05 (moved in by
0.001 / 0.005 / 0.01, `1c.fine`): 94 / 67 / 61 still pass. TS-808 tone = 1 is 50 of the 102: with the
shorted leg of the 20 k linear pot at 20 / 100 / 200 ohm, 47 / 30 / 29 still pass, at 1 k none; `build.py` renders a
shorted leg as R_MIN = 1 ohm (ideal pot).

## Conclusion: which explanation the data support

**Reference-circuit range on a locked or wrong chain: supported, the main reason the end stops are
needed.** Designs on a chain other than the hidden solution's depend on their end stops far more than
designs on the solution chain: they fail at 0.95 in 8/9 (agent), 10/13 (fixed-topology agent, locked to
`od_ts808`) and 27/50 (random) cases, against 2/11, 0/3 and 27/110 on the solution chain. The fixed-topology
agent uses an end stop in 90 % of everything it proposes, and on the generated subset targets random
search with the chain locked (random_fixed_topology) is the only random method whose passing designs use
end stops more than its samples (67 % vs 50 % proposed). On the solution chain the end stops are not needed: the oracle's passing
designs use them less than its samples (30 % vs 57 %). Failures go in the direction of "the window needs
more than this chain gives". Together: when the chain cannot comfortably reach the target, the passing
region is pushed against the pot's end stop.

**LLM preference for extremes: supported, as a second effect.** The agent's passing designs use end
stops more than random_catalog's on the same targets (74 % vs 48 % of designs; bootstrap difference +0.26
[−0.04, +0.61], an interval that includes 0), and more than it proposes (51 %). The fixed-topology agent
sets an end stop in 90 % of its proposals, far above any random sampler (50-57 %). But many LLM end stops
are not needed: on the solution chain 9/11 agent designs still pass with the knob at 0.95.

**Generator bias: not supported.** The hidden solutions sit near an end stop at the generator's sampling
rate (23 % vs 28.9 %); random designs passing generated targets use end stops no more than they sample
them (47 % / 45 % vs 54 % / 50 %), and the same holds on the hand-written targets (56 % / 50 % vs
53 % / 51 %), which the generator did not make.

**What remains open.**
- The hand-written comparison for the LLM methods rests on 2 targets (H4, H5), 7 agent passing designs.
- Clustering by target: the agent's 31 passing designs on the generated subset come from 8 targets; the
  bootstrap intervals are wide, and the agent − random_catalog difference is not distinguishable from 0.
- One batch S run per method (subset of 12 targets); the "other chain" groups are small (9 and 13 designs).
- The steepest end-stop dependence (TS-808 tone = 1) depends on the ideal-pot model at the stop (1 ohm
  shorted leg); real end resistance is not modelled.
- The batch S subset favours edge targets: 8 of its 11 generated targets were labelled B/C by the
  generator because none of 250 `od_ts808` draws reached them (benchmarks/v1_report.md).

## 1d. Widened-range experiment (proposal only, not run)

Not run (do not widen pot or capacitor ranges). Which end stops could be widened at all:
- **TS-808 drive = 1** is the 500 k rheostat at its maximum; a larger pot is a real design change.
  Proposal: re-simulate the 53 passing designs with drive = 1 (all sources) with R19 = 1 M and 2 M, and the
  11 that fail at 0.95 also at 0.95 with each value: 53 x 2 + 11 x 2 = 128 simulations (about 2 min on 2
  workers at the measured 0.9 s per simulation). Shows whether the pass region continues past 500 k.
- **Shorted-leg end stops** (TS-808 tone, Distortion+ gain = 1 and level = 1, Fuzz Face fuzz = 1) cannot be
  widened: the stop is already a short (R_MIN). Going further means changing fixed parts, which the agent
  cannot adjust. A related check that is not a range change: re-simulate the 237 end-stop designs with the
  shorted leg at a stated end resistance instead of 1 ohm (237 simulations, about 2 min).
Both need an analysis-only render override; `block.yaml`, the Checker and the evaluated agent stay unchanged.

## 1e. Follow-ups run (final report F3, 2026-12-06)

Run on 2026-12-06 with `python -m scripts.lr4_endstops_followup --workers 2` (no LLM calls; 555 simulations,
181 s). Same 237 end-stop designs as 1c (`scripts.lr4_endstops.sensitivity_jobs`). Analysis-only render override
inside the script; `block.yaml`, `build.py`, the Checker and the evaluated agent are unchanged (a test checks
that the override with nothing changed renders exactly what `build.render` renders). Tables:
[lr4_endstops/followup_end_resistance.csv](lr4_endstops/followup_end_resistance.csv),
[lr4_endstops/followup_drive_pot.csv](lr4_endstops/followup_drive_pot.csv),
[lr4_endstops/followup.json](lr4_endstops/followup.json).

**Realistic pot end resistance instead of 1 ohm.** Value and source: the maximum residual resistance in a
manufacturer specification for 16 mm rotary pots, Taiwan Alpha Electronic, specification SP08120136 (part
RV16A01F-20-17K), section 2.3 "Residual resistance, terminal 1~2 / 2~3": **10 ohm** for pots up to 20 k (TS-808
tone 20 k, Fuzz Face fuzz 1 k), **20 ohm** for 20 k-100 k (TS-808 level, Distortion+ level), **50 ohm** for
100 k-1 M (TS-808 drive, Distortion+ gain, Fuzz Face volume, all 500 k). The same table is in Alpha
SP26030164. These are maximum values (a real pot is at or below them); every pot leg below the value is raised
to it, others are unchanged.

| | Designs | Still pass |
|---|---|---|
| All end-stop designs | 237 | 230 = 97 % [94-99] |
| TS-808 tone = 1 (shorted leg 10 ohm) | 68 | 67 |
| TS-808 drive = 1 / = 0 | 53 / 21 | 53 / 21 |
| TS-808 level = 1 | 45 | 44 |
| Distortion+ gain = 1 / level = 1 | 40 / 41 | 40 / 41 |
| Fuzz Face fuzz = 1 (1 k pot, 10 ohm = 1 % of the pot) | 11 | 5 |
| Fuzz Face volume = 0 | 5 | 3 |

The 7 that fail are all random-method designs (6 random_catalog, on G02, H3, H6, 5 of them with Fuzz Face fuzz
= 1, failing mostly "ac_peak_hz low"; 1 random_fixed_topology on G15, "gain_1k_db high"); no agent,
fixed-topology agent or oracle design fails. So the ideal-pot end stop matters only for the Fuzz Face fuzz pot,
whose 1 k track makes 10 ohm a large fraction; elsewhere a realistic end resistance does not change the 1c
picture. This replaces the open point "real end resistance is not modelled" below 1c for the passing designs
themselves; the 1c inward moves were not repeated with the new floor.

**TS-808 drive pot 1 M and 2 M** (R19; the block uses 500 k). Every design with drive = 1 (53), simulated at
drive = 1 and 0.95 with R19 = 500 k, 1 M, 2 M:

| R19 | Pass at drive = 1 | Pass at drive = 0.95 |
|---|---|---|
| 500 k (as rendered by build.py) | 53/53 = 100 % [93-100] | 42/53 = 79 % [67-88] |
| 1 M | 24/53 = 45 % [33-59] | 29/53 = 55 % [41-67] |
| 2 M | 18/53 = 34 % [23-47] | 21/53 = 40 % [28-53] |

- Of the 11 designs that fail at 0.95 with 500 k (as in 1d), 9 pass at 0.95 with 1 M and 9 with 2 M.
- With the larger pot at drive = 1 most failures are "too much": ac_peak_db high 49, gain_1k_db high 39 of the
  failing metrics (then ac_peak_hz low 5, even_odd low 4, thd_pct high 1). Moving inward at 500 k failed the other
  way ("low", 1c).
- By source at drive = 1, 1 M: agent 3/11, fixed-topology agent 4/12, oracle 7/14, random_catalog 2/4,
  random_fixed_topology 8/12 (2 M: 2/11, 3/12, 5/14, 1/4, 7/12).

Reading: the pass region does not simply continue past 500 k; for most designs it lies around the end of the
500 k pot (more drive overshoots, less undershoots). With a 1 M pot the designs that need the stop at 500 k
mostly pass with the knob inside the range (0.95, about 800 k on the log taper), so for TS-808 drive the end stop
reflects where the window sits relative to the pot's maximum, not a target the circuit cannot reach. This is an
analysis of a modified circuit; the benchmark and the agent keep the 500 k pot.
