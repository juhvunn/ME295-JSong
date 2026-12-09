"""F8: package the run records the paper's tables and figures are computed from (no LLM calls).

Writes one xz-compressed tar per run set into repro/runs/ (committed; each well under GitHub's 50 MB warning)
and a manifest repro/runs_manifest.csv (archive, path, bytes, sha256 of every run file). The tars are
deterministic (sorted names, fixed mtime/owner), so packaging the same files again gives the same bytes.
Only RunRecord JSON files are packaged (no netlists, logs or audio). FakeLLM runs (fake-*) are never included.

Sets (paths relative to the repo):
  v1_batch_s     runs/bench/v1/*/              batch S LLM runs + random baselines, restricted knob range
  v1_full_knobs  runs/bench/v1_full_knobs/*/   random baselines, full knob range
  v1_targeted    runs/bench/v1_targeted/*/     targeted set: agent, one-shot LLM
  v2             runs/bench/v2/*/              benchmark v2: all six methods
  sessions       runs/<id>.json                human-review sessions 1 and 2 and the illustrative example

Usage:
  python -m scripts.package_runs                build the archives and the manifest
  python -m scripts.package_runs --extract      unpack into runs/ (checks every SHA-256; never overwrites a
                                                file that differs; identical files are left as they are)
  python -m scripts.package_runs --verify       check local runs/ files against the manifest
"""
import argparse
import csv
import hashlib
import io
import lzma
import sys
import tarfile
from pathlib import Path

from pedal_agent.config import REPO_ROOT

OUT = REPO_ROOT / "repro" / "runs"
MANIFEST = REPO_ROOT / "repro" / "runs_manifest.csv"
SESSION_RUNS = ("20261201-223410-i-want-a-warm-f237", "20261201-223752-i-m-looking-for-8957",
                "20261201-224041-i-want-a-thick-b810", "20261203-205441-i-want-something-a-1f20",
                "20261206-023414-i-want-a-nasty-01bb", "20261206-024640-i-want-my-guitar-8203",
                "20261206-025031-i-want-a-smooth-d922", "example-jazz-christmas")
SETS = {"v1_batch_s": "runs/bench/v1", "v1_full_knobs": "runs/bench/v1_full_knobs",
        "v1_targeted": "runs/bench/v1_targeted", "v2": "runs/bench/v2"}


def files_of(name: str, root: Path = REPO_ROOT) -> list[Path]:
    if name == "sessions":
        return [root / "runs" / f"{rid}.json" for rid in SESSION_RUNS]
    base = root / SETS[name]
    return sorted(p for p in base.glob("*/*.json") if not p.name.startswith("fake-"))


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build(root: Path = REPO_ROOT) -> list[dict]:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in [*SETS, "sessions"]:
        files = files_of(name, root)
        missing = [p for p in files if not p.exists()]
        if missing:
            sys.exit(f"{name}: missing {missing[:3]}")
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
            for p in files:
                data = p.read_bytes()
                rel = p.relative_to(root).as_posix()
                info = tarfile.TarInfo(rel)
                info.size, info.mtime, info.mode, info.uid, info.gid, info.uname, info.gname = \
                    len(data), 0, 0o644, 0, 0, "", ""
                tar.addfile(info, io.BytesIO(data))
                rows.append({"archive": f"{name}.tar.xz", "path": rel, "bytes": len(data), "sha256": sha256(data)})
        xz = lzma.compress(buf.getvalue(), preset=6)
        (OUT / f"{name}.tar.xz").write_bytes(xz)
        print(f"{name}: {len(files)} files, {buf.tell() / 1e6:.1f} MB -> {len(xz) / 1e6:.1f} MB, "
              f"sha256 {sha256(xz)}", flush=True)
    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["archive", "path", "bytes", "sha256"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def manifest() -> dict[str, dict]:
    with MANIFEST.open(encoding="utf-8") as f:
        return {r["path"]: r for r in csv.DictReader(f)}


def extract(root: Path = REPO_ROOT) -> dict:
    man, done = manifest(), {"written": 0, "identical": 0, "conflict": []}
    for xz in sorted(OUT.glob("*.tar.xz")):
        with tarfile.open(fileobj=io.BytesIO(lzma.decompress(xz.read_bytes())), mode="r") as tar:
            for m in tar.getmembers():
                if not m.isfile() or m.name not in man or ".." in Path(m.name).parts or Path(m.name).is_absolute():
                    sys.exit(f"{xz.name}: unexpected member {m.name!r}")
                data = tar.extractfile(m).read()
                if sha256(data) != man[m.name]["sha256"]:
                    sys.exit(f"{xz.name}: {m.name} does not match the manifest")
                dest = root / m.name
                if dest.exists():
                    if sha256(dest.read_bytes()) == man[m.name]["sha256"]:
                        done["identical"] += 1
                    else:
                        done["conflict"].append(m.name)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                done["written"] += 1
    return done


def verify(root: Path = REPO_ROOT) -> dict:
    bad = [p for p, r in manifest().items()
           if not (root / p).exists() or sha256((root / p).read_bytes()) != r["sha256"]]
    return {"files": len(manifest()), "missing_or_different": bad}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--extract", action="store_true")
    g.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    if args.extract:
        d = extract()
        print(f"written {d['written']}, already identical {d['identical']}, conflicts {len(d['conflict'])}")
        for c in d["conflict"]:
            print("  conflict (local file differs, left unchanged):", c)
        return 1 if d["conflict"] else 0
    if args.verify:
        d = verify()
        print(f"{d['files']} files in the manifest; missing or different: {len(d['missing_or_different'])}")
        return 1 if d["missing_or_different"] else 0
    rows = build()
    print(f"manifest: {len(rows)} files, {sum(r['bytes'] for r in rows) / 1e6:.1f} MB of JSON")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
