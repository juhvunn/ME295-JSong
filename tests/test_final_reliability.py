"""F2 reliability script (scripts/final_reliability.py) on hand-made benchmark RunRecords (no ngspice, no LLM)."""
import pytest

from pedal_agent.schemas import BenchmarkRef, BlockInstance, LLMUsage
from scripts import final_reliability as R
from tests.test_design_step import make_run


def bench_run(tid, ok, sims, block="od_ts808", tokens=1000, seed=1, method="agent"):
    run = make_run((0.0, ("pass", "pass"), True, block) if ok else (0.5, ("low", "pass"), True, block))
    run.stop_reason = "all_pass" if ok else "budget"
    run.sims_used, run.seed, run.mode, run.code_commit = sims, seed, method, "b0044e1abc"
    run.price_in_per_mtok, run.price_out_per_mtok = 10.0, 0.0
    run.steps[2].llm = LLMUsage(node="planner", model_id="m", effort="e", input_tokens=tokens, output_tokens=0)
    run.benchmark = BenchmarkRef(set="v1", target_id=tid, category="B",
                                 start_chain=[BlockInstance(block_id="od_ts808")])
    run.run_id = f"{tid}-{seed}"
    return run


def test_target_row_counts_agreement_chains_sims_and_cost():
    runs = [bench_run("G08", True, 3, seed=1), bench_run("G08", True, 5, "dist_distplus", seed=2),
            bench_run("G08", False, 12, tokens=3000, seed=3)]
    r = R.target_row("batch S", "agent", "G08", runs, {"G08": "B"}, {"G08": "A"})
    assert (r["repeats"], r["successes"], r["outcomes_agree"]) == (3, 2, False)
    assert (r["category"], r["checked_category"]) == ("B", "A")
    assert r["wilson_lo"] < 2 / 3 < r["wilson_hi"]
    assert r["final_chains"] == "od_ts808 ×2; dist_distplus ×1"
    assert r["n_chains_success"] == 2 and r["same_chain_success"] is False
    assert (r["sims_to_pass_min"], r["sims_to_pass_median"], r["sims_to_pass_max"]) == (3, 4, 5)
    assert r["cost_total_usd"] == pytest.approx(0.05) and r["cost_max_usd"] == pytest.approx(0.03)
    assert r["commits"] == "b0044e1"


def test_all_failing_target_agrees_and_has_no_sims_to_pass():
    r = R.target_row("t", "agent", "U3", [bench_run("U3", False, 12, seed=s) for s in (1, 2)], {"U3": "D"}, {})
    assert r["outcomes_agree"] and r["successes"] == 0 and r["sims_to_pass_median"] is None
    assert r["same_chain_success"] is None and r["checked_category"] == "D"


def test_collect_and_markdown_from_run_folders(tmp_path):
    folder = tmp_path / "runs" / "agent"
    folder.mkdir(parents=True)
    for run in (bench_run("G03", True, 2, seed=1), bench_run("G03", True, 2, seed=2), bench_run("H4", False, 12)):
        (folder / f"{run.run_id}.json").write_text(run.model_dump_json(), encoding="utf-8")
    rows = R.collect((("batch S", "agent", "runs/agent"),), root=tmp_path)
    assert [r["target"] for r in rows] == ["G03", "H4"]                    # generated before hand targets
    md = R.markdown(rows)
    assert "Runs: 2/3 = 67 % [21–94] successful" in md
    assert "Targets whose repeats all agree on the outcome: 2/2" in md
    assert "| G03 | A | 2/2 = 100 % [34–100] | yes | od_ts808 ×2 | 2 / 2 / 2 |" in md
