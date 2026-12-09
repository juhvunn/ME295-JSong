"""Frequency response of the design shown at each review #2 pause (no LLM calls, no simulation; reads RunRecords).

For each pause: the design of record (scripts.review_summary.review2, `design_step`), the Planner step that
produced it (action, title), the response peak from the CheckReport metrics (ac_peak_hz, ac_peak_db), the
small-signal gain at 20 Hz, 1, 2, 5 and 10 kHz interpolated linearly in log-frequency from the stored AC sweep
(report.plots freq_hz / mag_db), 10 kHz minus 1 kHz, and the peak-to-peak output of the stored 1 kHz test-tone
transient (report.plots v_out). Used for docs/results/lr4_review_s2.md (P5 table).

Usage: python -m scripts.review_rounds_response runs/<run id>.json [--out FILE.csv]
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

from pedal_agent.schemas import RunRecord
from scripts import review_summary as R

FREQS = (20.0, 1e3, 2e3, 5e3, 1e4)


def gain_at(plots: dict, f: float) -> float:
    return float(np.interp(np.log10(f), np.log10(plots.freq_hz), plots.mag_db))


def rows(run: RunRecord) -> list[dict]:
    _, pauses = R.review2(run)
    out = []
    for p in pauses:
        step = run.steps[p["design_step"] - 1]
        assert step.n == p["design_step"] and step.report is not None
        pl, m = step.report.plots, step.report.metrics
        g = {f: gain_at(pl, f) for f in FREQS}
        out.append({"pause": p["pause"], "design_step": step.n, "agent": step.agent, "action": step.action,
                    "change": step.title, "checker_pass": p["checker_pass"], "decision": p["decision"],
                    "peak_hz": round(m["ac_peak_hz"], 1), "peak_db": round(m["ac_peak_db"], 2),
                    **{f"gain_{int(f)}hz_db": round(v, 2) for f, v in g.items()},
                    "gain_10k_minus_1k_db": round(g[1e4] - g[1e3], 2),
                    "out_pk_pk_v": round(float(np.max(pl.v_out) - np.min(pl.v_out)), 4)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    rs = rows(RunRecord.model_validate_json(args.run.read_text(encoding="utf-8")))
    fh = args.out.open("w", newline="", encoding="utf-8") if args.out else sys.stdout
    w = csv.DictWriter(fh, fieldnames=list(rs[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    if args.out:
        fh.close()
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
