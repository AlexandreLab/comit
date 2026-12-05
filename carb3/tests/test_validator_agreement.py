"""The validator and the package declare some rules twice; this holds the two copies equal.

``docs/notes/examples/validate_carb3_data.py`` is stdlib-only and runs from ``make
data-check`` outside the carb3 environment, so neither side can import the other. Each
constant below therefore exists in both, with a comment saying "the two must agree". Before
this file only the grade families were checked; a change to one copy of the others would
have passed both suites while the gate and the model applied different rules.
"""

from __future__ import annotations

from carb3 import load, schema


def test_every_grade_family_has_a_direction(validator) -> None:
    """``carb3`` refuses a family it does not know at load; the validator's set must match."""
    assert validator.GRADE_FAMILIES == set(load.GRADE_FAMILIES)


def test_the_input_roles_agree(validator) -> None:
    """Both sides sum a unit's draws over the same roles (§3.6)."""
    assert validator.INPUT_ROLES == set(schema.INPUT_ROLES)


def test_the_energy_closure_tolerance_agrees(validator) -> None:
    """V2's closure leg (§3.6): the gate and the loader refuse the same units."""
    assert validator.ENERGY_CLOSURE_TOLERANCE == load.ENERGY_CLOSURE_TOLERANCE


def test_the_cost_fields_agree(validator) -> None:
    """The fields whose blank makes a unit uncostable, in the order both report them."""
    assert tuple(validator.COST_FIELDS) == load.COST_FIELDS
