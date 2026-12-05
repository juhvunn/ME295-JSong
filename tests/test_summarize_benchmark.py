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


# ---------- solution chain tried (per target, all categories; sets without an analysis file) ----------
def test_solution_tried_exact_other_order_neither_and_first_sim():
    sol = ("dist_distplus", "od_ts808")
    assert S.solution_tried(c_run("G02", [("od_ts808",), ("od_ts808", "dist_distplus"), sol, sol]), sol) == ("exact", 3)
    assert S.solution_tried(c_run("G02", [("od_ts808", "dist_distplus")]), sol) == ("other_order", None)
    assert S.solution_tried(c_run("G02", [("dist_distplus",), ("od_ts808", "dist_distplus", "fuzz_ff_si")]), sol) \
        == ("neither", None)                                                # a longer chain containing both is not the chain
    assert S.solution_tried(c_run("G01", [("od_ts808",), ("dist_distplus",)]), ("dist_distplus",)) == ("exact", 2)


def test_solution_chain_rows_cover_b_targets_and_pool():
    sol = {"G02": "dist_distplus -> od_ts808", "G09": "od_ts808 -> dist_distplus"}
    runs = [c_run("G02", [("od_ts808",), ("dist_distplus", "od_ts808")]),
            c_run("G02", [("od_ts808", "dist_distplus")]),
            c_run("G09", [("od_ts808", "dist_distplus")])]
    runs[0].benchmark.category = runs[1].benchmark.category = "B"
    targets = [{"id": "G02", "category": "B"}, {"id": "G09", "category": "C"}, {"id": "G99", "category": "C"}]
    rows = {(x["target"], x["method"]): x for x in S.solution_chain_rows(runs, ["agent"], targets, sol)}
    g02 = rows[("G02", "agent")]
    assert (g02["runs"], g02["exact"], g02["other_order"], g02["neither"], g02["first_sim_median"]) == (2, 1, 1, 0, 2)
    assert rows[("pooled All", "agent")]["exact"] == 2 and rows[("pooled B", "agent")]["runs"] == 2
    assert ("G99", "agent") not in rows                                     # no runs, no row
    md = "\n".join(S.solution_chain_table("t", list(rows.values()), "`benchmarks/v2_solutions.yaml`"))
    assert "| G02 | B | dist_distplus -> od_ts808 | agent | 2 | 1 | 1 | 0 | 2 (2–2) |" in md


def test_v1_summary_has_no_solution_chain_table(tmp_path):
    run = c_run("G01", [("dist_distplus",)])
    run.benchmark = BenchmarkRef(set="v1", target_id="G01", category="A", start_chain=[])
    run.stop_reason, run.seed, run.run_id = "budget", 1, "r1"
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "r1.json").write_text(run.model_dump_json(), encoding="utf-8")
    assert S.main([str(tmp_path / "in"), "--set", "v1", "--out", str(tmp_path / "out")]) == 0
    assert "Solution chain tried" not in (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert not (tmp_path / "out" / "solution_chain.csv").exists()


# ---------- one-shot LLM method in the summary ----------
def write_runs(folder, runs):
    folder.mkdir(parents=True)
    for r in runs:
        (folder / f"{r.run_id}.json").write_text(r.model_dump_json(), encoding="utf-8")


def v2_run(mode, seed, chain, ok):
    run = c_run("G09", [chain])
    run.mode, run.seed, run.run_id = mode, seed, f"{mode}-{seed}"
    run.stop_reason, run.sims_used = ("all_pass" if ok else "budget"), 1
    if mode == "one_shot_llm":
        run.sim_budget = 1
    return run


def test_one_shot_runs_are_summarized_with_their_budget_note(tmp_path):
    sol = ("od_ts808", "dist_distplus")
    write_runs(tmp_path / "in", [v2_run("one_shot_llm", 1, sol, True), v2_run("one_shot_llm", 2, sol[::-1], False),
                                 v2_run("random_catalog", 1, ("od_ts808",), False)])
    assert S.main([str(tmp_path / "in"), "--set", "v2", "--out", str(tmp_path / "out")]) == 0
    md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "methods: random_catalog, one_shot_llm" in md and "one-shot LLM: one Planner proposal" in md
    assert "| G09 | C |  | – | 0/1 (–) | 1/2 (1) |" in md                                    # per-target table
    assert "| G09 | C | od_ts808 -> dist_distplus | one-shot LLM | 2 | 1 | 1 | 0 | 1 (1–1) |" in md  # chain table
    assert (tmp_path / "out" / "success_vs_sims.png").exists()


def test_summary_without_one_shot_runs_has_no_one_shot_note(tmp_path):
    write_runs(tmp_path / "in", [v2_run("random_catalog", 1, ("od_ts808",), False)])
    assert S.main([str(tmp_path / "in"), "--set", "v2", "--out", str(tmp_path / "out")]) == 0
    md = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "one-shot" not in md
