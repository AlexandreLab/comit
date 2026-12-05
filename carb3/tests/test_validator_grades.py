"""``docs/notes/examples/validate_carb3_data.py``: grade direction and drying (note 25).

The validator is stdlib-only and has no test suite of its own, so the checks note 25 adds to
it are pinned here, loaded by path as ``test_reference_mvp.py`` loads its generator. Each
reads the committed reference tables through the validator's own ``read``.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def validator(repo_root: Path):
    path = repo_root / "docs" / "notes" / "examples" / "validate_carb3_data.py"
    spec = importlib.util.spec_from_file_location("validate_carb3_data", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def tables(validator) -> dict[str, list[dict]]:
    names = ("carrier", "activity_process_duty_profile", "unit", "unit_input_output",
             "unit_eligibility")
    return {name: validator.read(f"{name}.csv") for name in names}


def test_drying_runs_as_heat_does(validator) -> None:
    """Note 25 check 7. Before the helper, four call sites read any family that is not heat
    as cooling, so a grade-4 dryer was refused a grade-2 drying duty."""
    reaches = validator.reaches
    assert not reaches("drying", 2, 3)  # a grade-2 dryer does not reach a grade-3 duty
    assert reaches("drying", 4, 2)  # a grade-4 dryer reaches a grade-2 one
    assert reaches("heat", 4, 2) and not reaches("heat", 2, 3)
    assert reaches("cooling", 1, 2) and not reaches("cooling", 3, 1)


def test_the_cascade_into_a_band_runs_the_same_way(validator) -> None:
    """C8's (carrier balance's) cascade, strictly: made hotter feeds a cooler draw."""
    assert validator.cascades_into("drying", 4, 2)
    assert not validator.cascades_into("drying", 2, 2)
    assert validator.cascades_into("cooling", 1, 2)
    assert not validator.cascades_into("heat", 1, 2)


def test_every_grade_family_has_a_direction(validator) -> None:
    """``carb3`` refuses a family it does not know at load; the validator's set must match."""
    from carb3.load import GRADE_FAMILIES

    assert validator.GRADE_FAMILIES == set(GRADE_FAMILIES)


def test_v34_drying_legs_pass_on_the_reference_data(validator, tables) -> None:
    """V34 (duties are services at a grade) legs (e) to (h) hold on the committed tables."""
    result = validator.check_drying_carriers(
        tables["activity_process_duty_profile"], tables["unit"],
        tables["unit_input_output"], tables["carrier"],
    )
    assert result.ok, result.failures
    assert result.note == "4 drying bands, 20 drying duty rows, 8 dryers"


def test_v34_refuses_a_drying_ladder_that_drifts(validator, tables) -> None:
    """V34 leg (h): ``rebuild_eligibility_join.py`` compares ``dryer_steam``'s drying grade
    with its heat input's rank, so the two ladders must keep the same band edges."""
    carriers = [dict(c) for c in tables["carrier"]]
    for c in carriers:
        if c["carrier_id"] == "drying_100_150":
            c["grade_label"] = "100-160C"
    result = validator.check_drying_carriers(
        tables["activity_process_duty_profile"], tables["unit"],
        tables["unit_input_output"], carriers,
    )
    assert not result.ok
    assert any("drying_100_150" in f and "(h)" in f for f in result.failures)


def test_v34_refuses_a_non_drying_duty_on_a_drying_band(validator, tables) -> None:
    """V34 leg (e), the direction V34 (c) does not cover: an ``OTH`` row may sit on any
    intermediate carrier, so only the if-and-only-if catches one on a drying band."""
    duty = [dict(d) for d in tables["activity_process_duty_profile"]]
    target = next(d for d in duty if d["duty_family"] == "DRY")
    target["duty_family"] = "OTH"
    result = validator.check_drying_carriers(
        duty, tables["unit"], tables["unit_input_output"], tables["carrier"],
    )
    assert any("(e)" in f for f in result.failures)


def test_no_eligibility_row_crosses_the_drying_boundary(validator, tables) -> None:
    """Note 25 check 9: the advisory dead-row count's drying class is 0 after the 97 rows
    were deleted. The other dead rows (heat pumps offered where no heat duty is, among them)
    are outside note 25 and are reported, not judged here."""
    rows = validator.dead_eligibility_rows(
        tables["unit_eligibility"], tables["activity_process_duty_profile"],
        tables["unit_input_output"], tables["carrier"],
    )
    assert [r for r in rows if r[2]] == []
