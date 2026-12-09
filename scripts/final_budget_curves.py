"""F6: success vs simulation budget from existing benchmark runs (no LLM calls; reads RunRecords only).

Cumulative success after k = 1..12 simulations: a run counts as solved by k if it stopped all_pass with
sims_used <= k (benchmark stop rules: the run stops at its first all-pass step, so sims_used is the
simulation at which it passed). 95 % Wilson interval per k over the pooled runs.

Simulation 1 is the common benchmark start (od_ts808 at defaults; the oracle starts on the hidden solution
chain at defaults), simulated before any method acts. For the LLM methods simulation 2 is the Planner's
first proposal, made after seeing the start result: "pass by k = 2" is the single-proposal comparison
(no loop beyond one proposal). It is not the plan's "single LLM, one candidate" baseline exactly, because
the proposal saw one simulation result.

Views (knob ranges kept separate: the LLM methods may set knobs in [0, 1]; random baselines either
restricted 0.05-0.95, runs/bench/v1, or full [0, 1], runs/bench/v1_full_knobs):
  batch_s_{restricted,full}   subset targets (benchmarks/v1_subset.yaml): agent + fixed-topology agent
                              (runs/bench/v1, commit b0044e1) + the random baselines of that knob range
  targeted_{restricted,full}  G21 G22 G24 H5: agent (runs/bench/v1_targeted, commit 9d18848) + random baselines
  full_set_{restricted,full}  all 36 targets: random baselines only (the LLM methods ran on the subset only)
Groups: All, and checked categories (benchmarks/v1_labels_check.yaml) A/B/C/D, Hand.

Outputs (default results/final/budget_curves/): curves.csv (view, method, group, k, runs, solved, rate,
wilson_lo, wilson_hi, target_weighted_rate), first_proposal.csv, curves_<view>.png, summary.md.
Usage: python -m scripts.final_budget_curves [--out DIR]

Benchmark v2 (--set v2, added 2026-12-06; the v1 output above is unchanged): one view with all six methods on the
15 v2 targets (runs/bench/v2/<method>, every method at the full knob range [0, 1]); groups All, B, C from
benchmarks/v2.yaml. Simulation 1 is od_ts808 at defaults for the agent, fixed-topology agent and both random
methods, the hidden solution chain at defaults for the oracle. The one-shot LLM (budget 1, no start step) has
one simulation, its only proposal: it is drawn as a single point at k = 2 (the first proposal of the other methods;
unlike them it saw no simulation result). Outputs (default results/final/budget_curves_v2/): curves.csv,
first_proposal.csv (incl. one-shot), curves_v2.png, paper_v2.png (single column, 3.5 in wide, 300 dpi), summary.md.
Usage: python -m scripts.final_budget_curves --set v2 [--out DIR]
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import yaml

from pedal_agent.config import REPO_ROOT
from scripts.summarize_benchmark import COLOR, MARKER, SHORT, load_runs, success, wilson

B = REPO_ROOT / "benchmarks"
BUDGET = 12
RANDOM = ("random_catalog", "random_fixed_topology", "random_fixed_topology_oracle")
LLM = {"agent": "runs/bench/v1/agent", "baseline_fixed_topology": "runs/bench/v1/baseline_fixed_topology"}
RANGE = {"restricted": ("runs/bench/v1", "random baselines: restricted knob range 0.05-0.95"),
         "full": ("runs/bench/v1_full_knobs", "random baselines: full knob range [0, 1]")}
TARGETED = ("G21", "G22", "G24", "H5")


def views() -> list[dict]:
    """Each view: key, title, target set (None = all), {method: folder}."""
    subset = tuple(yaml.safe_load((B / "v1_subset.yaml").read_text(encoding="utf-8"))["targets"])
    out = []
    for rng, (base, label) in RANGE.items():
        rand = {m: f"{base}/{m}" for m in RANDOM}
        out += [{"key": f"batch_s_{rng}", "title": f"Batch S subset (12 targets); LLM methods [0, 1], {label}",
                 "targets": subset, "folders": LLM | rand},
                {"key": f"targeted_{rng}", "title": f"Targeted set (G21, G22, G24, H5); agent [0, 1], {label}",
                 "targets": TARGETED, "folders": {"agent": "runs/bench/v1_targeted/agent"} | rand},
                {"key": f"full_set_{rng}", "title": f"Full set (all targets); {label}", "targets": None,
                 "folders": rand}]
    return out


def checked_groups() -> dict[str, str]:
    targets = yaml.safe_load((B / "v1.yaml").read_text(encoding="utf-8"))["targets"]
    checked = {tid: v["new"] for tid, v in
               yaml.safe_load((B / "v1_labels_check.yaml").read_text(encoding="utf-8"))["targets"].items()}
    return {t["id"]: "Hand" if t["source"] == "hand" else checked.get(t["id"], t["category"]) for t in targets}


def curve(runs, budget=BUDGET) -> list[dict]:
    """Pooled cumulative success per k with Wilson interval, and the target-weighted rate (mean over targets
    of each target's solved fraction), which removes the effect of unequal repeats per target."""
    by_t = defaultdict(list)
    for r in runs:
        by_t[r.benchmark.target_id].append(r)
    rows = []
    for k in range(1, budget + 1):
        solved = sum(success(r) and r.sims_used <= k for r in runs)
        lo, hi = wilson(solved, len(runs))
        tw = sum(sum(success(r) and r.sims_used <= k for r in rs) / len(rs) for rs in by_t.values()) / len(by_t)
        rows.append({"k": k, "runs": len(runs), "targets": len(by_t), "solved": solved, "rate": solved / len(runs),
                     "wilson_lo": lo, "wilson_hi": hi, "target_weighted_rate": tw})
    return rows


def collect(root: Path = REPO_ROOT, view_list=None, groups=None) -> dict:
    """{view key: {"view": view, "curves": {(method, group): [rows]}}}"""
    groups = groups or checked_groups()
    out = {}
    for v in view_list or views():
        cur = {}
        for m, folder in v["folders"].items():
            runs = [r for r in load_runs(root / folder) if v["targets"] is None or r.benchmark.target_id in v["targets"]]
            if not runs:
                continue
            assert all(r.mode == m and r.sim_budget == BUDGET for r in runs), folder
            cur[(m, "All")] = curve(runs)
            for g in ("A", "B", "C", "D", "Hand"):
                rs = [r for r in runs if groups.get(r.benchmark.target_id) == g]
                if rs:
                    cur[(m, g)] = curve(rs)
        out[v["key"]] = {"view": v, "curves": cur}
    return out


def pct(row) -> str:
    return (f"{row['solved']}/{row['runs']} = {100 * row['rate']:.0f} % "
            f"[{100 * row['wilson_lo']:.0f}–{100 * row['wilson_hi']:.0f}]")


def first_proposal_rows(data: dict) -> list[dict]:
    rows = []
    for key, d in data.items():
        for (m, g), c in d["curves"].items():
            rows.append({"view": key, "method": m, "group": g, "runs": c[0]["runs"], "targets": c[0]["targets"],
                         "solved_k1": c[0]["solved"], "solved_k2": c[1]["solved"], "solved_k12": c[-1]["solved"],
                         "rate_k2": c[1]["rate"], "wilson_lo_k2": c[1]["wilson_lo"], "wilson_hi_k2": c[1]["wilson_hi"],
                         "rate_k12": c[-1]["rate"], "wilson_lo_k12": c[-1]["wilson_lo"],
                         "wilson_hi_k12": c[-1]["wilson_hi"],
                         "target_weighted_k2": c[1]["target_weighted_rate"],
                         "target_weighted_k12": c[-1]["target_weighted_rate"]})
    return rows


def plot(path: Path, d: dict, group: str = "All") -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.6))
    ks = list(range(1, BUDGET + 1))
    for (m, g), c in d["curves"].items():
        if g != group:
            continue
        ax.fill_between(ks, [100 * r["wilson_lo"] for r in c], [100 * r["wilson_hi"] for r in c],
                        color=COLOR[m], alpha=0.12, linewidth=0)
        ax.plot(ks, [100 * r["rate"] for r in c], color=COLOR[m], marker=MARKER[m], markersize=5, linewidth=2,
                label=f"{SHORT[m]} (n={c[0]['runs']} runs, {c[0]['targets']} targets)")
    ax.axvline(2, color="#999999", linewidth=1, linestyle=":")
    ax.text(2.1, 97, "first proposal", fontsize=8, color="#666666", va="top")
    ax.set_xlim(0.7, BUDGET + 0.3)
    ax.set_ylim(0, 100)
    ax.set_xticks(ks)
    ax.set_xlabel("simulations used (1 = common start, not chosen by the method)")
    ax.set_ylabel("runs solved (%)")
    ax.set_title(d["view"]["title"], fontsize=9, loc="left")
    ax.grid(color="#e5e5e2", linewidth=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(0, 0.93))
    fig.text(0.01, 0.005, "Shaded: 95 % Wilson interval over pooled runs (repeats of a target are not independent).",
             fontsize=7, color="#666666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def summary(data: dict, fp: list[dict]) -> str:
    L = ["# Success vs simulation budget (F6)", "",
         "Generated by `python -m scripts.final_budget_curves` from existing runs (no LLM calls). Solved by k = "
         "stopped all_pass with sims_used ≤ k. Intervals: 95 % Wilson over pooled runs. k = 1 is the common start "
         "(not chosen by the method); k = 2 is the first proposal. Target-weighted: mean over targets of each "
         "target's solved fraction.", ""]
    for key, d in data.items():
        L += [f"## {key}: {d['view']['title']}", "",
              "| Method | Group | Runs (targets) | Solved by k = 1 | by k = 2 (first proposal) | by k = 12 | "
              "Target-weighted k = 2 / k = 12 |", "|---|---|---|---|---|---|---|"]
        for r in fp:
            if r["view"] != key:
                continue
            c = d["curves"][(r["method"], r["group"])]
            L.append(f"| {SHORT[r['method']]} | {r['group']} | {r['runs']} ({r['targets']}) | {pct(c[0])} | "
                     f"{pct(c[1])} | {pct(c[-1])} | {100 * r['target_weighted_k2']:.0f} % / "
                     f"{100 * r['target_weighted_k12']:.0f} % |")
        L += ["", f"![{key}](curves_{key}.png)", ""]
    return "\n".join(L)


# ---------- benchmark v2 ----------
V2_LOOP = ("agent", "baseline_fixed_topology", "random_catalog", "random_fixed_topology", "random_fixed_topology_oracle")
V2_TITLE = "Benchmark v2 (15 targets: B 7, C 8); every method full knob range [0, 1]"
V2_OUT = REPO_ROOT / "results" / "final" / "budget_curves_v2"


def v2_view() -> dict:
    return {"key": "v2", "title": V2_TITLE, "targets": None, "folders": {m: f"runs/bench/v2/{m}" for m in V2_LOOP}}


def v2_groups() -> dict[str, str]:
    return {t["id"]: t["category"] for t in yaml.safe_load((B / "v2.yaml").read_text(encoding="utf-8"))["targets"]}


def one_shot_points(root: Path = REPO_ROOT, groups=None) -> dict[str, dict]:
    """One-shot LLM on v2: solved / runs per group (its single simulation is its only proposal)."""
    groups = groups or v2_groups()
    runs = load_runs(root / "runs/bench/v2/one_shot_llm")
    assert all(r.mode == "one_shot_llm" and r.sim_budget == 1 for r in runs)
    out = {}
    for g in ("All", "B", "C"):
        rs = [r for r in runs if g == "All" or groups.get(r.benchmark.target_id) == g]
        if rs:
            k = sum(success(r) for r in rs)
            lo, hi = wilson(k, len(rs))
            out[g] = {"runs": len(rs), "targets": len({r.benchmark.target_id for r in rs}), "solved": k,
                      "rate": k / len(rs), "wilson_lo": lo, "wilson_hi": hi}
    return out


def plot_paper(path: Path, d: dict, one_shot: dict | None, group: str = "All") -> None:
    """Single-column figure: 3.5 in wide, 6.5-7.5 pt text at print size, 300 dpi."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"font.size": 7, "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 6.5, "font.family": "DejaVu Sans"}):
        fig, ax = plt.subplots(figsize=(3.5, 2.9))
        ks = list(range(1, BUDGET + 1))
        for m in [m for m in V2_LOOP if (m, group) in d["curves"]]:
            c = d["curves"][(m, group)]
            ax.fill_between(ks, [100 * r["wilson_lo"] for r in c], [100 * r["wilson_hi"] for r in c],
                            color=COLOR[m], alpha=0.10, linewidth=0)
            both_zero = m in ("baseline_fixed_topology", "random_fixed_topology")   # both 0 %: alternate markers
            ax.plot(ks, [100 * r["rate"] for r in c], color=COLOR[m], marker=MARKER[m], markersize=3, linewidth=1.4,
                    linestyle="--" if m == "baseline_fixed_topology" else "-",
                    markevery=((0 if m == "random_fixed_topology" else 1), 2) if both_zero else None,
                    zorder=4 if m == "baseline_fixed_topology" else 3, label=f"{SHORT[m]} (n={c[0]['runs']})")
        if one_shot and group in one_shot:
            p = one_shot[group]
            y = 100 * p["rate"]
            ax.errorbar([2], [y], yerr=[[y - 100 * p["wilson_lo"]], [100 * p["wilson_hi"] - y]],
                        color=COLOR["one_shot_llm"], marker=MARKER["one_shot_llm"], markersize=5, linewidth=0,
                        elinewidth=1, capsize=2, label=f"{SHORT['one_shot_llm']}, 1 sim (n={p['runs']})", zorder=5)
        ax.axvline(2, color="#999999", linewidth=0.7, linestyle=":")
        ax.set_xlim(0.6, BUDGET + 0.4)
        ax.set_ylim(-2, 100)
        ax.set_xticks(ks)
        ax.set_xlabel("simulations used (k)")
        ax.set_ylabel("runs solved by k (%)")
        ax.grid(color="#e5e5e2", linewidth=0.5)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, handlelength=1.6,
                  columnspacing=1.0, borderaxespad=0)
        fig.tight_layout(pad=0.3)
        fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.02)
        plt.close(fig)


def summary_v2(d: dict, fp: list[dict], one_shot: dict) -> str:
    L = ["# Success vs simulation budget, benchmark v2", "",
         "Generated by `python -m scripts.final_budget_curves --set v2` from existing runs (no LLM calls). Solved by "
         "k = stopped all_pass with sims_used <= k. Intervals: 95 % Wilson over pooled runs. k = 1 is the start "
         "(od_ts808 at defaults; oracle: the hidden solution chain at defaults), not chosen by the method; k = 2 is "
         "the first proposal. One-shot LLM: one proposal, one simulation, no start step (shown in the k = 2 column).",
         "", "| Method | Group | Runs (targets) | Solved by k = 1 | by k = 2 (first proposal) | by k = 12 | "
         "Target-weighted k = 2 / k = 12 |", "|---|---|---|---|---|---|---|"]
    for r in fp:
        if r["method"] == "one_shot_llm":
            p = one_shot[r["group"]]
            L.append(f"| {SHORT['one_shot_llm']} | {r['group']} | {p['runs']} ({p['targets']}) | – | {pct(p)} | – | – |")
            continue
        c = d["curves"][(r["method"], r["group"])]
        L.append(f"| {SHORT[r['method']]} | {r['group']} | {r['runs']} ({r['targets']}) | {pct(c[0])} | "
                 f"{pct(c[1])} | {pct(c[-1])} | {100 * r['target_weighted_k2']:.0f} % / "
                 f"{100 * r['target_weighted_k12']:.0f} % |")
    L += ["", "![v2](curves_v2.png)", "", "Paper figure (single column): ![v2 paper](paper_v2.png)", ""]
    return "\n".join(L)


def main_v2(out: Path, plots: bool = True) -> int:
    out.mkdir(parents=True, exist_ok=True)
    groups = v2_groups()
    data = collect(view_list=[v2_view()], groups=groups)
    d = data["v2"]
    one_shot = one_shot_points(groups=groups)
    with (out / "curves.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["view", "method", "group", "k", "runs", "targets", "solved", "rate", "wilson_lo", "wilson_hi",
                    "target_weighted_rate"])
        for (m, g), c in d["curves"].items():
            for r in c:
                w.writerow(["v2", m, g, r["k"], r["runs"], r["targets"], r["solved"], f"{r['rate']:.6g}",
                            f"{r['wilson_lo']:.6g}", f"{r['wilson_hi']:.6g}", f"{r['target_weighted_rate']:.6g}"])
    fp = first_proposal_rows(data)
    for g, p in one_shot.items():
        fp.append({"view": "v2", "method": "one_shot_llm", "group": g, "runs": p["runs"], "targets": p["targets"],
                   "solved_k1": "", "solved_k2": p["solved"], "solved_k12": "", "rate_k2": p["rate"],
                   "wilson_lo_k2": p["wilson_lo"], "wilson_hi_k2": p["wilson_hi"], "rate_k12": "", "wilson_lo_k12": "",
                   "wilson_hi_k12": "", "target_weighted_k2": "", "target_weighted_k12": ""})
    with (out / "first_proposal.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fp[0]))
        w.writeheader()
        w.writerows(fp)
    if plots:
        plot(out / "curves_v2.png", d)
        plot_paper(out / "paper_v2.png", d, one_shot)
    md = summary_v2(d, fp, one_shot)
    (out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--no-plots", action="store_true")
    ap.add_argument("--set", choices=("v1", "v2"), default="v1")
    args = ap.parse_args(argv)
    if args.set == "v2":
        return main_v2(args.out or V2_OUT, not args.no_plots)
    args.out = args.out or REPO_ROOT / "results" / "final" / "budget_curves"
    args.out.mkdir(parents=True, exist_ok=True)
    data = collect()
    with (args.out / "curves.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["view", "method", "group", "k", "runs", "targets", "solved", "rate", "wilson_lo", "wilson_hi",
                    "target_weighted_rate"])
        for key, d in data.items():
            for (m, g), c in d["curves"].items():
                for r in c:
                    w.writerow([key, m, g, r["k"], r["runs"], r["targets"], r["solved"], f"{r['rate']:.6g}",
                                f"{r['wilson_lo']:.6g}", f"{r['wilson_hi']:.6g}", f"{r['target_weighted_rate']:.6g}"])
    fp = first_proposal_rows(data)
    with (args.out / "first_proposal.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fp[0]))
        w.writeheader()
        w.writerows(fp)
    if not args.no_plots:
        for key, d in data.items():
            plot(args.out / f"curves_{key}.png", d)
    md = summary(data, fp)
    (args.out / "summary.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
