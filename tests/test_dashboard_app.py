"""The Streamlit page runs without errors (streamlit.testing, no browser, no simulations)."""
import json
import re

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from dashboard import data  # noqa: E402
from pedal_agent import actions  # noqa: E402
from pedal_agent.config import REPO_ROOT  # noqa: E402

APP = str(REPO_ROOT / "dashboard" / "app.py")


def html(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_example_run_page_renders_with_illustrative_badge():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    example = next(e for e in data.build_index() if "example-jazz-christmas" in e["path"])
    at.radio[1].set_value(example["run_id"]).run()                       # the project list may hold other runs too
    assert not at.exception, at.exception
    text = html(at)
    assert data.ILLUSTRATIVE_BADGE in text and "targets met - waiting for feedback" in text
    assert "Guitar pickup (6k, 2.5 H)" in text and "Reference models" in text
    assert "Highlighted rows are parameters the agent can change." in [c.value for c in at.caption]
    assert all(b.disabled for b in at.button if b.label in ("Send to Planner", "Accept design"))   # example: read-only
    assert "Read-only: illustrative example." in [c.value for c in at.caption]
    blocks = data.load_run(example["path"]).best.candidate.chain           # one schematic per block, no placeholder
    assert [b.proto.label for b in at.get("download_button")] == ["Download PNG", "Download SVG"] * len(blocks)
    assert [e.label for e in at.expander].count("Full size") == len(blocks) and not at.warning
    assert "Schematic placeholder" not in text


def test_real_project_run_has_no_illustrative_badge():
    real = [e for e in data.build_index() if e["set"] is None and not e["illustrative"]]
    if not real:
        pytest.skip("no real project run in runs/")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[1].set_value(real[0]["run_id"]).run()
    assert not at.exception, at.exception
    assert data.ILLUSTRATIVE_BADGE not in html(at)


def test_benchmark_run_page_renders_without_badge():
    if not [e for e in data.build_index() if e["set"]]:
        pytest.skip("no benchmark runs in runs/bench")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Benchmark runs").run()
    assert not at.exception, at.exception
    text = html(at)
    assert data.ILLUSTRATIVE_BADGE not in text and re.search(r"Benchmark v\d", text)   # newest local set first


# ---------- live mode (actions stubbed: no worker, no simulation) ----------
def live_app(monkeypatch, tmp_path, status=None):
    from pedal_agent.graph import RunStore, new_run
    from pedal_agent.llm import FakeLLM
    from pedal_agent.schemas import MetricTarget, Step
    runs = tmp_path / "runs"
    monkeypatch.setenv("PEDAL_RUNS_DIR", str(runs))
    monkeypatch.setenv("PEDAL_DASHBOARD_LLM", "fake")
    store = RunStore(runs)
    run = None
    if status:
        run = new_run("warm clean jazz tone", FakeLLM())
        run.spec.targets = [MetricTarget(name="gain_1k_db", lo=10.0, hi=20.0, unit="dB", label="Gain at 1 kHz")]
        run.steps.append(Step(n=1, agent="tone_analyst", action="tone_analyst", title="Target spec drafted", why="warm"))
        run.status = status
        store.save(run)
    calls = []
    for name in ("create_project", "approve_spec", "reject_spec", "send_feedback", "accept", "stop_review"):
        monkeypatch.setattr(actions, name, lambda *a, _n=name, **k: calls.append((_n, a, k)) or "new-run-id")
    return AppTest.from_file(APP, default_timeout=60), store, run, calls



def test_spec_approval_panel_calls_approve(monkeypatch, tmp_path):
    at, store, run, calls = live_app(monkeypatch, tmp_path, "awaiting_spec_approval")
    at.run()
    assert not at.exception, at.exception
    assert any("Approve the target spec" in m.value for m in at.markdown)
    at.text_input(key=f"r1-{run.run_id}").input("windows look right for a warm tone")
    next(b for b in at.button if b.label == "Approve targets").click().run()
    assert calls == [("approve_spec", (run.run_id, None), {"llm": "fake", "store": calls[0][2]["store"],
                                                          "reason": "windows look right for a warm tone"})]


def test_create_form_calls_create_project_and_lock_disables_it(monkeypatch, tmp_path):
    at, store, _, calls = live_app(monkeypatch, tmp_path)
    at.run()
    assert not at.exception, at.exception
    at.text_input[0].input("Jazz Christmas")
    at.text_area[0].input("warm, clean jazz tone")
    next(b for b in at.button if b.label == "Create and draft target spec").click().run()
    assert calls and calls[0][0] == "create_project" and calls[0][1][:3] == ("Jazz Christmas", None, "warm, clean jazz tone")
    (store.dir / actions.LOCK_NAME).write_text('{"run_id": "other", "pid": 0}', encoding="utf-8")   # a starting worker
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert next(b for b in at.button if b.label == "Create and draft target spec").disabled
    assert any("one run at a time" in c.value for c in at.caption)


def test_accepted_run_offers_export_then_downloads(monkeypatch, tmp_path):
    at, store, _, calls = live_app(monkeypatch, tmp_path)
    example = next(REPO_ROOT.glob("runs/example-jazz-christmas*.json"))
    run = data.load_run(example)
    run.run_id, run.status, run.stop_reason = "20261117-jazz-accepted", "accepted", "human_accept"   # a real project run
    store.save(run)
    monkeypatch.setattr(actions, "export_design", lambda *a, **k: calls.append(("export_design", a, k)))
    at.run()
    assert not at.exception, at.exception
    next(b for b in at.button if b.label == "Export design (netlist, BOM, summary)").click().run()
    assert calls[-1][0] == "export_design" and calls[-1][1] == (run.run_id,)
    folder = actions.export_folder(run.run_id, store)
    folder.mkdir(parents=True)
    for f in ("bom.csv", "netlist.cir", "summary.md"):
        (folder / f).write_text("x", encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    assert not [b for b in at.button if b.label.startswith("Export design")]
    assert any(f"exported to {folder}" in c.value for c in at.caption)


def test_center_column_order():
    """Header, chain, schematics, demo sound | feedback, test result, design choices, component list (DASHBOARD_SPEC 1)."""
    at = AppTest.from_file(APP, default_timeout=60).run()
    example = next(e for e in data.build_index() if "example-jazz-christmas" in e["path"])
    at.radio[1].set_value(example["run_id"]).run()
    assert not at.exception, at.exception
    order = ["Selected project", "Signal chain", "Block schematic", "Demo sound", "Feedback", "Test result",
             "Design choices", "Component list"]
    texts = [m.value for m in at.markdown]
    first = [next(i for i, t in enumerate(texts) if name in t) for name in order]
    assert first == sorted(first), dict(zip(order, first))
    assert "Highlighted rows are parameters the agent can change." in [c.value for c in at.caption]


def test_waveform_scale_toggle_defaults_to_normalized():
    at = AppTest.from_file(APP, default_timeout=60).run()
    example = next(e for e in data.build_index() if "example-jazz-christmas" in e["path"])
    at.radio[1].set_value(example["run_id"]).run()
    toggle = at.button_group(key="wave_scale")
    assert toggle.value == "Normalized"

    def wave_y_title():
        chart = next(c for c in at.get("vega_lite_chart") if '"Waveform"' in c.proto.spec)
        return json.loads(chart.proto.spec)["layer"][0]["encoding"]["y"]["title"]

    assert wave_y_title() == "normalized (peak = 1)"
    toggle.set_value("Volts").run()
    assert not at.exception, at.exception
    assert wave_y_title() in ("mV", "V")


# ---------- demo sound (Phase 6) ----------
def accepted_with_clip(monkeypatch, tmp_path):
    import numpy as np
    from scipy.io import wavfile
    from pedal_agent import audio
    clips = tmp_path / "audio"
    clips.mkdir()
    monkeypatch.setenv("PEDAL_CLIPS_DIR", str(clips))
    base = audio.cfg()                                   # no session clip configured: clips in name order
    monkeypatch.setattr(audio, "cfg", lambda: {**base, "default_clip": None, "default_clip_sha256": None})
    wavfile.write(clips / "di_riff.wav", 48000, (np.sin(np.arange(48000) / 20) * 9000).astype(np.int16))
    at, store, _, calls = live_app(monkeypatch, tmp_path)
    monkeypatch.setattr(actions, "render_audio", lambda *a, **k: calls.append(("render_audio", a, k)))
    monkeypatch.setattr(actions, "preview_audio", lambda *a, **k: calls.append(("preview_audio", a, k)))
    run = data.load_run(next(REPO_ROOT.glob("runs/example-jazz-christmas*.json")))
    run.run_id, run.status = "20261118-jazz-accepted", "accepted"
    store.save(run)
    return at, store, run, calls, audio, clips / "di_riff.wav"


def test_demo_sound_offers_render_then_plays_with_level_and_assumption(monkeypatch, tmp_path):
    at, store, run, calls, audio, clip = accepted_with_clip(monkeypatch, tmp_path)
    at.run()
    assert not at.exception, at.exception
    assert at.selectbox(key="clip").options == ["di riff", "synthetic plucks"]
    next(b for b in at.button if b.label == "Render demo sound").click().run()
    assert calls[-1][0] == "render_audio" and calls[-1][1] == (run.run_id, "di_riff.wav")
    out = audio.folder(store.dir, run.run_id, clip)                       # what the worker would have written
    out.mkdir(parents=True)
    for f in ("dry.wav", "processed.wav"):
        (out / f).write_bytes(clip.read_bytes())
    meta = audio._key(run, clip) | {"input_peak_v": 0.3, "out_dbfs": -1.0, "oversample": 1, "fs": 48000, "seconds": 1.0,
                                    "output_peak_v": 0.217}
    (out / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    assert len(at.get("audio")) == 1 and not [b for b in at.button if b.label == "Render demo sound"]
    captions = " ".join(c.value for c in at.caption)
    assert "output peak 0.217 V (-13.3 dBV)" in captions and "0.3 V peak EMF at the pickup" in captions
    assert "about 1 V" in captions


def fake_render(store, run, clip, audio, peak=0.05):
    """What the audio worker would have written for this run's design and clip."""
    out = audio.folder(store.dir, run.run_id, clip)
    out.mkdir(parents=True, exist_ok=True)
    for f in ("dry.wav", "processed.wav"):
        (out / f).write_bytes(clip.read_bytes())
    meta = audio._key(run, clip) | {"input_peak_v": 0.3, "out_dbfs": -1.0, "oversample": 1, "fs": 48000,
                                    "seconds": 1.0, "output_peak_v": peak}
    (out / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


def test_review2_offers_a_preview_sound_before_accept(monkeypatch, tmp_path):
    at, store, run, calls, audio, clip = accepted_with_clip(monkeypatch, tmp_path)
    run.status, run.stop_reason = "awaiting_feedback", "all_pass"
    store.save(run)
    at.run()
    assert not at.exception, at.exception
    assert not at.get("audio") and not [b for b in at.button if b.label == "Render demo sound"]
    next(b for b in at.button if b.label == "Preview sound before accept").click().run()
    assert calls[-1][0] == "preview_audio" and calls[-1][1] == (run.run_id, "di_riff.wav")
    fake_render(store, run, clip, audio)
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    assert len(at.get("audio")) == 1 and not [b for b in at.button if b.label == "Preview sound before accept"]
    captions = " ".join(c.value for c in at.caption)
    assert f"Sound of step {run.design.n} (preview of the design for review, not accepted yet)" in captions
    assert not next(b for b in at.button if b.label == "Accept design").disabled


def test_running_run_offers_no_sound(monkeypatch, tmp_path):
    at, store, run, calls, audio, clip = accepted_with_clip(monkeypatch, tmp_path)
    run.status = "running"
    store.save(run)
    at.run()
    assert not at.exception, at.exception
    assert "The demo sound is rendered at review #2 (preview) or when the design is accepted." in [c.value for c in at.caption]
    assert not at.get("audio") and not [b for b in at.button if "sound" in b.label]


def test_accept_warns_but_allows_a_dc_failing_design(monkeypatch, tmp_path):
    at, store, run, calls, audio, clip = accepted_with_clip(monkeypatch, tmp_path)
    run.status, run.stop_reason = "awaiting_feedback", "budget"
    for s in run.steps:                                   # every simulated step fails DC: no all-pass step
        if s.report is not None:
            s.report.dc_ok, s.report.errors = False, ["DC c2=1.07 V outside [2.0, 7.0]"]
    store.save(run)
    at.run()
    assert not at.exception, at.exception
    warn = [w.value for w in at.warning if "the design Accept would take" in w.value]
    assert len(warn) == 1 and "DC c2=1.07 V outside [2.0, 7.0]" in warn[0]
    accept = next(b for b in at.button if b.label == "Accept design")
    assert not accept.disabled
    accept.click().run()
    assert calls[-1][0] == "accept"

def test_review2_reason_and_stop_without_accepting(monkeypatch, tmp_path):
    at, store, run, calls, audio, clip = accepted_with_clip(monkeypatch, tmp_path)
    run.status, run.stop_reason = "awaiting_feedback", "all_pass"
    run.review_clip = {"file": "di_riff.wav", "sha256": "ab" * 32}
    store.save(run)
    at.run()
    assert not at.exception, at.exception
    assert any("Session listening clip: di_riff.wav" in c.value for c in at.caption)
    at.text_input(key=f"r2-{run.run_id}-{len(run.steps)}").input("too thin on the low strings")
    next(b for b in at.button if b.label == "Stop without accepting").click().run()
    assert calls[-1] == ("stop_review", (run.run_id,), {"store": calls[-1][2]["store"],
                                                        "reason": "too thin on the low strings"})


def test_render_finishing_mid_page_does_not_freeze_on_rendering(monkeypatch, tmp_path):
    """T6: the lock is held when the page starts drawing and released before it ends (the worker finished
    meanwhile). The page must re-run once more and leave the "Rendering…" view, not stay on it."""
    import time
    at, store, run, calls = live_app(monkeypatch, tmp_path, status="awaiting_feedback")
    looks = iter([{"run_id": run.run_id, "pid": 1, "task": "audio"}])      # 1st reading: held; later: free
    monkeypatch.setattr(actions, "active", lambda s: next(looks, None))
    slept, real_sleep = [], time.sleep
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s) if s == 2 else real_sleep(s))   # only the page refresh
    at.run()
    assert not at.exception, at.exception
    assert slept == [2]                                                    # one refresh after "Rendering…"
    assert not any("Rendering the demo sound" in i.value for i in at.info)


def test_no_refresh_loop_when_nothing_is_working(monkeypatch, tmp_path):
    import time
    at, store, run, calls = live_app(monkeypatch, tmp_path, status="awaiting_feedback")
    monkeypatch.setattr(actions, "active", lambda s: None)
    slept, real_sleep = [], time.sleep
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s) if s == 2 else real_sleep(s))   # only the page refresh
    at.run()
    assert not at.exception, at.exception
    assert slept == []
