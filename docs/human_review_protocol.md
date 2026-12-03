# Human review protocol (LR4, TA point 2)

**Question.** At the two human review points of the agent loop, what does the human do?
- **Review #1, spec approval:** how often does the reviewer change the Tone Analyst's target spec, which
  metrics, and by how much?
- **Review #2, after the agent stops:** does the reviewer accept or give feedback, how many feedback
  rounds until accept, and does a feedback round improve the Checker score?

**Reviewer:** one person, the project author. The tone prompts are also written by the author.

## 1. Before any run: fix the prompt list

1. Choose N (the number of tone prompts) and the review #2 round cap R (suggested: at most 3 feedback
   rounds per run, to bound cost). Write both at the top of `docs/human_review_prompts.md`.
2. Write the N tone prompts in that file as a numbered list: goal text, plus genre and reference if wanted.
   They are written by the reviewer, not generated. Write them all before running any of them.
3. Commit the file before the first run. The commit time shows the list was fixed in advance; the list
   is not changed afterwards, and no prompt is dropped or replaced because of its result.
4. Before running, Claude Code shows the run count, expected wall time and API-equivalent cost and waits
   for "go" (project rule for real-LLM runs). Measured so far, from the run files, up to the first
   review #2 pause: $0.10 and $0.26 (SDK cost estimate) for the two existing real runs; batch S agent runs
   averaged $14.78 for 51 runs (LOG.md). Each feedback round adds up to 4 simulations
   (`router.feedback_extra_sims`) and the Planner calls for them.

## 2. Running each prompt

- Same code for every run: one commit, clean tree, recorded in LOG.md. Model and effort come from
  `config.yaml` (pinned) and are stored in each run file.
- Start each run from the dashboard (Create new project) or with
  `python -m pedal_agent run --goal "..."` **without** `--auto-approve` and **without** `--no-feedback`,
  real LLM. One run at a time, in list order.
- Write the run id next to its prompt in `docs/human_review_prompts.md` as soon as the run starts.
- A run that ends in an infrastructure error (stop reason `infra_error`) is noted with its id and rerun
  once; every other outcome counts, including stalls and LLM errors.

## 3. Reviewing

**Review #1 (spec approval).** Read the drafted targets and edit the windows as you would for a real
design, then Approve (or Reject if the draft is unusable). Both the dashboard and the CLI let you change
each metric's lo and hi, or remove a bound (empty in the dashboard, `-` in the CLI). They cannot add a
metric, remove one, or change weights; to drop a metric, clear both bounds (the summary reports this as
"cleared"). Nothing needs to be recorded by hand: the
run file keeps the Tone Analyst's draft (`spec.draft_targets`) next to the approved targets
(`spec.targets`), from 2026-12-01 on.

**Review #2 (after the agent stops).** Look at the result as you would for a real design: Test result,
schematics, demo sound. From 2026-12-02 (F4) the dashboard can render the demo sound at this
pause ("Preview sound before accept") and warns next to Accept when the design fails a DC check; the
sessions of 2026-12-01 (prompts 1-3) did not have this (see LOG.md). Accept if you would build it; otherwise give feedback in your own words. Stop at
the round cap R: after R feedback rounds, the run's review ends with the next decision (accept, or leave it
open and note that the cap was reached). Feedback text is stored in the run file
(`human_feedback` steps) and goes into the summary tables.

## 4. Analysis

```
python -m scripts.review_summary runs/<run_id>.json [more run files] --out results/lr4/review
```

Inputs: exactly the run ids listed in `docs/human_review_prompts.md`. Outputs: `runs.csv` (one row per
run), `review1_targets.csv` (draft vs approved window per metric: kept / edited / cleared / added / removed, bound
shifts and width change in dB, decades for THD, peak frequency and output level, or linear units),
`review2_rounds.csv` (each pause: stop reason, best score at the pause, decision, feedback text, sims and
best score in the following round), `summary.md` (counts with 95 % Wilson intervals). The LR4 write-up
goes to `docs/results/lr4_review.md` and quotes only these outputs.

## 5. Limitations (state them in the report)

- **One reviewer**, who is also the system's author and wrote the prompts: the results describe this
  reviewer, not users in general. There is no blinding and no second reviewer to measure agreement.
- **Small N:** the intervals will be wide; this is a case study of the review points, not an estimate of
  how often people in general edit specs.
- **No ground truth:** an edit at review #1 shows disagreement with the Tone Analyst, not that the draft
  was wrong; accept at review #2 is the reviewer's judgment from simulated results and the demo sound,
  not a listening test or a built pedal.
- **Limited edits at review #1:** the interfaces only change bounds, so "added" and "removed" metrics will be
  0 by construction; the edit counts measure window changes, not changes in which metrics matter.
- **Feedback changes the budget:** each round adds simulations, so scores before and after a round are not
  at equal simulation budget.
- Runs before 2026-12-01 did not record the draft; the two earlier real runs (approved unedited, no
  review #2 decision) are not part of this study.
