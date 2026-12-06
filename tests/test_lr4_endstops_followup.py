"""scripts/lr4_endstops_followup.py: the analysis-only render override reproduces build.render exactly when
nothing is changed, and applies the residual-resistance floor and the drive pot value only where intended."""
import pytest

from pedal_agent import build
from scripts import lr4_endstops_followup as F

CASES = [("od_ts808", {"drive": 1.0, "tone": 1.0, "level": 0.0}), ("od_ts808", {}),
         ("dist_distplus", {"gain": 1.0, "level": 1.0}), ("fuzz_ff_si", {"fuzz": 1.0, "volume": 0.0})]


@pytest.mark.parametrize("block_id,ov", CASES)
def test_ideal_variant_is_build_render(block_id, ov):
    assert F.render_variant(block_id, ov) == build.render(block_id, ov)
    assert F.render_variant(block_id, ov, drive_r_total="500k") == build.render(block_id, ov)


def test_residual_table():
    assert [F.residual_ohms(x) for x in (1e3, 20e3, 20.1e3, 100e3, 500e3, 1e6)] == [10, 10, 20, 20, 50, 50]
    with pytest.raises(ValueError):
        F.residual_ohms(2e6)


def test_alpha_floor_only_changes_shorted_legs():
    ideal = F.render_variant("od_ts808", {"tone": 1.0, "drive": 0.5}).splitlines()
    alpha = F.render_variant("od_ts808", {"tone": 1.0, "drive": 0.5}, end_model="alpha").splitlines()
    changed = [(a, b) for a, b in zip(ideal, alpha) if a != b]
    assert len(changed) == 1 and changed[0][0].split()[3] == "1" and changed[0][1].split()[3] == "10"


def test_drive_pot_value():
    one = F.render_variant("od_ts808", {"drive": 1.0}, drive_r_total="1Meg")
    assert any(l.split()[3] == "1e+06" for l in one.splitlines() if l.upper().startswith("R19"))
    assert F.render_variant("dist_distplus", {}, drive_r_total="1Meg") == build.render("dist_distplus", {})
