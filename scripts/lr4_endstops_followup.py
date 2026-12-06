"""F3 end-stop follow-ups to LR4 Task 1 (docs/results/lr4_endstops.md, section 1d). No LLM calls.

Analysis-only render override: `pedal_agent.checker.render` is replaced inside this script's worker processes;
blocks/*/block.yaml, pedal_agent/build.py, the Checker's metrics and the evaluated agent are unchanged.
Designs: the 237 distinct passing designs with a knob at an end stop (scripts.lr4_endstops.sensitivity_jobs,
same run files and definitions as LR4 Task 1).

A  Realistic pot end resistance. build.render floors every pot leg at R_MIN = 1 ohm (ideal pot). Here the
   floor is the pot's maximum residual resistance from a manufacturer specification instead:
   Taiwan Alpha Electronic, specification SP08120136 (RV16A01F-20-17K, 16 mm rotary pot), section 2.3
   "Residual resistance, terminal 1~2 / 2~3": R <= 20 k: 10 ohm max; 20 k < R <= 100 k: 20 ohm max;
   100 k < R <= 1 M: 50 ohm max (the same table is in SP26030164, RV16A01F-10-20R-B10K-3).
   Every pot leg below that value is raised to it; legs above it are unchanged. Each design is simulated once.
B  TS-808 drive pot (R19, 500 k rheostat) at 1 M and 2 M: every design with od_ts808 drive = 1, simulated at
   drive = 1 and drive = 0.95 with R19 = 500 k (reference, as rendered by build.py), 1 M and 2 M
   (residual floor 1 ohm, as build.py).

Outputs (results/lr4/, gitignored): endstops_followup.json, endstops_followup_A.csv, endstops_followup_B.csv.
Usage: python -m scripts.lr4_endstops_followup [--workers 2]
"""
import argparse
import csv
import json
import time
from multiprocessing import Pool

from pedal_agent import build
from pedal_agent.schemas import BlockInstance, Candidate, TargetSpec
from scripts.lr4_endstops import OUT, failing, frac, sensitivity_jobs

SOURCE = ("Taiwan Alpha Electronic Co., specification SP08120136 (part RV16A01F-20-17K), section 2.3 "
          "residual resistance, terminals 1-2 / 2-3")
DRIVE_VALUES = ("500k", "1Meg", "2Meg")


def residual_ohms(r_total: float) -> float:
    """Maximum residual (end) resistance per the Alpha table (section 2.3)."""
    if r_total <= 20e3:
        return 10.0
    if r_total <= 100e3:
        return 20.0
    if r_total <= 1e6:
        return 50.0
    raise ValueError(f"no residual-resistance value for {r_total:g} ohm (table ends at 1 M)")


def render_variant(block_id, overrides=None, *, end_model="ideal", drive_r_total=None):
    """build.render with two analysis-only changes: the pot-leg floor (end_model "ideal" = build.R_MIN,
    "alpha" = residual_ohms(r_total)) and, for od_ts808, the drive pot's total resistance."""
    d, meta = build.load_block(block_id)
    meta = json.loads(json.dumps(meta))
    if drive_r_total and block_id == "od_ts808":
        meta["params"]["drive"]["r_total"] = drive_r_total
    vals = {k: p.get("default", p.get("value")) for k, p in meta["params"].items()}
    vals.update(overrides or {})
    ctx = dict(meta["models"])
    for name, p in meta["params"].items():
        v = vals[name]
        if p["type"] == "pot":
            x = 1.0 - float(v) if p.get("invert") else float(v)
            rt, f = build.parse_value(p["r_total"]), build.taper(x, p["taper"])
            floor = residual_ohms(rt) if end_model == "alpha" else build.R_MIN
            des = p["designator"]
            if p["mode"] == "rheostat":
                ctx[des] = f"{max(rt * f, floor):.6g}"
            else:
                ctx[des + "A"] = f"{max(rt * f, floor):.6g}"
                ctx[des + "B"] = f"{max(rt * (1 - f), floor):.6g}"
        elif p["type"] == "choice":
            if v not in p["choices"]:
                raise ValueError(f"{name}={v} not in {p['choices']}")
            ctx[name] = v
        else:
            ctx[name] = f"{build.parse_value(v):.6g}"
    from jinja2 import Environment, FileSystemLoader, StrictUndefined
    env = Environment(loader=FileSystemLoader(d), undefined=StrictUndefined, keep_trailing_newline=True)
    return env.get_template(meta["template"]).render(**ctx)


def check_variant(chain, spec, **variant):
    from pedal_agent import checker
    original = checker.render
    checker.render = lambda block_id, overrides=None: render_variant(block_id, overrides, **variant)
    try:
        rep = checker.check(Candidate(chain=[BlockInstance(**b) for b in chain], rationale="F3 end-stop follow-up"),
                            TargetSpec.model_validate(spec))
    finally:
        checker.render = original
    f = failing(rep)
    return {"pass": not f and bool(rep.results), "score": rep.score, "failing": f,
            "metrics": rep.metrics, "dc_ok": rep.dc_ok}


def drive_positions(chain):
    return [i for i, b in enumerate(chain) if b["block_id"] == "od_ts808" and b["params"].get("drive") == 1.0]


def run_a(job):
    return {"key": job["key"], **check_variant(job["chain"], job["spec"], end_model="alpha")}


def run_b(job):
    out = {"key": job["key"], "rows": []}
    for pos in drive_positions(job["chain"]):
        for x in (1.0, 0.95):
            chain = json.loads(json.dumps(job["chain"]))
            chain[pos]["params"]["drive"] = x
            for rt in DRIVE_VALUES:
                out["rows"].append({"position": pos, "drive": x, "r19": rt,
                                    **check_variant(chain, job["spec"], drive_r_total=rt)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    jobs = sensitivity_jobs()
    b_jobs = [j for j in jobs if drive_positions(j["chain"])]
    print(f"A: {len(jobs)} end-stop designs, 1 simulation each; B: {len(b_jobs)} designs with od_ts808 drive = 1, "
          f"{sum(len(drive_positions(j['chain'])) for j in b_jobs) * 2 * len(DRIVE_VALUES)} simulations")
    with Pool(args.workers) as pool:
        a = {r["key"]: r for r in pool.map(run_a, jobs)}
        b = {r["key"]: r for r in pool.map(run_b, b_jobs)}
    a_rows, b_rows = [], []
    for j in jobs:
        r = a[j["key"]]
        knobs = ";".join(f"{bid}.{k}={v:g}" for _, bid, k, v in j["ends"])
        a_rows.append({"target": j["target"], "found_by": ";".join(sorted({x.split(":")[0] for x in j["found_by"]})),
                       "end_knobs": knobs, "pass_alpha_end_resistance": r["pass"], "score": r["score"],
                       "failing": ";".join(r["failing"])})
    for n, j in enumerate(b_jobs):
        for r in b[j["key"]]["rows"]:
            b_rows.append({"design": n, "target": j["target"], "found_by": ";".join(sorted({x.split(":")[0] for x in j["found_by"]})),
                           "position": r["position"], "drive": r["drive"], "r19": r["r19"], "pass": r["pass"],
                           "score": r["score"], "failing": ";".join(r["failing"]),
                           "gain_1k_db": r["metrics"].get("gain_1k_db"), "ac_peak_db": r["metrics"].get("ac_peak_db")})
    per_knob = {}
    for row in a_rows:
        for kn in row["end_knobs"].split(";"):
            pk = per_knob.setdefault(kn, [0, 0])
            pk[0] += 1
            pk[1] += row["pass_alpha_end_resistance"]
    summary = {"source": SOURCE, "residual_ohms": {"<=20k": 10, "20k-100k": 20, "100k-1M": 50},
               "A": {"designs": len(a_rows), "still_pass": frac(sum(r["pass_alpha_end_resistance"] for r in a_rows), len(a_rows)),
                     "per_end_knob_designs_pass": {k: {"designs": n, "pass": p} for k, (n, p) in sorted(per_knob.items())}},
               "B": {"designs": len(b_jobs), "by": {}}, "simulations": len(a_rows) + len(b_rows),
               "wall_s": round(time.time() - t0, 1)}
    for x in (1.0, 0.95):
        for rt in DRIVE_VALUES:
            rows = [r for r in b_rows if r["drive"] == x and r["r19"] == rt]
            summary["B"]["by"][f"drive={x:g},R19={rt}"] = frac(sum(r["pass"] for r in rows), len(rows))
    ref = {(r["design"], r["position"]): r for r in b_rows if r["drive"] == 0.95 and r["r19"] == "500k"}
    fail95 = [k for k, r in ref.items() if not r["pass"]]
    summary["B"]["fail_at_0.95_with_500k"] = len(fail95)
    for rt in DRIVE_VALUES[1:]:
        rescued = sum(1 for r in b_rows if r["drive"] == 0.95 and r["r19"] == rt and r["pass"]
                      and (r["design"], r["position"]) in fail95)
        summary["B"][f"fail_at_0.95_500k_pass_at_0.95_{rt}"] = rescued
    for name, rows in (("A", a_rows), ("B", b_rows)):
        with open(OUT / f"endstops_followup_{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    (OUT / "endstops_followup.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
