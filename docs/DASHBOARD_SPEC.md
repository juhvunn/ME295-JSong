# Guitar Pedal Agent: Dashboard Spec (target for all backend work)

The dashboard mockup (claude.ai canvas "Pedal Agent Dashboard") is the final
target. Backend work is "done" when every panel below can be filled from
`runs/<run_id>.json` (a `RunRecord`, see `schemas.py`) plus the block library.

`design` = `RunRecord.design` (`router.design_step`, 2026-12-02): the last step that passes every target window AND the DC checks, else `best` (lowest score). The dashboard's default step, accept, export and the demo sound use it; the Planner and the stop rules keep `best_step` (frozen agent). `best_step` alone can pick a DC-failing step, because the score covers the windows only.

`reason` (all review actions): the reviewer's optional free text, stored on the human step (`Step.reason`), never sent to the LLM. `create_project` records the session listening clip (`config.yaml audio.default_clip`) in `RunRecord.review_clip`.

Rule: the UI only READS run files and calls the five actions in section 3.
All agent logic lives in the backend and runs (and is testable) without the UI.

## 1. Panel → data map

Layout: left column = Create new project, Saved circuits; right column = Reference models, Agent run, Repeated runs.
Center column, top to bottom (2026-11-17): Selected project header, Signal chain, Block schematic(s),
Demo sound | Feedback (side by side, equal height; Export design with Feedback), Test result, Design choices, Component list.

| Panel | Field(s) | Producer |
|---|---|---|
| Create new project | `Project.name/genre/describe/reference` | UI input |
| Saved circuits | `projects/*.json`, `design` step of latest run: `n_pass / len(results)`, chain | store |
| Selected project header | `Project.name`, `spec.goal_text`, `status`, `design.report.n_pass` | graph |
| Signal chain | `design.candidate.chain[*].block_id/params` | Planner |
| Block schematic | `pedal_agent/schematics/<id>.py` rendered with resolved params, one per block; fitted to the column, full size in an expander, PNG/SVG download | schematic (Phase 4) |
| Demo sound | every WAV in `audio/` as a clip; Dry/Processed player of the `design` step, after accept or as a preview at review #2 (button "Preview sound before accept", `preview_audio`), from `runs/audio/<run_id>/<clip>/{dry,processed}.wav` + `meta.json`; real output level and the 0.3 V input assumption under the player; Render button for clips not rendered yet | `pedal_agent/audio.py` (Phase 6) |
| Feedback | appends `Step(action="human_feedback")`, resumes graph; also Accept and Export design; at review #2 a warning next to Accept when the `design` step fails a DC check (accepting stays allowed) and a note when another step is shown (`data.accept_warning`, `data.accept_note`) | graph, export |
| Test result: waveform, freq. response | `design.report.plots`; dashboard/charts.py: Vega-Lite charts drawn by the page as SVG, same height (400 px), legend at the top inside the plot, padded y range; two-line subtitles (waveform: actual peaks; response: peak gain and frequency); waveform toggle Normalized (default: each trace scaled to its own peak) / Volts (mV below 1 V) in the waveform column, with an equal-height spacer above the response so both plots align, log x 20 Hz-20 kHz, hover guide line with exact values, width follows the column | Checker |
| Test result: target table | `spec.targets` + `design.report.results` | Checker |
| Design choices | `steps[*].n/action/title/why`; timeline in a fixed-height (400 px) scrolling box that opens at the newest step | Tone Analyst, Planner, human |
| Component list | `build.render_context(block_id, params)` + `block.yaml` (highlight = keys of `params`); per block, in one fixed-height (400 px) scrolling box | build |
| Reference models | `blocks/*/block.yaml`: `category, name, character, source` | library |
| Agent run | `len(steps)`, `sims_used/sim_budget`, `topology_changes`, `stop_reason` | graph |
| Repeated runs | all runs of a project with same `spec`: success rate, median `sims_used` | eval script (Phase 3) |

## 2. Run status machine

```
awaiting_spec_approval --approve--> running --(all_pass|budget|stall|duplicate)--> awaiting_feedback
awaiting_feedback --feedback--> running        awaiting_feedback --accept--> accepted
any --error--> stopped
```
Human review points: spec approval, feedback/accept. The graph must pause there
(LangGraph interrupt + checkpointer; check current docs before implementing).

## 3. Backend actions the UI may call

| Action | Effect |
|---|---|
| `create_project(name, genre, describe, reference)` | writes `Project`, starts run → Tone Analyst → `awaiting_spec_approval`; refused while another run is active (one active run at a time, simple lock) |
| `approve_spec(run_id, edited_targets=None, reason=None)` | stores approved `TargetSpec` and keeps the Tone Analyst's draft in `spec.draft_targets` (record keeping for the review evaluation, never sent to the Planner), resumes graph |
| `send_feedback(run_id, text, reason=None)` | appends feedback step, resumes Planner |
| `stop_review(run_id, reason=None)` | review #2: ends the run without accepting (`status=stopped`, `stop_reason=human_review`); no LLM call |
| `accept(run_id, reason=None)` | `status=accepted`, then starts `render_audio` for every clip (if any) |
| `export_design(run_id)` | accepted runs only, on the user's click: `exports/<run_id>/` with `netlist.cir` (the exact simulated netlist, SHA-256 checked against the Checker report; refused if it no longer reproduces), `bom.csv` (signal-path parts per block, pots with knob setting), `schematic_<n>_<block>.svg/.png` per block (pedal_agent/schematics, connections checked against the netlist, subcircuit verbatim in `netlist.cir`) and `summary.md` (with the demo-sound input assumption and the output level of each current render); never overwrites (`pedal_agent/export.py`) |
| `preview_audio(run_id, clip=None)` | runs awaiting feedback (review #2) only: same worker, lock, render path and cache as `render_audio`, so the preview files are exactly what accept gives (accept then skips clips already current); the run file is not changed |
| `render_audio(run_id, clip=None)` | accepted runs only; a worker under the same one-run lock (task `audio`, so never alongside an agent run's simulations) simulates the clip(s) through the `design` step: transient at the clip's rate, input from an XSPICE filesource reading a data file that `simulate()` writes (the only file reference the filter allows, audio renders only); cached per design and clip file (SHA-256) |

## 4. Fixed choices

- Model: `claude-opus-5-5`, effort pinned in `config.yaml` (temperature cannot be set; reliability = repeated runs).
- No forced tool use (unsupported); Planner output parsed and validated with Pydantic.
- Checker, Validate, Build, Router are deterministic code. Test signal: 1 kHz sine, 300 mV EMF through the pickup model in `harness.py`.

## 5. Phases and acceptance criteria

1. **Checker** (`checker.py`, done for single-block chains): `check(candidate, spec) -> CheckReport`; `pytest tests/test_checker.py` passes. Real component models replace `smoke_models.lib`.
2. **Graph on the command line**: `python -m pedal_agent run --goal "..." [--auto-approve]` writes a valid `RunRecord`; Validate rejects bad chains without using sim budget; multi-block chains supported in `checker.simulate`.
3. **Reliability + baseline**: `--repeats N` and `--mode baseline_fixed_topology` (Planner limited to `adjust_params`); summary table of success rate, sims used, score.
4. **Schematics**: `pedal_agent/schematics/<id>.py` per block (code, kept out of `blocks/`, which holds the block data the
   Checker reads), labels from the same resolved values as the netlist.
5. **Streamlit UI**: reproduces the mockup from `runs/example-jazz-christmas.json` first, then live runs via section 3.
6. **Audio**: DI clips (own recordings, mono WAV 44.1/48 kHz in `audio/`; synthetic test clip `audio/synthetic_plucks.wav`, generated on first use from fixed parameters by `pedal_agent/audio.py:synth` (four plucked notes E2 A2 D3 G3, then a strummed E major chord; 8 s, 44.1 kHz, −6 dBFS; gitignored)) → first 8 s, scaled to 0.3 V peak at the pickup → transient sim → dry/processed WAV at −1 dBFS, cached per accepted design. Measured render time for an 8 s clip: 6.6 s (TS-808), 9.8 s (3-block chain).
   **Limitation (aliasing):** by default (`config.yaml audio.oversample: 1`) the circuit is simulated at the clip's sample rate, so output content above half the sample rate (hard fuzz harmonics) can fold back as aliasing in the processed WAV. `oversample: 2` simulates at twice the rate and low-pass filters back (measured about 1.5× render time: 8 s clip, TS-808 6.6 → 9.9 s, 3-block chain 9.8 → 14.9 s). The export summary states which was used.
