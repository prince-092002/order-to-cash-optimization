"""The pass marks and the verdict rule may not move unnoticed (defects Q-01 and Q-03)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import generate as G  # noqa: E402
import simulate as S  # noqa: E402

pytestmark = pytest.mark.meta


def test_pass_marks_match_the_requirements():
    assert (S.H1_MIN_DAYS, S.H3_MAX_RATE) == (2.0, 0.01)
    text = (ROOT / "docs" / "requirements.md").read_text(encoding="utf-8")
    assert "by at least 2.0 days" in text and "at most 1% of auto-approved orders" in text


def test_saved_verdict_follows_from_the_saved_results():
    r = pd.read_csv(ROOT / "outputs" / "scenario_results.csv")
    m = r[r.scenario == "medium"]
    assert len(m) == 30
    assert m.h1_days_saved.mean() < 2.0 and m.h3_rate.mean() > 0.01  # both tests fail
    v = pd.read_csv(ROOT / "outputs" / "hypothesis_verdict.csv").set_index(["hypothesis", "scenario"]).verdict
    assert v[("H1", "medium")] == v[("H3", "medium")] == "FAIL" and v[("RECOMMENDATION", "medium")] == "Do not pilot"


def test_rescued_count_matches_the_saved_results():
    saved = pd.read_csv(ROOT / "outputs" / "scenario_results.csv").set_index(["seed", "scenario"])
    P = G.Params()
    sim = S.Sim(P)
    for seed in range(1, 11):
        lat = G.draw_latents(seed, P)
        asis = sim.simulate(lat)
        for sc in ("low", "medium", "high"):
            assert sim.compare(asis, sim.simulate(lat, sc), sc)["n_rescued"] == saved.n_rescued[(seed, sc)], (seed, sc)
