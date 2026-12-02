"""Knob end-stop analysis for Lab Report 4, Task 1 (no LLM calls; simulations only in 1c).

Question: do passing designs sit at knob end stops because of the benchmark generator (its knob
distribution), the reference circuits (the pass region is cut off by the pot's range), or the LLM's
preference? Reads run files and benchmarks/v1*.yaml; never changes them.

1a  hidden solutions of the generated targets (benchmarks/v1_solutions.yaml): fraction of knob values
    within 0.05 of 0 or 1, vs the generator's sampling distribution (Beta(0.5, 0.5), values rounded to
    3 decimals, as in pedal_agent/baselines/sampling.generator_params).
1b  passing designs (the all_pass step of each successful run): fraction of knob values exactly 0 or 1,
    per method, generated vs hand-written targets; next to it the same fraction over every design the
    method proposed and simulated (the benchmark's fixed start step excluded), so selection by passing
    is visible.
    Batch S (runs/bench/v1/agent, baseline_fixed_topology; commit b0044e1) and the FULL knob range random
    runs (runs/bench/v1_full_knobs/*). The restricted-range random runs (0.05-0.95) cannot reach an end
    stop and are left out.
1c  sensitivity: every distinct passing design with a knob at 0 or 1 is re-simulated unchanged (must still
    pass), then with that one knob moved inward to 0.95 / 0.9 / 0.8 (from 1) or 0.05 / 0.1 / 0.2 (from 0),
    the others fixed. Records pass (all windows met, DC OK), score, and the metrics that fail.

Outputs (results/lr4/, gitignored): endstops_solutions.csv, endstops_passing.csv, endstops_sensitivity.csv,
endstops.json (all numbers in the summary).

Usage: python -m scripts.lr4_endstops [--workers 2] [--skip-sims]
"""
import argparse
import csv
import functools
import json
import math
import random
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import yaml
from scipy.stats import beta

from pedal_agent.build import R_MIN, load_block, parse_value, taper
from pedal_agent.config import REPO_ROOT
from pedal_agent.router import all_pass
from pedal_agent.schemas import BlockInstance, Candidate, RunRecord, TargetSpec
from pedal_agent.validate import fingerprint
from scripts.summarize_benchmark import load_runs, wilson

OUT = REPO_ROOT / "results" / "lr4"
BENCH = REPO_ROOT / "benchmarks"
NEAR = 0.05                                   # 1a: "within 0.05 of 0 or 1"
INWARD = (0.05, 0.1, 0.2)                     # 1c: distance moved in from the end stop
FINE = (0.001, 0.005, 0.01)                   # 1c follow-up: for knobs that already fail at 0.05
SOURCES = {                    # 1b: label -> (method, run folder, what it is, targets used (None = all))
    "agent (batch S)": ("agent", "runs/bench/v1/agent", "LLM, batch S, commit b0044e1", None),
    "agent fixed-topology (batch S)": ("baseline_fixed_topology", "runs/bench/v1/baseline_fixed_topology",
                                       "LLM, batch S, commit b0044e1", None),
    "agent (targeted, H5 only)": ("agent", "runs/bench/v1_targeted/agent",
                                  "LLM, targeted run, commit 9d18848 (agent code as b0044e1)", {"H5"}),
    "random_catalog (full knobs)": ("random_catalog", "runs/bench/v1_full_knobs/random_catalog",
                                    "full knob range [0, 1] with end stops", None),
    "random_fixed_topology (full knobs)": ("random_fixed_topology", "runs/bench/v1_full_knobs/random_fixed_topology",
                                           "full knob range [0, 1] with end stops", None),
    "oracle (full knobs)": ("random_fixed_topology_oracle", "runs/bench/v1_full_knobs/random_fixed_topology_oracle",
                            "full knob range [0, 1] with end stops", None),
}
COMBINED = {                   # 1b: pooled rows (hand-written targets: H4 from batch S + H5 from the targeted run)
    "agent, all LLM runs (batch S + targeted H5)": ("agent (batch S)", "agent (targeted, H5 only)"),
}
COMPARE = (                    # 1b like-with-like on the batch S subset targets
    ("agent (batch S)", "random_catalog (full knobs)"),
    ("agent fixed-topology (batch S)", "random_fixed_topology (full knobs)"),
)
SIMS_CACHE = "endstops_sims.json"


def pots(block_id: str) -> list[str]:
    return [k for k, _ in pot_defaults(block_id)]


@functools.cache
def pot_defaults(block_id: str) -> tuple[tuple[str, float], ...]:
    params = load_block(block_id)[1]["params"]
    return tuple((k, float(parse_value(params[k]["default"]))) for k in sorted(params) if params[k]["type"] == "pot")


def knob_values(chain: list[BlockInstance]) -> list[tuple[int, str, str, float]]:
    """(position, block_id, knob, value) for every pot of every block, defaults filled in
    (same values as validate.full_params; block files read once)."""
    return [(i, blk.block_id, k, round(float(parse_value(blk.params.get(k, d))), 9))
            for i, blk in enumerate(chain) for k, d in pot_defaults(blk.block_id)]


def proposed(step) -> bool:
    """A simulated design chosen by the method (excludes the benchmark's fixed start step, agent 'router')."""
    return step.report is not None and step.candidate is not None and step.agent == "planner"


def near_end(v: float, d: float = NEAR) -> bool:
    return v <= d + 1e-12 or v >= 1 - d - 1e-12


def at_end(v: float) -> bool:
    return v == 0.0 or v == 1.0


def generator_near_end_p(d: float = NEAR, decimals: int = 3) -> float:
    """P(a generator knob value, Beta(0.5, 0.5) rounded to `decimals`, is within d of 0 or 1)."""
    half = 0.5 * 10 ** -decimals
    return float(beta.cdf(d + half, 0.5, 0.5) + beta.sf(1 - d - half, 0.5, 0.5))


def inward_values(v: float) -> list[float]:
    """Knob values for 1c: moved in from the end stop by INWARD."""
    assert at_end(v), v
    return [round(1 - s, 3) if v == 1.0 else round(s, 3) for s in INWARD]


def passing_step(run: RunRecord):
    """The all_pass step that ended a successful run (the last checked step)."""
    if run.stop_reason != "all_pass":
        return None
    step = [s for s in run.steps if s.report is not None][-1]
    assert all_pass(step), run.run_id
    return step


def failing(report) -> list[str]:
    """Why a report does not pass: metric names with low/high, plus 'DC' / 'error'."""
    out = [f"{m.name} {m.status}" for m in report.results if m.status != "pass"]
    if not report.dc_ok:
        out.append("DC")
    if report.errors and report.dc_ok:
        out.append("error")
    return out


def frac(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": k / n if n else None, "lo": lo, "hi": hi}


def fmt(f: dict) -> str:
    if not f["n"]:
        return "–"
    return f"{f['k']}/{f['n']} = {100 * f['p']:.0f} % [{100 * f['lo']:.0f}–{100 * f['hi']:.0f}]"


# ---------- 1a ----------
def task_1a() -> dict:
    sols = yaml.safe_load((BENCH / "v1_solutions.yaml").read_text(encoding="utf-8"))
    rows = []
    sols = {t: s for t, s in sols.items() if group_of(t) == "generated"}   # H entries: a passing pool design, not
    for tid, s in sols.items():                                           # the target's origin (make_benchmarks step 5)
        chain = [BlockInstance(block_id=b["block_id"], params=b["params"]) for b in s["chain"]]
        for pos, bid, k, v in knob_values(chain):
            rows.append({"target": tid, "position": pos, "block": bid, "knob": k, "value": v,
                         "near_end": near_end(v), "exact_end": at_end(v)})
    per_knob = defaultdict(lambda: [0, 0])
    for r in rows:
        per_knob[f"{r['block']}.{r['knob']}"][0] += r["near_end"]
        per_knob[f"{r['block']}.{r['knob']}"][1] += 1
    return {"rows": rows, "targets": sorted(sols),
            "near_end": frac(sum(r["near_end"] for r in rows), len(rows)),
            "exact_end": frac(sum(r["exact_end"] for r in rows), len(rows)),
            "generator_p": generator_near_end_p(),
            "per_knob": {k: frac(*v) for k, v in sorted(per_knob.items())}}


# ---------- 1b ----------
GROUPS = ("generated", "hand")


def group_of(target_id: str) -> str:
    return "hand" if target_id.startswith("H") else "generated"


def source_runs(label: str) -> list[RunRecord]:
    method, folder, _, targets = SOURCES[label]
    runs = [r for r in load_runs(REPO_ROOT / folder) if targets is None or r.benchmark.target_id in targets]
    assert runs and {r.mode for r in runs} == {method}, (label, {r.mode for r in runs})
    return runs


def stats(runs: list[RunRecord]) -> dict:
    """End-stop rates for a set of runs: among the knob values of the passing designs (one per successful
    run) and among all knob values the method proposed and simulated."""
    p_vals, a_vals, p_any, n_pass, a_any, n_prop = [], [], 0, 0, 0, 0
    for r in runs:
        for s in r.steps:
            if proposed(s):
                vs = [v for *_, v in knob_values(s.candidate.chain)]
                a_vals += vs
                n_prop += 1
                a_any += any(map(at_end, vs))
        step = passing_step(r)
        if step is not None:
            kv = [v for *_, v in knob_values(step.candidate.chain)]
            n_pass += 1
            p_any += any(map(at_end, kv))
            p_vals += kv
    return {"runs": len(runs), "targets_run": sorted({r.benchmark.target_id for r in runs}),
            "targets_with_pass": sorted({r.benchmark.target_id for r in runs if r.stop_reason == "all_pass"}),
            "passing_designs": n_pass, "passing_at_end": frac(sum(map(at_end, p_vals)), len(p_vals)),
            "passing_at_0": sum(v == 0.0 for v in p_vals), "passing_at_1": sum(v == 1.0 for v in p_vals),
            "designs_with_end": frac(p_any, n_pass), "proposed_designs_with_end": frac(a_any, n_prop),
            "all_simulated_at_end": frac(sum(map(at_end, a_vals)), len(a_vals))}


def by_group(runs: list[RunRecord]) -> dict:
    return {g: stats([r for r in runs if group_of(r.benchmark.target_id) == g]) for g in GROUPS}


def task_1b() -> dict:
    subset = set(yaml.safe_load((BENCH / "v1_subset.yaml").read_text(encoding="utf-8"))["targets"])
    runs = {label: source_runs(label) for label in SOURCES}
    rows = []
    for label, rs in runs.items():
        for r in rs:
            step = passing_step(r)
            if step is None:
                continue
            for pos, bid, k, v in knob_values(step.candidate.chain):
                rows.append({"source": label, "group": group_of(r.benchmark.target_id), "subset": r.benchmark.target_id in subset,
                             "target": r.benchmark.target_id, "run_id": r.run_id, "position": pos, "block": bid,
                             "knob": k, "value": v, "at_0": v == 0.0, "at_1": v == 1.0})
    out = {}
    for label, rs in runs.items():
        out[label] = {"what": SOURCES[label][2],
                      "commits": dict(Counter((r.code_commit or "?")[:7] for r in rs)),
                      "all_targets": by_group(rs),
                      "subset_targets": by_group([r for r in rs if r.benchmark.target_id in subset])}
    combined = {label: by_group([r for part in parts for r in runs[part]]) for label, parts in COMBINED.items()}
    gen_subset = sorted(t for t in subset if group_of(t) == "generated")
    bootstrap = {f"{a} vs {b}": cluster_bootstrap(design_ends(runs[a], gen_subset), design_ends(runs[b], gen_subset))
                 for a, b in COMPARE}
    per_knob = defaultdict(lambda: [0, 0])
    for r in rows:
        key = (r["source"], r["group"], f"{r['block']}.{r['knob']}")
        per_knob[key][0] += r["at_0"] or r["at_1"]
        per_knob[key][1] += 1
    return {"rows": rows, "subset": sorted(subset), "by_source": out, "combined": combined,
            "compare_on_subset": [list(p) for p in COMPARE], "bootstrap_generated_subset": bootstrap,
            "per_knob": [{"source": s, "group": g, "knob": k, **frac(*v)} for (s, g, k), v in sorted(per_knob.items())]}


BOOT_N, BOOT_SEED = 10_000, 1201


def design_ends(runs: list[RunRecord], targets: list[str]) -> dict[str, list[bool]]:
    """target -> one bool per passing design (successful run): has at least one knob exactly at 0 or 1."""
    out = {t: [] for t in targets}
    for r in runs:
        step = passing_step(r)
        if step is not None and r.benchmark.target_id in out:
            out[r.benchmark.target_id].append(any(at_end(v) for *_, v in knob_values(step.candidate.chain)))
    return out


def cluster_bootstrap(a: dict[str, list[bool]], b: dict[str, list[bool]], n: int = BOOT_N, seed: int = BOOT_SEED) -> dict:
    """Target-level cluster bootstrap of the design-level end-stop rate of two methods on the same targets:
    resample targets with replacement (same draw for both methods), pool their passing designs, take the
    rate; 95 % percentile intervals for each rate and for the difference a - b. Resamples where a method
    has no passing design are skipped (counted)."""
    targets = sorted(set(a) & set(b))
    rng = random.Random(seed)
    ra, rb, diff, skipped = [], [], [], 0
    for _ in range(n):
        pick = [rng.choice(targets) for _ in targets]
        xa = [x for t in pick for x in a[t]]
        xb = [x for t in pick for x in b[t]]
        if not xa or not xb:
            skipped += 1
            continue
        pa, pb = sum(xa) / len(xa), sum(xb) / len(xb)
        ra.append(pa), rb.append(pb), diff.append(pa - pb)

    def ci(xs):
        xs = sorted(xs)
        return [xs[int(0.025 * (len(xs) - 1))], xs[int(0.975 * (len(xs) - 1))]]

    da, db = [x for t in targets for x in a[t]], [x for t in targets for x in b[t]]
    return {"targets": targets, "resamples": n, "seed": seed, "skipped": skipped,
            "a": {"designs_with_end": sum(da), "designs": len(da),
                  "targets_with_pass": sum(bool(a[t]) for t in targets), "rate": sum(da) / len(da), "ci": ci(ra)},
            "b": {"designs_with_end": sum(db), "designs": len(db),
                  "targets_with_pass": sum(bool(b[t]) for t in targets), "rate": sum(db) / len(db), "ci": ci(rb)},
            "diff": sum(da) / len(da) - sum(db) / len(db), "diff_ci": ci(diff)}


# ---------- 1c ----------
def sensitivity_jobs() -> list[dict]:
    """One job per distinct (target, passing design); each lists its end-stop knobs."""
    jobs = {}
    for label in SOURCES:
        for r in source_runs(label):
            step = passing_step(r)
            if step is None:
                continue
            ends = [(pos, bid, k, v) for pos, bid, k, v in knob_values(step.candidate.chain) if at_end(v)]
            if not ends:
                continue
            key = job_key(r.benchmark.target_id, step.candidate)
            job = jobs.setdefault(key, {"key": key, "target": r.benchmark.target_id,
                                        "spec": r.spec.model_dump(mode="json"),
                                        "chain": [b.model_dump(mode="json") for b in step.candidate.chain],
                                        "ends": ends, "found_by": []})
            job["found_by"].append(f"{label}:{r.run_id}")
    return list(jobs.values())


def job_key(target_id: str, candidate: Candidate) -> str:
    return target_id + "|" + json.dumps(fingerprint(candidate), default=str)


def moved(chain: list[dict], pos: int, knob: str, value: float) -> Candidate:
    chain = json.loads(json.dumps(chain))
    chain[pos]["params"][knob] = value
    return Candidate(chain=[BlockInstance(**b) for b in chain], rationale="lr4 end-stop sensitivity")


def run_job(job: dict) -> dict:
    from pedal_agent.checker import check
    spec = TargetSpec.model_validate(job["spec"])
    base = check(Candidate(chain=[BlockInstance(**b) for b in job["chain"]], rationale="lr4 end-stop sensitivity"), spec)
    out = {**job, "base_pass": not failing(base) and bool(base.results), "base_score": base.score,
           "base_metrics": base.metrics, "moves": []}
    for pos, bid, k, v in job["ends"]:
        out["moves"] += [move_result(job["chain"], spec, pos, bid, k, v, nv) for nv in inward_values(v)]
    return out


def move_result(chain, spec, pos, bid, k, v, nv) -> dict:
    from pedal_agent.checker import check
    rep = check(moved(chain, pos, k, nv), spec)
    f = failing(rep)
    return {"position": pos, "block": bid, "knob": k, "from": v, "to": nv, "pass": not f and bool(rep.results),
            "score": rep.score, "failing": f, "metrics": rep.metrics, "leg_ohms": end_leg_ohms(bid, k, nv)}


def end_leg_ohms(block_id: str, knob: str, x: float) -> float:
    """Resistance of the pot section that the nearest end stop shorts (build.render rounds it up to R_MIN):
    divider: the smaller of the two legs; rheostat: its resistance."""
    p = load_block(block_id)[1]["params"][knob]
    x = 1.0 - x if p.get("invert") else x
    rt, f = parse_value(p["r_total"]), taper(x, p["taper"])
    return max(rt * f, R_MIN) if p["mode"] == "rheostat" else max(min(rt * f, rt * (1 - f)), R_MIN)


def fine_items(results: list[dict]) -> list[dict]:
    """End-stop knob instances that already fail at the first INWARD step: these get the FINE sweep."""
    items = []
    for r in results:
        for pos, bid, k, v in r["ends"]:
            first = next(m for m in r["moves"] if m["position"] == pos and m["knob"] == k)
            if not first["pass"]:
                items.append({"key": f"{r['key']}|{pos}|{k}|fine", "target": r["target"], "spec": r["spec"],
                              "chain": r["chain"], "end": (pos, bid, k, v), "found_by": r["found_by"]})
    return items


def run_fine(item: dict) -> dict:
    spec = TargetSpec.model_validate(item["spec"])
    pos, bid, k, v = item["end"]
    nvs = [round(1 - s, 4) if v == 1.0 else round(s, 4) for s in FINE]
    return {"key": item["key"], "moves": [move_result(item["chain"], spec, pos, bid, k, v, nv) for nv in nvs],
            "end_ohms": end_leg_ohms(bid, k, v)}


def summarize_fine(items: list[dict], cache: dict) -> dict:
    rows, per_knob = [], defaultdict(lambda: {"n": 0, **{str(d): 0 for d in FINE}})
    for it in items:
        res = cache[it["key"]]
        pos, bid, k, v = it["end"]
        row = {"target": it["target"], "found_by": ";".join(it["found_by"]), "block": bid, "knob": k, "end": v,
               "end_leg_ohms": round(res["end_ohms"], 3)}
        pk = per_knob[f"{bid}.{k}={v:g}"]
        pk["n"] += 1
        for d, m in zip(FINE, res["moves"]):
            row[f"pass_{d}"] = m["pass"]
            row[f"leg_ohms_{d}"] = round(m["leg_ohms"], 3)
            pk[str(d)] += m["pass"]
        rows.append(row)
    return {"rows": rows, "n": len(rows),
            "still_pass": {str(d): frac(sum(r[f"pass_{d}"] for r in rows), len(rows)) for d in FINE},
            "per_knob": dict(sorted(per_knob.items())),
            "by_finder": {f: {"n": len(xs), **{str(d): frac(sum(r[f"pass_{d}"] for r in xs), len(xs)) for d in FINE}}
                          for f, xs in split_by_finder(rows).items()}}


def fail_detail(result: dict, move: dict) -> str:
    """For each failing metric of a move: window bound crossed, value at the end stop, value after the move,
    and the end-stop value's margin inside the window as a fraction of the window width (log scale for
    the ratio metrics); a small margin means the passing design sat at the window edge."""
    windows = {t["name"]: (t.get("lo"), t.get("hi")) for t in result["spec"]["targets"]}
    out = []
    for f in move["failing"]:
        name, _, status = f.partition(" ")
        if name not in windows:
            out.append(f)
            continue
        lo, hi = windows[name]
        bound = lo if status == "low" else hi
        base, now = result["base_metrics"].get(name), move["metrics"].get(name)
        margin = ""
        if lo is not None and hi is not None and base is not None:
            log = name in ("thd_pct", "ac_peak_hz", "out_pk_v") and lo > 0 and base > 0
            tr = (lambda x: math.log10(x)) if log else (lambda x: x)
            margin = f", margin {abs(tr(base) - tr(bound)) / (tr(hi) - tr(lo)):.2f} of window"
        out.append(f"{name} {status}: {base:.4g} -> {now:.4g} (bound {bound:.4g}{margin})"
                   if base is not None and now is not None else f)
    return "; ".join(out)


def summarize_1c(results: list[dict]) -> dict:
    """Per end-stop knob instance: passes at each inward step, and what fails at the first failing step."""
    inst = []
    for r in results:
        for pos, bid, k, v in r["ends"]:
            ms = [m for m in r["moves"] if m["position"] == pos and m["knob"] == k]
            first_fail = next((m for m in ms if not m["pass"]), None)
            inst.append({"target": r["target"], "found_by": ";".join(r["found_by"]), "block": bid, "knob": k,
                         "end": v, "base_pass": r["base_pass"],
                         **{f"pass_{d}": m["pass"] for d, m in zip(INWARD, ms)},
                         "first_fail_step": None if first_fail is None else round(abs(first_fail["to"] - v), 3),
                         "first_fail": "" if first_fail is None else ", ".join(first_fail["failing"]),
                         "first_fail_detail": "" if first_fail is None else fail_detail(r, first_fail)})
    n = len(inst)
    still = {d: sum(i[f"pass_{d}"] for i in inst) for d in INWARD}
    first = Counter()
    for i in inst:
        if i["first_fail"]:
            for f in i["first_fail"].split(", "):
                first[f] += 1
    per_knob = defaultdict(lambda: {"n": 0, **{d: 0 for d in INWARD}})
    for i in inst:
        pk = per_knob[f"{i['block']}.{i['knob']}={i['end']:g}"]
        pk["n"] += 1
        for d in INWARD:
            pk[d] += i[f"pass_{d}"]
    return {"instances": inst, "n_instances": n, "n_designs": len(results),
            "base_pass": sum(r["base_pass"] for r in results),
            "still_pass": {str(d): frac(still[d], n) for d in INWARD},
            "fail_by_0.05": frac(sum(not i["pass_0.05"] for i in inst), n),
            "first_fail_counts": dict(first.most_common()),
            "per_knob": {k: {"n": v["n"], **{str(d): v[d] for d in INWARD}} for k, v in sorted(per_knob.items())},
            "by_finder": {f: {"n": len(xs), **{str(d): frac(sum(i[f"pass_{d}"] for i in xs), len(xs)) for d in INWARD}}
                          for f, xs in split_by_finder(inst).items()},
            "first_fail_by_knob": {k: dict(v.most_common()) for k, v in sorted(first_by_knob(inst).items())},
            "original_bc_share_generated": original_bc_share(inst),
            "design_groups": design_groups(results)}


def original_bc_share(inst: list[dict]) -> dict:
    """Generated targets only: end-stop knobs on targets the generator originally labelled B or C
    (benchmarks/v1.yaml, before the reachability relabelling), among all and among those failing at INWARD[0]."""
    cat = {t["id"]: t["category"] for t in yaml.safe_load((BENCH / "v1.yaml").read_text(encoding="utf-8"))["targets"]}
    gen = [i for i in inst if group_of(i["target"]) == "generated"]
    fail = [i for i in gen if not i[f"pass_{INWARD[0]}"]]
    return {"all": frac(sum(cat[i["target"]] in ("B", "C") for i in gen), len(gen)),
            f"fail_at_{INWARD[0]}": frac(sum(cat[i["target"]] in ("B", "C") for i in fail), len(fail))}


METHOD_OF = {"agent (batch S)": "agent", "agent (targeted, H5 only)": "agent",
             "agent fixed-topology (batch S)": "fixed-topology agent"}      # everything else: random/oracle


@functools.cache
def solution_chains() -> dict[str, tuple[str, ...]]:
    sols = yaml.safe_load((BENCH / "v1_solutions.yaml").read_text(encoding="utf-8"))
    return {t: tuple(b["block_id"] for b in s["chain"]) for t, s in sols.items()}


def chain_status(target_id: str, chain: list[dict]) -> str:
    """'solution chain' if the design's blocks (in order) equal the hidden solution's, 'other chain' if not,
    'hand-written (no hidden solution)' for H targets."""
    if group_of(target_id) == "hand":
        return "hand-written (no hidden solution)"
    sol = solution_chains()[target_id]
    return "solution chain" if tuple(b["block_id"] for b in chain) == sol else "other chain"


def design_groups(results: list[dict]) -> list[dict]:
    """Design-level 1c by method x chain status. A design fails at an inward step d if any one of its
    end-stop knobs, moved in by d (others fixed), fails. A design found by several methods is counted
    once under each of them. First failing metrics: per end-stop knob, at its first failing step."""
    groups = defaultdict(list)
    for r in results:
        for m in sorted({METHOD_OF.get(x.split(":")[0], "random/oracle sample") for x in r["found_by"]}):
            groups[(m, chain_status(r["target"], r["chain"]))].append(r)
    out = []
    for (m, status), rs in sorted(groups.items()):
        fails = {d: 0 for d in INWARD}
        first = Counter()
        for r in rs:
            for d, nv_index in zip(INWARD, range(len(INWARD))):
                fails[d] += any(not mv["pass"] for mv in r["moves"][nv_index::len(INWARD)])
            for pos, bid, k, v in r["ends"]:
                ff = next((mv for mv in r["moves"] if mv["position"] == pos and mv["knob"] == k and not mv["pass"]), None)
                if ff:
                    first.update(ff["failing"])
        out.append({"method": m, "chain": status, "designs": len(rs), "targets": len({r["target"] for r in rs}),
                    **{f"fail_{d}": frac(fails[d], len(rs)) for d in INWARD},
                    "first_fail": dict(first.most_common())})
    return out


def finder(found_by: str) -> str:
    """'LLM' if an LLM method (agent, fixed-topology agent) found the design, else 'random' (random or oracle)."""
    return "LLM" if any(x.split(":")[0].startswith("agent") for x in found_by.split(";")) else "random"


def split_by_finder(inst: list[dict]) -> dict:
    out = defaultdict(list)
    for i in inst:
        out[f"{finder(i['found_by'])}, {group_of(i['target'])}"].append(i)
    return dict(sorted(out.items()))


def first_by_knob(inst: list[dict]) -> dict:
    out = defaultdict(Counter)
    for i in inst:
        if i["first_fail"]:
            out[f"{i['block']}.{i['knob']}={i['end']:g}"].update(i["first_fail"].split(", "))
    return out


def flat(prefix: str, f: dict) -> dict:
    """A frac() as CSV columns: k, n, percent and the 95 % Wilson interval in percent."""
    pct = (lambda x: None if x is None else round(100 * x, 1))
    return {f"{prefix}_k": f["k"], f"{prefix}_n": f["n"], f"{prefix}_pct": pct(f["p"]),
            f"{prefix}_wilson_lo_pct": pct(f["lo"]) if f["n"] else None,
            f"{prefix}_wilson_hi_pct": pct(f["hi"]) if f["n"] else None}


def design_level_rows(b: dict) -> list[dict]:
    """1b design-level table (docs/results/lr4_endstops/design_level.csv): per view x source x group, passing
    designs with at least one knob exactly at 0/1 and proposed designs with one; the bootstrap difference
    vs the paired random method on the LLM rows of the generated subset view."""
    boot = {pair.split(" vs ")[0]: (pair.split(" vs ")[1], bs) for pair, bs in b["bootstrap_generated_subset"].items()}
    rows = []
    for view in ("subset_targets", "all_targets"):
        for label, res in b["by_source"].items():
            for g in GROUPS:
                x = res[view][g]
                if not x["runs"]:
                    continue
                row = {"view": "batch S subset targets" if view == "subset_targets" else "all 36 targets",
                       "source": label, "what": res["what"], "group": g, "runs": x["runs"],
                       "targets_with_pass": len(x["targets_with_pass"]),
                       "targets_with_pass_ids": " ".join(x["targets_with_pass"]),
                       **flat("passing_designs_with_end", x["designs_with_end"]),
                       **flat("proposed_designs_with_end", x["proposed_designs_with_end"])}
                if view == "subset_targets" and g == "generated" and label in boot:
                    other, bs = boot[label]
                    row.update({"bootstrap_vs": other, "bootstrap_diff": round(bs["diff"], 3),
                                "bootstrap_diff_lo": round(bs["diff_ci"][0], 3),
                                "bootstrap_diff_hi": round(bs["diff_ci"][1], 3),
                                "bootstrap_resamples": bs["resamples"], "bootstrap_seed": bs["seed"],
                                "bootstrap_skipped": bs["skipped"]})
                rows.append(row)
    for label, res in b["combined"].items():
        for g in GROUPS:
            x = res[g]
            rows.append({"view": "all targets, pooled", "source": label, "what": "agent: batch S + targeted H5",
                         "group": g, "runs": x["runs"], "targets_with_pass": len(x["targets_with_pass"]),
                         "targets_with_pass_ids": " ".join(x["targets_with_pass"]),
                         **flat("passing_designs_with_end", x["designs_with_end"]),
                         **flat("proposed_designs_with_end", x["proposed_designs_with_end"])})
    return rows


def method_chain_rows(groups: list[dict]) -> list[dict]:
    """1c method x chain table (docs/results/lr4_endstops/method_chain.csv)."""
    return [{"method": g["method"], "chain": g["chain"], "designs": g["designs"], "targets": g["targets"],
             **{k: v for d in INWARD for k, v in flat(f"fail_at_{round(1 - d, 2)}", g[f"fail_{d}"]).items()},
             "first_fail_counts": "; ".join(f"{m} {n}" for m, n in g["first_fail"].items())} for g in groups]


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--skip-sims", action="store_true", help="1a and 1b only")
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    a, b = task_1a(), task_1b()
    write_csv(OUT / "endstops_solutions.csv", a.pop("rows"))
    write_csv(OUT / "endstops_passing.csv", b.pop("rows"))
    write_csv(OUT / "endstops_design_level.csv", design_level_rows(b))
    result = {"1a": a, "1b": b}
    print("1a hidden solutions within 0.05 of an end:", fmt(a["near_end"]),
          f"(generator Beta(0.5,0.5): {100 * a['generator_p']:.1f} %)")
    for view in ("all_targets", "subset_targets"):
        for label, res in b["by_source"].items():
            for g in GROUPS:
                x = res[view][g]
                if x["runs"]:
                    print(f"1b {view:14s} {label:36s} {g:9s} targets {len(x['targets_run']):2d}"
                          f" passing at 0/1: {fmt(x['passing_at_end']):22s} all proposed: {fmt(x['all_simulated_at_end'])}")
    for pair, bs in b["bootstrap_generated_subset"].items():
        print(f"1b design-level, generated subset, {pair}: "
              f"{bs['a']['designs_with_end']}/{bs['a']['designs']} ({bs['a']['targets_with_pass']} targets) "
              f"vs {bs['b']['designs_with_end']}/{bs['b']['designs']} ({bs['b']['targets_with_pass']} targets); "
              f"diff {bs['diff']:+.2f} [{bs['diff_ci'][0]:+.2f}, {bs['diff_ci'][1]:+.2f}] (skipped {bs['skipped']})")
    for label, res in b["combined"].items():
        for g in GROUPS:
            x = res[g]
            print(f"1b {label} {g}: targets {x['targets_with_pass']} passing at 0/1: {fmt(x['passing_at_end'])}")
    if not args.skip_sims:
        jobs = sensitivity_jobs()
        cache_path = OUT / SIMS_CACHE
        cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        todo = [j for j in jobs if j["key"] not in cache]
        n_sims = len(jobs) + sum(len(j["ends"]) * len(INWARD) for j in jobs)
        n_new = len(todo) + sum(len(j["ends"]) * len(INWARD) for j in todo)
        print(f"1c: {len(jobs)} distinct passing designs with an end stop, {n_sims} simulations "
              f"({n_new} new, the rest from {SIMS_CACHE}), {args.workers} workers")
        if todo:
            with Pool(args.workers) as pool:
                for done in pool.imap_unordered(run_job, todo):
                    cache[done["key"]] = {k: done[k] for k in ("base_pass", "base_score", "base_metrics", "moves")}
                    cache_path.write_text(json.dumps(cache), encoding="utf-8")
        res = [{**j, **cache[j["key"]]} for j in jobs]
        c = summarize_1c(res)
        write_csv(OUT / "endstops_sensitivity.csv", c.pop("instances"))
        write_csv(OUT / "endstops_method_chain.csv", method_chain_rows(c["design_groups"]))
        result["1c"] = {**c, "simulations": n_sims}
        print("1c base designs still pass:", c["base_pass"], "/", c["n_designs"])
        for d, f in c["still_pass"].items():
            print(f"1c moved in by {d}: still pass {fmt(f)}")
        print("1c first failing metric:", c["first_fail_counts"])
        for g in c["design_groups"]:
            print(f"1c designs {g['method']:22s} {g['chain']:34s} designs {g['designs']:3d} targets {g['targets']:2d} fail at "
                  + " / ".join(fmt(g[f'fail_{d}']) for d in INWARD), "| first:", dict(list(g["first_fail"].items())[:3]))
        items = fine_items(res)
        todo = [i for i in items if i["key"] not in cache]
        print(f"1c fine sweep: {len(items)} knobs that fail at {INWARD[0]}, moved in by {FINE}: "
              f"{len(items) * len(FINE)} simulations ({len(todo) * len(FINE)} new)")
        if todo:
            with Pool(args.workers) as pool:
                for done in pool.imap_unordered(run_fine, todo):
                    cache[done["key"]] = {"moves": done["moves"], "end_ohms": done["end_ohms"]}
                    cache_path.write_text(json.dumps(cache), encoding="utf-8")
        fine = summarize_fine(items, cache)
        write_csv(OUT / "endstops_fine.csv", fine.pop("rows"))
        result["1c"]["fine"] = {**fine, "simulations": len(items) * len(FINE)}
        for d, f in fine["still_pass"].items():
            print(f"1c fine: moved in by {d}: still pass {fmt(f)}")
        print("1c fine per knob:", fine["per_knob"])
    result["seconds"] = round(time.time() - t0)
    (OUT / "endstops.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    print("wrote", OUT, f"({result['seconds']} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
