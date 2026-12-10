"""Traceability: fails on orphans. Requirements are parsed from docs/requirements.md, never hardcoded."""
import pytest

import conftest
from o2c_helpers import parse_requirements


@pytest.mark.meta
def test_traceability():
    reqs = parse_requirements()
    assert None not in reqs, f"AC listed outside any US: {reqs.get(None)}"
    assert len(reqs) >= 11
    empty = [u for u, a in reqs.items() if not a]
    assert not empty, f"US without AC: {empty}"
    all_acs = {a for acs in reqs.values() for a in acs}
    assert len(all_acs) >= 26
    covered, orphans = set(), []
    for it in conftest.ITEMS:
        if it.get_closest_marker("meta"):
            continue
        ids = [i for m in it.iter_markers("ac") for i in m.args]
        if not ids or any(i not in all_acs for i in ids):
            orphans.append(it.nodeid)
        covered.update(ids)
    assert not orphans, f"tests naming no AC or an unknown AC: {orphans}"
    assert not (all_acs - covered), f"AC without a test: {sorted(all_acs - covered)}"
