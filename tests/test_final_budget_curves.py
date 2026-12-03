"""F6 budget curves (scripts/final_budget_curves.py) on hand-made benchmark RunRecords (no ngspice, no LLM)."""
import pytest

from scripts import final_budget_curves as F
from tests.test_final_reliability import bench_run


def test_curve_counts_runs_solved_by_k_with_wilson_and_target_weighting():
    runs = [bench_run("G03", True, 2, seed=1), bench_run("G03", True, 5, seed=2),
            bench_run("G03", False, 12, seed=3), bench_run("G08", True, 12, seed=1)]
    c = F.curve(runs)
    assert [r["solved"] for r in c] == [0, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 3]
    assert c[1]["rate"] == 0.25 and c[1]["wilson_lo"] < 0.25 < c[1]["wilson_hi"]
    assert c[-1]["target_weighted_rate"] == pytest.approx((2 / 3 + 1) / 2)      # G03 2/3, G08 1/1
    assert c[1]["target_weighted_rate"] == pytest.approx((1 / 3 + 0) / 2)


def test_collect_filters_targets_groups_by_checked_label_and_plots(tmp_path):
    for m, runs in (("agent", [bench_run("G03", True, 2, seed=1), bench_run("G99", True, 3, seed=1)]),
                    ("random_catalog", [bench_run("G03", False, 12, seed=s, method="random_catalog")
                                        for s in (1, 2)])):
        d = tmp_path / m
        d.mkdir()
        for r in runs:
            (d / f"{r.run_id}.json").write_text(r.model_dump_json(), encoding="utf-8")
    view = {"key": "v", "title": "test view", "targets": ("G03",),
            "folders": {"agent": "agent", "random_catalog": "random_catalog"}}
    data = F.collect(tmp_path, [view], groups={"G03": "A"})
    cur = data["v"]["curves"]
    assert set(cur) == {("agent", "All"), ("agent", "A"), ("random_catalog", "All"), ("random_catalog", "A")}
    assert cur[("agent", "All")][0]["runs"] == 1 and cur[("agent", "All")][1]["solved"] == 1   # G99 filtered out
    fp = {(r["method"], r["group"]): r for r in F.first_proposal_rows(data)}
    assert fp[("agent", "All")]["solved_k2"] == 1 and fp[("random_catalog", "All")]["solved_k12"] == 0
    F.plot(tmp_path / "c.png", data["v"])
    assert (tmp_path / "c.png").read_bytes()[:4] == b"\x89PNG"
    md = F.summary(data, F.first_proposal_rows(data))
    assert "| agent | All | 1 (1) | 0/1 = 0 % [0–79] | 1/1 = 100 % [21–100] |" in md


def test_views_keep_knob_ranges_separate():
    vs = {v["key"]: v for v in F.views()}
    assert set(vs) == {f"{s}_{r}" for s in ("batch_s", "targeted", "full_set") for r in ("restricted", "full")}
    assert all("v1_full_knobs" not in f for m, f in vs["batch_s_restricted"]["folders"].items())
    assert all(f.startswith("runs/bench/v1_full_knobs") for m, f in vs["full_set_full"]["folders"].items())
    assert "agent" not in vs["full_set_full"]["folders"] and vs["targeted_full"]["targets"] == F.TARGETED
