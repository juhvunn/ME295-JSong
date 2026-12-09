"""T5 exploratory A/B prep (no session data is collected): for three accepted runs, render two simulated steps with
the same block chain that differ only in knob/component values, through audio/demo1_di.wav, into
docs/results/ab_listening/.

Rendering is the dashboard's (pedal_agent.audio: load_clip, design_netlist, simulate, the same interpolation and
oversample setting); pedal_agent/audio.py itself is not changed. The run files are only read.

Per pair two versions of each step:
- normalized:      A and B scaled to the same RMS level; the common factor puts the louder peak at out_dbfs.
                   Loudness differences are removed, so only the tone differs.
- not_normalized:  A and B scaled by ONE common factor (volts to full scale), chosen so the louder of the two peaks
                   sits at out_dbfs. The real output-level difference of the circuit is kept.
plus dry.wav (the clip as fed to the pickup model, peak at out_dbfs) and levels.csv with the measured volts.

Usage: python -m scripts.ab_listening
"""
import csv
import io
import time
from pathlib import Path

import numpy as np

from pedal_agent import audio as A
from pedal_agent.config import REPO_ROOT
from pedal_agent.schemas import RunRecord
from pedal_agent.tools.simulate import read_wrdata, simulate

OUT = REPO_ROOT / "docs" / "results" / "ab_listening"
CLIP = REPO_ROOT / "audio" / "demo1_di.wav"
PAIRS = [("1_ts808", "runs/20261203-205441-i-want-something-a-1f20.json", 3, 11),
         ("2_distplus", "runs/20261201-223752-i-m-looking-for-8957.json", 5, 6),
         ("3_fuzzface", "runs/20261201-224041-i-want-a-thick-b810.json", 3, 6)]


def db(x: float) -> float:
    return 20 * np.log10(x)


def rms(y: np.ndarray) -> float:
    return float(np.sqrt(np.mean(y ** 2)))


def scale_pair(a: np.ndarray, b: np.ndarray, peak: float, normalized: bool) -> tuple[np.ndarray, np.ndarray]:
    """normalized: both to the same RMS, the louder peak at `peak`; else one common factor, louder peak at `peak`."""
    if normalized:
        a, b = a / rms(a), b / rms(b)
    g = peak / max(np.abs(a).max(), np.abs(b).max())
    return a * g, b * g


def render(cand, fs: int, x: np.ndarray) -> tuple[np.ndarray, float]:
    """Output volts on the clip's sample grid (DC removed) and the render time; same steps as audio.render_clip."""
    k = A.oversample()
    buf = io.StringIO()
    np.savetxt(buf, np.c_[np.arange(len(x)) / fs, x], fmt="%.9g")
    t0 = time.perf_counter()
    r = simulate(A.design_netlist(cand, fs, len(x), k), clip=buf.getvalue(), timeout_s=A.cfg()["timeout_s"])
    s = time.perf_counter() - t0
    if not r.ok or not (r.run_dir / "out.txt").exists():
        raise RuntimeError(f"ngspice failed (exit {r.returncode}, timed out {r.timed_out}); log {r.log_path}")
    ts, v = read_wrdata(r.run_dir / "out.txt", 1)
    ts, i = np.unique(ts, return_index=True)
    y = np.interp(np.arange(k * len(x)) / (k * fs), ts, v[i, 0])
    if k > 1:
        y = A.resample_poly(y, 1, k)
    return y - y.mean(), s


def main(argv=None) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fs, x = A.load_clip(CLIP)
    peak = 10 ** (A.cfg()["out_dbfs"] / 20)
    A.write_wav(OUT / "dry.wav", fs, x / np.abs(x).max() * peak)
    rows = []
    for name, path, na, nb in PAIRS:
        run = RunRecord.model_validate_json((REPO_ROOT / path).read_text(encoding="utf-8"))
        steps = {s.n: s for s in run.steps}
        sa, sb = steps[na], steps[nb]
        ca, cb = sa.candidate.chain, sb.candidate.chain
        assert [b.block_id for b in ca] == [b.block_id for b in cb] and sa.report and sb.report, name
        assert run.status == "accepted"
        ya, ta = render(sa.candidate, fs, x)
        yb, tb = render(sb.candidate, fs, x)
        d = OUT / name
        d.mkdir(exist_ok=True)
        for normalized, tag in ((True, "normalized"), (False, "not_normalized")):
            a, b = scale_pair(ya, yb, peak, normalized)
            A.write_wav(d / f"A_step{na:02d}_{tag}.wav", fs, a)
            A.write_wav(d / f"B_step{nb:02d}_{tag}.wav", fs, b)
        for lab, s, y, t in (("A", sa, ya, ta), ("B", sb, yb, tb)):
            rows.append({"pair": name, "side": lab, "run_id": run.run_id, "step": s.n, "action": s.action,
                         "accepted_design": s.n == run.design.n,
                         "chain": " + ".join(f"{b.block_id} {b.params}" for b in s.candidate.chain),
                         "checker_pass": f"{sum(r.status == 'pass' for r in s.report.results)}/{len(s.report.results)}",
                         "clip_out_peak_v": f"{np.abs(y).max():.4g}", "clip_out_rms_v": f"{rms(y):.4g}",
                         "render_s": f"{t:.1f}"})
        print(f"{name}: A step {na} peak {np.abs(ya).max():.4g} V rms {rms(ya):.4g} V; B step {nb} peak "
              f"{np.abs(yb).max():.4g} V rms {rms(yb):.4g} V; B-A rms {db(rms(yb) / rms(ya)):+.1f} dB", flush=True)
    with (OUT / "levels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
