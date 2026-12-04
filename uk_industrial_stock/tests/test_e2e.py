"""Every implemented step on the synthetic area, in order, in both tiers (task 3b, eng review D10).

The open tier runs in the pre-push gate; the full tier is marked slow (eng review D18). On a
lane branch only the steps that exist there run; the whole chain first runs when the lanes
merge into ``feat/ukis-lanes``.
"""

import filecmp
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from shapely import wkt

from ukis.steps import Context, available_steps, run_step

FIXTURES = Path(__file__).parent / "fixtures"
AREA = FIXTURES / "area_mini"
NAMED = {"shed_prtr", "terrace_voa", "works_levels", "unrecorded_shed"}


def _scenario():
    return json.loads((AREA / "scenario.json").read_text())


def test_fixture_is_reproducible(tmp_path):
    out = tmp_path / "area_mini"
    subprocess.run([sys.executable, str(FIXTURES / "make_area_mini.py"), str(out)], check=True)
    comparison = filecmp.dircmp(AREA, out)
    stack, mismatched = [comparison], []
    while stack:
        cmp = stack.pop()
        mismatched += cmp.left_only + cmp.right_only
        mismatched += filecmp.cmpfiles(cmp.left, cmp.right, cmp.common_files, shallow=False)[1]
        stack += cmp.subdirs.values()
    assert mismatched == [], "regenerate with: uv run python tests/fixtures/make_area_mini.py tests/fixtures/area_mini"


def test_scenario_names_the_four_buildings():
    scenario = _scenario()
    roles = {b["role"] for b in scenario["buildings"]}
    assert NAMED <= roles
    assert len(scenario["uprns"]) == 30
    assert len(scenario["records"]) == 15
    voa = [r for r in scenario["records"] if r["source"] == "voa_rating_list_2023"]
    assert all(r["licence_tier"] == "restricted" for r in voa)
    terrace = next(b for b in scenario["buildings"] if b["role"] == "terrace_voa")
    assert sum(1 for r in voa if r["building_id"] == terrace["building_id"]) == 3


def _run_chain(tier, tmp_path, monkeypatch):
    steps = available_steps()
    if not steps:
        pytest.skip("no pipeline step is implemented yet")
    monkeypatch.setenv("UKIS_WORK_DIR", str(tmp_path / "work"))
    scenario = _scenario()
    ctx = Context(tier=tier, area=wkt.loads(scenario["area_wkt"]), raw=lambda source_id: AREA / "raw" / source_id)
    for step in steps:
        run_step(step, ctx)
        expected = Path(__file__).parent / "e2e" / f"expected_{step}.py"
        if expected.exists():
            spec = importlib.util.spec_from_file_location(f"expected_{step}", expected)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.check(scenario, tier)


def test_chain_open_tier(tmp_path, monkeypatch):
    _run_chain("open", tmp_path, monkeypatch)


@pytest.mark.slow
def test_chain_full_tier(tmp_path, monkeypatch):
    _run_chain("full", tmp_path, monkeypatch)
