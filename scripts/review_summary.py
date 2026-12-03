"""Human-review summary (LR4 Task 3): what the human did at the two review points of each run.

Review #1, spec approval: per target metric, whether the human kept, edited, cleared (both bounds removed;
the dashboard and CLI can only change lo/hi, so this is how a metric is dropped), added or removed it, with
the window before (Tone Analyst draft, RunRecord spec.draft_targets) and after (approved spec.targets).
Review #2, after the agent stops: accept or feedback at each pause, feedback rounds until accept, and the
Checker score before and after each feedback round. Scores count only DC-valid steps (DC checks pass, no
error; router.valid_score), so a DC-failing step never counts as score 0. Reads RunRecords only; makes no LLM calls.

Runs written before spec.draft_targets existed (2026-12-01) only say whether the spec was edited (step
title "Target spec approved (edited)"); their per-metric changes are reported as "draft not recorded".

Outputs (default results/lr4/review/): runs.csv (one row per run), review1_targets.csv (one row per run x
metric), review2_rounds.csv (one row per review #2 pause), summary.md (counts with 95 % Wilson intervals).

Usage: python -m scripts.review_summary [run files or folders ...] [--out DIR]
  default input: runs/*.json without benchmark runs and illustrative examples (example-*.json)
"""
import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

from pedal_agent.config import REPO_ROOT
from pedal_agent.router import valid_score
from pedal_agent.schemas import MetricTarget, RunRecord
from scripts.summarize_benchmark import wilson

LOG_METRICS = {"thd_pct", "ac_peak_hz", "out_pk_v"}      # windows compared in decades; the rest linear (dB, ratio)


def load(paths: list[Path]) -> list[tuple[Path, RunRecord]]:
    files = []
    for p in paths:
        files += sorted(p.glob("*.json")) if p.is_dir() else [p]
    out = []
    for f in files:
        if f.name.startswith("example-") or f.name.endswith(".lock"):
            continue
        try:
            r = RunRecord.model_validate_json(f.read_text(encoding="utf-8"))
        except ValueError:
            continue                                     # not a RunRecord (e.g. a manifest)
        if r.benchmark is None and r.spec is not None:
            out.append((f, r))
    return out


def width(t: MetricTarget | None) -> float | None:
    """Window width in the metric's scale (decades for LOG_METRICS, else its unit); None if one-sided."""
    if t is None or t.lo is None or t.hi is None:
        return None
    if t.name in LOG_METRICS:
        return math.log10(t.hi / t.lo) if t.lo > 0 and t.hi > 0 else None
    return t.hi - t.lo


def shift(a: float | None, b: float | None, name: str) -> float | None:
    """Bound change from draft a to approved b: decades for LOG_METRICS, else difference; None if either missing."""
    if a is None or b is None:
        return None
    if name in LOG_METRICS:
        return math.log10(b / a) if a > 0 and b > 0 else None
    return b - a


def review1(run: RunRecord) -> tuple[dict, list[dict]]:
    approve = next((s for s in run.steps if s.action == "human_approve_spec"), None)
    rejected = any(s.action == "stop" and s.agent == "human" for s in run.steps)
    edited_title = approve is not None and "(edited)" in approve.title
    base = {"run_id": run.run_id, "goal": run.spec.goal_text}
    if run.spec.draft_targets is None:
        return {**base, "review1": "approved" if approve else ("rejected" if rejected else "pending"),
                "draft_recorded": False, "edited": edited_title if approve else None,
                "n_draft": None, "n_approved": len(run.spec.targets) if approve else None,
                "n_edited": None, "n_cleared": None, "n_added": None, "n_removed": None}, []
    draft = {t.name: t for t in run.spec.draft_targets}
    final = {t.name: t for t in run.spec.targets} if approve else {}
    rows = []
    for name in list(draft) + [n for n in final if n not in draft]:
        d, f = draft.get(name), final.get(name)
        if not approve:
            change = "not approved"
        elif f is None:
            change = "removed"
        elif d is None:
            change = "added"
        elif (d.lo, d.hi, d.weight) == (f.lo, f.hi, f.weight):
            change = "kept"
        elif f.lo is None and f.hi is None:
            change = "cleared"          # both bounds removed: the UIs' only way to drop a metric
        else:
            change = "edited"
        wd, wf = width(d), width(f)
        rows.append({"run_id": run.run_id, "metric": name, "change": change,
                     "draft_lo": d.lo if d else None, "draft_hi": d.hi if d else None,
                     "approved_lo": f.lo if f else None, "approved_hi": f.hi if f else None,
                     "draft_weight": d.weight if d else None, "approved_weight": f.weight if f else None,
                     "scale": "decades" if name in LOG_METRICS else "linear",
                     "lo_shift": shift(d.lo if d else None, f.lo if f else None, name),
                     "hi_shift": shift(d.hi if d else None, f.hi if f else None, name),
                     "draft_width": wd, "approved_width": wf,
                     "width_change": None if wd is None or wf is None else wf - wd,
                     "bound_added": bool(d and f and ((d.lo is None and f.lo is not None) or (d.hi is None and f.hi is not None))),
                     "bound_removed": bool(d and f and ((d.lo is not None and f.lo is None) or (d.hi is not None and f.hi is None)))})
    count = lambda c: sum(r["change"] == c for r in rows)  # noqa: E731
    n_changed = count("edited") + count("cleared") + count("added") + count("removed")
    return {**base, "review1": "approved" if approve else ("rejected" if rejected else "pending"),
            "draft_recorded": True, "edited": (n_changed > 0) if approve else None,
            "n_draft": len(draft), "n_approved": len(final) if approve else None,
            "n_edited": count("edited"), "n_cleared": count("cleared"), "n_added": count("added"),
            "n_removed": count("removed")}, rows


def checked_steps(steps) -> list:
    return [s for s in steps if s.report is not None]


def scores(steps) -> list[float]:
    """Scores of the valid designs among the steps (router.valid_score: DC checks pass, no error); a DC-failing
    step never counts as score 0."""
    return [v for s in steps if (v := valid_score(s)) is not None]


def review2(run: RunRecord) -> tuple[dict, list[dict]]:
    """Each router stop is a review #2 pause; the next human step (feedback or accept) is the decision."""
    steps = run.steps
    pauses = [i for i, s in enumerate(steps) if s.agent == "router" and s.action == "stop"]
    rows = []
    for k, i in enumerate(pauses):
        before = scores(steps[:i])
        nxt = next((s for s in steps[i + 1:] if s.agent == "human"), None)
        decision = "open" if nxt is None else ("accept" if nxt.action == "human_accept" else "feedback")
        row = {"run_id": run.run_id, "pause": k + 1, "stop": steps[i].title.removeprefix("Stopped: "),
               "best_score_at_pause": min(before) if before else None, "sims_at_pause": len(checked_steps(steps[:i])),
               "decision": decision, "feedback_text": nxt.why if decision == "feedback" else ""}
        if decision == "feedback":
            end = pauses[k + 1] if k + 1 < len(pauses) else len(steps)
            j = steps.index(nxt)
            in_round = scores(steps[j + 1:end])
            row.update({"round_sims": len(checked_steps(steps[j + 1:end])), "round_best_score": min(in_round) if in_round else None,
                        "best_score_after_round": min(before + in_round) if before + in_round else None})
        rows.append(row)
    decisions = [r["decision"] for r in rows]
    accepted = "accept" in decisions
    return {"pauses": len(rows), "feedback_rounds": decisions.count("feedback"),
            "outcome": "accepted" if accepted else ("open" if "open" in decisions else
                                                    ("stopped" if run.status == "stopped" else "no review #2")),
            "rounds_until_accept": decisions.index("accept") if accepted else None,
            "accepted_first_time": decisions[:1] == ["accept"],
            "final_best_score": min(scores(steps), default=None)}, rows


def frac(k: int, n: int) -> str:
    if not n:
        return "–"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.0f} % [{100 * lo:.0f}-{100 * hi:.0f}]"


def summary_md(runs: list[dict], targets: list[dict], rounds: list[dict], sources: list[str]) -> str:
    approved = [r for r in runs if r["review1"] == "approved"]
    recorded = [r for r in approved if r["draft_recorded"]]
    changes = [t for t in targets if t["change"] != "not approved"]
    reached = [r for r in runs if r["pauses"]]
    decided = [r for r in reached if r["outcome"] == "accepted" or r["feedback_rounds"]]
    acc = [r for r in reached if r["outcome"] == "accepted"]
    fb = [r for r in rounds if r["decision"] == "feedback"]
    improved = [r for r in fb if r["round_best_score"] is not None and r["best_score_at_pause"] is not None
                and r["round_best_score"] < r["best_score_at_pause"]]
    L = ["# Human review summary", "",
         f"Runs: {len(runs)} (benchmark runs and illustrative examples excluded). Inputs: {', '.join(sources)}.",
         "Generated by `python -m scripts.review_summary`; per-run rows in runs.csv, review1_targets.csv,",
         "review2_rounds.csv. Intervals: 95 % Wilson.", "",
         "## Review #1: target spec approval", "",
         f"- Approved: {len(approved)}; rejected: {sum(r['review1'] == 'rejected' for r in runs)}; "
         f"pending: {sum(r['review1'] == 'pending' for r in runs)}.",
         f"- Approved specs the human changed: {frac(sum(bool(r['edited']) for r in approved), len(approved))} "
         f"(Tone Analyst draft recorded for {len(recorded)} of them; the others only record whether the spec was edited).",
         f"- Target metrics (draft recorded): kept {sum(t['change'] == 'kept' for t in changes)}, "
         f"edited {sum(t['change'] == 'edited' for t in changes)}, "
         f"cleared (both bounds removed) {sum(t['change'] == 'cleared' for t in changes)}, added {sum(t['change'] == 'added' for t in changes)}, "
         f"removed {sum(t['change'] == 'removed' for t in changes)}.", ""]
    edits = [t for t in changes if t["change"] == "edited"]
    if edits:
        L += ["| Run | Metric | Draft window | Approved window | lo shift | hi shift | Width change | Scale |",
              "|---|---|---|---|---|---|---|---|"]
        g = lambda x: "–" if x is None else f"{x:.4g}"  # noqa: E731
        for t in edits:
            L.append(f"| {t['run_id']} | {t['metric']} | {g(t['draft_lo'])}–{g(t['draft_hi'])} | "
                     f"{g(t['approved_lo'])}–{g(t['approved_hi'])} | {g(t['lo_shift'])} | {g(t['hi_shift'])} | "
                     f"{g(t['width_change'])} | {t['scale']} |")
        L.append("")
    L += ["## Review #2: after the agent stops", "",
          f"- Runs that reached review #2: {len(reached)}; with a decision: {len(decided)}; "
          f"still open: {sum(r['outcome'] == 'open' and not r['feedback_rounds'] for r in reached)}.",
          f"- Accepted: {frac(len(acc), len(decided))} of runs with a decision; accepted at the first pause "
          f"(no feedback): {sum(r['accepted_first_time'] for r in acc)}.",
          f"- Feedback rounds until accept: "
          f"{', '.join(str(r['rounds_until_accept']) for r in acc) or '–'}"
          + (f" (median {statistics.median(r['rounds_until_accept'] for r in acc):g})" if acc else "") + ".",
          f"- Feedback rounds: {len(fb)}; round found a lower (better) score than the best before it: "
          f"{frac(len(improved), len(fb))}.",
          "- Scores: lowest score among DC-valid steps (DC checks pass, no error); a DC-failing step never counts.", ""]
    if fb:
        L += ["| Run | Pause | Stop before | Best score at pause | Sims in round | Best score in round | Best after |",
              "|---|---|---|---|---|---|---|"]
        g = lambda x: "–" if x is None else f"{x:.3g}"  # noqa: E731
        for r in fb:
            L.append(f"| {r['run_id']} | {r['pause']} | {r['stop']} | {g(r['best_score_at_pause'])} | "
                     f"{r['round_sims']} | {g(r['round_best_score'])} | {g(r['best_score_after_round'])} |")
        L.append("")
    return "\n".join(L)


def write_csv(path: Path, rows: list[dict]):
    keys = list(dict.fromkeys(k for r in rows for k in r)) or ["run_id"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*", type=Path, default=[REPO_ROOT / "runs"])
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "results" / "lr4" / "review")
    args = ap.parse_args(argv)
    loaded = load(args.paths)
    runs, targets, rounds = [], [], []
    for _, r in loaded:
        s1, t = review1(r)
        s2, rr = review2(r)
        runs.append({**s1, **s2, "status": r.status, "model_id": r.model_id})
        targets += t
        rounds += rr
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "runs.csv", runs)
    write_csv(args.out / "review1_targets.csv", targets)
    write_csv(args.out / "review2_rounds.csv", rounds)
    md = summary_md(runs, targets, rounds, [str(p) for p in args.paths])
    (args.out / "summary.md").write_text(md + "\n", encoding="utf-8")
    sys.stdout.write(md + "\n")
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
