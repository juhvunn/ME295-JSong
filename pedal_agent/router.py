"""Router: deterministic stop/continue decision from the RunRecord.

Called after every Planner attempt (checked, invalid, or duplicate). Rules, in order:
  all_pass   the latest check passes every target (DC checks OK, no errors)
  budget     sims_used >= run.sim_budget, or the Planner-call safety net is reached
  stall      the best score has not improved in the last `stall_checks` checks
  duplicate  the last two Planner proposals were both duplicates of earlier candidates
all_pass, stall and duplicate only look at steps after the latest human feedback.
Benchmark runs (run.benchmark set) use only all_pass and budget (with the Planner-call cap);
their common start step counts as a check like any Planner proposal.
"""
from dataclasses import dataclass

from pedal_agent.config import load_config
from pedal_agent.schemas import Candidate, RunRecord, Step
from pedal_agent.validate import fingerprint


@dataclass
class RouterConfig:
    sim_budget: int = 12                # initial RunRecord.sim_budget
    stall_checks: int = 3
    planner_calls_per_sim: int = 2      # safety net: planner calls <= this * run.sim_budget
    feedback_extra_sims: int = 4        # added to run.sim_budget by each human feedback

    @classmethod
    def from_config(cls, cfg: dict | None = None) -> "RouterConfig":
        run = (cfg or load_config())["run"]
        return cls(run["sim_budget"], run["stall_checks"], run["max_planner_calls_per_sim"],
                   run["feedback_extra_sims"])


def planner_steps(run: RunRecord) -> list[Step]:
    return [s for s in run.steps if s.agent == "planner"]


def since_feedback(run: RunRecord) -> list[Step]:
    """Steps after the latest human feedback (all steps if there is none)."""
    last = max((i for i, s in enumerate(run.steps) if s.action == "human_feedback"), default=-1)
    return run.steps[last + 1:]


def checked_steps(run: RunRecord) -> list[Step]:
    return [s for s in run.steps if s.report is not None]


def best_step(run: RunRecord) -> Step | None:
    return min(checked_steps(run), key=lambda s: s.report.score, default=None)


def find_duplicate(run: RunRecord, candidate: Candidate) -> int | None:
    """Step.n of an earlier checked step with the same chain (defaults filled in)."""
    fp = fingerprint(candidate)
    return next((s.n for s in checked_steps(run) if fingerprint(s.candidate) == fp), None)


def all_pass(step: Step) -> bool:
    r = step.report
    return r.dc_ok and not r.errors and bool(r.results) and all(m.status == "pass" for m in r.results)


def design_step(run: RunRecord) -> Step | None:
    """The design of record after the agent stops: what the dashboard shows by default and what accept,
    export and the demo sound use. The last checked step that passes every target window AND the DC checks
    (all_pass); if there is none, best_step. Not used by the Planner, its prompts or the stop rules, which
    keep best_step (frozen agent behaviour). best_step alone can pick a DC-failing step: score covers the
    windows only and ties at 0 go to the earlier step."""
    passing = [s for s in checked_steps(run) if all_pass(s)]
    return passing[-1] if passing else best_step(run)


def valid_score(step: Step) -> float | None:
    """The step's score for reporting, or None if the design is not valid (a DC check failed or the check
    reported an error), so a DC-failing step can never count as score 0 in a summary."""
    r = step.report
    return r.score if r is not None and r.dc_ok and not r.errors else None


def best_valid_score(steps: list[Step]) -> float | None:
    """Lowest valid_score over the steps; None if no step is a valid design."""
    return min((v for s in steps if (v := valid_score(s)) is not None), default=None)


def route(run: RunRecord, cfg: RouterConfig) -> str | None:
    """Return a stop_reason, or None to continue with the Planner."""
    recent = since_feedback(run)
    planned = [s for s in recent if s.agent == "planner"]
    proposals = [s for s in recent if s.candidate is not None]   # planner steps and the benchmark start step
    if proposals and proposals[-1].report is not None and all_pass(proposals[-1]):
        return "all_pass"
    if run.sims_used >= run.sim_budget or len(planner_steps(run)) >= cfg.planner_calls_per_sim * run.sim_budget:
        return "budget"
    if run.benchmark is not None:      # benchmark stop rules: no stall, no duplicate stop
        return None
    scores = [s.report.score for s in recent if s.report is not None]
    n = cfg.stall_checks
    if len(scores) > n and min(scores[-n:]) >= min(scores[:-n]):
        return "stall"
    if len(planned) >= 2 and all(s.duplicate_of is not None for s in planned[-2:]):
        return "duplicate"
    return None
