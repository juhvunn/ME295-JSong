"""F2: repeated-run reliability of the LLM methods, per target (no LLM calls; reads RunRecords only).

Sources (agent code identical in both: b0044e1..9d18848 changes only pedal_agent/actions.py and the random
baselines' sampler):
  batch S    runs/bench/v1/{agent,baseline_fixed_topology}   commit b0044e1, subset targets, repeats A=3,B=5,C=5,D=2,hand=3
  targeted   runs/bench/v1_targeted/agent                    commit 9d18848, G21 G22 G24 H5, 5 repeats
The LLM methods may set knobs anywhere in [0, 1] (full knob range, as Validate allows).

Per source x method x target:
  successes / repeats with a 95 % Wilson interval; outcome agreement (all repeats pass or all fail);
  final chains (the design step's chain: RunRecord.design, i.e. the passing step for successful runs) with
  counts, and whether all successful repeats used the same chain; simulations to pass (sims_used of the
  successful runs: min / median / max); API-equivalent cost per run (no per-token billing: tokens x
  config.yaml prices; median, min-max, total).
Categories: original (benchmarks/v1.yaml) and checked (benchmarks/v1_labels_check.yaml).

Outputs: <out>/reliability.csv and <out>/reliability.md (default results/final/reliability/).
Usage: python -m scripts.final_reliability [--out DIR]
"""
import argparse
import csv
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from pedal_agent.config import REPO_ROOT
from scripts.summarize_benchmark import load_runs, success, wilson

B = REPO_ROOT / "benchmarks"
SOURCES = (("batch S", "agent", "runs/bench/v1/agent"),
           ("batch S", "baseline_fixed_topology", "runs/bench/v1/baseline_fixed_topology"),
           ("targeted", "agent", "runs/bench/v1_targeted/agent"))
SHORT = {"agent": "agent", "baseline_fixed_topology": "agent fixed-topo"}
COLUMNS = ["source", "method", "target", "category", "checked_category", "repeats", "successes", "rate",
           "wilson_lo", "wilson_hi", "outcomes_agree", "final_chains", "n_chains_success", "same_chain_success",
           "sims_to_pass_min", "sims_to_pass_median", "sims_to_pass_max", "cost_median_usd", "cost_min_usd",
           "cost_max_usd", "cost_total_usd", "commits"]


def labels() -> tuple[dict, dict, dict]:
    targets = yaml.safe_load((B / "v1.yaml").read_text(encoding="utf-8"))["targets"]
    original = {t["id"]: t["category"] for t in targets}
    source = {t["id"]: t["source"] for t in targets}
    checked = {tid: v["new"] for tid, v in
               yaml.safe_load((B / "v1_labels_check.yaml").read_text(encoding="utf-8"))["targets"].items()}
    return original, checked, source


def chain_of(run) -> str:
    d = run.design
    return " → ".join(b.block_id for b in d.candidate.chain) if d and d.candidate else "–"


def target_row(src: str, method: str, tid: str, runs, original: dict, checked: dict) -> dict:
    ok = [r for r in runs if success(r)]
    lo, hi = wilson(len(ok), len(runs))
    chains = Counter(chain_of(r) for r in runs)
    ok_chains = Counter(chain_of(r) for r in ok)
    sims = [r.sims_used for r in ok]
    cost = [r.api_equivalent_cost_usd for r in runs]
    return {"source": src, "method": method, "target": tid, "category": original.get(tid, "?"),
            "checked_category": checked.get(tid, original.get(tid, "?")),
            "repeats": len(runs), "successes": len(ok), "rate": len(ok) / len(runs), "wilson_lo": lo, "wilson_hi": hi,
            "outcomes_agree": len(ok) in (0, len(runs)),
            "final_chains": "; ".join(f"{c} ×{n}" for c, n in sorted(chains.items(), key=lambda x: (-x[1], x[0]))),
            "n_chains_success": len(ok_chains), "same_chain_success": len(ok_chains) == 1 if ok else None,
            "sims_to_pass_min": min(sims) if sims else None,
            "sims_to_pass_median": statistics.median(sims) if sims else None,
            "sims_to_pass_max": max(sims) if sims else None,
            "cost_median_usd": statistics.median(cost), "cost_min_usd": min(cost), "cost_max_usd": max(cost),
            "cost_total_usd": sum(cost), "commits": ",".join(sorted({(r.code_commit or "?")[:7] for r in runs}))}


def collect(sources=SOURCES, root: Path = REPO_ROOT) -> list[dict]:
    original, checked, _ = labels()
    rows = []
    for src, method, folder in sources:
        by_t = defaultdict(list)
        for r in load_runs(root / folder):
            assert r.mode == method, (folder, r.run_id)
            by_t[r.benchmark.target_id].append(r)
        rows += [target_row(src, method, t, by_t[t], original, checked) for t in sorted(by_t, key=order_key)]
    return rows


def order_key(tid: str):
    return (tid[0] != "G", int(tid[1:]) if tid[1:].isdigit() else 0, tid)


def g(x, spec=".3g"):
    return "–" if x is None else format(x, spec)


def pct(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.0f} % [{100 * lo:.0f}–{100 * hi:.0f}]" if n else "–"


def markdown(rows: list[dict]) -> str:
    L = ["# Repeated-run reliability (F2)", "",
         "Generated by `python -m scripts.final_reliability`. LLM methods, full knob range [0, 1]. Success = run "
         "stopped all_pass (every window and DC). Intervals: 95 % Wilson. Cost: API-equivalent USD "
         "(no per-token billing).", ""]
    for src in dict.fromkeys(r["source"] for r in rows):
        for method in dict.fromkeys(r["method"] for r in rows if r["source"] == src):
            rs = [r for r in rows if r["source"] == src and r["method"] == method]
            k, n = sum(r["successes"] for r in rs), sum(r["repeats"] for r in rs)
            agree = sum(r["outcomes_agree"] for r in rs)
            mixed = [r["target"] for r in rs if not r["outcomes_agree"]]
            L += [f"## {src}: {SHORT[method]} (commit {', '.join(sorted({r['commits'] for r in rs}))})", "",
                  f"- Runs: {pct(k, n)} successful; targets: {len(rs)}.",
                  f"- Targets whose repeats all agree on the outcome: {pct(agree, len(rs))}"
                  + (f"; mixed: {', '.join(mixed)}." if mixed else "."),
                  f"- Targets with ≥ 2 successful repeats that all used one chain: "
                  f"{sum(r['same_chain_success'] is True for r in rs if r['successes'] >= 2)}/"
                  f"{sum(r['successes'] >= 2 for r in rs)}.",
                  f"- Cost: {sum(r['cost_total_usd'] for r in rs):.2f} USD in total.", "",
                  "| Target | Cat. (checked) | Success (95 % CI) | Agree | Final chains (design step) | "
                  "Sims to pass min / med / max | Cost per run median (min–max) USD |",
                  "|---|---|---|---|---|---|---|"]
            for r in rs:
                cat = r["category"] + ("" if r["checked_category"] == r["category"] else f" ({r['checked_category']})")
                L.append(f"| {r['target']} | {cat} | {pct(r['successes'], r['repeats'])} | "
                         f"{'yes' if r['outcomes_agree'] else 'no'} | {r['final_chains']} | "
                         f"{g(r['sims_to_pass_min'])} / {g(r['sims_to_pass_median'])} / {g(r['sims_to_pass_max'])} | "
                         f"{r['cost_median_usd']:.3f} ({r['cost_min_usd']:.3f}–{r['cost_max_usd']:.3f}) |")
            L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "results" / "final" / "reliability")
    args = ap.parse_args(argv)
    rows = collect()
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "reliability.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    md = markdown(rows)
    (args.out / "reliability.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
