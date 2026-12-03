"""F7: benchmark v2 generator rules (scripts/make_benchmark_v2.py) and the frozen v2 files. No simulations."""
import hashlib

import yaml

from pedal_agent.config import REPO_ROOT
from pedal_agent.schemas import MetricTarget, TargetSpec
from scripts import make_benchmark_v2 as V


def test_classify_rejects_start_chain_reachable_and_labels_b_or_c():
    assert V.classify(("dist_distplus",), {"od_ts808"}) is None                   # od_ts808 passes: an A target
    assert V.classify(("od_ts808",), set()) is None
    assert V.classify(("fuzz_ff_si",), set()) == "B"                              # another single block solution
    assert V.classify(("fuzz_ff_si", "od_ts808"), {"dist_distplus"}) == "B"       # 2-block, a single block passes
    assert V.classify(("fuzz_ff_si", "od_ts808"), set()) == "C"                   # no single block passes


def test_evidence_passes_counts_per_block():
    ev = {"od_ts808": [({}, {"gain_1k_db": 5.0}, "grid"), ({}, {"gain_1k_db": 50.0}, "uniform")],
          "fuzz_ff_si": [({}, {"gain_1k_db": 1.0}, "run")]}
    targets = [{"name": "gain_1k_db", "lo": 10.0, "hi": None}]
    assert V.evidence_passes(ev, targets) == {"od_ts808": 1, "fuzz_ff_si": 0}


def test_frozen_v2_set_matches_its_generator_and_rules():
    d = yaml.safe_load((REPO_ROOT / "benchmarks" / "v2.yaml").read_text(encoding="utf-8"))
    h, rows = d["header"], d["targets"]
    for f, sha in h["generator_sha256"].items():                          # produced by the committed generator
        assert hashlib.sha256((REPO_ROOT / f).read_bytes()).hexdigest() == sha, f
    assert h["categories"] == {"B": 7, "C": 8} and len(rows) == 15 and h["seed"] == 1203
    sols = yaml.safe_load((REPO_ROOT / "benchmarks" / "v2_solutions.yaml").read_text(encoding="utf-8"))
    for r in rows:
        TargetSpec(goal_text=r["label"], targets=[MetricTarget(**t) for t in r["targets"]])
        rc = r["reachability"]
        assert rc["evidence_passes"]["od_ts808"] == 0 and rc["local_search"]["od_ts808"]["found"] is None
        assert "od_ts808" not in rc["passing_single_blocks"] and r["calibration"]["hit_rate"] >= 0.05
        chain = [b["block_id"] for b in sols[r["id"]]["chain"]]
        assert V.classify(tuple(chain), set(rc["passing_single_blocks"])) == r["category"]
