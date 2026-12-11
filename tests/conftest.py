"""Test plumbing: src on the path, AC markers, session fixtures, and result artifacts
(outputs/traceability.csv and uat/uat_cases.csv are written from the real results of a full run)."""
import csv
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as G  # noqa: E402
import simulate as S  # noqa: E402
from o2c_helpers import parse_requirements  # noqa: E402

OUTCOME, UAT, ITEMS, PARTIAL = {}, {}, [], {}


def pytest_configure(config):
    config.addinivalue_line("markers", "ac(*ids): acceptance criteria this test covers")
    config.addinivalue_line("markers", "inspection: design-document inspection, not executed behaviour")
    config.addinivalue_line("markers", "meta: traceability self-check, covers no AC")


def pytest_collection_modifyitems(items):
    ITEMS[:] = items


def pytest_runtest_logreport(report):
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        OUTCOME[report.nodeid] = report.outcome


@pytest.fixture(scope="session")
def P():
    return G.Params()


@pytest.fixture(scope="session")
def sim(P):
    return S.Sim(P)


@pytest.fixture(scope="session")
def lat1(P):
    return G.draw_latents(1, P)


@pytest.fixture(scope="session")
def db():
    path = ROOT / "data" / "o2c.db"
    assert path.exists(), "data/o2c.db missing: run python run_all.py once"
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    yield con
    con.close()


@pytest.fixture(scope="session")
def seed_runs(P, sim):
    """{seed: (lat, asis_result, {scenario: result})} for the 30 seeds."""
    out = {}
    for sd in range(P("seed_first"), P("seed_last") + 1):
        lat = G.draw_latents(sd, P)
        out[sd] = (lat, sim.simulate(lat), {sc: sim.simulate(lat, sc) for sc in S.SC})
    return out


@pytest.fixture
def partial():
    """partial("AC-08", note): the test passed but the criterion is only partly met; reported as 'partial'."""
    def rec(ac, note):
        PARTIAL[ac] = note
    return rec


@pytest.fixture
def uat(request):
    def rec(case_id, persona, ids, steps, expected, actual, partial=False):
        UAT[request.node.nodeid] = dict(case_id=case_id, persona=persona, ids=ids, steps=steps, expected=expected, actual=actual, partial=partial)
    return rec


def _marks(item):
    ids = [i for m in item.iter_markers("ac") for i in m.args]
    return ids


def _full_run(config):
    return not config.option.keyword and not config.option.markexpr and all(Path(a).resolve() == ROOT for a in config.args or [str(ROOT)])


def pytest_sessionfinish(session, exitstatus):
    if session.config.option.collectonly or exitstatus not in (0, 1) or session.shouldfail or session.shouldstop:
        return  # nothing ran, or the run was cut short: keep the saved results
    if not _full_run(session.config) or not any(i.nodeid.endswith("test_traceability.py::test_traceability") for i in ITEMS):
        return
    reqs = parse_requirements()
    (ROOT / "outputs").mkdir(exist_ok=True)
    with open(ROOT / "outputs" / "traceability.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["US", "AC", "test_ids", "type", "result", "note"])
        for us, acs in reqs.items():
            for ac in acs:
                its = [i for i in ITEMS if ac in _marks(i)]
                res = [OUTCOME.get(i.nodeid, "not run") for i in its]
                kinds = {"inspection" if i.get_closest_marker("inspection") else "automated" for i in its}
                kind = " + ".join(k for k in ("automated", "inspection") if k in kinds) or "none"
                out = "none" if not its else "fail" if any(r != "passed" for r in res) else "partial" if ac in PARTIAL else "pass"
                w.writerow([us, ac, "; ".join(i.nodeid.split("::", 1)[1] for i in its), kind, out, PARTIAL.get(ac, "")])
    (ROOT / "uat").mkdir(exist_ok=True)
    with open(ROOT / "uat" / "uat_cases.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "persona", "us_ac_ids", "steps", "expected", "actual", "result", "signoff_status"])
        for nid, c in sorted(UAT.items(), key=lambda kv: kv[1]["case_id"]):
            w.writerow([c["case_id"], c["persona"], c["ids"], c["steps"], c["expected"], c["actual"],
                        ("partial" if c["partial"] else "pass") if OUTCOME.get(nid) == "passed" else "fail", "not signed off; no real stakeholder"])
