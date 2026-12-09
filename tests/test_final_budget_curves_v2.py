"""scripts/final_budget_curves.py --set v2: groups from benchmarks/v2.yaml, the one-shot point (budget 1), and the
single-column paper figure (3.5 in wide at 300 dpi). The v1 output is checked against the committed files."""
from pathlib import Path

import pytest
from PIL import Image

from pedal_agent.config import REPO_ROOT
from scripts import final_budget_curves as F
from tests.test_summarize_benchmark import v2_run


def test_v2_groups_are_the_15_b_and_c_targets():
    g = F.v2_groups()
    assert len(g) == 15 and sorted(set(g.values())) == ["B", "C"] and g["G01"] == "B" and g["G09"] == "C"


def write(root: Path, mode: str, runs):
    d = root / "runs" / "bench" / "v2" / mode
    d.mkdir(parents=True)
    for r in runs:
        (d / f"{r.run_id}.json").write_text(r.model_dump_json(), encoding="utf-8")


def test_one_shot_point_counts_its_single_simulation(tmp_path):
    sol = ("od_ts808", "dist_distplus")
    write(tmp_path, "one_shot_llm", [v2_run("one_shot_llm", 1, sol, True), v2_run("one_shot_llm", 2, sol, False)])
    p = F.one_shot_points(root=tmp_path, groups={"G09": "C"})
    assert (p["All"]["solved"], p["All"]["runs"], p["C"]["runs"]) == (1, 2, 2) and "B" not in p


def test_paper_figure_is_single_column(tmp_path):
    runs = []
    for seed, ok in ((1, True), (2, False)):
        r = v2_run("agent", seed, ("od_ts808", "dist_distplus"), ok)
        r.sim_budget = 12
        runs.append(r)
    write(tmp_path, "agent", runs)
    view = {**F.v2_view(), "folders": {"agent": "runs/bench/v2/agent"}}
    d = F.collect(root=tmp_path, view_list=[view], groups={"G09": "C"})["v2"]
    F.plot_paper(tmp_path / "p.png", d, {"All": {"runs": 2, "solved": 0, "rate": 0.0, "wilson_lo": 0.0,
                                                 "wilson_hi": 0.66, "targets": 1}})
    w, h = Image.open(tmp_path / "p.png").size
    assert 950 <= w <= 1060 and h < w * 1.2                 # about 3.5 in at 300 dpi (tight bbox)


@pytest.mark.skipif(not (REPO_ROOT / "runs/bench/v1/agent").exists(), reason="no local v1 runs")
def test_v1_output_unchanged(tmp_path):
    assert F.main(["--out", str(tmp_path), "--no-plots"]) == 0
    for name, committed in (("curves.csv", "curves.csv"), ("first_proposal.csv", "first_proposal.csv"),
                            ("summary.md", "tables.md")):
        new = (tmp_path / name).read_text(encoding="utf-8").replace("\r", "")
        old = (REPO_ROOT / "docs/results/final_budget_curves" / committed).read_text(encoding="utf-8").replace("\r", "")
        assert new == old, name
