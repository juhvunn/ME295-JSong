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
