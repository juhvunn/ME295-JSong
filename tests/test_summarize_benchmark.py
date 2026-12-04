"""scripts/summarize_benchmark.py: where the solution chain for the block-order table comes from (v1: analysis
file, unchanged; v2: hidden solutions file) and how the table counts solution order vs reversed order."""
import yaml

from pedal_agent.schemas import BenchmarkRef, BlockInstance
from scripts import summarize_benchmark as S
from tests.test_design_step import make_run


def test_v1_keeps_the_analysis_file():
    chains, source = S.solution_chains("v1")
    analysis = yaml.safe_load((S.B / "v1_solutions_analysis.yaml").read_text(encoding="utf-8"))["targets"]
    assert source == "the analysis file" and chains == {t: v["chain"] for t, v in analysis.items()}


def test_v2_reads_block_ids_from_the_solutions_file():
    chains, source = S.solution_chains("v2")
    targets = yaml.safe_load((S.B / "v2.yaml").read_text(encoding="utf-8"))["targets"]
    assert source == "`benchmarks/v2_solutions.yaml`" and set(chains) == {t["id"] for t in targets}
    assert chains["G01"] == "dist_distplus" and chains["G09"] == "od_ts808 -> dist_distplus"
    assert chains["G08"] == "dist_distplus -> od_ts808"                    # values as in docs/benchmark_v2.md


def test_unknown_set_has_no_solution_chains():
    assert S.solution_chains("v_missing") == ({}, "the analysis file")


def c_run(tid, chains):
    """A C-target run whose checked steps simulated the given chains, in order."""
    run = make_run(*[(0.5, ("low", "pass"), True, "od_ts808") for _ in chains])
    for s, ch in zip([s for s in run.steps if s.report is not None], chains):
        s.candidate.chain = [BlockInstance(block_id=b) for b in ch]
    run.mode = "agent"
    run.benchmark = BenchmarkRef(set="v2", target_id=tid, category="C", start_chain=[])
    return run


def test_order_table_counts_solution_order_and_reversed_only():
    sol = {"G09": "od_ts808 -> dist_distplus"}
    runs = [c_run("G09", [("od_ts808", "dist_distplus")]),                             # solution order
            c_run("G09", [("dist_distplus", "od_ts808")]),                             # only reversed
            c_run("G09", [("dist_distplus", "od_ts808"), ("od_ts808", "dist_distplus")]),  # both orders
            c_run("G09", [("od_ts808",)])]                                               # no 2-block chain
    row = S.order_table(runs, ["agent"], sol, "t", "`benchmarks/v2_solutions.yaml`")
    assert "solution chain from `benchmarks/v2_solutions.yaml`" in row[2]
    assert "| agent | 4 | 3 | 1 | 4 | 2 | 1 |" in row
