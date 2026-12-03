"""Benchmark v2: topology-requiring targets with a built-in reachability check (final report F7).

Same generator as v1 (scripts/make_benchmarks.py, functions reused unchanged): generator-distribution pool
(250 draws per chain), metric eligibility from the pool spreads, floors (solution out_pk_v >= 0.05 V; THD only
>= 10 x the Checker floor; even_odd only where THD >= 1 %), 3-4 metrics per target, windows around the
solution's measured values widened by the v1 calibration (smallest factor 1 ... 4 with hit rate >= 5 % on the
solution's chain), excluded if od_ts808 at its defaults passes, solution re-checked.

New: only B and C targets, each accepted only after the reachability check of scripts/reachability.py, run
here before acceptance instead of afterwards:
  evidence per single block: corner grid (knobs {0, 0.5, 1} x validated choices x parts {min, default, max}),
  uniform full-range samples (knobs [0, 1], default 2000 per block), the generator pool's single-block draws,
  and every single-block design simulated in existing benchmark runs (runs/bench/**, read only);
  then local search (pattern search from the 3 best evidence designs, <= 100 simulations per start).
  - not reachable on the start chain: no od_ts808 design in the evidence passes and its local search finds none
    (otherwise rejected: it would be an A target);
  - reachable on the solution chain: the solution passes (re-simulated) and the calibrated hit rate of
    generator draws on that chain is >= 5 %;
  - B: the solution is dist_distplus or fuzz_ff_si alone, or another single block passes;
    C: 2-block solution and no single block passes (evidence and local search on every block).
Quotas: B 7, C 8 (15 targets). No D or hand targets.

Outputs: benchmarks/v2.yaml (targets, evidence, reachability), benchmarks/v2_solutions.yaml (hidden; read only
by the oracle runner and analysis), benchmarks/v2_report.md. Nothing in v1 is read except existing run files
(as evidence) and nothing in v1 is changed.

Usage: python -m scripts.make_benchmark_v2 [--seed 1203] [--samples 2000] [--workers 2]
"""
import argparse
import hashlib
import json
import math
import random
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import yaml

from pedal_agent.baselines.sampling import generator_design
from pedal_agent.checker import model_paths
from pedal_agent.config import REPO_ROOT
from pedal_agent.provenance import describe
from pedal_agent.schemas import MetricTarget, TargetSpec
from pedal_agent.validate import block_ids
from scripts.make_benchmarks import (DRAWS_PER_CHAIN, FACTORS, METRICS, OUT_PK_MIN, START, TARGET_HIT, THD_MIN,
                                     all_chains, calibrate, evidence, git_commit, hit_rates, meaningful, passes,
                                     playable, simulate, spread_ok, values)
from scripts.reachability import STARTS, SEARCH_SIMS, grid, local_search, random_params, run_designs, score

OUT = REPO_ROOT / "benchmarks"
VERSION = "v2"
QUOTAS = {"B": 7, "C": 8}


def sim_design(design):
    """(chain design) -> (design, metrics or None); None = DC check or simulation failure."""
    rep = simulate(design)
    return design, (rep.metrics if rep.dc_ok and not rep.errors else None)


def classify(chain: tuple, passing_blocks: set) -> str | None:
    """None = reachable on the start chain (rejected); else B or C (v1 evidence rules)."""
    if START[0] in passing_blocks or tuple(chain) == START:
        return None
    return "B" if len(chain) == 1 or passing_blocks else "C"


def evidence_passes(ev_by_block: dict, targets: list) -> dict:
    """block -> number of evidence designs that pass the targets."""
    return {b: sum(passes(m, targets) for _, m, _ in ds) for b, ds in ev_by_block.items()}


def search_block(pool: Pool, block: str, ev_by_block: dict, targets: list, tid: str) -> dict:
    """Local search on one single block from its 3 best evidence designs; stops after the first start that
    finds a pass. Returns {"starts", "sims", "best_score", "found"}."""
    best = sorted(ev_by_block[block], key=lambda x: score(x[1], targets))[:STARTS]
    out = {"starts": 0, "sims": 0, "best_score": math.inf, "found": None}
    for r in pool.imap(local_search, [(tid, block, targets, p) for p, _, _ in best]):
        _, _, sims, found, best_s, _ = r
        out["starts"] += 1
        out["sims"] += sims
        out["best_score"] = min(out["best_score"], best_s)
        if found is not None and out["found"] is None:
            out["found"] = found
    out["best_score"] = round(out["best_score"], 4) if math.isfinite(out["best_score"]) else "inf"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1203)
    ap.add_argument("--samples", type=int, default=2000, help="uniform full-range samples per single block")
    ap.add_argument("--draws-per-chain", type=int, default=DRAWS_PER_CHAIN)
    ap.add_argument("--max-attempts", type=int, default=6000)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--runs", default=str(REPO_ROOT / "runs" / "bench"), help="run folder used as extra evidence")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    rng = random.Random(args.seed)
    t0 = time.time()
    log = lambda *a: print(f"[{time.time() - t0:6.0f}s]", *a, flush=True)  # noqa: E731
    singles, doubles = all_chains()
    blocks = block_ids()

    with Pool(args.workers) as pool:
        # 1. generator pool (designs drawn in a fixed order from the seed, simulated in parallel)
        plan = [(c, generator_design(rng, list(c))) for c in singles + doubles for _ in range(args.draws_per_chain)]
        res = pool.map(sim_design, [d for _, d in plan], chunksize=8)
        gpool, draws = {c: [] for c in singles + doubles}, {c: args.draws_per_chain for c in singles + doubles}
        for (c, _), (d, m) in zip(plan, res):
            if m is not None:
                gpool[c].append((d, m))
        log("pool:", {" -> ".join(c): len(v) for c, v in gpool.items()})
        spreads = {c: {n: dict(zip(("ok", "spread"), spread_ok(n, values(s, n)))) for n in METRICS}
                   for c, s in gpool.items()}
        default_metrics = simulate([("od_ts808", {})]).metrics

        # 2. reachability evidence per single block (shared by all candidates)
        rrng = random.Random(args.seed + 1)
        designs = [(b, p, "grid") for b in blocks for p in grid(b)]
        designs += [(b, random_params(b, rrng), "uniform") for b in blocks for _ in range(args.samples)]
        sampled = pool.map(sim_design, [[(b, p)] for b, p, _ in designs], chunksize=16)
        ev_by_block = {b: [] for b in blocks}
        for (b, p, src), (_, m) in zip(designs, sampled):
            if m is not None:
                ev_by_block[b].append((p, m, src))
        for (b,), samples in ((c, gpool[c]) for c in singles):
            ev_by_block[b] += [(d[0][1], m, "generator") for d, m in samples]
        runs = run_designs(Path(args.runs))
        for b, p, m, src in runs:
            if b in ev_by_block:
                ev_by_block[b].append((p, m, "run"))
        log("evidence designs per block:", {b: len(v) for b, v in ev_by_block.items()},
            f"(grid {sum(s == 'grid' for *_, s in designs)}, uniform {args.samples}/block, runs {len(runs)})")

        # 3. candidates
        stats = {k: 0 for k in ("attempts", "dc_or_sim_failure", "too_quiet", "too_few_eligible_metrics",
                                "calibration_capped", "excluded_default_passes", "self_check_failed",
                                "start_chain_pool_passes", "start_chain_evidence_passes",
                                "start_chain_search_passes", "category_full", "local_search_sims")}
        found = {k: [] for k in QUOTAS}
        while any(len(found[k]) < q for k, q in QUOTAS.items()) and stats["attempts"] < args.max_attempts:
            stats["attempts"] += 1
            want = rng.choice([k for k, q in QUOTAS.items() if len(found[k]) < q])
            chain = rng.choice([c for c in singles if c != START]) if want == "B" else rng.choice(doubles)
            design = generator_design(rng, list(chain))
            rep = simulate(design)
            if not rep.dc_ok or rep.errors:
                stats["dc_or_sim_failure"] += 1
                continue
            if rep.metrics["out_pk_v"] < OUT_PK_MIN:
                stats["too_quiet"] += 1
                continue
            eligible = [n for n in METRICS if spreads[chain][n]["ok"] and meaningful(n, rep.metrics)]
            if len(eligible) < 3:
                stats["too_few_eligible_metrics"] += 1
                continue
            names = sorted(rng.sample(eligible, min(rng.choice([3, 4]), len(eligible))), key=METRICS.index)
            targets, calib = calibrate(names, rep.metrics, gpool[chain], draws[chain])
            if calib["capped"]:
                stats["calibration_capped"] += 1
                continue
            if passes(default_metrics, targets):
                stats["excluded_default_passes"] += 1
                continue
            if not passes(simulate(design).metrics, targets):
                stats["self_check_failed"] += 1
                continue
            ev = evidence(gpool, singles, targets)
            if ev["start_chain"][1] > 0:
                stats["start_chain_pool_passes"] += 1
                continue
            ep = evidence_passes(ev_by_block, targets)
            if ep[START[0]] > 0:
                stats["start_chain_evidence_passes"] += 1
                continue
            tid = f"cand{stats['attempts']}"
            search = {START[0]: search_block(pool, START[0], ev_by_block, targets, tid)}
            stats["local_search_sims"] += search[START[0]]["sims"]
            if search[START[0]]["found"] is not None:
                stats["start_chain_search_passes"] += 1
                log(f"  rejected ({' -> '.join(chain)}): od_ts808 reachable by local search")
                continue
            passing = {b for b, k in ep.items() if k > 0}
            if len(chain) == 2 and not passing:           # C candidate: every other block must fail too
                for b in blocks:
                    if b != START[0]:
                        search[b] = search_block(pool, b, ev_by_block, targets, tid)
                        stats["local_search_sims"] += search[b]["sims"]
                        if search[b]["found"] is not None:
                            passing.add(b)
                            break
            cat = classify(chain, passing)
            if len(found[cat]) >= QUOTAS[cat]:
                stats["category_full"] += 1
                continue
            found[cat].append({"chain": chain, "design": design, "metrics": rep.metrics, "targets": targets,
                               "evidence": ev, "calibration": calib, "hit_rates": hit_rates(gpool, draws, targets),
                               "reachability": {"evidence_passes": ep, "local_search": search,
                                                "passing_single_blocks": sorted(passing)}})
            log(f"target {cat} #{len(found[cat])} on {' -> '.join(chain)}: {names} factor {calib['factor']} "
                f"hit {calib['hit_rate']:.3f}; evidence passes {ep}; passing single blocks {sorted(passing)}")
            log("  stats:", stats)

    rows, solutions = [], {}
    n = 0
    for cat in ("B", "C"):
        for t in found[cat]:
            n += 1
            tid = f"G{n:02d}"
            c = t["calibration"]
            rows.append({"id": tid, "source": "generated", "category": cat, "label": f"generated target {tid}",
                         "targets": t["targets"], "evidence": t["evidence"],
                         "calibration": {"factor": c["factor"], "hit_rate": c["hit_rate"],
                                         "hit_rate_factor_1": c["hit_rate_factor_1"], "capped": c["capped"]},
                         "reachability": t["reachability"]})
            solutions[tid] = {"chain": [{"block_id": b, "params": p} for b, p in t["design"]], "metrics": t["metrics"],
                              "calibration": {**c, "chain": " -> ".join(t["chain"])}, "hit_rates_by_chain": t["hit_rates"]}
    for r in rows:
        TargetSpec(goal_text=r["label"], targets=[MetricTarget(**t) for t in r["targets"]])
    header = {
        "version": VERSION, "seed": args.seed, "git_commit": git_commit(),
        "generator_sha256": {f: hashlib.sha256((REPO_ROOT / f).read_bytes()).hexdigest() for f in
                             ("scripts/make_benchmark_v2.py", "scripts/make_benchmarks.py", "scripts/reachability.py")},
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_files": [describe(p).model_dump() for p in model_paths()],
        "start_chain": list(START),
        "rules": {"generator": "scripts/make_benchmarks.py functions unchanged (v1 floors, eligibility, calibration)",
                  "draws_per_chain": args.draws_per_chain, "quotas": QUOTAS,
                  "calibration": f"smallest factor in {list(FACTORS)} with hit rate >= {TARGET_HIT} on the solution's chain",
                  "floors": f"solution out_pk_v >= {OUT_PK_MIN} V; thd_pct only if THD >= {THD_MIN:.2g} %; "
                            "even_odd only if THD >= 1 %",
                  "reachability": f"rejected if any od_ts808 design passes: corner grid, {args.samples} uniform "
                                  "full-range samples per block, generator pool, single-block designs from "
                                  f"{args.runs}, local search ({STARTS} starts x <= {SEARCH_SIMS} sims); C also "
                                  "requires every other single block to fail the same check"},
        "stats": {**stats, "evidence_designs": {b: len(v) for b, v in ev_by_block.items()},
                  "seconds": round(time.time() - t0)},
        "categories": {c: sum(r["category"] == c for r in rows) for c in "BC"},
    }
    args.out.mkdir(exist_ok=True)
    (args.out / f"{VERSION}.yaml").write_text(yaml.safe_dump({"header": header, "targets": rows}, sort_keys=False,
                                                             allow_unicode=True), encoding="utf-8", newline="\n")
    (args.out / f"{VERSION}_solutions.yaml").write_text(
        "# HIDDEN SOLUTIONS: for analysis only. No planner, baseline or runner may read this file\n"
        "# (except random_fixed_topology_oracle, which reads only the chain).\n" +
        yaml.safe_dump(solutions, sort_keys=False), encoding="utf-8", newline="\n")
    write_report(args.out, header, rows)
    log("done:", header["categories"], stats)
    return 0 if all(len(found[k]) == q for k, q in QUOTAS.items()) else 2


def write_report(out: Path, header: dict, rows: list) -> None:
    L = [f"# Benchmark set {VERSION}: generation report (topology-requiring targets)", "",
         f"Seed {header['seed']}, commit `{header['git_commit'][:10]}`, generated {header['generated_at']}, "
         f"{header['stats']['seconds']} s. Categories: {header['categories']}.", "",
         "Rules: " + "; ".join(f"**{k}**: {v}" for k, v in header["rules"].items()), "",
         "Generation statistics: " + ", ".join(f"{k} {v}" for k, v in header["stats"].items()), "",
         "| Id | Cat. | Targets | Factor | Hit rate (at factor 1) | od_ts808 evidence / search | Other single blocks |",
         "|---|---|---|---|---|---|---|"]
    for r in rows:
        c, rc = r["calibration"], r["reachability"]
        tg = "; ".join(f"{t['name']} {'' if t['lo'] is None else f'{t['lo']:g}'}–{'' if t['hi'] is None else f'{t['hi']:g}'}"
                       for t in r["targets"])
        s0 = rc["local_search"][START[0]]
        others = ", ".join(f"{b}: {k} pass" + (f", search {rc['local_search'][b]['sims']} sims "
                                                f"{'found' if rc['local_search'][b]['found'] else 'none'}"
                                                if b in rc["local_search"] else "")
                           for b, k in rc["evidence_passes"].items() if b != START[0])
        L.append(f"| {r['id']} | {r['category']} | {tg} | {c['factor']:g} | {c['hit_rate']:.3f} ({c['hit_rate_factor_1']:.3f}) | "
                 f"0 pass; search {s0['sims']} sims, best score {s0['best_score']} | {others} |")
    (out / f"{VERSION}_report.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
