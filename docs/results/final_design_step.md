# F1: design of record after the agent stops (best-step fix)

Date: 2026-12-02. No new runs and no LLM calls; all numbers come from the run files via the scripts named here.

## Problem

`router.best_step` is the checked step with the lowest score. The score covers the target windows only, and
ties go to the earlier step, so a step that meets every window but fails a DC bias check (score 0) can be
"best". The stop rule (`router.all_pass`) does check DC, so a run could stop "all_pass" on a later step while
the dashboard, accept, export and demo sound all used the earlier DC-failing step.

Example: human-review prompt 3 (`20261201-224041-i-want-a-thick-b810`). Step 5 (R5 = 12 k) met all 5 windows
but failed DC (`DC c2=1.07 V outside [2.0, 7.0]`); step 6 (R5 = 10 k) passed everything and ended the run.
The dashboard showed, and the reviewer heard and accepted, step 5.

## Fix (option 2: the frozen agent is unchanged)

- `router.design_step(run)` / `RunRecord.design`: the last checked step that passes every window **and** the
  DC checks; if no step does, `best_step` as before.
- These now use `design`: the dashboard's default step, its index row (chain, targets met) and the step
  label "(design)"; accept and export (`export.py`); the demo sound and its cache key (`audio.py`); the CLI
  summary ("Design: step n").
- Unchanged: `best_step`, `run.best`, the stored `best_step` field, the Planner prompt (`prompts.py` still
  sends `best_step` as `best_so_far`; tested), the stop rules, and the router's stop text.
- Dashboard index cache entries written before the fix are re-read (`dashboard/data.py INDEX_VERSION`).

Scope (`python -m scripts.design_step_scan`, 4,050 run files):
- The best step fails a DC check in 100 runs: 87 budget-stopped random_catalog runs (40 restricted knob range,
  47 full knob range), 1 budget-stopped targeted agent run, and 12 runs with a passing step.
- `design` differs from the best step in those 12 runs:
  - the prompt 3 review run;
  - 1 targeted agent run on H5;
  - 2 random_catalog runs in `runs/bench/v1` (restricted knob range);
  - 8 random_catalog runs in `runs/bench/v1_full_knobs` (full knob range).
- In the 88 runs without a passing step, `design` is still the best step, so the dashboard shows a design
  that fails DC (the target table and Checker errors say so).

**Success rates are not affected.** They are counted from `stop_reason == "all_pass"`, which already required
DC. All regenerated `per_target.csv`, `success_vs_sims.csv` and plots are byte-identical to the committed ones.

## Median best score in the benchmark summaries

New rule (`router.valid_score`): a run's best score is the lowest score among steps whose DC checks pass and
whose check reported no error; a DC-failing step never counts as score 0. A run with no such step would be
left out of the median and counted in brackets. No run in these folders has zero DC-valid steps, so no
brackets appear. The same rule is used by `scripts/review_summary.py`; the three review-session runs give
identical outputs before and after.

Method: the 5 committed summaries were regenerated with the old code (byte-identical to the committed files),
then with the new code (commands in README.md, "Summaries"). 21 cells changed, all in random_catalog rows of
the full-set details tables. No agent, fixed-topology agent, random_fixed_topology or oracle value changed,
and no subset-view value changed.

**Restricted knob range (0.05-0.95), batch S folder `runs/bench/v1`:**

| Summary | Method | Group | Runs | Old median best score | New |
|---|---|---|---|---|---|
| `batch_s_original_labels` | random catalog | B | 180 | 0.173 | 0.174 |
| `batch_s_original_labels` | random catalog | C | 200 | 0.464 | 0.473 |
| `batch_s_original_labels` | random catalog | Hand | 120 | 0.121 | 0.195 |
| `batch_s_original_labels` | random catalog | All | 720 | 0.297 | 0.306 |
| `batch_s_checked_labels` | random catalog | A | 460 | 0.204 | 0.212 |
| `batch_s_checked_labels` | random catalog | Hand | 120 | 0.121 | 0.195 |
| `batch_s_checked_labels` | random catalog | All | 720 | 0.297 | 0.306 |

**Full knob range (0-1), `runs/bench/v1_full_knobs`** (the targeted summary also reads this folder for its
random rows):

| Summary | Method | Group | Runs | Old median best score | New |
|---|---|---|---|---|---|
| `random_full_knobs_original_labels` | random catalog | A | 140 | 0.101 | 0.102 |
| `random_full_knobs_original_labels` | random catalog | B | 180 | 0.213 | 0.232 |
| `random_full_knobs_original_labels` | random catalog | C | 200 | 0.462 | 0.465 |
| `random_full_knobs_original_labels` | random catalog | D | 80 | 0.794 | 0.8 |
| `random_full_knobs_original_labels` | random catalog | Hand | 120 | 0.0463 | 0.101 |
| `random_full_knobs_original_labels` | random catalog | All | 720 | 0.323 | 0.34 |
| `random_full_knobs_checked_labels` | random catalog | A | 460 | 0.276 | 0.312 |
| `random_full_knobs_checked_labels` | random catalog | D | 80 | 0.794 | 0.8 |
| `random_full_knobs_checked_labels` | random catalog | Hand | 120 | 0.0463 | 0.101 |
| `random_full_knobs_checked_labels` | random catalog | All | 720 | 0.323 | 0.34 |
| `targeted_checked_labels` | random catalog | A | 460 | 0.276 | 0.312 |
| `targeted_checked_labels` | random catalog | D | 80 | 0.794 | 0.8 |
| `targeted_checked_labels` | random catalog | Hand | 120 | 0.0463 | 0.101 |
| `targeted_checked_labels` | random catalog | All | 720 | 0.323 | 0.34 |

Effect: the old medians made random_catalog look closer to passing than it was, most on Hand targets
(0.0463 → 0.101 with full knob range). The comparisons in earlier reports are about success rates, which are
unchanged.

## Consequences for the human review (prompt 3)

- The reviewer accepted, and heard, step 5, which fails DC. The design of record is now step 6: same block
  (fuzz_ff_si, fuzz 0.85, volume 0.7, QBC549C, C1 2.2 µF), R5 10 k instead of 12 k.
- Checker results for step 6: all 5 windows and DC pass; output peak 35.4 mV, against 30.6 mV for step 5.
- The cached demo sound of step 5 is no longer current; the dashboard offers a new render for step 6.
- The review record (accept at the first pause) stays as it happened. The accept judgment was made on step
  5's sound, and the LR4/final review write-up must say so.

## Tests

`tests/test_design_step.py` (11):
- design vs best_step;
- fallback when no step passes;
- latest of several passing steps;
- the Planner prompt still reports best_step;
- valid_score;
- the audio cache key and the CLI;
- the dashboard index, default step and stale-cache re-read;
- the median best score cell;
- the review summary scores;
- the scan script;
- a real-simulation export that picks the passing step over a DC-failing best step.

`tests/test_graph.py`: the old-run-file test now selects files written before 2026-12-01. It had started to
pick up the review-session runs, which do have `draft_targets`.
