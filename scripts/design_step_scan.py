"""F1 scan: runs whose best step (lowest score, what the Planner sees) fails a DC check, and runs whose design of
record (RunRecord.design: last step passing every window and the DC checks, else best) differs from it.
Reads RunRecords only (same run files as the dashboard index: runs/**, ngspice scratch skipped).

Usage: python -m scripts.design_step_scan [root]      (default root: runs/)
"""
import sys
from collections import Counter
from pathlib import Path

from dashboard.data import run_files
from pedal_agent.config import REPO_ROOT
from pedal_agent.schemas import RunRecord


def scan(root: Path | None = None) -> tuple[int, Counter, Counter]:
    """(run files read, Counter of DC-failing best steps, Counter of design != best), keyed by
    (folder, mode, stop_reason)."""
    n, dc_best, moved = 0, Counter(), Counter()
    for p in run_files(root):
        try:
            r = RunRecord.model_validate_json(p.read_text(encoding="utf-8"))
        except ValueError:
            continue                                   # not a RunRecord (e.g. a project file)
        n += 1
        if r.best is None or r.best.report is None:
            continue
        try:
            folder = p.parent.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            folder = p.parent.as_posix()
        key = (folder, r.mode, r.stop_reason)
        if not r.best.report.dc_ok:
            dc_best[key] += 1
        if r.design.n != r.best.n:
            moved[key] += 1
    return n, dc_best, moved


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    n, dc_best, moved = scan(Path(argv[0]) if argv else None)
    print(f"Run files read: {n}")
    for title, c in (("Best step fails a DC check", dc_best), ("Design step differs from best step", moved)):
        print(f"\n{title}: {sum(c.values())}\n\n| Folder | Mode | Stop reason | Runs |\n|---|---|---|---|")
        for (folder, mode, stop), k in sorted(c.items()):
            print(f"| {folder} | {mode} | {stop} | {k} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
