# Final report: success vs simulation budget (F6)

Date: 2026-12-02. No LLM calls; existing runs only. Every number comes from
`python -m scripts.final_budget_curves` (output `results/final/budget_curves/`, copied to
[final_budget_curves/](final_budget_curves/): `curves.csv` with every k, method, group and view,
`first_proposal.csv`, the figures, and all group tables in [tables.md](final_budget_curves/tables.md)).

**Measure.** A run counts as solved by k if it stopped all_pass (every window and the DC checks) with
`sims_used` ≤ k. Benchmark runs stop at their first passing step, so `sims_used` is the simulation at which
they passed. Each curve has a 95 % Wilson interval per k over the pooled runs. Budget is 12 simulations for
every run.

**Simulation 1** is the common benchmark start (`od_ts808` at defaults; the oracle starts on the hidden
solution chain at defaults), simulated before the method acts. **Simulation 2** is the method's first
proposal.

**Single-proposal comparison.** The plan's "single LLM, one candidate" baseline was not run (README,
Limitations). The closest data we have is the agent's pass rate by k = 2: one Planner proposal and no
further loop. It is not the same baseline: that proposal had seen the start design's simulation result, and
it used the loop's Planner prompt.

**Knob ranges are kept separate.** The LLM methods may set knobs in [0, 1]. The random baselines come in
two separate run sets: restricted 0.05-0.95 (`runs/bench/v1`) and full [0, 1] (`runs/bench/v1_full_knobs`,
the equal action space). Group labels are the checked labels; "Hand" = hand-written targets (H4 in batch S,
H5 in the targeted set).

## Main table: all targets of each view

Columns: runs (targets), solved by k = 1 (start, no method choice), solved by k = 2 (first proposal),
solved by k = 12 (full budget). Brackets: 95 % Wilson.

**Batch S subset** (12 targets; LLM runs `runs/bench/v1`, commit `b0044e1`).

Random baselines, restricted knob range 0.05-0.95:

| Method | Runs (targets) | k = 1 | k = 2 (first proposal) | k = 12 |
|---|---|---|---|---|
| agent | 51 (12) | 0/51 | 9/51 = 18 % [10–30] | 34/51 = 67 % [53–78] |
| agent fixed-topo | 51 (12) | 0/51 | 9/51 = 18 % [10–30] | 31/51 = 61 % [47–73] |
| random catalog | 240 (12) | 0/240 | 2/240 = 1 % [0–3] | 45/240 = 19 % [14–24] |
| random fixed-topo | 240 (12) | 0/240 | 7/240 = 3 % [1–6] | 46/240 = 19 % [15–25] |
| oracle | 200 (10) | 40/200 | 49/200 = 24 % [19–31] | 145/200 = 72 % [66–78] |

Random baselines, full knob range [0, 1]:

| Method | Runs (targets) | k = 1 | k = 2 (first proposal) | k = 12 |
|---|---|---|---|---|
| agent | 51 (12) | 0/51 | 9/51 = 18 % [10–30] | 34/51 = 67 % [53–78] |
| agent fixed-topo | 51 (12) | 0/51 | 9/51 = 18 % [10–30] | 31/51 = 61 % [47–73] |
| random catalog | 240 (12) | 0/240 | 5/240 = 2 % [1–5] | 40/240 = 17 % [12–22] |
| random fixed-topo | 240 (12) | 0/240 | 7/240 = 3 % [1–6] | 50/240 = 21 % [16–26] |
| oracle | 200 (10) | 40/200 | 42/200 = 21 % [16–27] | 117/200 = 58 % [52–65] |

**Targeted set** (G21, G22, G24, H5; agent runs `runs/bench/v1_targeted`, commit `9d18848`, same agent code).

Random baselines, restricted knob range 0.05-0.95:

| Method | Runs (targets) | k = 1 | k = 2 (first proposal) | k = 12 |
|---|---|---|---|---|
| agent | 20 (4) | 0/20 | 0/20 = 0 % [0–16] | 18/20 = 90 % [70–97] |
| random catalog | 80 (4) | 0/80 | 3/80 = 4 % [1–10] | 13/80 = 16 % [10–26] |
| random fixed-topo | 80 (4) | 0/80 | 0/80 = 0 % [0–5] | 0/80 = 0 % [0–5] |
| oracle | 60 (3) | 0/60 | 1/60 = 2 % [0–9] | 25/60 = 42 % [30–54] |

Random baselines, full knob range [0, 1]:

| Method | Runs (targets) | k = 1 | k = 2 (first proposal) | k = 12 |
|---|---|---|---|---|
| agent | 20 (4) | 0/20 | 0/20 = 0 % [0–16] | 18/20 = 90 % [70–97] |
| random catalog | 80 (4) | 0/80 | 3/80 = 4 % [1–10] | 25/80 = 31 % [22–42] |
| random fixed-topo | 80 (4) | 0/80 | 0/80 = 0 % [0–5] | 0/80 = 0 % [0–5] |
| oracle | 60 (3) | 0/60 | 2/60 = 3 % [1–11] | 26/60 = 43 % [32–56] |

**Full set** (all 36 targets; random baselines only; the LLM methods were run on the subset only).

| Method | Knob range | Runs (targets) | k = 1 | k = 2 | k = 12 |
|---|---|---|---|---|---|
| random catalog | restricted 0.05-0.95 | 720 (36) | 0/720 | 13/720 = 2 % [1–3] | 135/720 = 19 % [16–22] |
| random fixed-topo | restricted 0.05-0.95 | 720 (36) | 0/720 | 24/720 = 3 % [2–5] | 109/720 = 15 % [13–18] |
| oracle | restricted 0.05-0.95 | 520 (26) | 60/520 | 87/520 = 17 % [14–20] | 316/520 = 61 % [57–65] |
| random catalog | full [0, 1] | 720 (36) | 0/720 | 20/720 = 3 % [2–4] | 133/720 = 18 % [16–21] |
| random fixed-topo | full [0, 1] | 720 (36) | 0/720 | 19/720 = 3 % [2–4] | 126/720 = 18 % [15–20] |
| oracle | full [0, 1] | 520 (26) | 60/520 | 84/520 = 16 % [13–20] | 289/520 = 56 % [51–60] |

## Figures

| | Random: restricted knob range | Random: full knob range |
|---|---|---|
| Batch S | ![](final_budget_curves/curves_batch_s_restricted.png) | ![](final_budget_curves/curves_batch_s_full.png) |
| Targeted | ![](final_budget_curves/curves_targeted_restricted.png) | ![](final_budget_curves/curves_targeted_full.png) |
| Full set | ![](final_budget_curves/curves_full_set_restricted.png) | ![](final_budget_curves/curves_full_set_full.png) |

## Findings

1. **One proposal is not enough; the loop provides most of the success.**
   - Batch S: the agent's first proposal solved 9/51 runs (18 % [10–30]); the full budget solved 34/51
     (67 % [53–78]).
   - Those 9 first-proposal successes are all on the three easiest targets: G03, G04 and H4, 3 each
     ([final_reliability.csv](final_reliability/reliability.csv), sims to pass = 2).
   - Targeted set, where a topology change is needed: the first proposal solved 0/20 (0 % [0–16]); the full
     budget solved 18/20 (90 % [70–97]).
   - The agent's curve keeps rising to the end of the budget: batch S 43 % at k = 6, 57 % at k = 7, 67 %
     at k = 12; targeted set 0 % at k = 3, then up at every k to 90 % at k = 12 (`curves.csv`).
2. **The LLM methods are above the random baselines at every k ≥ 2 in batch S, in both knob ranges.** At
   k = 12, full knob range: agent 67 %, fixed-topology agent 61 %, random catalog 17 % [12–22], random fixed
   topology 21 % [16–26]. The oracle (10 targets, no D or hand target, starts on the solution chain) reaches
   58 % [52–65] with full knob range and 72 % [66–78] with restricted range.
3. **Agent vs fixed-topology agent in batch S is not separated.**
   - The fixed-topology agent is ahead at k = 3-6: 35 / 43 / 53 / 55 % against 27 / 35 / 43 / 43 %.
   - The agent is ahead from k = 7 on, ending 67 % against 61 %.
   - The intervals overlap at every k. With the checked labels, every batch S target except U3 is reachable
     on `od_ts808`; U3 (D, unreachable) was solved by neither method.
4. **On the targeted set, only the agent's curve is high.**
   - The random fixed-topology baseline solves none of 80 runs, since the targets need another chain.
   - Random catalog reaches 31 % [22–42] with full knob range (18 of its 25 successes are on the hand
     target H5, 18/20).
   - The oracle (3 targets, without H5) reaches 43 % [32–56].
   - These are 4 targets chosen after batch S: an indication only.

## Limitations

- **Pooled Wilson intervals** treat runs as independent, but the repeats of one target are correlated (F2),
  so the true uncertainty is larger, mostly for the 51-run and 20-run LLM sets.
- **Target mix differs between methods.**
  - LLM repeats per original label are A=3, B=5, C=5, D=2, hand=3; random baselines have 20 seeds per
    target; the oracle skips D and hand targets.
  - The target-weighted rates (mean over targets of each target's solved fraction) in
    [tables.md](final_budget_curves/tables.md) remove the repeat weighting. For the agent they move k = 2
    from 18 % to 25 %; k = 12 stays 67 %.
- **k = 2 is a proxy** for the single-LLM baseline (see above).
- **Batch S tests parameter search, not topology**: with the checked labels, 10 of 12 subset targets are A.
  The targeted set and benchmark v2 (F7) address topology-requiring targets.

## Benchmark v2: all six methods (added 2026-12-06, overnight T2)

From `python -m scripts.final_budget_curves --set v2` (no LLM calls; existing runs in `runs/bench/v2`; the v1
output above is unchanged, checked by `tests/test_final_budget_curves_v2.py`). Files:
[curves_v2.csv](final_budget_curves/curves_v2.csv), [first_proposal_v2.csv](final_budget_curves/first_proposal_v2.csv),
[tables_v2.md](final_budget_curves/tables_v2.md) (All, B, C), [curves_v2.png](final_budget_curves/curves_v2.png), and the
paper figure [paper_v2.png](final_budget_curves/paper_v2.png) (single column: 3.5 in wide at 300 dpi, text 6.5-7.5 pt).

Every v2 method uses the full knob range [0, 1]. k = 1 is od_ts808 at defaults for agent, fixed-topology agent and
both random methods, and the hidden solution chain at defaults for the oracle. The one-shot LLM has one
simulation (its only proposal, no start step); it is shown at k = 2, the first proposal of the other methods, which
unlike it had seen the start result.

| Method | Runs (targets) | k = 1 | k = 2 (first proposal) | k = 12 |
|---|---|---|---|---|
| agent | 75 (15) | 0/75 | 1/75 = 1 % [0–7] | 62/75 = 83 % [73–90] |
| agent fixed-topo | 45 (15) | 0/45 | 0/45 = 0 % [0–8] | 0/45 = 0 % [0–8] |
| random catalog | 300 (15) | 0/300 | 3/300 = 1 % [0–3] | 43/300 = 14 % [11–19] |
| random fixed-topo | 300 (15) | 0/300 | 0/300 = 0 % [0–1] | 0/300 = 0 % [0–1] |
| oracle | 300 (15) | 0/300 | 9/300 = 3 % [2–6] | 119/300 = 40 % [34–45] |
| one-shot LLM | 75 (15) | – | 1/75 = 1 % [0–7] (its one simulation) | – |

![v2 paper figure](final_budget_curves/paper_v2.png)
