# Human review, session 2 (P4-P7): results

Written 2026-12-06 by Claude Code from the run records. Nothing in any run record was edited. Protocol, prompts
and earlier deviations: `docs/human_review_prompts_s2.md`. Generated tables:
`python -m scripts.review_summary runs/20261203-205441-i-want-something-a-1f20.json runs/20261206-023414-i-want-a-nasty-01bb.json runs/20261206-024640-i-want-my-guitar-8203.json runs/20261206-025031-i-want-a-smooth-d922.json --out results/final/review_s2`
(output copied to `docs/results/lr4_review_s2/`: summary.md, runs.csv, review1_targets.csv, review2_rounds.csv).
The P5 frequency-response numbers below come from the AC sweep stored in each step's CheckReport
(`report.plots.freq_hz`, `report.plots.mag_db`), interpolated linearly in log-frequency at 1, 2, 5 and 10 kHz. Script (added 2026-12-08): `python -m scripts.review_rounds_response runs/20261206-023414-i-want-a-nasty-01bb.json --out docs/results/lr4_review_s2/p5_rounds.csv`; the P5 table below matches its output (one cell, step 10 "10 kHz minus 1 kHz", corrected from -19.55 to the script value -19.56 on 2026-12-08: the first version subtracted rounded values).

All times are local (-08:00). Real LLM (claude-opus-5-5). The reviewer's notes, in their words, are quoted where used.

## Runs

| Prompt | Run id | Created on | Listening clip recorded (`review_clip`) | Sims used / budget | Feedback rounds | Decision (time) | Accepted step: design | Checker PASS |
|---|---|---|---|---|---|---|---|---|
| P4 | 20261203-205441-i-want-something-a-1f20 | commit fecb846 | demo1_di.wav (wrong: listened with synthetic_plucks.wav, see the s2 doc) | 5 / 20 | 2 | Accept, 2026-12-06 02:22:35 | step 11: od_ts808 (drive 0.4, tone 0.33, level 0.5, si, C3 47 nF) | yes |
| P5 | 20261206-023414-i-want-a-nasty-01bb | dashboard on d138359 | synthetic_plucks.wav | 5 / 24 | 3 | Accept, 02:45:29 | step 13: fuzz_ff_si (fuzz 0.8, volume 0.4, Q2N3904, R5 6.8 k, C1 220 nF) → dist_distplus (gain 0.8, level 0.35, no clipping diodes, C4 47 nF, C7 470 pF) | yes |
| P6 | 20261206-024640-i-want-my-guitar-8203 | dashboard on d138359 | synthetic_plucks.wav | 1 / 12 | 0 | Accept, 02:49:54 | step 3: od_ts808 (drive 0.2, tone 0.8, level 0.5, si, C3 22 nF) | yes |
| P7 | 20261206-025031-i-want-a-smooth-d922 | dashboard on d138359 | synthetic_plucks.wav | 8 / 12 | 0 | Accept, 02:54:39 | step 10: od_ts808 (drive 0.6, tone 0.7, level 0.5, si, C3 100 nF, C4 22 pF) → dist_distplus (gain 0.1, level 0.8, si) | yes |

Run ids, times, steps, designs and PASS: from the run files and `docs/results/lr4_review_s2/runs.csv`. "Created on"
for P5-P7: the dashboard was started on d138359 for the resumed session (clean tree, checked before the session).
Budgets above 12 come from the feedback rounds (each adds 4 simulations, config `feedback_extra_sims`).

## Summary (from `docs/results/lr4_review_s2/summary.md`)

- Review #1: 4 specs approved, 0 edited (0/4 = 0 % [0-49]); 22 target metrics, all kept as drafted.
- Review #2: 4/4 accepted (100 % [51-100]); accepted at the first pause, without feedback: 2 (P6, P7).
- Feedback rounds until accept: P4 2, P5 3, P6 0, P7 0. All 5 rounds started from a design that already passed
  (score 0), so no round could lower the score (0/5 found a lower score).
- Checker PASS vs human ACCEPT: PASS and ACCEPT in all 4 runs; no design failing PASS was accepted.
- Planner actions in the feedback rounds: 7 simulated proposals (P4 4, P5 3), 6 value changes (`adjust_params`) and 1 topology
  change (`add_block`, P5 round 3). No proposal was a duplicate left unsimulated, none was rejected by Validate.

## Deviations from the protocol (cap: at most 1 feedback round, 2 listening decisions per prompt)

- **P4:** 2 feedback rounds with the same text (recorded earlier in the s2 doc). At the resumed session the
  reviewer previewed step 11 and accepted it (02:22:35), as the amendment allowed; no further feedback.
- **P5:** 3 feedback rounds with the same text, "higher high frequency gain" (02:39:44, 02:42:12, 02:43:20). The
  reviewer's note: "I gave the feedback 'higher high frequency gain' and had to send it about twice before the sound
  and I/O graphs changed, then accepted." The run file has three rounds; the third produced the first audible and
  visible change (see below). Recorded as a deviation from the 1-round cap, not removed.
- **Listening clip:** P5-P7 record `synthetic_plucks.wav` (the amendment); P4's record names demo1_di.wav (see the
  correction in the s2 doc). Accept renders every clip not yet rendered, so each accepted design also has a
  demo1_di.wav render made just after Accept (`runs/audio/<run id>/demo1_di/`, 14-28 s after the Accept time, from the file times);
  these were not used for the decisions.
- The render cache keeps only the latest render per clip, so the previews heard between P5's rounds were
  overwritten (the synthetic_plucks.wav file now holds step 13, rendered 02:44:24); which earlier P5 previews were
  played is not recoverable from the files.

## P5: what each feedback round changed

Small-signal AC response of the design at each pause (peak from the CheckReport metrics; gains interpolated from
the stored sweep). Output peak-to-peak: the 1 kHz, 0.3 V test tone (stored transient).

| Design (pause) | Round that produced it: Planner action | Change | Peak (Hz, dB) | Gain 1 kHz | 2 kHz | 5 kHz | 10 kHz | Gain 20 Hz | 10 kHz minus 1 kHz | Out pk-pk |
|---|---|---|---|---|---|---|---|---|---|---|
| step 4 (pause 1) | before feedback | – | 152, 1.54 | -5.54 dB | -11.01 | -18.80 | -24.79 | -10.50 | -19.25 dB | 0.0226 V |
| step 7 (pause 2) | round 1: adjust_params | C1 2.2 µF → 470 nF | 174, 1.94 | -5.42 | -10.98 | -18.80 | -24.79 | -18.21 | -19.37 | 0.0224 |
| step 10 (pause 3) | round 2: adjust_params | C1 470 nF → 220 nF | 219, 2.13 | -5.25 | -10.94 | -18.80 | -24.80 | -24.43 | -19.56 | 0.0224 |
| step 13 (pause 4, accepted) | round 3: add_block | added dist_distplus after the fuzz (gain 0.8, level 0.35, no clipping, C7 470 pF) | 332, 9.16 | +4.01 | -2.05 | -13.04 | -25.55 | -38.78 | -29.56 | 0.0771 |

Each round simulated 1 design; duplicates not simulated: 0; Validate rejections: 0. Each round's design passed
every window (score 0).

What this shows:
- Rounds 1 and 2 changed only the input coupling capacitor C1. That moved the low end (gain at 20 Hz -10.5 →
  -18.2 → -24.4 dB, response peak 152 → 174 → 219 Hz) but changed gain at 1-10 kHz by at most 0.17 dB per round,
  and the test-tone output by under 1 %. This fits the reviewer's report that the sound and graphs did not change.
  The Planner's stated reason was "This cuts bass going into the fuzz so the highs come forward."
- Round 3 (topology change) raised the gain by +9.3 dB at 1 kHz, +8.9 dB at 2 kHz and +5.8 dB at 5 kHz, but
  -0.7 dB at 10 kHz, and the output level about 3.4× (0.0224 → 0.0771 V pk-pk). Relative to 1 kHz the 10 kHz
  response is 10.0 dB lower than before (-19.56 → -29.56 dB; corrected 2026-12-08 from "10.3 dB", which compared with step 4 instead of step 10): the change is mostly more level and upper-mid gain, not
  more treble. The reviewer accepted this design.
- "Higher high frequency gain" is not a metric in the approved spec (targets: THD, even/odd, gain at 1 kHz, peak
  frequency 60-800 Hz, output level), so the Checker could not tell whether a round met the request; every design
  already passed.
