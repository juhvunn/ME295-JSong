"""F1: the design of record (RunRecord.design / router.design_step) vs best_step.

Prompt-3 pattern (run 20261201-224041-i-want-a-thick-b810): an earlier step meets every window (score 0) but
fails a DC check, a later step passes everything. best_step (lowest score, ties to the earlier step) picks the
DC-failing one; the design shown, accepted, exported and rendered must be the later all-pass step, while the
Planner keeps seeing best_step (frozen agent)."""
import io
import json

import pytest

from pedal_agent import audio, export
from pedal_agent.checker import check
from pedal_agent.cli import print_summary
from pedal_agent.graph import RunStore, new_run
from pedal_agent.llm import FakeLLM
from pedal_agent.prompts import planner_prompts
from pedal_agent.router import all_pass, best_step, best_valid_score, design_step, valid_score
from pedal_agent.schemas import (BlockInstance, Candidate, CheckReport, MetricResult, MetricTarget, RunRecord,
                                 Step, TargetSpec)
from dashboard import data
from scripts import review_summary, summarize_benchmark

DC_ERR = "DC c2=1.07 V outside [2.0, 7.0]"


def cand(block="fuzz_ff_si", **params):
    return Candidate(chain=[BlockInstance(block_id=block, params=params)], rationale="t")


def rep(score, statuses=("pass", "pass"), dc_ok=True, sha="a" * 64):
    return CheckReport(metrics={}, score=score, dc_ok=dc_ok, errors=[] if dc_ok else [DC_ERR], netlist_sha256=sha,
                       results=[MetricResult(name=n, value=1.0, status=s)
                                for n, s in zip(("gain_1k_db", "thd_pct"), statuses)])


def make_run(*checks, accepted=True) -> RunRecord:
    """checks: (score, statuses, dc_ok[, block]) per Planner proposal; then a router stop and (optionally) accept."""
    spec = TargetSpec(goal_text="thick fuzz", approved=True,
                      targets=[MetricTarget(name="gain_1k_db", lo=-12, hi=20, unit="dB", label="Gain"),
                               MetricTarget(name="thd_pct", lo=30, unit="%", label="THD")])
    steps = [Step(n=1, agent="tone_analyst", action="tone_analyst", title="", why=""),
             Step(n=2, agent="human", action="human_approve_spec", title="", why="")]
    for c in checks:
        score, statuses, dc_ok = c[:3]
        block = c[3] if len(c) > 3 else "fuzz_ff_si"
        steps.append(Step(n=len(steps) + 1, agent="planner", action="adjust_params", title=f"step {len(steps) + 1}",
                          why="", candidate=cand(block, fuzz=0.85), report=rep(score, statuses, dc_ok)))
    steps.append(Step(n=len(steps) + 1, agent="router", action="stop", title="Stopped: all_pass", why=""))
    if accepted:
        steps.append(Step(n=len(steps) + 1, agent="human", action="human_accept", title="Design accepted", why=""))
    run = RunRecord(run_id="r-f1", project_id="p", model_id="m", effort="e", spec=spec, steps=steps,
                    status="accepted" if accepted else "awaiting_feedback", sims_used=len(checks))
    run.best_step = best_step(run).n
    return run


PROMPT3 = ((0.69, ("low", "pass"), True), (0.0, ("pass", "pass"), False), (0.0, ("pass", "pass"), True, "od_ts808"))


def test_design_is_the_last_all_pass_step_and_best_step_is_unchanged():
    run = make_run(*PROMPT3)
    assert run.best_step == 4 and run.best.n == 4 and not run.best.report.dc_ok      # the old choice: DC-failing
    assert run.design.n == 5 and design_step(run).n == 5 and all_pass(run.design)


def test_design_falls_back_to_best_step_when_no_step_passes():
    run = make_run((0.69, ("low", "pass"), True), (0.0, ("pass", "pass"), False))
    assert run.design.n == run.best.n == 4


def test_design_is_the_latest_of_several_passing_steps():
    run = make_run((0.0, ("pass", "pass"), True), (0.4, ("low", "pass"), True), (0.0, ("pass", "pass"), True))
    assert run.best_step == 3 and run.design.n == 5


def test_planner_still_sees_best_step():                                  # frozen agent: prompt unchanged
    run = make_run(*PROMPT3)
    ctx = json.loads(planner_prompts(run)[1])
    assert ctx["best_so_far"]["step"] == 4


def test_valid_score_never_counts_a_dc_failing_step():
    run = make_run(*PROMPT3)
    s3, s4, s5 = run.steps[2:5]
    assert valid_score(s3) == 0.69 and valid_score(s4) is None and valid_score(s5) == 0.0
    assert best_valid_score([s3, s4]) == 0.69 and best_valid_score([s4]) is None


def test_audio_key_and_cli_use_the_design(tmp_path):
    run = make_run(*PROMPT3)
    clip = tmp_path / "c.wav"
    clip.write_bytes(b"x")
    assert audio._key(run, clip)["step"] == 5
    out = io.StringIO()
    print_summary(run, "x.json", out)
    assert "Design: step 5 (passes every target and the DC checks)" in out.getvalue()


def test_dashboard_index_and_default_step_use_the_design(tmp_path):
    run = make_run(*PROMPT3)
    p = tmp_path / "r-f1.json"
    p.write_text(run.model_dump_json(), encoding="utf-8")
    e = data.index_entry(p)
    assert e["chain"] == "od_ts808" and e["n_pass"] == 2                  # step 5's chain, not step 4's fuzz
    assert data.display_step(run).n == 5 and data.display_step(run, 4).n == 4
    cache = tmp_path / "idx.json"                                          # entries cached before F1 are re-read
    st = p.stat()
    stale = dict(e, chain="fuzz_ff_si")
    cache.write_text(json.dumps({str(p): {"stamp": [st.st_size, st.st_mtime_ns], "entry": stale}}), encoding="utf-8")
    assert data.build_index(tmp_path, cache)[0]["chain"] == "od_ts808"


def test_benchmark_median_best_score_ignores_dc_failing_steps():
    a = make_run((0.0, ("pass", "pass"), False))                           # only a DC-failing "score 0"
    b = make_run((0.5, ("low", "pass"), True))
    md = "\n".join(summarize_benchmark.details_table("t", {"All": {"agent": [a, b]}}, ["agent"]))
    row = next(x for x in md.splitlines() if x.startswith("| ") and "| All |" in x)
    assert "| 0.5 (1 without a DC-valid step) |" in row                    # old code: median(0, 0.5) = 0.25


def test_review_summary_scores_ignore_dc_failing_steps():
    run = make_run((0.7, ("low", "pass"), True), (0.0, ("pass", "pass"), False))
    s, rows = review_summary.review2(run)
    assert s["final_best_score"] == 0.7 and rows[0]["best_score_at_pause"] == 0.7 and rows[0]["sims_at_pause"] == 2


# ---------- export: real simulation of the passing design ----------
CHAIN = [BlockInstance(block_id="od_ts808", params={"drive": 0.8})]


@pytest.fixture(scope="module")
def real_report():
    run = new_run("crunch", FakeLLM())
    run.spec.targets = [MetricTarget(name="gain_1k_db", lo=-100.0, hi=100.0, unit="dB", label="Gain at 1 kHz")]
    return run.spec, check(Candidate(chain=CHAIN, rationale="test"), run.spec)


def test_export_uses_the_design_not_the_dc_failing_best_step(tmp_path, real_report):
    spec, good = real_report
    assert good.dc_ok and not good.errors and good.score == 0
    store = RunStore(tmp_path / "runs")
    run = new_run("crunch", FakeLLM())
    run.spec = spec
    bad = rep(0.0, ("pass",), dc_ok=False, sha="0" * 64)                    # would be refused: sha does not rebuild
    bad.results = [MetricResult(name="gain_1k_db", value=1.0, status="pass")]
    run.steps = [Step(n=1, agent="planner", action="initial_chain", title="t", why="w",
                      candidate=Candidate(chain=CHAIN, rationale="dc fail"), report=bad),
                 Step(n=2, agent="planner", action="adjust_params", title="t", why="w",
                      candidate=Candidate(chain=CHAIN, rationale="ok"), report=good.model_copy(deep=True)),
                 Step(n=3, agent="human", action="human_accept", title="Design accepted", why="")]
    run.best_step, run.sims_used, run.status = best_step(run).n, 2, "accepted"
    assert run.best_step == 1
    store.save(run)
    out = export.export_run(run.run_id, store)
    assert "exported design = step 2 of 3" in (out / "summary.md").read_text(encoding="utf-8")


def test_design_step_scan_counts_dc_failing_best_and_moved_design(tmp_path):
    from scripts import design_step_scan
    for name, checks in (("a", PROMPT3), ("b", ((0.5, ("low", "pass"), True),)),
                         ("c", ((0.0, ("pass", "pass"), False), (0.3, ("low", "pass"), True)))):
        run = make_run(*checks)
        run.run_id = name
        (tmp_path / f"{name}.json").write_text(run.model_dump_json(), encoding="utf-8")
    n, dc_best, moved = design_step_scan.scan(tmp_path)
    assert n == 3 and sum(dc_best.values()) == 2 and sum(moved.values()) == 1    # c: no all-pass step, design = best


def test_accept_warning_and_note_at_review2():
    run = make_run((0.69, ("low", "pass"), True), (0.0, ("pass", "pass"), False), accepted=False)
    assert run.design.n == 4                                               # no all-pass step: DC-failing best
    w = data.accept_warning(run)
    assert w.startswith("Step 4, the design Accept would take, fails a DC check") and DC_ERR in w
    assert data.accept_note(run, 3) == ("Accept and the preview sound use step 4 (the design of record), "
                                        "not the step shown (3).") and data.accept_note(run, 4) is None
    ok = make_run(*PROMPT3, accepted=False)                                # step 5 passes everything
    assert data.accept_warning(ok) is None and data.accept_note(ok, 4).startswith("Accept and the preview sound use step 5")
    done = make_run((0.0, ("pass", "pass"), False))                        # accepted: no review-2 messages
    assert data.accept_warning(done) is None and data.accept_note(done, 1) is None
