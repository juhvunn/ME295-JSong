"""T5 A/B listening: level scaling of a pair (normalized = same RMS; not normalized = one common factor)."""
import numpy as np

from scripts import ab_listening as AB


def test_normalized_pair_has_equal_rms_and_louder_peak_at_target():
    t = np.linspace(0, 1, 4800, endpoint=False)
    a = 0.05 * np.sin(2 * np.pi * 110 * t)
    b = 0.5 * np.sign(np.sin(2 * np.pi * 110 * t))            # square: lower crest factor, 20 dB louder
    x, y = AB.scale_pair(a, b, 0.9, normalized=True)
    assert np.isclose(AB.rms(x), AB.rms(y))
    assert np.isclose(max(np.abs(x).max(), np.abs(y).max()), 0.9)


def test_not_normalized_pair_keeps_the_real_level_difference():
    t = np.linspace(0, 1, 4800, endpoint=False)
    a = 0.05 * np.sin(2 * np.pi * 110 * t)
    b = 0.5 * np.sin(2 * np.pi * 220 * t)
    x, y = AB.scale_pair(a, b, 0.9, normalized=False)
    assert np.isclose(AB.db(AB.rms(y) / AB.rms(x)), AB.db(AB.rms(b) / AB.rms(a)))
    assert np.isclose(np.abs(y).max(), 0.9)


def test_pairs_are_same_chain_value_only_steps_of_accepted_runs():
    """The three chosen pairs: same block chain, different values, both simulated, run accepted."""
    from pedal_agent.config import REPO_ROOT
    from pedal_agent.schemas import RunRecord
    import pytest
    for name, path, na, nb in AB.PAIRS:
        p = REPO_ROOT / path
        if not p.exists():
            pytest.skip("run files not extracted")
        run = RunRecord.model_validate_json(p.read_text(encoding="utf-8"))
        s = {x.n: x for x in run.steps}
        a, b = s[na].candidate.chain, s[nb].candidate.chain
        assert run.status == "accepted" and s[na].report and s[nb].report
        assert [k.block_id for k in a] == [k.block_id for k in b]
        assert [k.params for k in a] != [k.params for k in b]
