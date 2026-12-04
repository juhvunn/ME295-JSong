"""F7: one-shot LLM baseline (pedal_agent/baselines/one_shot.py). FakeLLM only (no Claude); a few real simulations."""
import json

import pytest

from pedal_agent.baselines.one_shot import MODE, one_shot_prompts, run_one_shot
from pedal_agent.graph import RunStore, new_benchmark_run
from pedal_agent.llm import FakeLLM, _decision
from pedal_agent.prompts import PLANNER_SYSTEM, planner_prompts
from pedal_agent.schemas import BenchmarkRef, MetricTarget, TargetSpec
from scripts import run_benchmark as RB

WIDE = [MetricTarget(name="gain_1k_db", lo=-100, hi=100, unit="dB", label="Gain")]
NARROW = [MetricTarget(name="gain_1k_db", lo=90, hi=100, unit="dB", label="Gain")]


def one_shot_run(targets, decision):
    llm = FakeLLM({"planner": [decision]})
    ref = BenchmarkRef(set="v2", target_id="G01", category="C", start_chain=[])
    run = new_benchmark_run(TargetSpec(goal_text="generated target G01", targets=targets), ref, llm, mode=MODE, seed=1)
    return run, llm


def test_prompt_is_the_agents_first_proposal_prompt_without_simulation_results():
    run, _ = one_shot_run(WIDE, None)
    system, user = one_shot_prompts(run)
    ctx = json.loads(user)
    assert system == PLANNER_SYSTEM and ctx["mode"] == "agent" and ctx["simulations_remaining"] == 1
    assert not {"latest_result", "best_so_far", "last_attempts", "human_feedback"} & set(ctx)
    agent_ctx = json.loads(planner_prompts(run.model_copy(update={"mode": "agent"}))[1])
    assert {k: v for k, v in agent_ctx.items() if k != "simulations_remaining"} == \
           {k: v for k, v in ctx.items() if k != "simulations_remaining"}   # only the remaining budget differs


@pytest.mark.parametrize("targets,stop", [(WIDE, "all_pass"), (NARROW, "budget")])
def test_one_design_simulated_once(tmp_path, targets, stop):
    run, llm = one_shot_run(targets, _decision("initial_chain", [("od_ts808", {"drive": 0.5})], "one try"))
    out = run_one_shot(run, llm, RunStore(tmp_path))
    assert out.stop_reason == stop and out.sims_used == 1 and out.sim_budget == 1 and out.mode == MODE
    assert [s.action for s in out.steps] == ["human_approve_spec", "initial_chain", "stop"]
    assert out.steps[1].report is not None and out.best_step == 2 and len(llm.calls) == 1
    assert RunStore(tmp_path).load(out.run_id).stop_reason == stop               # saved


def test_validate_rejection_is_a_failure_without_simulation(tmp_path):
    run, llm = one_shot_run(WIDE, _decision("initial_chain", [("od_ts808", {"drive": 3.0})], "out of range"))
    out = run_one_shot(run, llm, RunStore(tmp_path))
    assert out.stop_reason == "budget" and out.sims_used == 0 and out.steps[1].validation_errors
    assert "not simulated" in out.steps[-1].why


def test_runner_plans_one_call_per_one_shot_run():
    cfg = {"llm": {"price_in_per_mtok": 5.0, "price_out_per_mtok": 25.0}, "run": {"sim_budget": 12, "max_planner_calls_per_sim": 2},
           "benchmark": {"est_input_tokens_per_call": 8400, "est_output_tokens_per_call": 930}}
    assert RB.calls_per_run(cfg, "one_shot_llm") == (1, 1) and RB.calls_per_run(cfg, "agent") == (11, 24)
    exp, worst = RB.cost_estimate(10, cfg, "one_shot_llm")
    assert exp == worst == pytest.approx(10 * (8400 * 5 + 930 * 25) / 1e6)
    assert "one_shot_llm" in RB.LLM_METHODS


def test_one_shot_through_the_runner_with_fake_llm(tmp_path):
    t = {"id": "G01", "category": "C", "label": "generated target G01",
         "targets": [x.model_dump() for x in WIDE]}
    llm = FakeLLM({"planner": [_decision("initial_chain", [("od_ts808", {})], "defaults")]})
    rec = RB.run_one("v2", t, "one_shot_llm", 3, RunStore(tmp_path), llm, None, ("abc", False))
    assert rec.mode == MODE and rec.seed == 3 and rec.benchmark.start_chain == [] and rec.code_commit == "abc"
