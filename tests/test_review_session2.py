"""Human-review session 2 tooling: reasons at review #1/#2, stop without accepting, the fixed session clip,
Checker PASS vs human ACCEPT in the review summary. Logging only: the agent's prompts are unchanged."""
import hashlib

import numpy as np
import pytest
from scipy.io import wavfile

from pedal_agent import actions, audio
from pedal_agent.graph import Agent, RunStore, new_run
from pedal_agent.llm import FakeLLM, _decision, default_fake_script
from scripts import review_summary as R

GOAL = "warm mid-forward overdrive with light breakup"
R1, R2, R3 = "REASON-ONE draft THD too high", "REASON-TWO wants more bite", "REASON-THREE still too dark"


def drive(store, answers, extra=()):
    s = default_fake_script()
    s["planner"] = s["planner"] + list(extra)
    llm = FakeLLM(s)
    agent = Agent(llm, store)
    run = new_run(GOAL, llm)
    agent.start(run)
    for a in answers:
        agent.resume(run.run_id, a)
    agent.close()
    return store.load(run.run_id), llm


@pytest.fixture(scope="module")
def stopped(tmp_path_factory):
    more = _decision("adjust_params", [("od_ts808", {"drive": 0.75})], "Feedback asked for more bite.")
    return drive(RunStore(tmp_path_factory.mktemp("runs")),
                 [{"action": "approve", "reason": R1},
                  {"action": "feedback", "text": "more bite", "reason": R2},
                  {"action": "stop", "reason": R3}], [more])


def test_reasons_are_stored_and_never_reach_the_llm(stopped):
    run, llm = stopped
    by = {s.action: s for s in run.steps if s.agent == "human"}
    assert by["human_approve_spec"].reason == R1 and by["human_feedback"].reason == R2 and by["stop"].reason == R3
    assert by["human_feedback"].why == "more bite"                       # the feedback text itself is unchanged
    sent = " ".join(p for _, p in llm.calls)
    assert "more bite" in sent and not any(x in sent for x in ("REASON-ONE", "REASON-TWO", "REASON-THREE"))


def test_stop_without_accepting_ends_the_run(stopped):
    run, _ = stopped
    assert (run.status, run.stop_reason) == ("stopped", "human_review")
    assert run.steps[-1].title == "Stopped without accepting"


def test_review_summary_reports_pass_vs_accept_and_reasons(stopped, tmp_path):
    run, _ = stopped
    s1, _ = R.review1(run)
    s2, rows = R.review2(run)
    assert s1["review1_reason"] == R1
    assert [r["decision"] for r in rows] == ["feedback", "stop"] and [r["reason"] for r in rows] == [R2, R3]
    assert s2["outcome"] == "stopped without accepting" and s2["human_accept"] is False
    assert s2["checker_pass"] == rows[-1]["checker_pass"] and rows[-1]["taken_step"] == rows[-1]["design_step"]
    assert not rows[-1]["decided_before_f1"]                              # decided now: Accept takes the design
    store_dir = tmp_path / "in"
    store_dir.mkdir()
    (store_dir / f"{run.run_id}.json").write_text(run.model_dump_json(), encoding="utf-8")
    assert R.main([str(store_dir), "--out", str(tmp_path / "out"), "--include-fake"]) == 0
    md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "## Checker PASS vs human ACCEPT" in md and R3 in md and f"{run.run_id}: {R1}" in md


def test_accept_before_f1_is_reported_on_the_best_score_step():
    from tests.test_design_step import make_run
    from datetime import datetime, timezone
    run = make_run((0.69, ("low", "pass"), True), (0.0, ("pass", "pass"), False), (0.0, ("pass", "pass"), True, "od_ts808"))
    run.steps[-1].at = datetime(2026, 12, 2, 6, 48, tzinfo=timezone.utc)   # like session 1, prompt 3
    s2, rows = R.review2(run)
    assert (rows[0]["design_step"], rows[0]["checker_pass"]) == (5, True)
    assert (rows[0]["taken_step"], rows[0]["taken_step_pass"]) == (4, False) and rows[0]["decided_before_f1"]
    assert s2["human_accept"] and s2["accepted_step"] == 4 and s2["accepted_step_pass"] is False


# ---------- actions and the session clip ----------
def test_stop_review_and_reasons_in_actions(tmp_path, monkeypatch):
    store = RunStore(tmp_path / "runs")
    run = new_run("warm", FakeLLM())
    store.save(run)                                                       # running: no review #2 decision
    with pytest.raises(actions.WrongState):
        actions.stop_review(run.run_id, store=store)
    run.status = "awaiting_feedback"
    store.save(run)
    sent = []
    monkeypatch.setattr(actions, "work", lambda s, rid, kind, answer, llm: sent.append(answer) or actions._release(s, rid))
    monkeypatch.setattr(actions, "render_audio", lambda *a, **k: None)
    actions.stop_review(run.run_id, store=store, reason="  not what I hear  ")
    actions.accept(run.run_id, store=store, reason="")                    # empty reason: not stored
    assert sent == [{"action": "stop", "reason": "not what I hear"}, {"action": "accept"}]
    assert actions.active(store) is None


@pytest.fixture
def clipdir(tmp_path, monkeypatch):
    d = tmp_path / "audio"
    d.mkdir()
    monkeypatch.setenv("PEDAL_CLIPS_DIR", str(d))
    wavfile.write(d / "zz_my_clean_di.wav", 48000, (np.sin(np.arange(48000) / 20) * 9000).astype(np.int16))
    return d


def set_clip(monkeypatch, name, sha):
    base = audio.cfg()
    monkeypatch.setattr(audio, "cfg", lambda: {**base, "default_clip": name, "default_clip_sha256": sha})


def test_session_clip_matches_config_and_regenerates(tmp_path):
    """Session 2 (amended 2026-12-05): config.yaml names synthetic_plucks.wav. It is generated (gitignored), so the
    recorded SHA-256 must also be what a fresh generation gives; the reviewer's DI clip stays committed."""
    rec = audio.default_clip_record()
    assert rec is not None and rec["file"] == audio.SYNTH_NAME
    assert hashlib.sha256(audio.synth(tmp_path / audio.SYNTH_NAME).read_bytes()).hexdigest() == rec["sha256"]
    fs, x = audio.load_clip(audio.default_clip())
    assert fs == 44100 and abs(abs(x).max() - audio.cfg()["input_peak_v"]) < 1e-9
    demo = audio.clips_dir() / "demo1_di.wav"
    assert hashlib.sha256(demo.read_bytes()).hexdigest() == \
        "fb60f5c900370f214f15adb40f2d73d73af07fb49f23776ef1366c60fe1226e1"


def test_default_clip_is_checked_listed_first_and_recorded(clipdir, tmp_path, monkeypatch):
    set_clip(monkeypatch, None, None)
    assert audio.default_clip() is None and audio.default_clip_record() is None   # not configured
    sha = hashlib.sha256((clipdir / "zz_my_clean_di.wav").read_bytes()).hexdigest()
    set_clip(monkeypatch, "zz_my_clean_di.wav", sha)
    assert audio.default_clip_record() == {"file": "zz_my_clean_di.wav", "sha256": sha}
    assert [c.name for c in audio.clips()] == ["zz_my_clean_di.wav", audio.SYNTH_NAME]   # default first
    monkeypatch.setattr(actions, "_spawn", lambda *a, **k: None)
    store = RunStore(tmp_path / "runs")
    rid = actions.create_project("S2", None, "gritty and raw", llm="fake", store=store)
    assert store.load(rid).review_clip == {"file": "zz_my_clean_di.wav", "sha256": sha}
    set_clip(monkeypatch, "zz_my_clean_di.wav", "0" * 64)                 # file changed since it was fixed
    with pytest.raises(audio.ClipError, match="SHA-256 differs"):
        actions.create_project("S2b", None, "gritty", llm="fake", store=store)
    set_clip(monkeypatch, "missing.wav", sha)
    with pytest.raises(audio.ClipError, match="not found"):
        audio.default_clip()


def test_fake_llm_runs_are_marked_and_never_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(actions, "_spawn", lambda *a, **k: None)
    store = RunStore(tmp_path / "runs")
    rid = actions.create_project("Demo", None, "gritty and raw", llm="fake", store=store)
    run = store.load(rid)
    assert rid.startswith("fake-") and run.model_id == "fake" and R.is_fake(run)
    from dashboard import data
    assert data.is_fake(run)
    skipped = []
    assert R.load([store.dir], skipped=skipped) == [] and skipped == [rid]        # left out by default
    assert [r.run_id for _, r in R.load([store.dir], include_fake=True)] == [rid]
    assert R.main([str(store.dir), "--out", str(tmp_path / "out")]) == 0
    md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert f"FakeLLM runs left out (not session data): 1 ({rid})." in md and "Runs: 0" in md
