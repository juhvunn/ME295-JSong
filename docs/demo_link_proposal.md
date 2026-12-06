# Public demo link: proposal

> **Status: PROPOSAL ONLY. Nothing has been deployed, no code has been changed, no service has been contacted.
> Waiting for the owner's approval.** Written 2026-12-06.

## 1. Goal and what a visitor can do

Give reviewers (TA, classmates) a link that shows the system working, without installing conda or ngspice and
**without ever using the owner's Claude token or any real LLM**.

- **Browse (main feature, read-only):** replayed real runs. For each run: the tone goal, the approved targets, every
  Planner step (topology vs value change), the ngspice results (pass/fail per metric), schematics, waveform and
  frequency-response charts, and the demo sound of the accepted design. Nothing can be changed.
- **"Try it" (optional):** create a project with the FakeLLM (`PEDAL_DASHBOARD_LLM=fake`, `pedal_agent/llm.py`
  `FakeLLM` / `default_fake_script`). Validate, build, ngspice, metrics and schematics run for real; the "designs"
  are scripted and not meaningful (the dashboard already shows a FakeLLM warning and gives these runs a `fake-` id).
- **No-simulation variant:** browse only; no ngspice in the deployment at all.

Every page states: *"Numbers and sounds are from recorded runs made with Claude (model pinned in config.yaml)
on the owner's machine. No LLM runs on this site."*

**Which runs exist (checked with `git ls-files runs`):**

| Run | In git? | Notes |
|---|---|---|
| `runs/example-jazz-christmas.json` | committed | illustrative example, already read-only in the dashboard |
| `20261203-205441-i-want-something-a-1f20` | gitignored (`runs/*`) | session 2, accepted |
| `20261206-023414-i-want-a-nasty-01bb` | gitignored | session 2 |
| `20261206-024640-i-want-my-guitar-8203` | gitignored | session 2 |
| `20261206-025031-i-want-a-smooth-d922` | gitignored | session 2 |
| `runs/audio/<run_id>/...` (rendered sounds) | gitignored | exist locally for the runs above |
| `runs/bench/**` (604 MB) | not committed | leave out of the demo |

The four session-2 runs would have to be copied into a dedicated demo folder (e.g. `demo_runs/`) and committed,
**after the owner reads them**: they contain the reviewer's goal text, feedback and optional "reason" fields.

## 2. Options

| Option | ngspice | Cost | Effort | Risk |
|---|---|---|---|---|
| **A. Streamlit Community Cloud** | apt package via `packages.txt` (Debian build, likely not 41; XSPICE code models for audio to be checked) | free | low (2–4 h) | needs the GitHub repo connected (public repo or account access); app sleeps when idle; small RAM; secrets UI exists, which makes an accidental token paste possible |
| **B. Hugging Face Spaces (Docker)** | `apt-get install ngspice` in the Dockerfile, or pin a version via conda/micromamba | free CPU tier | medium (4–6 h) | public Space by default; shared CPU, slow sims (~30 s for hard clipping); Space secrets exist (same accidental-paste risk) |
| **C. Static export (GitHub Pages or similar)** | none needed (pre-rendered on the owner's machine) | free | medium (5–8 h for an export script + simple page) | lowest: no server, no code runs, no secrets possible; but no "try it" |
| **D. Self-hosted VM** (cloud VM or lab machine) | full control, conda ngspice 41 as tested | ~$5–20/month or lab resources | high (6–10 h + upkeep) | owner must patch, firewall, TLS, watch disk; most exposure |

## 3. Recommendation

**Start with C (static export) for the replayed runs; add B (Hugging Face Docker Space, FakeLLM "try it") only if the
owner wants live simulation.**

- C shows exactly the recorded results (which are the point of the project) with no running code, no LLM path and
  no secrets anywhere. Reviewers can open it on a phone. It is also an archive that does not depend on any free tier.
- B is the better live option than A: the Dockerfile pins ngspice and the image contents are explicit, so it is
  easy to prove there is no `.env` or token inside. A works too but its ngspice version and audio code models are
  less certain.
- D is not worth the upkeep for a course demo.

## 4. Safety controls

1. **No secrets anywhere.** No `.env` in the image or static export (add `.env` to `.dockerignore`); no
   `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_API_KEY` in Space or Cloud secrets. A startup check in public mode refuses to
   start if either variable is set or a `.env` file exists.
2. **Real LLM impossible in public mode.** New `PEDAL_PUBLIC_DEMO=1` forces `LLM = "fake"` regardless of
   `PEDAL_DASHBOARD_LLM`, and `actions.create_project` / `_spawn` refuse `llm="real"` when the flag is set (fail
   closed, even if a token were present). A test covers both.
3. **Project creation off by default**; when "try it" is on: one active run at a time (existing
   `runs/active_run.lock`), a per-session cap (e.g. 3 projects), a global daily cap, and a cleanup job that deletes
   `fake-*` runs and `runs/sims/*` older than a day.
4. **Simulation limits.** Existing SPICE directive filter (`pedal_agent/tools/simulate.py`, `check_netlist`;
   `.shell/.system/.include/.lib/.exec` rejected, `.control` allowlist) and ngspice timeout stay as is. Netlists come
   only from templates; FakeLLM output is fixed anyway. Lower timeouts in public mode (e.g. 60 s sim, 120 s audio)
   and keep the 12-sim budget.
5. **No uploads.** No audio or file upload in public mode; free-text fields are length-limited (e.g. 300 chars) and
   only go to the FakeLLM, which ignores them.
6. **Read-only run store.** Replayed runs live in a separate read-only folder (`PEDAL_RUNS_DIR` already exists);
   fake runs write to a scratch folder. Feedback, accept and export buttons are hidden for replayed runs (already
   the case for `example-` runs via `data.is_illustrative`).
7. **No personal data.** `audio/demo1_di.wav` is the owner's own recording (committed, but publishing it on a site
   is a separate choice): **ask the owner** before including it or any render made from it. `synthetic_plucks.wav`
   is generated (`python -m pedal_agent.audio synth`) and safe. The owner reviews run JSON text fields (goals,
   feedback, reasons) before publishing; `audio_examples/` (untracked) stays out unless approved.
8. **Labelling.** Banner on every page: recorded runs, FakeLLM for anything live, simulation only (fitted models,
   no physical build).

## 5. Code changes needed (small)

| File | Change |
|---|---|
| `dashboard/app.py` | read `PEDAL_PUBLIC_DEMO`; force fake LLM; banner; hide create form unless "try it" enabled; hide export / render buttons for replayed runs; text length limits |
| `pedal_agent/actions.py` | refuse `llm="real"` in public mode; per-session/daily caps for `create_project` |
| `pedal_agent/config.py` or `config.yaml` | env override for `ngspice.executable` (`ngspice` on Linux) and public-mode timeouts |
| `dashboard/data.py` | treat everything in the demo runs folder as read-only (generalize `is_illustrative`) |
| `scripts/export_static_demo.py` (new, option C) | render each demo run to HTML + PNG charts/schematics + WAV/MP3 into `site/` |
| `Dockerfile`, `.dockerignore` (new, option B) | Python 3.12, pinned ngspice, `requirements.txt`, no `.env`, start Streamlit with the demo flags |
| `scripts/cleanup_demo.py` (new, option B) | delete old `fake-*` runs and sim scratch |
| `tests/test_public_demo.py` (new) | public mode refuses real LLM; startup refuses when a token variable or `.env` exists; uploads absent |
| `demo_runs/` (new) | copies of the approved replay runs and their sounds |

**Effort estimate:** option C alone 5–8 h; adding option B 4–6 h more; tests and review 2 h. Total 7–16 h.

## 6. Needs the owner's approval

- Whether to publish at all, and which option(s).
- Which runs to publish (after reading their text fields) and committing copies of the gitignored session-2 runs.
- Whether to publish `audio/demo1_di.wav` or any sound rendered from it.
- Creating any account, Space, Pages site or VM; connecting the GitHub repo; any `git push`.
- Turning on "try it" (live FakeLLM + ngspice) and its caps.

Nothing above has been done. No code was changed for this proposal.
