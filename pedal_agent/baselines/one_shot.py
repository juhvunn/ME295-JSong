"""One-shot LLM baseline (final report F7): the Planner proposes ONE design from the targets alone, simulated once.

A new method next to the frozen agent; it does not change the agent, its graph or its prompts. It reuses:
  - the Planner's system prompt and user-prompt builder (prompts.planner_prompts), called on a copy of the run
    with mode "agent" and no steps, so the prompt is the agent's first-proposal prompt without the start-design
    result: no latest_result / best_so_far / last_attempts, and simulations_remaining = 1;
  - the same LLM client, Pydantic validation and bounded retries (llm.generate);
  - Validate (validate.validate, mode "agent") and the Checker (checker.check).
No common start design is simulated (BenchmarkRef.start_chain is empty). Outcome: all_pass if the one design
passes every window and the DC checks (router.all_pass), else "budget" (its one proposal is used up; also when
Validate rejects the proposal, then without a simulation). LLM output errors end the run as "error" and
infrastructure errors as "infra_error", as in the agent.
"""
from pedal_agent.checker import check
from pedal_agent.llm import LLMInfraError, LLMOutputError
from pedal_agent.prompts import planner_prompts
from pedal_agent.router import all_pass, best_step
from pedal_agent.schemas import PlannerDecision, RunRecord, Step
from pedal_agent.validate import validate

MODE = "one_shot_llm"


def one_shot_prompts(run: RunRecord) -> tuple[str, str]:
    """The Planner's prompt as for a first proposal with nothing simulated and one simulation available."""
    shadow = run.model_copy(update={"mode": "agent", "steps": [], "sims_used": 0, "sim_budget": 1})
    return planner_prompts(shadow)


def _add(run: RunRecord, **kw) -> Step:
    step = Step(n=len(run.steps) + 1, **kw)
    run.steps.append(step)
    return step


def run_one_shot(run: RunRecord, llm, store) -> RunRecord:
    """Complete a one-shot run (mode one_shot_llm, pre-approved benchmark spec); saves and returns it."""
    run.sim_budget = 1
    _add(run, agent="human", action="human_approve_spec", title="Target spec approved (benchmark spec, pre-approved)",
         why=f"benchmark {run.benchmark.set} {run.benchmark.target_id}, category {run.benchmark.category}"
         if run.benchmark else "")
    store.save(run)
    system, user = one_shot_prompts(run)
    try:
        decision, usage = llm.generate("planner", system, user, PlannerDecision)
    except LLMOutputError as e:
        _add(run, agent="router", action="stop", title="Error in planner", why=str(e), llm=e.usage)
        run.status, run.stop_reason = "stopped", "error"
        store.save(run)
        return run
    except LLMInfraError as e:
        _add(run, agent="router", action="stop", title="Infrastructure error", why=f"{type(e).__name__}: {e}")
        run.status, run.stop_reason = "stopped", "infra_error"
        store.save(run)
        raise
    step = _add(run, agent="planner", action="initial_chain", title="One-shot proposal", why=decision.rationale,
                candidate=decision.to_candidate(), llm=usage)
    res = validate(step.candidate, "initial_chain", None, "agent")
    step.warnings = res.warnings
    if not res.ok:
        step.validation_errors = res.errors
        step.title = f"Rejected proposal ({len(res.errors)} error{'s' * (len(res.errors) > 1)})"
        reason = "budget"
    else:
        step.candidate = res.candidate
        step.report = check(res.candidate, run.spec)
        run.sims_used = 1
        run.best_step = best_step(run).n
        reason = "all_pass" if all_pass(step) else "budget"
    why = f"{run.sims_used}/1 simulations used" + (f"; score {step.report.score:.3g}" if step.report else
                                                   "; proposal rejected by Validate, not simulated")
    _add(run, agent="router", action="stop", title=f"Stopped: {reason}", why=why)
    run.status, run.stop_reason = "awaiting_feedback", reason
    store.save(run)
    return run
