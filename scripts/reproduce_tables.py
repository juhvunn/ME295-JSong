"""F8: regenerate every committed result table and figure from the run records and compare with docs/results/.
No LLM calls. Needs the run files in runs/ (a fresh clone: `python -m scripts.package_runs --extract` first).

Each job runs the same script that made the committed files, into a temporary folder, then compares:
- CSV and JSON files: exact text (line endings normalized);
- Markdown: exact text after normalizing line endings, path separators and the line naming the input folders
  (it lists the folders given on the command line, e.g. `runs\\bench\\v2` vs the three method folders);
- PNG: SHA-256; a different PNG is reported as a warning, not a failure (font rendering and matplotlib
  versions change pixels without changing numbers; the numbers behind each figure are in a compared CSV).

Default jobs read run files only (a few minutes). `--with-sims` adds the two end-stop jobs that re-simulate
designs with ngspice (lr4_endstops 1c: 1,554 simulations; F3 follow-up: 555; about 12 min on 2 workers on 2026-12-08); without
it, only the parts of lr4_endstops that read run files (1a, 1b: design_level.csv) are compared.

Not covered (stated in docs/reproducibility.md): docs/results/final_design_step.md (its counts were taken over
all 4,050 run files in runs/ on 2026-12-02, before v2 existed; the scan script prints, writes no table) and
benchmark generation (scripts.make_benchmarks, scripts.make_benchmark_v2: committed benchmark files).

Usage: python -m scripts.reproduce_tables [--with-sims] [--only NAME ...] [--keep DIR]
Exit code 0 when every compared table matches.
"""
import argparse
import hashlib
import re
import shutil
import tempfile
import time
from pathlib import Path

from pedal_agent.config import REPO_ROOT

D = REPO_ROOT / "docs" / "results"
V2_RANDOM = ["runs/bench/v2/random_catalog", "runs/bench/v2/random_fixed_topology",
             "runs/bench/v2/random_fixed_topology_oracle"]
SESSION2 = ["runs/20261203-205441-i-want-something-a-1f20.json", "runs/20261206-023414-i-want-a-nasty-01bb.json",
            "runs/20261206-024640-i-want-my-guitar-8203.json", "runs/20261206-025031-i-want-a-smooth-d922.json"]
SUMMARY_FILES = {"summary.md": "summary.md", "per_target.csv": "per_target.csv",
                 "success_vs_sims.csv": "success_vs_sims.csv", "success_vs_sims.png": "success_vs_sims.png"}


def summarize(args, folder, extra=()):
    from scripts import summarize_benchmark as S

    def run(out):
        assert S.main([*args, "--out", str(out)]) == 0
    files = dict(SUMMARY_FILES)
    for f in extra:
        files[f] = f
    if (D / folder / "success_vs_sims_subset.png").exists():
        files["success_vs_sims_subset.png"] = "success_vs_sims_subset.png"
    return run, {D / folder / committed: new for committed, new in files.items()}


def budget_v1():
    from scripts import final_budget_curves as F

    def run(out):
        assert F.main(["--out", str(out)]) == 0
    m = {D / "final_budget_curves" / c: n for c, n in (("curves.csv", "curves.csv"),
                                                       ("first_proposal.csv", "first_proposal.csv"),
                                                       ("tables.md", "summary.md"))}
    for v in ("batch_s", "targeted", "full_set"):
        for r in ("restricted", "full"):
            m[D / "final_budget_curves" / f"curves_{v}_{r}.png"] = f"curves_{v}_{r}.png"
    return run, m


def budget_v2():
    from scripts import final_budget_curves as F

    def run(out):
        assert F.main(["--set", "v2", "--out", str(out)]) == 0
    return run, {D / "final_budget_curves" / c: n for c, n in (
        ("curves_v2.csv", "curves.csv"), ("first_proposal_v2.csv", "first_proposal.csv"),
        ("tables_v2.md", "summary.md"), ("curves_v2.png", "curves_v2.png"), ("paper_v2.png", "paper_v2.png"))}


def reliability():
    from scripts import final_reliability as F

    def run(out):
        assert F.main(["--out", str(out)]) == 0
    return run, {D / "final_reliability" / "reliability.csv": "reliability.csv"}


def review_s2():
    from scripts import review_rounds_response as RR
    from scripts import review_summary as R

    def run(out):
        assert R.main([str(REPO_ROOT / p) for p in SESSION2] + ["--out", str(out)]) == 0
        assert RR.main([str(REPO_ROOT / SESSION2[1]), "--out", str(out / "p5_rounds.csv")]) == 0
    return run, {D / "lr4_review_s2" / f: f for f in ("summary.md", "runs.csv", "review1_targets.csv",
                                                      "review2_rounds.csv", "p5_rounds.csv")}


def endstops(with_sims: bool):
    from scripts import lr4_endstops as L

    def run(out):
        L.OUT = out
        assert L.main([] if with_sims else ["--skip-sims"]) == 0
    m = {D / "lr4_endstops" / "design_level.csv": "endstops_design_level.csv"}
    if with_sims:
        m[D / "lr4_endstops" / "method_chain.csv"] = "endstops_method_chain.csv"
    return run, m


def endstops_followup():
    from scripts import lr4_endstops_followup as F

    def run(out):
        F.OUT = out
        assert F.main(["--workers", "2"]) == 0
    return run, {D / "lr4_endstops" / c: n for c, n in (("followup_end_resistance.csv", "endstops_followup_A.csv"),
                                                        ("followup_drive_pot.csv", "endstops_followup_B.csv"))}


def jobs(with_sims: bool) -> dict:
    j = {
        "batch_s_original_labels": summarize(["runs/bench/v1"], "batch_s_original_labels"),
        "batch_s_checked_labels": summarize(["runs/bench/v1", "--labels", "checked"], "batch_s_checked_labels"),
        "random_full_knobs_original_labels": summarize(["runs/bench/v1_full_knobs"], "random_full_knobs_original_labels"),
        "random_full_knobs_checked_labels": summarize(["runs/bench/v1_full_knobs", "--labels", "checked"],
                                                      "random_full_knobs_checked_labels"),
        "targeted_checked_labels": summarize(["runs/bench/v1_targeted", "runs/bench/v1_full_knobs", "--labels", "checked"],
                                             "targeted_checked_labels"),
        "v2_random_baselines": summarize([*V2_RANDOM, "--set", "v2"], "v2_random_baselines", ("solution_chain.csv",)),
        "v2_llm_methods": summarize(["runs/bench/v2", "--set", "v2"], "v2_llm_methods", ("solution_chain.csv",)),
        "final_budget_curves_v1": budget_v1(),
        "final_budget_curves_v2": budget_v2(),
        "final_reliability": reliability(),
        "lr4_review_s2": review_s2(),
        "lr4_endstops": endstops(with_sims),
    }
    if with_sims:
        j["lr4_endstops_followup"] = endstops_followup()
    return j




def norm_md(text: str) -> str:
    lines = []
    for line in text.replace("\r\n", "\n").replace("\\", "/").split("\n"):
        line = re.sub(r"^(\d+ finished runs from ).*?(; methods:)", r"\1<inputs>\2", line)
        line = re.sub(r"(Inputs: ).*?(\.$)", r"\1<inputs>\2", line)
        lines.append(line)
    return "\n".join(lines)


def compare(committed: Path, new: Path) -> str:
    if not new.exists():
        return "MISSING"
    if committed.suffix == ".png":
        return "same" if hashlib.sha256(committed.read_bytes()).digest() == hashlib.sha256(new.read_bytes()).digest() \
            else "png-differs"
    a, b = committed.read_text(encoding="utf-8"), new.read_text(encoding="utf-8")
    if committed.suffix == ".md":
        return "same" if norm_md(a) == norm_md(b) else "DIFFERS"
    return "same" if a.replace("\r\n", "\n") == b.replace("\r\n", "\n") else "DIFFERS"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-sims", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--keep", type=Path, help="keep the regenerated files in this folder")
    args = ap.parse_args(argv)
    import os
    os.chdir(REPO_ROOT)                                       # the summaries are given relative run folders
    missing = [p for p in ("runs/bench/v1", "runs/bench/v1_full_knobs", "runs/bench/v1_targeted", "runs/bench/v2",
                           *SESSION2) if not (REPO_ROOT / p).exists()]
    if missing:
        print("run files missing (run `python -m scripts.package_runs --extract` first):", missing)
        return 2
    base = Path(tempfile.mkdtemp(prefix="reproduce_"))
    results, failed = [], 0
    for name, (run, files) in jobs(args.with_sims).items():
        if args.only and name not in args.only:
            continue
        out = base / name
        out.mkdir()
        t0 = time.time()
        run(out)
        for committed, new in files.items():
            status = compare(committed, out / new)
            failed += status in ("DIFFERS", "MISSING")
            results.append((name, committed.relative_to(REPO_ROOT).as_posix(), status))
        print(f"{name}: {time.time() - t0:.0f} s, " + ", ".join(f"{Path(c).name} {s}" for n, c, s in results
                                                                  if n == name), flush=True)
    print()
    print("| Job | Committed file | Result |\n|---|---|---|")
    for n, c, s in results:
        print(f"| {n} | {c} | {s} |")
    n_png = sum(s == "png-differs" for *_, s in results)
    print(f"\n{len(results)} files compared: {sum(s == 'same' for *_, s in results)} same, {failed} differ or "
          f"missing (tables), {n_png} PNG with different bytes (warning only).")
    if args.keep:
        shutil.copytree(base, args.keep, dirs_exist_ok=True)
    shutil.rmtree(base, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
