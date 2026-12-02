"""Knob end-stop analysis (scripts/lr4_endstops.py). No simulations, no run folders needed."""
import random
from types import SimpleNamespace

import pytest

from pedal_agent.schemas import BlockInstance, CheckReport, MetricResult
from scripts import lr4_endstops as E


def test_knob_values_fill_defaults_and_list_only_pots():
    kv = E.knob_values([BlockInstance(block_id="od_ts808", params={"drive": 1.0, "C3": "220n", "D_clip": "led"}),
                        BlockInstance(block_id="fuzz_ff_si", params={})])
    assert [(p, b, k) for p, b, k, _ in kv] == [(0, "od_ts808", "drive"), (0, "od_ts808", "level"),
                                               (0, "od_ts808", "tone"), (1, "fuzz_ff_si", "fuzz"),
                                               (1, "fuzz_ff_si", "volume")]
    assert [v for *_, v in kv] == [1.0, 0.5, 0.5, 0.5, 0.5]


def test_knob_values_agree_with_validate_full_params():
    from pedal_agent.validate import full_params
    for blk in (BlockInstance(block_id="dist_distplus", params={"gain": 0.0, "level": "0.25"}),
                BlockInstance(block_id="fuzz_ff_si", params={"fuzz": 1, "Q_model": "Q2N3904"})):
        fp = full_params(blk)
        assert {k: v for _, _, k, v in E.knob_values([blk])} == {k: fp[k] for k in E.pots(blk.block_id)}


def test_proposed_excludes_the_benchmark_start_step():
    rep = CheckReport(metrics={}, score=1.0, dc_ok=True, results=[])
    cand = object()
    assert E.proposed(SimpleNamespace(agent="planner", report=rep, candidate=cand))
    assert not E.proposed(SimpleNamespace(agent="router", report=rep, candidate=cand))     # start chain
    assert not E.proposed(SimpleNamespace(agent="planner", report=None, candidate=cand))   # rejected / duplicate


def test_end_stop_tests():
    assert E.at_end(0.0) and E.at_end(1.0) and not E.at_end(0.999) and not E.at_end(0.001)
    assert E.near_end(0.05) and E.near_end(0.95) and E.near_end(0.0) and not E.near_end(0.051)
    assert not E.near_end(0.949)
    assert E.inward_values(1.0) == [0.95, 0.9, 0.8] and E.inward_values(0.0) == [0.05, 0.1, 0.2]
    with pytest.raises(AssertionError):
        E.inward_values(0.5)


def test_generator_reference_matches_its_sampler():
    """The Beta(0.5, 0.5) reference equals the share of near-end values the generator's own draw produces."""
    p = E.generator_near_end_p()
    rng = random.Random(0)
    draws = [round(rng.betavariate(0.5, 0.5), 3) for _ in range(200_000)]
    assert abs(sum(map(E.near_end, draws)) / len(draws) - p) < 0.005
    assert 0.28 < p < 0.30                     # docs/phase3_plan.md: "about 29 %" outside [0.05, 0.95]


def test_failing_names_metrics_and_dc():
    rep = CheckReport(metrics={}, score=1.0, dc_ok=False,
                      results=[MetricResult(name="gain_1k_db", value=1, status="low"),
                               MetricResult(name="thd_pct", value=1, status="pass")], errors=["DC o1=1 V"])
    assert E.failing(rep) == ["gain_1k_db low", "DC"]
    ok = CheckReport(metrics={}, score=0.0, dc_ok=True, results=[MetricResult(name="thd_pct", value=1, status="pass")])
    assert E.failing(ok) == []


def test_moved_changes_one_knob_only_and_keeps_the_original():
    chain = [{"block_id": "od_ts808", "params": {"drive": 1.0, "tone": 1.0}}]
    c = E.moved(chain, 0, "drive", 0.9)
    assert c.chain[0].params == {"drive": 0.9, "tone": 1.0} and chain[0]["params"]["drive"] == 1.0


def test_summarize_1c_counts_first_failure():
    def move(to, ok, f=(), gain=30.0):
        return {"position": 0, "block": "od_ts808", "knob": "drive", "from": 1.0, "to": to, "pass": ok,
                "score": 0.0, "failing": list(f), "metrics": {"gain_1k_db": gain}}
    spec = {"targets": [{"name": "gain_1k_db", "lo": 28.0, "hi": 38.0}]}
    common = {"spec": spec, "base_metrics": {"gain_1k_db": 29.0}, "ends": [(0, "od_ts808", "drive", 1.0)],
              "chain": [{"block_id": "od_ts808"}]}
    res = [{"target": "G08", "found_by": ["agent:x"], "base_pass": True, **common,
            "moves": [move(0.95, True), move(0.9, False, ["gain_1k_db low"], 27.5),
                      move(0.8, False, ["gain_1k_db low"], 25.0)]},
           {"target": "G09", "found_by": ["agent:y"], "base_pass": True, **common,
            "moves": [move(0.95, True), move(0.9, True), move(0.8, True)]}]
    s = E.summarize_1c(res)
    assert s["n_instances"] == 2 and s["base_pass"] == 2
    assert s["still_pass"]["0.05"]["k"] == 2 and s["still_pass"]["0.1"]["k"] == 1 and s["still_pass"]["0.2"]["k"] == 1
    assert s["first_fail_counts"] == {"gain_1k_db low": 1}
    assert s["instances"][0]["first_fail_step"] == 0.1 and s["instances"][1]["first_fail"] == ""
    assert s["per_knob"]["od_ts808.drive=1"] == {"n": 2, "0.05": 2, "0.1": 1, "0.2": 1}
    # 29 dB at the end stop, window 28-38 dB: margin 1/10 of the window; 27.5 dB after the move
    assert s["instances"][0]["first_fail_detail"] == "gain_1k_db low: 29 -> 27.5 (bound 28, margin 0.10 of window)"


def test_fail_detail_uses_log_scale_for_ratio_metrics_and_passes_dc_through():
    r = {"spec": {"targets": [{"name": "thd_pct", "lo": 10.0, "hi": 100.0}]}, "base_metrics": {"thd_pct": 12.0}}
    d = E.fail_detail(r, {"failing": ["thd_pct low", "DC"], "metrics": {"thd_pct": 9.0}})
    assert d == "thd_pct low: 12 -> 9 (bound 10, margin 0.08 of window); DC"     # log10(1.2) = 0.079 decades of 1


def test_end_leg_ohms_follows_build_render():
    # TS-808 tone: linear 20k divider; at 1 the B leg is shorted (rendered as R_MIN), at 0.995 it is 100 ohm
    assert E.end_leg_ohms("od_ts808", "tone", 1.0) == E.R_MIN
    assert E.end_leg_ohms("od_ts808", "tone", 0.995) == pytest.approx(100.0)
    assert E.end_leg_ohms("od_ts808", "tone", 0.0) == E.R_MIN
    # drive: 500k log rheostat, at 0 it is R_MIN; invert (Distortion+ gain) flips the end
    assert E.end_leg_ohms("od_ts808", "drive", 0.0) == E.R_MIN
    assert E.end_leg_ohms("dist_distplus", "gain", 1.0) == E.R_MIN


def test_fine_items_only_for_knobs_failing_at_the_first_step():
    def m(knob, ok):
        return {"position": 0, "knob": knob, "pass": ok}
    r = {"key": "G08|x", "target": "G08", "spec": {}, "chain": [], "found_by": ["agent:x"],
         "ends": [(0, "od_ts808", "tone", 1.0), (0, "od_ts808", "drive", 1.0)],
         "moves": [m("tone", False), m("tone", False), m("tone", False), m("drive", True), m("drive", False),
                   m("drive", False)]}
    items = E.fine_items([r])
    assert [i["end"] for i in items] == [(0, "od_ts808", "tone", 1.0)] and items[0]["key"] == "G08|x|0|tone|fine"


def test_finder_splits_llm_and_random():
    assert E.finder("agent (batch S):r1;random_catalog (full knobs):r2") == "LLM"
    assert E.finder("agent fixed-topology (batch S):r1") == "LLM"
    assert E.finder("oracle (full knobs):r1;random_catalog (full knobs):r2") == "random"
    inst = [{"found_by": "agent (batch S):a", "target": "G08"}, {"found_by": "oracle (full knobs):b", "target": "H5"}]
    assert set(E.split_by_finder(inst)) == {"LLM, generated", "random, hand"}


def test_original_bc_share_counts_generated_targets_only():
    inst = [{"target": "G08", "pass_0.05": False}, {"target": "G03", "pass_0.05": True},   # v1.yaml: G08 B, G03 A
            {"target": "H5", "pass_0.05": False}]                                          # hand: left out
    s = E.original_bc_share(inst)
    assert (s["all"]["k"], s["all"]["n"]) == (1, 2) and (s["fail_at_0.05"]["k"], s["fail_at_0.05"]["n"]) == (1, 1)


def test_group_and_sources_are_labelled():
    assert E.group_of("H5") == "hand" and E.group_of("G21") == "generated" and E.group_of("U3") == "generated"
    assert E.SOURCES["agent (targeted, H5 only)"][3] == {"H5"}
    for label in E.SOURCES:
        assert "batch S" in label or "full knobs" in label or "targeted" in label   # knob range / batch in every label
    assert all(a in E.SOURCES and b in E.SOURCES for a, b in E.COMPARE)


def test_passing_step_is_the_final_all_pass_step():
    good = SimpleNamespace(report=CheckReport(metrics={}, score=0.0, dc_ok=True,
                                              results=[MetricResult(name="thd_pct", value=1, status="pass")]))
    bad = SimpleNamespace(report=CheckReport(metrics={}, score=1.0, dc_ok=True,
                                             results=[MetricResult(name="thd_pct", value=1, status="low")]))
    assert E.passing_step(SimpleNamespace(stop_reason="all_pass", steps=[bad, good])) is good
    assert E.passing_step(SimpleNamespace(stop_reason="budget", steps=[bad])) is None


def test_chain_status_uses_generated_solutions_only():
    assert E.chain_status("G21", [{"block_id": "dist_distplus"}, {"block_id": "od_ts808"}]) == "solution chain"
    assert E.chain_status("G21", [{"block_id": "od_ts808"}, {"block_id": "dist_distplus"}]) == "other chain"  # order
    assert E.chain_status("H5", [{"block_id": "fuzz_ff_si"}]) == "hand-written (no hidden solution)"


def test_design_groups_fail_if_any_end_knob_fails_and_count_each_finder():
    def mv(knob, ok, f=()):
        return {"position": 0, "knob": knob, "pass": ok, "failing": list(f)}
    r = {"target": "G21", "chain": [{"block_id": "od_ts808"}],
         "found_by": ["agent (batch S):a", "random_catalog (full knobs):b"],
         "ends": [(0, "od_ts808", "drive", 1.0), (0, "od_ts808", "tone", 1.0)],
         # run_job order: per end knob, the INWARD steps in order
         "moves": [mv("drive", True), mv("drive", False, ["gain_1k_db low"]), mv("drive", False, ["gain_1k_db low"]),
                   mv("tone", False, ["thd_pct low"]), mv("tone", False, ["thd_pct low"]), mv("tone", False, ["thd_pct low"])]}
    g = E.design_groups([r])
    assert [(x["method"], x["chain"]) for x in g] == [("agent", "other chain"), ("random/oracle sample", "other chain")]
    assert g[0]["fail_0.05"]["k"] == 1 and g[0]["fail_0.1"]["k"] == 1 and g[0]["designs"] == 1
    assert g[0]["first_fail"] == {"gain_1k_db low": 1, "thd_pct low": 1}


def test_cluster_bootstrap_is_deterministic_and_brackets_the_point_estimate():
    a = {"G1": [True, True], "G2": [False], "G3": [True]}
    b = {"G1": [False], "G2": [False, True], "G3": []}
    s1, s2 = E.cluster_bootstrap(a, b, n=500), E.cluster_bootstrap(a, b, n=500)
    assert s1 == s2
    assert s1["a"]["rate"] == 0.75 and s1["b"]["rate"] == pytest.approx(1 / 3)
    assert s1["a"]["targets_with_pass"] == 3 and s1["b"]["targets_with_pass"] == 2
    assert s1["diff_ci"][0] <= s1["diff"] <= s1["diff_ci"][1]


def test_stats_counts_designs_and_excludes_start_step():
    def step(agent, params, ok=True):
        rep = CheckReport(metrics={}, score=0.0 if ok else 1.0, dc_ok=True,
                          results=[MetricResult(name="thd_pct", value=1, status="pass" if ok else "low")])
        cand = SimpleNamespace(chain=[BlockInstance(block_id="od_ts808", params=params)])
        return SimpleNamespace(agent=agent, report=rep, candidate=cand)
    run = SimpleNamespace(stop_reason="all_pass", benchmark=SimpleNamespace(target_id="G08"),
                          steps=[step("router", {}, ok=False), step("planner", {"drive": 0.7}, ok=False),
                                 step("planner", {"drive": 1.0})])
    s = E.stats([run])
    assert s["passing_designs"] == 1 and s["designs_with_end"]["k"] == 1
    assert (s["proposed_designs_with_end"]["k"], s["proposed_designs_with_end"]["n"]) == (1, 2)   # start step left out
    assert s["targets_with_pass"] == ["G08"]


def test_csv_tables_for_the_doc():
    f = E.frac(2, 4)
    row = E.method_chain_rows([{"method": "agent", "chain": "other chain", "designs": 4, "targets": 2,
                                **{f"fail_{d}": f for d in E.INWARD}, "first_fail": {"gain_1k_db low": 3}}])[0]
    assert row["fail_at_0.95_k"] == 2 and row["fail_at_0.8_pct"] == 50.0 and row["first_fail_counts"] == "gain_1k_db low 3"
    x = {"runs": 5, "targets_with_pass": ["G08"], "designs_with_end": f, "proposed_designs_with_end": E.frac(0, 0)}
    empty = {"runs": 0}
    b = {"by_source": {"agent (batch S)": {"what": "LLM", "subset_targets": {"generated": x, "hand": empty},
                                           "all_targets": {"generated": x, "hand": empty}}},
         "combined": {}, "bootstrap_generated_subset": {
             "agent (batch S) vs random_catalog (full knobs)": {"diff": 0.25, "diff_ci": [-0.1, 0.6], "resamples": 10,
                                                                "seed": 1, "skipped": 0}}}
    rows = E.design_level_rows(b)
    assert len(rows) == 2 and rows[0]["bootstrap_vs"] == "random_catalog (full knobs)" and "bootstrap_vs" not in rows[1]
    assert rows[0]["proposed_designs_with_end_pct"] is None and rows[0]["targets_with_pass_ids"] == "G08"
