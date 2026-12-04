"""survival.py — D11 survival function, computed before the LP.

Note 21 §4.3 is explicit that C4, e_{u,t} and the vintages are **mechanism, not driver**:
they change no number in this slice, because C2 (activity limited by available capacity) is
an inequality and an incumbent's capex is sunk, so the model abandons the incumbent at the
first buildable period regardless of age. These tests therefore assert **the decay itself**
— that surviving capacity falls as η_{u,t} says — and never that a build waits for a
retirement. That test would fail, and the plan says so.
"""

from __future__ import annotations

import pandas as pd
import pytest

from carb3 import survival

PERIODS: tuple[int, ...] = (2021, 2025, 2030, 2035, 2040, 2045, 2050)


def _unit_table() -> pd.DataFrame:
    """``unit.csv``'s two columns the survival function reads, plus one blank lifetime.

    13 of the reference table's 137 units carry a blank ``lifetime`` (§3.2); the screen drops
    them before the LP, and a vintage row naming one must not be aged silently.
    """
    return pd.DataFrame(
        [
            {"unit_id": "boiler_lt_gas", "lifetime": 25},
            {"unit_id": "heat_pump_lt_air", "lifetime": 20},
            {"unit_id": "kiln_cement_dry", "lifetime": 40},
            {"unit_id": "no_lifetime_unit", "lifetime": None},
        ]
    )


def test_signatures(assert_signature) -> None:
    assert_signature(
        survival, "survival_fraction", ("install_year", "lifetime_years", "year")
    )
    assert_signature(survival, "surviving_capacity", ("vintages", "unit", "periods"))


# --------------------------------------------------------------------------------------
# η — the survival fraction
# --------------------------------------------------------------------------------------


def test_survival_is_one_until_end_of_life_and_zero_after() -> None:
    """The archived baseline §5.3.1 tier-1 point mass: a cohort stands whole, then goes.

    A kiln commissioned in 2004 with a 40-year life stands until 2043 and is gone in 2044.
    """
    assert survival.survival_fraction(2004, 40, 2043) == 1.0
    assert survival.survival_fraction(2004, 40, 2044) == 0.0
    assert survival.survival_fraction(2004, 40, 2021) == 1.0


def test_lifetime_is_read_as_years_not_as_periods() -> None:
    """**The failure this prevents** (§10): a 25-year life read as 25 periods is a 125-year
    asset. A boiler commissioned in 2010 is gone by 2035, not by 2145."""
    assert survival.survival_fraction(2010, 25, 2030) == 1.0
    assert survival.survival_fraction(2010, 25, 2035) == 0.0
    # The period *index* would put the same unit alive throughout a seven-period horizon.
    assert survival.survival_fraction(2010, 25, 2050) == 0.0


def test_a_unit_already_past_its_lifetime_at_t0_survives_nothing() -> None:
    """A 1990 boiler with a 25-year life reaches 2021 already fifteen years past it.

    §5.3.1 clamps the final operating year to the base year so such a premise stays feasible
    on arrival; the contract here is the stricter one, which is safe in this slice only
    because C2 is an inequality and no stranding charge reads e_{u,t}.
    """
    assert survival.survival_fraction(1990, 25, 2021) == 0.0


def test_a_cohort_commissioned_after_the_period_is_clamped_not_negative() -> None:
    """§3.15 requires ``commissioned_year`` ≤ ``data_year``; a negative age is a base-year
    offset rather than a plant that has not been built."""
    assert survival.survival_fraction(2023, 25, 2021) == 1.0


def test_a_blank_lifetime_cannot_be_aged() -> None:
    with pytest.raises(ValueError, match="lifetime_years must be positive"):
        survival.survival_fraction(2010, 0, 2030)


# --------------------------------------------------------------------------------------
# e_{u,t} — surviving incumbent capacity
# --------------------------------------------------------------------------------------


def test_surviving_capacity_decays_as_eta_says() -> None:
    """The assertion note 21 §4.3 asks for: the **decay itself**, not a deferred build."""
    vintages = pd.DataFrame(
        [{"unit_id": "boiler_lt_gas", "commissioned_year": 2010, "capacity": 4.0}]
    )
    standing = survival.surviving_capacity(vintages, _unit_table(), PERIODS)
    by_period = dict(zip(standing["period"], standing["capacity"], strict=True))
    # A 25-year life from 2010 ends in 2035.
    assert by_period[2021] == pytest.approx(4.0)
    assert by_period[2030] == pytest.approx(4.0)
    assert by_period[2035] == pytest.approx(0.0)
    assert by_period[2050] == pytest.approx(0.0)
    # η is non-increasing in t, which is what §5.3.1 requires across every ageing tier.
    values = [by_period[year] for year in PERIODS]
    assert all(later <= earlier for earlier, later in zip(values, values[1:], strict=False))


def test_several_cohorts_decay_as_a_staircase() -> None:
    """§3.15's two-line works: a share-weighted sum of point masses, per §5.3.1."""
    vintages = pd.DataFrame(
        [
            {
                "unit_id": "kiln_cement_dry",
                "commissioned_year": 1998,
                "capacity": 10.0,
                "capacity_share": 0.6,
            },
            {
                "unit_id": "kiln_cement_dry",
                "commissioned_year": 2016,
                "capacity": 10.0,
                "capacity_share": 0.4,
            },
        ]
    )
    standing = survival.surviving_capacity(vintages, _unit_table(), PERIODS)
    by_period = dict(zip(standing["period"], standing["capacity"], strict=True))
    # A 40-year life: the 1998 line goes in 2038, the 2016 line in 2056.
    assert by_period[2021] == pytest.approx(10.0)
    assert by_period[2035] == pytest.approx(10.0)
    assert by_period[2040] == pytest.approx(4.0)
    assert by_period[2050] == pytest.approx(4.0)


def test_capacity_share_of_zero_is_honoured_rather_than_defaulted() -> None:
    """A stated 0.0 is a cohort with no capacity, not a missing column."""
    vintages = pd.DataFrame(
        [
            {
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2010,
                "capacity": 4.0,
                "capacity_share": 0.0,
            }
        ]
    )
    standing = survival.surviving_capacity(vintages, _unit_table(), PERIODS)
    assert standing["capacity"].abs().max() == pytest.approx(0.0)


def test_a_unit_with_no_vintage_row_carries_no_incumbent_capacity() -> None:
    """Zero rows for a premise is the normal case (§3.15), and it is not an error."""
    vintages = pd.DataFrame(
        [{"unit_id": "boiler_lt_gas", "commissioned_year": 2010, "capacity": 4.0}]
    )
    standing = survival.surviving_capacity(vintages, _unit_table(), PERIODS)
    assert set(standing["unit_id"]) == {"boiler_lt_gas"}
    assert "heat_pump_lt_air" not in set(standing["unit_id"])


def test_no_vintage_rows_at_all_returns_an_empty_frame() -> None:
    empty = survival.surviving_capacity(pd.DataFrame(), _unit_table(), PERIODS)
    assert list(empty.columns) == list(survival.SURVIVING_COLUMNS)
    assert len(empty) == 0


def test_the_frame_is_long_with_one_row_per_unit_and_period() -> None:
    vintages = pd.DataFrame(
        [
            {"unit_id": "boiler_lt_gas", "commissioned_year": 2010, "capacity": 4.0},
            {"unit_id": "heat_pump_lt_air", "commissioned_year": 2018, "capacity": 1.0},
        ]
    )
    standing = survival.surviving_capacity(vintages, _unit_table(), PERIODS)
    assert list(standing.columns) == list(survival.SURVIVING_COLUMNS)
    assert len(standing) == 2 * len(PERIODS)
    assert standing["period"].tolist() == list(PERIODS) * 2


def test_a_vintage_row_for_an_unknown_unit_raises() -> None:
    """A broken FK must not silently understate incumbent capacity."""
    vintages = pd.DataFrame(
        [{"unit_id": "not_a_unit", "commissioned_year": 2010, "capacity": 4.0}]
    )
    with pytest.raises(ValueError, match="no usable lifetime"):
        survival.surviving_capacity(vintages, _unit_table(), PERIODS)


def test_a_vintage_row_for_a_unit_with_a_blank_lifetime_raises() -> None:
    """13 units carry a blank ``lifetime``; one reaching the survival function is a screen
    failure, not something to age at zero."""
    vintages = pd.DataFrame(
        [{"unit_id": "no_lifetime_unit", "commissioned_year": 2010, "capacity": 4.0}]
    )
    with pytest.raises(ValueError, match="no usable lifetime"):
        survival.surviving_capacity(vintages, _unit_table(), PERIODS)


def test_missing_vintage_columns_fail_loud() -> None:
    vintages = pd.DataFrame([{"unit_id": "boiler_lt_gas", "commissioned_year": 2010}])
    with pytest.raises(ValueError, match="missing"):
        survival.surviving_capacity(vintages, _unit_table(), PERIODS)


def test_a_unit_table_without_a_lifetime_column_fails_loud() -> None:
    vintages = pd.DataFrame(
        [{"unit_id": "boiler_lt_gas", "commissioned_year": 2010, "capacity": 4.0}]
    )
    with pytest.raises(ValueError, match="'unit_id' and 'lifetime'"):
        survival.surviving_capacity(
            vintages, pd.DataFrame([{"unit_id": "boiler_lt_gas"}]), PERIODS
        )


# --------------------------------------------------------------------------------- the
# magnitude behind a cohort
# ---------------------------------------------------------------------------------------


def _premise(detail_rows, unit_rows):
    """A minimal :class:`~carb3.load.PremiseTables` stand-in for ``vintage_capacity``.

    ``unit_rows`` are ``premise_process_unit`` rows; a row that states no ``valid_from_year``
    hangs off the 2009 window and one that states no ``cohort_id`` is cohort ``"1"``.
    """
    from carb3.load import PremiseTables

    unit_rows = [{"valid_from_year": 2009, "cohort_id": "1", **row} for row in unit_rows]
    detail = pd.DataFrame(detail_rows)
    for column in ("known_capacity", "known_activity"):  # the loader adds blank optionals
        if column not in detail.columns:
            detail[column] = float("nan")

    return PremiseTables(
        premise_record=pd.DataFrame([{"premise_id": "fx", "data_year": 2024}]),
        premise_connection=pd.DataFrame(),
        premise_throughput=pd.DataFrame(),
        premise_process_detail=detail,
        premise_process_unit=pd.DataFrame(unit_rows),
    )


def _costed_unit_table() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "unit_id": "boiler_lt_gas",
                "lifetime": 25,
                "capacity_to_activity_factor": 1.0,
                "availability_factor": 0.9823,
            }
        ]
    )


def test_vintage_capacity_inverts_gamma_alpha_to_get_the_capacity_behind_a_duty() -> None:
    """``known_activity`` is the process's annual **activity**, and C2 reads a capacity.

    §3.10.2 carries a ``capacity_share`` and no capacity; the magnitude is one table up. C2
    is ``z <= a γ α``, so the capacity behind an annual magnitude of ``D`` is ``D/(γα)``.

    **Reading ``known_activity`` as a capacity instead makes ``mvp-minimal`` infeasible at
    the base year**, which is how the two readings are told apart: 0.100000 PJ/yr at
    ``availability_factor`` 0.9823 delivers only 0.098230, C5 (no building in the start
    year) forbids topping it up, and C1 (duty satisfaction) cannot close.
    """
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_activity": 0.1,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2009,
                "capacity_share": 1.0,
            }
        ],
    )
    unit = _costed_unit_table()
    frame = survival.vintage_capacity(premise, unit)
    assert float(frame.loc[0, "capacity"]) == pytest.approx(0.1 / 0.9823)

    standing = survival.surviving_capacity(frame, unit, PERIODS)
    deliverable = float(standing.loc[0, "capacity"]) * 0.9823
    assert deliverable == pytest.approx(0.1), "the incumbent must just cover its own duty"


def test_vintage_capacity_takes_a_stated_known_capacity_over_the_activity() -> None:
    """Where ``known_capacity`` is given it wins over the activity; no ``1/(γα)`` is applied.

    A permit-style row states 0.95 and an activity of 0.85 on ``boiler_lt_gas`` (γ = 1, α =
    0.9823). Dividing the activity by γα would give 0.85/0.9823, not the stated 0.95.
    """
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_capacity": 0.95,
                "known_activity": 0.85,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2009,
                "capacity_share": 1.0,
            }
        ],
    )
    frame = survival.vintage_capacity(premise, _costed_unit_table())
    assert float(frame.loc[0, "capacity"]) == pytest.approx(0.95)


def test_vintage_capacity_divides_a_stated_known_capacity_by_gamma() -> None:
    """§3.10 states ``known_capacity`` in output units; the worked examples define
    utilisation = activity / (capacity × γ), so the build variable is ``known_capacity / γ``.

    A unit with γ = 0.031536 (the PV rows' capacity-to-activity factor) and a stated 0.063072
    PJ/yr is 2.0 units of capacity, not 0.063072. Availability is not part of the division.
    """
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_capacity": 0.063072,
                "known_activity": 0.05,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "pv_like",
                "commissioned_year": 2009,
                "capacity_share": 1.0,
            }
        ],
    )
    unit = pd.DataFrame(
        [
            {
                "unit_id": "pv_like",
                "lifetime": 30,
                "capacity_to_activity_factor": 0.031536,
                "availability_factor": 0.11,
            }
        ]
    )
    frame = survival.vintage_capacity(premise, unit)
    assert float(frame.loc[0, "capacity"]) == pytest.approx(2.0)


def test_real_premises_pin_the_incumbent_capacity() -> None:
    """The cement kiln cohorts carry the 0.95 permit capacity and the dairy dryer 0.10.

    Both units have γ = 1, so the stated nameplate is the capacity; ``surviving_capacity``
    then splits the kiln's 0.95 by ``capacity_share`` (0.871369 coal, 0.128631 gas).
    """
    from carb3 import load

    reference = load.load_reference_tables()
    unit = reference.unit
    cement = survival.vintage_capacity(load.load_premise_tables("mvp-cement"), unit)
    kiln = cement[cement["process_id"] == "kiln_pyroprocessing"].set_index("unit_id")
    assert set(kiln.index) == {"kiln_dry_coal", "kiln_dry_gas"}
    assert float(kiln.loc["kiln_dry_coal", "capacity"]) == pytest.approx(0.95)
    assert float(kiln.loc["kiln_dry_gas", "capacity"]) == pytest.approx(0.95)
    shares = kiln["capacity"] * kiln["capacity_share"].astype(float)
    assert float(shares["kiln_dry_coal"]) == pytest.approx(0.95 * 0.871369)
    assert float(shares["kiln_dry_gas"]) == pytest.approx(0.95 * 0.128631)

    dairy = survival.vintage_capacity(load.load_premise_tables("mvp-dairy"), unit)
    dryer = dairy[dairy["unit_id"] == "dryer_direct_gas"]
    assert [float(c) for c in dryer["capacity"]] == [pytest.approx(0.10)]


def test_vintage_capacity_uses_known_capacity_when_activity_is_blank() -> None:
    """A capacity with no activity still sizes the incumbent (the wet-line style row)."""
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_capacity": 0.7,
                "known_activity": None,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2009,
                "capacity_share": 0.5,
            },
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "boiler_lt_gas",
                "cohort_id": "2",
                "commissioned_year": 2010,
                "capacity_share": 0.5,
            },
        ],
    )
    frame = survival.vintage_capacity(premise, _costed_unit_table())
    assert list(frame["capacity"]) == pytest.approx([0.7, 0.7])  # the line total; capacity_share splits it later


def test_vintage_capacity_skips_a_process_with_no_activity() -> None:
    """A blank ``known_activity`` and ``known_capacity`` give no duty, so it must give no incumbent either.

    ``mvp-cement``'s ``clinker_cooling`` and ``site_services`` are the case. Giving them a
    capacity while A2 gives them no duty would add fixed opex for plant with nothing to do.
    """
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_activity": None,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2009,
                "capacity_share": 1.0,
            }
        ],
    )
    assert survival.vintage_capacity(premise, _costed_unit_table()).empty


def test_vintage_capacity_refuses_a_cohort_whose_process_is_not_valid_at_the_base_year() -> None:
    """§3.10.2's cohorts hang off §3.10's intervals; an orphan is a broken input."""
    premise = _premise(
        [
            {
                "premise_id": "fx",
                "process_id": "process_hot_water_and_steam",
                "valid_from_year": 2009,
                "valid_to_year": None,
                "known_activity": 0.1,
            }
        ],
        [
            {
                "premise_id": "fx",
                "process_id": "direct_heating",
                "unit_id": "boiler_lt_gas",
                "commissioned_year": 2009,
                "capacity_share": 1.0,
            }
        ],
    )
    with pytest.raises(ValueError, match="no premise_process_detail row"):
        survival.vintage_capacity(premise, _costed_unit_table())


def test_a_blank_lifetime_arrives_as_pd_na_from_a_real_reference_table() -> None:
    """The loader keeps ``lifetime`` ``Int64``, so a blank is ``pd.NA``, not ``nan``.

    ``float(pd.NA)`` raises outright, so the intended "skip a unit with no lifetime" became
    a ``TypeError`` the moment the function met ``unit.csv`` instead of a fixture.
    """
    unit = pd.DataFrame(
        {
            "unit_id": ["boiler_lt_gas", "heat_exchanger_lt_steam"],
            "lifetime": pd.array([25, None], dtype="Int64"),
        }
    )
    vintages = pd.DataFrame(
        [{"unit_id": "boiler_lt_gas", "commissioned_year": 2010, "capacity": 4.0}]
    )
    standing = survival.surviving_capacity(vintages, unit, PERIODS)
    assert set(standing["unit_id"]) == {"boiler_lt_gas"}


def _detail(valid_from_year: int, valid_to_year, known_activity: float = 0.1) -> dict:
    return {
        "premise_id": "fx",
        "process_id": "process_hot_water_and_steam",
        "valid_from_year": valid_from_year,
        "valid_to_year": valid_to_year,
        "known_activity": known_activity,
    }


def _child(valid_from_year: int, commissioned_year, share, cohort_id: str = "1") -> dict:
    return {
        "premise_id": "fx",
        "process_id": "process_hot_water_and_steam",
        "valid_from_year": valid_from_year,
        "cohort_id": cohort_id,
        "unit_id": "boiler_lt_gas",
        "commissioned_year": commissioned_year,
        "capacity_share": share,
    }


def test_vintage_capacity_skips_a_row_under_a_closed_window_silently() -> None:
    """A window that ended before the base year is history, not an error."""
    premise = _premise(
        [_detail(2000, 2010), _detail(2011, None)],
        [_child(2000, 1995, 1.0), _child(2011, 2011, 1.0)],
    )
    frame = survival.vintage_capacity(premise, _costed_unit_table())
    assert list(frame["valid_from_year"]) == [2011]


def test_vintage_capacity_skips_a_row_with_a_blank_commissioned_year() -> None:
    """Tier 2 (a bounded window) is not reachable in this slice, so the row carries nothing."""
    premise = _premise([_detail(2009, None)], [_child(2009, None, 1.0)])
    assert survival.vintage_capacity(premise, _costed_unit_table()).empty


def test_vintage_capacity_refuses_a_multi_row_window_with_blank_shares() -> None:
    """A4's carrier-mix split is not built, so several cohorts must state their shares."""
    premise = _premise(
        [_detail(2009, None)],
        [_child(2009, 2009, None, "1"), _child(2009, 2015, None, "2")],
    )
    with pytest.raises(ValueError, match="share must be stated"):
        survival.vintage_capacity(premise, _costed_unit_table())
