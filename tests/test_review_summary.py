"""Human-review summary (scripts/review_summary.py) on runs driven through the real graph with the FakeLLM."""
import csv

import pytest

from pedal_agent.graph import Agent, RunStore, new_run
from pedal_agent.llm import FakeLLM, _decision, default_fake_script
from scripts import review_summary as R

GOAL = "warm mid-forward overdrive with light breakup"


def fake(extra=()):
    s = default_fake_script()
    s["planner"] = s["planner"] + list(extra)
    return FakeLLM(s)


def drive(store, answers, extra=()):
    """Start a run and resume it with the given answers; answer 'edit' changes the first target's lo and
    drops the last target."""
    llm = fake(extra)
    agent = Agent(llm, store)
    run = new_run(GOAL, llm)
    pending = agent.start(run)
    for a in answers:
        if a == "edit":
            t = pending["spec"]["targets"]
            t[0]["lo"] = (t[0]["lo"] or 0) + 2.0
            a = {"action": "approve", "targets": t[:-1]}
        pending = agent.resume(run.run_id, a)
    agent.close()
    return store.load(run.run_id)


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    d = tmp_path_factory.mktemp("runs")
    store = RunStore(d)
    more = _decision("adjust_params", [("od_ts808", {"drive": 0.75})], "Feedback asked for a bit more gain.")
    edited = drive(store, ["edit", {"action": "feedback", "text": "a little more gain"}, {"action": "accept"}], [more])
    plain = drive(store, [{"action": "approve"}, {"action": "accept"}])
    open_ = drive(store, [{"action": "approve"}])
    rejected = drive(store, [{"action": "reject", "why": "not this"}])
    return d, {"edited": edited, "plain": plain, "open": open_, "rejected": rejected}


def test_review1_records_edits_against_the_draft(runs):
    _, r = runs
    s, rows = R.review1(r["edited"])
    first, last = r["edited"].spec.draft_targets[0], r["edited"].spec.draft_targets[-1]
    assert s["draft_recorded"] and s["edited"] and (s["n_edited"], s["n_removed"], s["n_added"]) == (1, 1, 0)
    by = {x["metric"]: x for x in rows}
    assert by[first.name]["change"] == "edited" and by[last.name]["change"] == "removed"
    shift = by[first.name]["lo_shift"]
    assert shift == pytest.approx(2.0 if first.name not in R.LOG_METRICS else
                                  __import__("math").log10((first.lo + 2) / first.lo))
    s2, rows2 = R.review1(r["plain"])
    assert s2["edited"] is False and {x["change"] for x in rows2} == {"kept"}
    s3, rows3 = R.review1(r["rejected"])
    assert s3["review1"] == "rejected" and {x["change"] for x in rows3} == {"not approved"}


def test_review2_counts_rounds_and_scores(runs):
    _, r = runs
    s, rows = R.review2(r["edited"])
    assert (s["outcome"], s["pauses"], s["feedback_rounds"], s["rounds_until_accept"]) == ("accepted", 2, 1, 1)
    fb = rows[0]
    assert fb["decision"] == "feedback" and fb["feedback_text"] == "a little more gain" and fb["round_sims"] == 1
    assert fb["best_score_after_round"] == min(fb["best_score_at_pause"], fb["round_best_score"])
    assert rows[1]["decision"] == "accept"
    s2, _ = R.review2(r["plain"])
    assert s2["accepted_first_time"] and s2["rounds_until_accept"] == 0
    s3, rows3 = R.review2(r["open"])
    assert s3["outcome"] == "open" and rows3[0]["decision"] == "open"
    assert R.review2(r["rejected"])[0]["outcome"] == "stopped"


def test_clearing_both_bounds_is_reported_as_cleared(runs):
    _, r = runs
    run = r["plain"].model_copy(deep=True)
    run.spec.targets[0] = run.spec.targets[0].model_copy(update={"lo": None, "hi": None})
    s, rows = R.review1(run)
    assert rows[0]["change"] == "cleared" and s["n_cleared"] == 1 and s["edited"] is True


def test_old_runs_without_draft_are_reported_as_not_recorded(runs):
    _, r = runs
    old = r["edited"].model_copy(deep=True)
    old.spec.draft_targets = None
    s, rows = R.review1(old)
    assert s["draft_recorded"] is False and s["edited"] is True and rows == []    # from the step title only


def test_main_writes_tables_and_summary(runs, tmp_path):
    d, _ = runs
    assert R.main([str(d), "--out", str(tmp_path), "--include-fake"]) == 0
    runs_csv = list(csv.DictReader((tmp_path / "runs.csv").open(encoding="utf-8")))
    assert len(runs_csv) == 4
    md = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "Approved specs the human changed: 1/3" in md
    assert "Accepted: 2/2" in md and "Feedback rounds until accept: " in md
    rounds = list(csv.DictReader((tmp_path / "review2_rounds.csv").open(encoding="utf-8")))
    assert sum(x["decision"] == "feedback" for x in rounds) == 1


def test_width_and_shift_scales():
    from pedal_agent.schemas import MetricTarget
    assert R.width(MetricTarget(name="thd_pct", lo=1.0, hi=10.0, label="")) == pytest.approx(1.0)       # decades
    assert R.width(MetricTarget(name="gain_1k_db", lo=10.0, hi=20.0, label="")) == 10.0
    assert R.width(MetricTarget(name="gain_1k_db", lo=10.0, label="")) is None                          # one-sided
    assert R.shift(10.0, 100.0, "ac_peak_hz") == pytest.approx(1.0) and R.shift(1.0, 3.0, "even_odd") == 2.0
    assert R.shift(None, 3.0, "even_odd") is None
