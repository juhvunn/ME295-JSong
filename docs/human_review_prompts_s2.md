# Human review prompts, session 2 (fixed before any session-2 run)

Date: 2026-12-02. Written by the reviewer (project author). Session 1: docs/human_review_prompts.md.

P4: I want something a little gritty and raw, but not too heavy. It should sound good when I'm strumming open chords and have enough bite to cut through a band mix.
P5: I want a nasty, broken-sounding fuzz that almost sounds like a dying battery. I love that sputtering sound where notes suddenly cut off instead of fading out smoothly.
P6: I want my guitar to sound pretty much the same as it does clean, just with a little more grit and fullness. I don't want the pedal to take away the sparkle or change the character of my pickups.
P7: I want a smooth, thick lead tone that sounds almost vocal when I bend notes. It should have plenty of gain without sounding harsh or piercing, especially when I play higher up the neck.

Note: P4 and P5 were in the session-1 list (commit 107e247, prompts 4 and 5) but were not run then. P6 and P7
were written now, before any session-2 run.

---

## Session protocol (fixed before any session-2 run)

- **N = 4**, run in the fixed order P4, P5, P6, P7. Real LLM (model and effort from config.yaml), started from
  the dashboard (Create new project); no `--auto-approve`, no `--no-feedback`. One run at a time.
- **Audio:** all 4 sessions use the same input clip, the reviewer's recorded clean DI clip. No session starts
  until that clip is committed in `audio/` and set as the default (config.yaml `audio.default_clip` and
  `audio.default_clip_sha256`). Its file name and SHA-256 are recorded here, in a separate commit before the
  first session-2 run, and in each run's record (`RunRecord.review_clip`, written when the project is created;
  project creation is refused if the file is missing or its SHA-256 differs).
  - Clip file: `audio/demo1_di.wav` (committed 2026-12-03)
  - SHA-256: `fb60f5c900370f214f15adb40f2d73d73af07fb49f23776ef1366c60fe1226e1`
  - Recording method (the reviewer's description): guitar plugged directly into an audio interface (instrument
    input), recorded as a clean DI.
  - Source and conversion: recorded as AAC (.m4a, **lossy**), then converted to mono 48 kHz 16-bit WAV. The WAV
    therefore carries AAC coding artifacts; it is not a lossless DI. The file's metadata says it was written by
    FFmpeg (Lavf60.16.100) and carries a C2PA content-credentials record signed by Anthropic ("Claude provided
    this file at the request of a user and may have created or modified the file contents"), i.e. the conversion
    was done with Claude's help; the audio is the reviewer's own playing.
  - Properties (measured): 48000 Hz, mono, 16-bit, 15.04 s, peak -4.1 dBFS, RMS -21.1 dBFS. The demo sound uses
    the first 8 s (config `audio.clip_s`), scaled to 0.3 V peak at the pickup (`audio.input_peak_v`).
- **Review #1 (spec approval):** every target edit is recorded (the Tone Analyst draft `spec.draft_targets` vs
  the approved `spec.targets`, already logged), with the reviewer's reason in the "Reason" box (`Step.reason`).
- **Review #2: at most 2 listening decisions per prompt.**
  1. Listen to the preview ("Preview sound before accept", the session clip), then Accept or give feedback.
  2. After at most one feedback round, listen again, then Accept or "Stop without accepting".
  Each decision may carry a reason ("Reason" box, `Step.reason`).
- **Checker PASS and human ACCEPT are recorded separately** for each run (`scripts/review_summary.py`, section
  "Checker PASS vs human ACCEPT"): PASS = the design Accept takes passes every window and the DC checks; ACCEPT =
  the reviewer's decision. Accepting a design that fails DC is allowed (the dashboard warns) and is reported.
- **Nothing is deleted or re-run:** every run, intermediate step and failed or abandoned outcome is kept and
  reported, including runs that end in an LLM or infrastructure error (noted with their id, not re-run).
- Reasons are record keeping only: they are stored on the human steps and never sent to the LLM (tested in
  `tests/test_review_session2.py`).
- Analysis: `python -m scripts.review_summary runs/<P4 run>.json runs/<P5 run>.json runs/<P6 run>.json
  runs/<P7 run>.json --out results/final/review_s2`. Run ids are added below after the session, in a separate
  commit; the prompts and protocol above are not edited.

## Session status and deviations (recorded 2026-12-05 13:36 -0800)

Recorded by Claude Code at the reviewer's request, from the run file, the dashboard worker log
(`logs/worker-<run id>.log`), the render folders (`runs/audio/<run id>/`, `runs/sims/`) and the reviewer's account.
Nothing was deleted, re-run or edited in any run record.

**Pause point.** Session 2 is paused after P4; P5, P6, P7 not started. The reviewer will resume later in the same
order (P5, P6, P7), listening with `synthetic_plucks.wav` (see the clip deviation below).

**P4 run:** `20261203-205441-i-want-something-a-1f20` (real LLM, claude-opus-5-5, dashboard on 127.0.0.1:8502,
commit fecb846). Times below are local (-08:00; step times in the run file are UTC).

| Review #2 pause | Design shown (design of record) | Renders for that design (clip, finished at, render time) | Decision recorded |
|---|---|---|---|
| 1 (after step 4, 20:55) | step 3: od_ts808 drive 0.4, tone 0.5, level 0.5, si; 5/5 pass | `demo1_di.wav` 20:56:14 (13.3 s, finished); `synthetic_plucks.wav` 23:05:50 | step 5 feedback 23:07: "I'd like to dial back the highs a bit and bring out the low end more." |
| 2 (after step 9, 23:08) | step 8: tone 0.4, C3 47 nF; 5/5 pass | `synthetic_plucks.wav` 23:36:18 | step 10 feedback 23:36, same text as step 5 |
| 3 (after step 12, 23:37) | step 11: tone 0.33, C3 47 nF; 5/5 pass | `synthetic_plucks.wav` 02:53:06 (12-04) | **none in the run file** |

- **Accept not in the record.** The reviewer reports P4 as accepted. The run file (last written 2026-12-03 23:37)
  ends at review #2 pause 3: status `awaiting_feedback`, no `human_accept` step, no "Stop without accepting".
  As recorded, P4 is not accepted. Not corrected here; the reviewer decides how to resolve it (e.g. Accept at
  resume, which records the decision with its actual time). The 02:53 preview did not change the run file
  (previews never do).
- **Feedback rounds: 2, protocol limit 1.** Two feedback rounds with identical text (steps 5 and 10), i.e. three
  review #2 pauses; the protocol allows at most one feedback round and 2 listening decisions. Reported as a
  deviation, not removed.
- A second dashboard (default port 8501, started 2026-12-03 20:54, not by Claude Code) was running alongside the
  8502 dashboard during the session, on the same `runs/` folder; which one each action came from is not recorded.

**Clip deviation.** The protocol fixes `demo1_di.wav` as the session clip. The reviewer reports that the
`demo1_di.wav` preview did not finish for hours, so they listened with `synthetic_plucks.wav` (the generated test
clip, not a DI recording) instead.
- Which runs used which clip: P4 is the only session-2 run. Its only `demo1_di.wav` render is of step 3 (pause 1);
  the files show it finished at 20:56:14 after 13.3 s, but the reviewer did not hear it. Every decision of P4 was
  made after listening with `synthetic_plucks.wav` (pause 1: step 3; pause 2: step 8; pause 3: step 11).
  The worker log lists exactly these 4 renders, all finished; no other `demo1_di.wav` render was started.
- **Run record wrong about its listening clip: yes, P4.** `RunRecord.review_clip` of P4 says `demo1_di.wav`
  (SHA-256 fb60f5c9…), written at project creation from config; the clip actually used for listening was
  `synthetic_plucks.wav` (SHA-256 d5269f7d…, from its render meta.json). The run file is not edited; this note is
  the correction.
- config.yaml still sets `demo1_di.wav` as `audio.default_clip`, so P5-P7 created as configured would also record
  `demo1_di.wav` while the reviewer listens with `synthetic_plucks.wav`. To be decided before resuming.
- Cause of the "preview did not finish": under diagnosis (code reading only, no renders); the evidence above shows
  the render itself finished in seconds, so the wait was in what the dashboard showed, not in ngspice.

## Protocol amendment: session clip (recorded 2026-12-05 13:51 -0800, before any further session-2 run)

Decided by the reviewer; recorded by Claude Code.
- **The session-2 listening clip is `synthetic_plucks.wav` for all prompts (P4-P7)**, because every P4 decision
  was made with it. SHA-256 `d5269f7df551fad41d59aa3d33213830c76a485fcf00fcaecfa6633f60ebb389` (the file P4's
  renders used; generated by `pedal_agent/audio.py`, gitignored, and a fresh generation gives the same bytes,
  checked by a test). config.yaml `audio.default_clip` / `default_clip_sha256` now name it, so P5-P7 record it
  in `RunRecord.review_clip`.
- This replaces the clip entry above (`demo1_di.wav`) for session 2. P4's run record names `demo1_di.wav`; it is
  not edited, and this note is the correction: P4's listening clip was `synthetic_plucks.wav`.
- `demo1_di.wav` stays in the repository (`audio/`, SHA-256 unchanged) for later A/B listening and the demo.
- **P4 at resume:** no more feedback. The reviewer previews step 11 (the design at pause 3) and then either
  Accepts or Stops without accepting. That decision is recorded with its actual time.
- Example clips the reviewer added to `audio/` were moved to `audio_examples/` (untracked) so they are not offered
  as clips in the dashboard; only `demo1_di.wav` and `synthetic_plucks.wav` remain in `audio/`.

## Session completed (recorded 2026-12-06 by Claude Code, from the run files and the reviewer's notes)

Resumed 2026-12-06 with the dashboard on 127.0.0.1:8502, real LLM, commit d138359 (clean tree, no batch or other
job running; dashboard stopped after the session). Run ids (the analysis command above uses these):

| Prompt | Run id | Outcome |
|---|---|---|
| P4 | `20261203-205441-i-want-something-a-1f20` | previewed step 11, then **Accept** 02:22:35 -08:00 (no further feedback, as the amendment set) |
| P5 | `20261206-023414-i-want-a-nasty-01bb` | 3 feedback rounds, then **Accept** of step 13, 02:45:29 |
| P6 | `20261206-024640-i-want-my-guitar-8203` | **Accept** of step 3 at the first pause, 02:49:54 |
| P7 | `20261206-025031-i-want-a-smooth-d922` | **Accept** of step 10 at the first pause, 02:54:39 |

Deviation, P5: 3 feedback rounds with the same text ("higher high frequency gain"), protocol limit 1. Reviewer's
note: "I gave the feedback 'higher high frequency gain' and had to send it about twice before the sound and I/O
graphs changed, then accepted." Rounds 1-2 changed only C1 (gain at 1-10 kHz moved by at most 0.17 dB); round 3
added dist_distplus. Reviewer's notes on P6 and P7: "sounded good, accepted." Analysis and the per-round
numbers: `docs/results/lr4_review_s2.md`. No run was deleted, re-run or edited.
