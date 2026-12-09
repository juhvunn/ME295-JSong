"""F8 tooling: run-record archives (deterministic, SHA-256 checked, never overwrite a different local file) and the
comparison rules of scripts/reproduce_tables.py."""
import pytest

from scripts import package_runs as PR
from scripts import reproduce_tables as RT


@pytest.fixture
def mini(tmp_path, monkeypatch):
    src = tmp_path / "src"
    for rel, text in (("runs/bench/vX/agent/a.json", '{"a": 1}'), ("runs/bench/vX/agent/fake-x.json", "{}"),
                      ("runs/s1.json", '{"s": 1}')):
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text, encoding="utf-8")
    monkeypatch.setattr(PR, "OUT", tmp_path / "repro" / "runs")
    monkeypatch.setattr(PR, "MANIFEST", tmp_path / "repro" / "runs_manifest.csv")
    monkeypatch.setattr(PR, "SETS", {"vX": "runs/bench/vX"})
    monkeypatch.setattr(PR, "SESSION_RUNS", ("s1",))
    return src, tmp_path


def test_archives_are_deterministic_and_skip_fake_runs(mini):
    src, tmp = mini
    rows = PR.build(src)
    assert sorted(r["path"] for r in rows) == ["runs/bench/vX/agent/a.json", "runs/s1.json"]
    first = (PR.OUT / "vX.tar.xz").read_bytes()
    PR.build(src)
    assert (PR.OUT / "vX.tar.xz").read_bytes() == first


def test_extract_checks_and_never_overwrites(mini):
    src, tmp = mini
    PR.build(src)
    dest = tmp / "clone"
    assert PR.extract(dest) == {"written": 2, "identical": 0, "conflict": []}
    assert (dest / "runs/s1.json").read_text(encoding="utf-8") == '{"s": 1}'
    assert PR.extract(dest)["identical"] == 2
    (dest / "runs/s1.json").write_text("changed", encoding="utf-8")
    d = PR.extract(dest)
    assert d["conflict"] == ["runs/s1.json"] and (dest / "runs/s1.json").read_text(encoding="utf-8") == "changed"
    assert PR.verify(dest)["missing_or_different"] == ["runs/s1.json"]


def test_markdown_comparison_ignores_only_input_folders_and_separators(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_bytes(b"900 finished runs from `runs\\bench\\v2`; methods: x\r\n| 1 % |\r\n")      # Windows line ends
    b.write_text("900 finished runs from `runs/bench/v2/random_catalog`, `y`; methods: x\n| 1 % |\n", encoding="utf-8")
    assert RT.compare(a, b) == "same"
    b.write_text("900 finished runs from `z`; methods: x\n| 2 % |\n", encoding="utf-8")
    assert RT.compare(a, b) == "DIFFERS"
    assert RT.compare(a, tmp_path / "missing.md") == "MISSING"


def test_committed_manifest_matches_archives():
    """The committed manifest lists every archived file once, in the committed archives."""
    if not PR.MANIFEST.exists():
        pytest.skip("no manifest yet")
    man = PR.manifest()
    archives = {r["archive"] for r in man.values()}
    assert archives == {p.name for p in PR.OUT.glob("*.tar.xz")}
    assert not any(p.rsplit("/", 1)[-1].startswith("fake-") for p in man)
