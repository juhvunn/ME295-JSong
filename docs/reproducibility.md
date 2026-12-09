# Reproducibility package (final report F8)

Written 2026-12-08. Everything here works without Claude: no LLM call, no token.

## What is packaged

**Run records: committed archives** (not a GitHub Release), in `repro/runs/`, built by
`python -m scripts.package_runs`. They hold the run records every reported table and figure is computed from.
Only RunRecord JSON files are included: no netlists, logs, audio, FakeLLM runs or the token. Before packaging,
the run files were checked for secrets and local user paths; none were found.

| Archive | Run files | JSON | Archive size | SHA-256 |
|---|---|---|---|---|
| `v1_batch_s.tar.xz` (runs/bench/v1: batch S agent and fixed-topology agent, random baselines with the restricted knob range) | 2,062 | 315.0 MB | 3.9 MB | 7b99cb629b756f45a6a6d1e2758941a4329c4d7a912339582a24a58fe25748b3 |
| `v1_full_knobs.tar.xz` (random baselines, full knob range) | 1,960 | 311.9 MB | 3.8 MB | 4c8c9ced9f273fe100e513d9ded67a6dec0a7a1b5d247be8cc371ec2be39070d |
| `v1_targeted.tar.xz` (targeted set: agent, one-shot LLM) | 40 | 2.9 MB | 0.2 MB | f025d7b9dbf60d6ce26dc613658e858f28208dcd13e370e6db7c3042f5b255e7 |
| `v2.tar.xz` (benchmark v2, all six methods) | 1,095 | 175.1 MB | 4.2 MB | 6fee7f86e8fd878a9e52f473b2bf10831cdd9706f007d20ba2dd3b8a35c57ea4 |
| `sessions.tar.xz` (human-review sessions 1 and 2, the illustrative example) | 8 | 0.5 MB | 0.1 MB | d922c5645ef7f09e5228a281ccc71c4a6e46db5b66f0b2dd8542b5b0a803d939 |
| **Total** | **5,165** | **799.5 MB** | **12.3 MB** (+ 0.9 MB manifest) | |

`repro/runs_manifest.csv` lists every file with its size and SHA-256. The archives are deterministic: packaging
the same files again gives the same bytes. Sizes and hashes are from the packaging output of 2026-12-08.
Extracting all archives into an empty folder gave 5,165 files, all matching the manifest; the local `runs/`
also matches it.

**Prompts and LLM settings:** [docs/repro/prompts.md](repro/prompts.md). It holds the Tone Analyst and Planner
system prompts, the user-prompt builders, the one-shot variant, the Claude Agent SDK options and the block
catalog. They are unchanged since the frozen agent commit `b0044e1`.

**Three selected traces** (every step: proposal, rationale, Checker numbers against the windows, and the
rebuilt prompts of the first Planner call). The prompts themselves are not stored in run records, so they are
rebuilt from the run state with the same code.
- [Agent pass](repro/traces/agent_pass_v2_G09.md): v2 target G09 (category C), passes after 4 simulations with
  `add_block`.
- [Agent fail](repro/traces/agent_fail_v2_G11.md): v2 target G11 (category C), budget of 12 simulations reached.
- [Session run](repro/traces/session2_P5.md): session 2, P5, with three feedback rounds, the third adding a block.

Regenerate prompts and traces with `python -m scripts.export_repro_docs`.

## Regenerate every table and figure

```powershell
python -m scripts.package_runs --extract      # fresh clone: unpack the run records into runs/ (SHA-256 checked)
python -m scripts.reproduce_tables            # regenerate and compare with docs/results/ (a few minutes)
python -m scripts.reproduce_tables --with-sims   # also the ngspice re-simulations of the end-stop analysis (~12 min)
```

`reproduce_tables` runs the same scripts that made the committed files into a temporary folder and compares the
outputs. CSV files are compared exactly. Markdown is compared exactly apart from line endings, path separators
and the line that names the input folders. PNGs are compared by SHA-256, and a difference there is only a
warning, because the numbers behind each figure are in a compared CSV.

**Result on 2026-12-08 (this machine, Windows, the pinned environment):**
- Default jobs: **56 files compared, 56 identical** (including every PNG), 0 different.
- Covered: batch S summaries (original and checked labels), random full-knob summaries, the targeted set, the
  v2 random baselines, v2 with all six methods, the budget curves for v1 and v2 (including `paper_v2.png`),
  reliability, the session-2 review summary and the P5 per-round table, and the end-stop design-level table.
- `--with-sims` (lr4_endstops 1c with 1,554 ngspice simulations, `method_chain.csv`, and the F3 follow-up tables
  with 555): **4 files compared, 4 identical** (`design_level.csv`, `method_chain.csv`,
  `followup_end_resistance.csv`, `followup_drive_pot.csv`); 504 s + 203 s on 2 workers.

**Not covered:**
- `docs/results/final_design_step.md`: its counts were taken on 2026-12-02 over all 4,050 run files then in
  `runs/`, before v2 existed. `scripts.design_step_scan` prints its counts and writes no table, so re-running it
  now also counts the v2 runs.
- Benchmark generation: `benchmarks/*.yaml` are committed, and the README "Reproduce the evaluation" table gives
  the commands.
- The LLM runs themselves: they are not deterministic. Re-running them gives similar rates, not identical runs.
  They need Claude, and the runner asks before every real-LLM batch.

## Versions

- `requirements.txt`: top-level packages, pinned.
- `requirements-lock.txt`: full `pip freeze` of the environment that produced every result (Python 3.12.15,
  Windows). `pywin32` is marked Windows-only.
- `environment.yml`: conda environment with Python 3.12.15 and **ngspice 41** from conda-forge (the version
  used: builds h57928b3_0 / h295a5eb_0 on Windows) and the locked pip packages.
- Model: pinned in `config.yaml` (`llm.model_id: claude-opus-5-5`, effort medium); each run record also stores
  the model that answered.

## Docker

`Dockerfile` (with `.dockerignore`, which keeps `.env`, `runs/`, `results/` and `logs/` out of the image) builds
micromamba, then the conda environment above, then the repo. Inside the image only, `config.yaml`'s ngspice
executable is changed to `ngspice` (the Linux name). The default command extracts the archives and runs
`reproduce_tables`.

**Not build-tested:** Docker is not installed on the machine the results were produced on (checked
2026-12-08). On Linux, ngspice and matplotlib may give slightly different floating-point output or pixels; the
comparison would show any change.
