"""The whole pipeline, on the real reference tables and the three synthetic premises.

These are the paths no per-module lane could write: every one of them needs ``load``,
``sets``, ``survival``, ``build`` and ``ledger`` at once, and the real
``docs/notes/data/`` rather than a three-unit fixture. The unit tests beside this file
prove each module against arithmetic; this file proves they compose.

**One of the three premises does not solve, and that is recorded here rather than worked
around.** ``mvp-cement``'s only real duty is a mass duty, and
``activity_process_duty_profile.csv`` contains no mass carrier anywhere — see
:func:`test_mvp_cement_is_blocked_by_a_duty_profile_with_no_mass_carrier`. Plan §5.2 makes
that an expected outcome with a named duty, not an error, and the assertion below is
written so that the day the reference table gains a ``cement`` row, it fails and asks to be
rewritten.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pandas as pd
import pytest

from carb3 import balance, build, cap_tracing, ledger, parameters, schema, solve, survival
from carb3.screen import screen_premise
from carb3.load import (
    PERIOD_YEARS,
    AdmissionScreen,
    ReferenceTables,
    load_premise_tables,
    load_reference_tables,
    screen_units,
)
from carb3.diagnose import diagnose_start_year_shortfall, diagnose_unservable_duties
from carb3.eligibility import incumbent_reject, recovery_units
from carb3.sets import build_sets, ModelSets, released_supply
from carb3.sets import model_units as sets_model_units

#: The three premises that solve on the reference tables as they stand today.
#: ``mvp-cement`` joined them when A2 learned to read ``premise_throughput`` for a D5 mass
#: duty (§3.1.2) — note 20 item 51 — and when the export variable gave ``co2_captured`` a
#: sink — item 53.
SOLVING_PREMISES: tuple[str, ...] = ("mvp-minimal", "mvp-dairy", "mvp-cement")

#: Every heat-pump unit note 21 §4.2's contest can be won by. The dairy's grade-2 duties
#: are won by the low-grade pumps; no heat pump reaches its grade-4 drying duty.
HEAT_PUMPS: frozenset[str] = frozenset(
    {"heat_pump_lt_air", "heat_pump_lt_reject", "heat_pump_chiller_condenser", "heat_pump_ht",
     "dryer_heat_pump"}
)

#: The passive recovery units of note 23: heat exchangers on a reject source class, which
#: burn nothing. A heat pump on a class is in HEAT_PUMPS.
HEAT_RECOVERY: frozenset[str] = frozenset({"economiser_flue_condensing", "recovery_engine_exhaust"})

TOLERANCE = 1e-6


@dataclasses.dataclass(frozen=True)
class Run:
    """One premise solved end to end, with the model kept so the matrix can be re-read."""

    premise_id: str
    sets: ModelSets
    model: object
    result: solve.SolveResult
    tables: ledger.Ledger


# --------------------------------------------------------------------------------------
# Fixtures — the pipeline runs once per session; each premise solves in well under a second
# --------------------------------------------------------------------------------------


@pytest.fixture(scope="session")
def reference(reference_root: Path) -> ReferenceTables:
    return load_reference_tables(reference_root)


@pytest.fixture(scope="session")
def screen(reference: ReferenceTables) -> AdmissionScreen:
    return screen_units(reference, PERIOD_YEARS)


@pytest.fixture(scope="session")
def axis(reference: ReferenceTables) -> parameters.PeriodAxis:
    rate = parameters.scalar_parameter(reference, "discount_rate")
    return parameters.period_axis(PERIOD_YEARS, rate)


def _incumbents(reference: ReferenceTables, premise) -> frozenset[str]:
    """The units with capacity left, as ``run_premise`` hands them to the screen."""
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    return frozenset(
        str(unit_id) for unit_id in surviving.loc[surviving["capacity"] > 0.0, "unit_id"]
    )


def _screened_sets(reference: ReferenceTables, premise, screen: AdmissionScreen) -> ModelSets:
    """``build_sets`` then the per-premise screen, in the order ``run_premise`` runs them, so
    every model built here holds the unit set the command line would."""
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    sets, _ = screen_premise(sets, reference, _incumbents(reference, premise))
    return sets


def _solve(
    premise_id: str,
    reference: ReferenceTables,
    screen: AdmissionScreen,
    axis: parameters.PeriodAxis,
) -> Run:
    premise = load_premise_tables(premise_id)
    sets = _screened_sets(reference, premise, screen)
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    model = build.build_model(sets, surviving, axis, reference)
    result = solve.solve(model)
    tables = (
        ledger.build_ledger(result, sets, axis, reference)
        if result.solution is not None
        else None
    )
    return Run(premise_id, sets, model, result, tables)


@pytest.fixture(scope="session")
def runs(
    reference: ReferenceTables, screen: AdmissionScreen, axis: parameters.PeriodAxis
) -> dict[str, Run]:
    return {
        premise_id: _solve(premise_id, reference, screen, axis)
        for premise_id in SOLVING_PREMISES
    }


# --------------------------------------------------------------------------------------
# The per-premise reachability screen
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_screen_leaves_every_objective_where_it_was(
    reference: ReferenceTables,
    screen: AdmissionScreen,
    axis: parameters.PeriodAxis,
    runs: dict[str, Run],
    premise_id: str,
) -> None:
    """The units the screen drops were held at zero by C8 (carrier balance) all along, so
    removing them must not move the optimum. Compared against the same premise solved
    without the screen, not a pinned number, so a data change cannot break it. It holds
    because none of them is an incumbent: dropping one removes its fixed opex."""
    premise = load_premise_tables(premise_id)
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    unscreened = solve.solve(build.build_model(sets, surviving, axis, reference))
    assert unscreened.termination_condition == "optimal"
    assert runs[premise_id].result.objective == pytest.approx(
        unscreened.objective, rel=TOLERANCE
    )


@pytest.mark.parametrize("premise_id", ["mvp-minimal", "mvp-dairy"])
def test_the_screen_drops_the_steelworks_gas_chps_where_no_steelworks_is(
    reference: ReferenceTables, screen: AdmissionScreen, premise_id: str
) -> None:
    """``unit_eligibility.csv``'s grade join offers the blast-furnace and coke-oven gas CHPs
    to any heat duty they reach; neither gas can be imported, and nothing here makes it.

    At the dairy the steam-coil dryer ``dryer_steam`` is not offered at all, so the screen
    has nothing to drop. It draws 150-400 °C steam, and nothing eligible at Food Processing
    Centre makes ``heat_150_400``: the boiler and the CHP make ``heat_100_150``, and the
    direct dryers make ``drying_150_400``, hot air no unit draws (§3.4). The eligibility
    join withholds it for that reason (note 20 item 79)."""
    premise = load_premise_tables(premise_id)
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    screened, drops = screen_premise(sets, reference, _incumbents(reference, premise))
    by_unit = {drop.unit_id: drop for drop in drops}
    expected = {"chp_bfg_gas_turbine", "chp_cog_gas_turbine"}
    if premise_id == "mvp-dairy":
        assert not any("dryer_steam" in units for units in sets.eligible.values())
    else:
        # Nothing at the minimal premise makes ``heat_lt60`` any more: its gas boiler's reject
        # is on ``reject_flue_clean`` (note 23), and no unit there releases that band.
        expected |= {"heat_pump_lt_reject"}
        assert "heat_lt60" in by_unit["heat_pump_lt_reject"].detail
    assert set(by_unit) == expected
    assert "blast_furnace_gas" in by_unit["chp_bfg_gas_turbine"].detail
    assert "coke_oven_gas" in by_unit["chp_cog_gas_turbine"].detail
    assert not set(by_unit) & screened.units
    # Kept: ``heat_60_100`` is released to C8 through z° by the units that make it for their
    # own duty. At the dairy ``heat_lt60`` is still released by the space-heat units and the
    # condensing economiser, so the reject heat pump stays.
    assert "heat_pump_ht" in screened.units
    if premise_id == "mvp-dairy":
        assert "heat_pump_lt_reject" in screened.units
    assert not set(by_unit) & _incumbents(reference, premise)


@pytest.mark.parametrize("premise_id", ["mvp-minimal", "mvp-dairy"])
def test_the_low_grade_heat_makers_release_to_the_lift_heat_pump(
    runs: dict[str, Run], premise_id: str
) -> None:
    """``heat_pump_ht`` draws ``heat_60_100``, which several units make for their own duty, so
    each of them gets a z° column on it (the activity a unit releases to C8, the carrier
    balance, rather than dispatches to a duty)."""
    sets = runs[premise_id].sets
    if premise_id == "mvp-minimal":
        # No heat_lt60 is made there since note 23, so the reject heat pump is screened out.
        assert sets.released == {
            "heat_60_100": frozenset({"boiler_spc_coal", "boiler_spc_gas", "heat_pump_lt_air"})
        }
        return
    # At the dairy the two recovery units that make 60-100 °C water release it as well.
    assert sets.released["heat_60_100"] == frozenset(
        {"boiler_spc_coal", "boiler_spc_gas", "heat_pump_lt_air", "heat_pump_lt_reject",
         "heat_pump_chiller_condenser", "recovery_engine_exhaust"}
    )
    # Site space heating on heat_lt60 (note 20 item 73) offers ``heat_exchanger_spc_steam``,
    # which draws 100-150 °C steam, so the units that make that band release it too; and the
    # heat_lt60 made by the space-heat units and the condensing economiser is drawn by
    # ``heat_pump_lt_reject``.
    assert set(sets.released) == {"heat_60_100", "heat_100_150", "heat_lt60"}
    assert {"boiler_lt_gas", "chp_gas_turbine"} <= sets.released["heat_100_150"]
    assert sets.released["heat_lt60"] == frozenset(
        {"economiser_flue_condensing", "heat_exchanger_spc_steam", "heat_pump_spc_air",
         "resistance_heater_spc"}
    )


def test_a_dryers_hot_air_is_never_released(runs: dict[str, Run]) -> None:
    """§3.4: a dryer's heat is air in contact with the product, so it reaches a drying duty
    through z only. The dairy's dryers make drying bands, which no unit draws, so no drying
    band is released and no dryer is in any released set, though ``heat_pump_ht`` draws
    ``heat_60_100``, the band the heat-pump dryer's output sat on before (note 25)."""
    sets = runs["mvp-dairy"].sets
    released = {unit for units in sets.released.values() for unit in units}
    assert not {u for u in released if u.startswith("dryer_")}
    assert not {c for c in sets.released if c.startswith("drying_")}
    assert "heat_150_400" not in sets.released


def test_the_dairy_stages_its_spray_dryer(runs: dict[str, Run]) -> None:
    """§3.4's band segments at work: from 2025 the heat-pump dryer takes the two below
    100 °C, and the 2019 gas dryer keeps only the top-up above it until it retires."""
    z = runs["mvp-dairy"].model.variables["z"].solution.to_pandas()
    heat_pump = z[z.index.str.startswith("dryer_heat_pump@")]
    assert heat_pump.sum()[2025] > 0.0
    served = {name.split("|")[-1] for name in heat_pump.index[heat_pump.sum(axis=1) > 1e-9]}
    assert served <= {"drying_lt60", "drying_60_100"}


def test_the_cement_works_gains_no_released_column(runs: dict[str, Run]) -> None:
    """Every drawn carrier at the cement works is D16 supply already (``clinker``,
    ``co2_captured``) or importable, so z° for duty units changes nothing there."""
    sets = runs["mvp-cement"].sets
    assert set(sets.supply) == {"clinker", "co2_captured"}
    # The kilns already release clinker as D16 supply, so they are not listed again.
    assert sets.released == {}


@pytest.mark.parametrize("premise_id", ["mvp-minimal", "mvp-dairy"])
def test_the_lift_heat_pump_runs_and_lowers_the_objective(
    reference: ReferenceTables,
    axis: parameters.PeriodAxis,
    runs: dict[str, Run],
    premise_id: str,
) -> None:
    """With z° the lift pump serves the 100-150 °C boiler-house duty from 2030, its
    ``earliest_year``. The comparison is against the same premise without the lift pump,
    which is the model before z° (the pump was held at zero there), so it can only be
    cheaper or equal; here it is strictly cheaper."""
    run = runs[premise_id]
    z = run.model.variables["z"].solution.to_pandas()
    lift = z[z.index.str.startswith("heat_pump_ht@")].sum()
    assert lift[2030] > 0.0

    premise = load_premise_tables(premise_id)
    without = dataclasses.replace(
        run.sets,
        units=run.sets.units - {"heat_pump_ht"},
        eligible={key: units - {"heat_pump_ht"} for key, units in run.sets.eligible.items()},
    )
    without = dataclasses.replace(without, released=released_supply(reference, without))
    # Without the lift pump nothing draws heat_60_100, so nothing releases it. The dairy
    # still releases heat_100_150 and heat_lt60 to its other drawers (note 20 item 73).
    assert "heat_60_100" not in without.released
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    before = solve.solve(build.build_model(without, surviving, axis, reference))
    assert before.termination_condition == "optimal"
    assert run.result.objective < before.objective - TOLERANCE


def test_c13_tracks_the_banned_coal_boilers_reject_heat_at_the_dairy(
    reference: ReferenceTables, runs: dict[str, Run]
) -> None:
    """``boiler_lt_coal`` is barred (``max_share`` 0.00) from the boiler house at a Food
    Processing Centre and still serves other duties. Its reject heat cannot reach the boiler
    house: a coal flue carries no ``reject`` row at all (note 23 section 10, the acid dew point
    bars recovery beyond the economiser already in its efficiency), so that route is closed by
    the data. Its 100-150 °C heat released through z° still is drawn,
    by ``heat_exchanger_spc_steam`` and ``heat_pump_ht``, and ``heat_pump_ht`` serves the
    boiler house; so C13 (a cap is not routed through a consumer) traces that boiler's
    energy."""
    sets = runs["mvp-dairy"].sets
    units = sorted({pair.unit_id for pair in balance.dispatch_pairs(sets)})
    terms = balance.balance_terms(
        reference, units, sets.periods, parameters.carrier_facts(reference), balance.supplied(sets)
    )
    parts = balance.balance_parts(terms, len(sets.periods))
    tracking = cap_tracing.c13_tracking(sets, reference, parts)
    assert {unit for unit, _duty in tracking.capped} >= {"boiler_lt_coal"}
    assert tracking.traced == ("boiler_lt_coal",)
    assert "tr_in" in runs["mvp-dairy"].model.variables
    # The reject route does not exist: the coal boiler puts nothing on any reject carrier.
    assert not [carrier for carrier, (by_activity, _by_release) in parts.items()
                if carrier.startswith("reject_") and "boiler_lt_coal" in by_activity]
    assert "boiler_lt_coal" in sets.released["heat_100_150"]


def test_a_recovery_unit_is_offered_only_above_its_min_viable_scale(
    reference: ReferenceTables, screen: AdmissionScreen, runs: dict[str, Run]
) -> None:
    """§3.5: A2 (expanding the premise to duties and candidate units) offers a recovery unit only where the premise's incumbents reject at least its
    ``min_viable_scale`` of the class it draws, at the base year (note 23 decision 3). The
    dairy's chillers reject about 0.087 PJ/yr of condenser heat, above the condenser heat
    pump's 0.01178; the minimal premise has no chiller and no CHP. A refusal is an
    eligibility drop, never an admission-screen drop: the unit might have paid."""
    dairy = runs["mvp-dairy"].sets
    offered = {unit for units in dairy.eligible.values() for unit in units}
    assert set(recovery_units(reference)) <= offered
    assert "min_viable_scale" not in {drop.reason for drop in dairy.eligibility_dropped}
    source = incumbent_reject(reference, load_premise_tables("mvp-dairy"))
    assert source["reject_chiller_condenser"] == pytest.approx(
        (0.064598 + 0.033661 * 0.027733) * 1.3333, rel=1e-6
    )

    minimal = runs["mvp-minimal"].sets
    refused = {
        drop.unit_id for drop in minimal.eligibility_dropped if drop.reason == "min_viable_scale"
    }
    assert refused == {"heat_pump_chiller_condenser", "recovery_engine_exhaust"}
    assert not refused & {unit for units in minimal.eligible.values() for unit in units}

    # Raise the floor above what the dairy's chillers reject, and the pump is refused there.
    unit = reference.unit.copy()
    unit.loc[unit["unit_id"] == "heat_pump_chiller_condenser", "min_viable_scale"] = 0.1
    raised = build_sets(
        dataclasses.replace(reference, unit=unit), load_premise_tables("mvp-dairy"), screen,
        PERIOD_YEARS,
    )
    drops = [d for d in raised.eligibility_dropped if d.reason == "min_viable_scale"]
    assert {d.unit_id for d in drops} == {"heat_pump_chiller_condenser"}
    assert "below min_viable_scale 0.1" in drops[0].detail
    assert "heat_pump_chiller_condenser" not in {
        unit for units in raised.eligible.values() for unit in units
    }


def test_the_dairy_economiser_built_below_its_min_viable_scale_is_reported(
    reference: ReferenceTables, runs: dict[str, Run]
) -> None:
    """The screen only decides whether a recovery unit is offered; the LP stays linear and
    may still build one smaller than its ``min_viable_scale`` (§3.5). At ``mvp-dairy`` it
    builds ``economiser_flue_condensing`` below its floor, and the post-solve check (§5.7)
    reports it rather than constraining it, so the objective does not move."""
    found = ledger.check_recovery_scale(runs["mvp-dairy"].tables.build, reference)
    assert "economiser_flue_condensing" in {row.unit_id for row in found}
    for row in found:
        assert 0.0 < row.new_capacity < row.min_viable_scale
        assert row.unit_id in recovery_units(reference)


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_c13_leaves_todays_objectives_where_they_were(
    reference: ReferenceTables,
    axis: parameters.PeriodAxis,
    runs: dict[str, Run],
    premise_id: str,
    monkeypatch,
) -> None:
    """No premise uses a routed cap today (the coal boiler never pays), so C13 must not move
    any objective. Compared against the same sets built with C13 switched off."""
    monkeypatch.setattr(build, "add_c13", lambda *a, **k: None)
    premise = load_premise_tables(premise_id)
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    off = solve.solve(build.build_model(runs[premise_id].sets, surviving, axis, reference))
    assert runs[premise_id].result.objective == pytest.approx(off.objective, rel=TOLERANCE)


def test_the_screen_drops_nothing_at_the_cement_works(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """Capture draws CO₂ that the kilns declare and A6 (the fuel-CO₂ derivation) derives.

    Note 23 moved the works' incumbent ``chiller_electric`` reject onto
    ``reject_chiller_condenser``, but no recovery unit is offered at a cement works, the
    chiller sits in ``site_services``, whose ``known_activity`` is blank, and the kilns' rows
    stay on ``heat_lt60`` (phase 2), so neither the screen nor A2 (expanding the premise to
    duties and candidate units) drops anything new."""
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    screened, drops = screen_premise(sets, reference, _incumbents(reference, premise))
    assert drops == ()
    assert screened == sets
    assert not {drop.reason for drop in sets.eligibility_dropped} & {"min_viable_scale"}
    assert not set(recovery_units(reference)) & sets.units & {
        unit for units in sets.eligible.values() for unit in units
    }


# --------------------------------------------------------------------------------------
# The solve itself
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_incumbents_meet_every_duty_in_the_start_year(
    reference: ReferenceTables, screen: AdmissionScreen, premise_id: str
) -> None:
    """The start-year adequacy check passes on every premise that solves.

    A premise that solves to optimality cannot fail it, because the check is a necessary
    condition for the start year's C1 (duty satisfaction) under C5 (no building in the start
    year). Failing here would mean the check is too strict, not that the data is wrong.
    """
    premise = load_premise_tables(premise_id)
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    assert diagnose_start_year_shortfall(sets, surviving, reference.unit) is None


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_premise_solves_to_optimality(runs: dict[str, Run], premise_id: str) -> None:
    """Plan §5.4's first exit condition, for the premises that can reach it.

    A non-optimal status would be *reported* rather than thrown (§5.2), which is why this
    asserts the termination condition rather than relying on the absence of an exception.
    """
    result = runs[premise_id].result
    assert result.termination_condition == "optimal", (
        f"{premise_id} terminated {result.termination_condition!r}; §5.2 reports that "
        "rather than raising, so a silent non-optimal run would otherwise pass"
    )
    assert result.objective is not None
    assert result.objective > 0.0


def test_mvp_cement_states_its_mass_duty_from_premise_throughput(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """**The cement works' duty is a mass, and the duty profile cannot state it.**

    ``activity_process_duty_profile.csv`` holds no mass carrier anywhere: its 538 rows name
    11 distinct ``carrier_id`` values and neither ``cement`` nor ``clinker`` is among them.
    ``Cement Works``'s ``cement_grinding`` row is classified ``MOT`` on ``motive_power`` at
    ``duty_share`` 1.00000, so an A2 that read only the register and the profile turned
    1.130000 **Mt of cement** into 1.130000 **PJ of motive power** — a weight labelled as an
    energy, which no unit could serve, and ``mvp-cement`` did not solve at all.

    §3.1.2 is where the answer already was: "Where the ``carrier_id`` is a product with
    ``may_export`` true, the row is the premise's duty on that product under D5." So A2 now
    reads ``premise_throughput`` for product duties, and three things follow, all asserted
    here: the ``cement`` duty exists at 1.130000 Mt/yr on ``cement_grinding``; the
    ``motive_power`` duty that process used to carry is gone, because its profile row
    classifies its energy need rather than stating a demand; and ``clinker``, a product
    with ``may_export`` false, becomes **no duty at all** — §3.1.2 makes its row evidence.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)

    profile = reference.activity_process_duty_profile
    assert "cement" not in set(profile["carrier_id"]), (
        "activity_process_duty_profile now carries a `cement` row; the duty would be "
        "derived twice and the throughput branch needs revisiting"
    )

    by_key = {duty.key: duty for duty in sets.duties}
    cement = by_key[("mvp-cement", "cement_grinding", "cement")]
    assert cement.grade_rank is None, "cement is not gradeable, so C10 has nothing to say"
    assert set(cement.quantity) == set(PERIOD_YEARS)
    assert all(
        quantity == pytest.approx(1.130000) for quantity in cement.quantity.values()
    )

    assert ("mvp-cement", "cement_grinding", "motive_power") not in by_key, (
        "cement_grinding's MOT profile row is a classification of its energy need; read "
        "as a duty it states 1.13 Mt of cement as 1.13 PJ of motive power"
    )
    assert not any(duty.carrier_id == "clinker" for duty in sets.duties), (
        "clinker is may_export FALSE, so §3.1.2 makes its throughput row evidence and "
        "§3.9 gives it no duty; C8 pins its makers instead"
    )

    # And the duty is servable: both grinders make cement and both clear the §3.2 screen.
    assert sets.eligible[cement.key] == frozenset(
        {"grinder_mixer_elec", "grinder_mixer_clinker_sub_elec"}
    )
    assert diagnose_unservable_duties(sets, screen) == ()


def test_mvp_cement_motive_power_duties_are_the_four_the_readme_states(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """0.168000 PJ/yr over four processes — the premise README's own figure.

    The README was written expecting ``cement_grinding`` to carry no motive-power duty, and
    it is the arithmetic check that A2 now reads the premise the way the premise was
    authored: 0.021000 + 0.100800 + 0.025200 + 0.021000 = 0.168000.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    motive = [duty for duty in sets.duties if duty.carrier_id == "motive_power"]
    assert {duty.process_id for duty in motive} == {
        "quarrying_crushing",
        "raw_grinding_blending",
        "raw_meal_homogenisation",
        "packing_dispatch",
    }
    total = sum(duty.quantity[PERIOD_YEARS[0]] for duty in motive)
    assert total == pytest.approx(0.168000)


def test_mvp_cement_kilns_and_the_capture_train_take_a_supply_column(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """A unit with no duty still needs an activity variable, and two families need one.

    ``clinker`` is a ``product`` with ``may_export`` false, so §3.9 gives the kilns no duty
    and C8 (carrier balance) pins them instead. ``co2_captured`` is a ``product`` with
    ``may_export`` **true** and still no duty, because no premise states a throughput of
    captured CO₂ — so ``ccs_amine`` needs the same treatment, and before this it had no
    variable at all and was therefore unbuildable however cheap it was (note 20 item 53).

    ``cement`` is excluded: the grinder *is* dispatched, to the §3.1.2 throughput duty, and
    a second undispatched column would let one Mt satisfy C1 and enter C8 as well.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)

    assert sets.supply == {
        "clinker": frozenset({"kiln_dry_coal", "kiln_dry_gas"}),
        "co2_captured": frozenset({"ccs_amine"}),
    }
    assert "cement" not in sets.supply

    supply_columns = {
        pair.unit_id for pair in balance.dispatch_pairs(sets) if pair.duty_key is None
    }
    assert supply_columns == {"kiln_dry_coal", "kiln_dry_gas", "ccs_amine"}


def test_the_capture_trains_earliest_year_reaches_a_unit_with_no_duty(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """``ccs_amine``'s 2035 gate is the only ``earliest_year`` row that binds on a train.

    It arrives through ``supply_earliest_year`` rather than through the duty-keyed map,
    because the train sits in no U_q. Reading only the duty-keyed map would have let the
    LP build a capture train in 2025.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    assert sets.supply_earliest_year == {("co2_captured", "ccs_amine"): 2035}

    bounds = build._build_upper_bounds(
        sets,
        ["ccs_amine"],
        PERIOD_YEARS,
        pd.Index(["ccs_amine"], name="unit"),
        pd.Index(PERIOD_YEARS, name="period"),
    )
    gated = {
        int(year): float(bounds.sel(unit="ccs_amine", period=year))
        for year in PERIOD_YEARS
    }
    assert gated[2021] == 0.0 and gated[2030] == 0.0
    assert gated[2035] == float("inf") and gated[2050] == float("inf")


def test_c9_gates_the_co2_export_on_the_premises_cluster(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """C9 (infrastructure availability), back in scope for one carrier and sourced.

    ``infrastructure_scenario.csv``'s 63 ``co2_transport`` rows say four clusters take CO₂
    from 2030 and five never do. ``mvp-cement`` sits at ``humber``, so its window opens at
    2030; moved to ``grangemouth`` it never opens and the export variable is bounded to
    zero throughout, which is the honest answer for a site with no pipeline.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    windows = {window.carrier_id: window for window in sets.export_windows}
    assert windows["co2_captured"].network == "co2_transport"
    assert windows["co2_captured"].periods == (2030, 2035, 2040, 2045, 2050)

    stranded = dataclasses.replace(premise, premise_record=premise.premise_record.assign(
        cluster_id="grangemouth"
    ))
    sets = build_sets(reference, stranded, screen, PERIOD_YEARS)
    windows = {window.carrier_id: window for window in sets.export_windows}
    assert windows["co2_captured"].periods == ()


def test_an_unpriced_export_is_refused_rather_than_becoming_free_disposal(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """``export_price`` covers ``electricity`` at six of seven periods, and not 2021.

    The partial case is the dangerous one — it is ``heavy_fuel_oil``'s single
    ``import_price`` row one table away. An export with no price is free disposal, and
    ``electricity`` is a ``primary`` carrier that §5.2's ``may_dispose`` gate forbids
    disposing of, so an unpriced export variable would reopen exactly what that gate
    closes. Every premise here has an electricity connection and all three refuse it.
    """
    prices = reference.scenario_parameters
    covered = {
        int(row.period)
        for row in prices.itertuples(index=False)
        if row.parameter_id == "export_price" and row.carrier_id == "electricity"
    }
    assert covered == {2025, 2030, 2035, 2040, 2045, 2050}, (
        "electricity's export_price now covers a different set of periods; if it covers "
        "all seven this test should assert an export window instead of a refusal"
    )

    for premise_id in SOLVING_PREMISES:
        premise = load_premise_tables(premise_id)
        sets = build_sets(reference, premise, screen, PERIOD_YEARS)
        refused = {refusal.carrier_id for refusal in sets.export_refused}
        assert "electricity" in refused, premise_id
        assert "electricity" not in {w.carrier_id for w in sets.export_windows}


def test_mvp_cement_reports_the_two_processes_it_could_not_size(
    reference: ReferenceTables, screen: AdmissionScreen
) -> None:
    """§3.10 cannot state a known zero, so a blank is named rather than read as one.

    ``clinker_cooling`` and ``site_services`` have a genuine duty of 0.00000 PJ/yr and are
    written blank with the reason in ``provenance``. A2 derives no duty for them, and the
    run report prints them — silence is the failure mode here, not the blank.
    """
    premise = load_premise_tables("mvp-cement")
    sets = build_sets(reference, premise, screen, PERIOD_YEARS)
    assert sets.no_activity == ("clinker_cooling", "site_services")
    assert not [duty for duty in sets.duties if duty.process_id in sets.no_activity]


# --------------------------------------------------------------------------------------
# C8, checked against the built matrix rather than against the solver
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_c8_closes_at_every_carrier_node_in_every_period(
    runs: dict[str, Run], premise_id: str
) -> None:
    """**Critical path.** A × sol − b, computed here, not asked of the solver (§5.3).

    Plan §10's failure mode is "a carrier node does not balance and the solver hides it".
    Nothing in this test consults HiGHS' opinion: the matrix and the right-hand side come
    off the built model, the solution vector comes back from the solve, and the residual is
    multiplied out here — so a node that does not balance is caught even where the status
    says ``optimal``.
    """
    run = runs[premise_id]
    violations = solve.check_constraint_rows(run.model, run.result, TOLERANCE)
    assert violations == (), f"{premise_id}: {violations}"

    # ...and there are C8 rows to have checked. An empty constraint set also passes the
    # loop above, which would make the assertion vacuous.
    c8 = [name for name in run.model.constraints if name.startswith("C8_")]
    assert c8, f"{premise_id} built no C8 rows at all"
    rows = sum(run.model.constraints[name].size for name in c8)
    assert rows == len(c8) * len(PERIOD_YEARS)


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_ledger_carrier_mix_nets_to_zero_at_every_c8_node(
    runs: dict[str, Run], premise_id: str
) -> None:
    """The same statement in the output: imported + produced − consumed − disposed = 0.

    The row check above proves the solver satisfied the constraint; this proves the ledger
    reports the flows the constraint was written over, which is a different failure — a
    coefficient read with the wrong sign would balance in the matrix and not in the table.
    """
    mix = runs[premise_id].tables.carrier_mix
    c8_carriers = {
        name.removeprefix("C8_") for name in runs[premise_id].model.constraints
        if name.startswith("C8_")
    }
    nodes = mix[mix["carrier_id"].isin(c8_carriers)]
    assert not nodes.empty
    assert nodes["net"].abs().max() < TOLERANCE


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_unit_flow_sums_to_the_carrier_mix(runs: dict[str, Run], premise_id: str) -> None:
    """The site report's edges are the ledger's, not a recomputation.

    Per carrier and period, ``unit_flow``'s C8-side rows, netted per unit, split into
    ``carrier_mix``'s ``produced`` (the positive ones) and ``consumed`` (the negative ones),
    and its ``duty_output`` rows sum to ``dispatched``. The first two are read from the same
    coefficient set, so they agree to rounding; the third is a separate read of z, so it
    agreeing is the evidence that no duty-serving unit was left out of the table.
    """
    tables = runs[premise_id].tables
    flow = tables.unit_flow
    assert not flow.empty
    assert set(flow["period"]) == set(PERIOD_YEARS)
    assert not flow.duplicated(["unit_id", "carrier_id", "role", "period"]).any()

    # carrier_mix splits a unit's flow by sign after summing its roles, so the capture
    # train's draw and its own A6 row on co2_fuel_fossil net before the split. Do the same.
    c8_side = (
        flow[flow["role"] != schema.DUTY_OUTPUT_ROLE]
        .groupby(["unit_id", "carrier_id", "period"], as_index=False)["flow"]
        .sum()
    )
    duty_side = flow[flow["role"] == schema.DUTY_OUTPUT_ROLE]
    produced = c8_side[c8_side["flow"] > 0].groupby(["carrier_id", "period"])["flow"].sum()
    consumed = -c8_side[c8_side["flow"] < 0].groupby(["carrier_id", "period"])["flow"].sum()
    dispatched = duty_side.groupby(["carrier_id", "period"])["flow"].sum()

    mix = tables.carrier_mix.set_index(["carrier_id", "period"])
    for column, sums in (
        ("produced", produced),
        ("consumed", consumed),
        ("dispatched", dispatched),
    ):
        expected = mix[column]
        actual = sums.reindex(expected.index, fill_value=0.0)
        assert (actual - expected).abs().max() < 1e-9, column
        # Nothing in unit_flow lands on a carrier the carrier mix does not know.
        assert set(sums.index) <= set(expected.index), column


def test_unit_flow_keeps_a_derived_emission_apart_from_a_declared_one(
    runs: dict[str, Run],
) -> None:
    """The capture train both draws ``co2_fuel_fossil`` and, burning gas, makes some.

    Summed over roles the two would net into one number and hide how much it captured.
    """
    flow = runs["mvp-cement"].tables.unit_flow
    ccs = flow[(flow["unit_id"] == "ccs_amine") & (flow["carrier_id"] == "co2_fuel_fossil")]
    by_role = ccs.groupby("role")["flow"].sum()
    assert by_role["emission_input"] < 0.0
    assert by_role[schema.A6_ROLE] > 0.0

    kiln = flow[(flow["unit_id"] == "kiln_dry_gas") & (flow["period"] == 2050)]
    assert set(kiln["role"]) >= {"primary_output", "fuel_input", "emission", schema.A6_ROLE}


def test_the_cement_train_takes_ninety_percent_of_each_stream_its_kiln_makes(
    runs: dict[str, Run],
) -> None:
    """Note 24: from 2035 ``ccs_amine`` treats ``kiln_dry_gas``'s flue and captures 0.90 of
    each of its three CO₂ streams. Under the old blend reading the biogenic stream ran out
    first and capture stopped at 0.0228 Mt/yr; here the scarce stream caps nothing."""
    tables = runs["mvp-cement"].tables
    flow = tables.unit_flow
    for carrier_id in ("co2_process", "co2_fuel_fossil", "co2_fuel_biogenic"):
        made = (
            flow[
                (flow["unit_id"] == "kiln_dry_gas")
                & (flow["carrier_id"] == carrier_id)
                & flow["role"].isin(["emission", schema.A6_ROLE])
            ]
            .groupby("period")["flow"]
            .sum()
        )
        taken = -(
            flow[
                (flow["unit_id"] == "ccs_amine")
                & (flow["carrier_id"] == carrier_id)
                & (flow["role"] == "emission_input")
            ]
            .groupby("period")["flow"]
            .sum()
        )
        for year in (2035, 2040, 2045, 2050):
            assert taken[year] == pytest.approx(0.90 * made[year], rel=1e-6), (carrier_id, year)
    captured = tables.carrier_mix.set_index(["carrier_id", "period"])["produced"]
    assert captured[("co2_captured", 2035)] > 0.5


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_post_solve_capture_check_is_clean(
    runs: dict[str, Run], reference: ReferenceTables, premise_id: str
) -> None:
    """V37 (a capture rate is a fraction of its hosts' streams), legs (c) to (f), on every
    premise that solves. A premise with no capture train has an empty per-host table."""
    tables = runs[premise_id].tables
    assert ledger.check_capture(tables, reference) == ()
    by_host = tables.capture_by_host
    if premise_id == "mvp-cement":
        assert set(by_host["host_unit_id"]) == {"kiln_dry_coal", "kiln_dry_gas"}
    else:
        assert by_host.empty


# --------------------------------------------------------------------------------------
# The objective
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_objective_terms_sum_to_the_reported_objective(
    runs: dict[str, Run], premise_id: str
) -> None:
    """§5.3's "objective decomposition" path.

    The ledger reads the solved variables and goes back to ``unit.csv`` and
    ``scenario_parameters.csv`` for every price, so agreeing with the number HiGHS reported
    is evidence the objective was assembled from the parameters it claims — not a
    restatement of the expression that built it.
    """
    run = runs[premise_id]
    total = float(run.tables.cost_by_term["discounted"].sum())
    assert total == pytest.approx(run.result.objective, rel=1e-9, abs=1e-9)

    by_term = run.tables.cost_by_term.groupby("term")["discounted"].sum()
    assert set(by_term.index) == set(ledger.COST_TERMS)
    # Every live term is positive: a negative capex or fuel bill would sum correctly and
    # still be nonsense. The biogenic credit has no row of its own: it nets off the carbon
    # term, and at mvp-cement it is nonzero (``ccs_amine`` captures biogenic CO2).
    assert (by_term >= -TOLERANCE).all()
    assert by_term["fuel"] > 0.0
    assert by_term["carbon"] > 0.0


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_capex_is_charged_on_new_capacity_only(
    runs: dict[str, Run], premise_id: str
) -> None:
    """An incumbent's capex is sunk (§4.2), and C5 forbids building in the start year.

    Together those make the start period's capex exactly zero, which is the cheapest
    available check that the annuity is charged on ``a − e`` and not on ``a``.
    """
    costs = runs[premise_id].tables.cost_by_term
    start = costs[(costs["period"] == PERIOD_YEARS[0]) & (costs["term"] == "capex")]
    assert float(start["annual"].iloc[0]) == pytest.approx(0.0, abs=TOLERANCE)
    assert float(costs[costs["term"] == "capex"]["annual"].sum()) > 0.0


# --------------------------------------------------------------------------------------
# Problem size — linopy #248
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_problem_is_sparse_not_dense(runs: dict[str, Run], premise_id: str) -> None:
    """**Critical path.** linopy #248: an ineffective mask builds a dense model silently.

    At three premises HiGHS solves either version in under a second, so the mistake would
    not surface until M5. The band below is derived from the screened set sizes rather than
    hardcoded: z_{u,q,t} is declared over the eligible pairs and nothing else, so its size
    is exactly ``|pairs| x |T|``, and the dense alternative — a mask over ``|U| x |Q|`` —
    would be larger by the ratio of the admitted set to the eligible sets.
    """
    run = runs[premise_id]
    sets = run.sets
    periods = len(sets.periods)

    # Duty columns, plus one z° column per unit and carrier: D16 supply and the duty units
    # whose output another unit draws (``released``), counted once where they coincide.
    pairs = sum(
        len(sets.eligible[duty.key] & sets.units) for duty in sets.duties
    ) + sum(len(units) for units in balance.z_release_columns(sets).values())
    assert run.model.variables["z"].size == pairs * periods

    model_units = {pair.unit_id for pair in balance.dispatch_pairs(sets)}
    # Two copies of "which units the LP holds" (sets.py cannot import build.py); one answer.
    assert model_units == set(sets_model_units(sets))
    # z^host of C14 (a capture train treats its hosts' flue gas): one column per (train,
    # host) whose host is in the model, never one per (train, unit).
    capture = (
        run.model.variables["z_host"].shape[0] if "z_host" in run.model.variables else 0
    )
    hosts = run.tables.capture_by_host
    assert capture == len(hosts.drop_duplicates(["unit_id", "host_unit_id"]))
    # n, a, e and at most one import and one disposal variable per carrier in the tables.
    ceiling = (pairs + 3 * len(model_units) + 2 * len(sets.units) + capture) * periods
    assert pairs * periods <= run.result.n_variables <= ceiling

    dense = len(sets.units) * len(sets.duties) * periods
    assert run.result.n_variables < dense, (
        f"{premise_id} built {run.result.n_variables} variables against a dense z of "
        f"{dense}; the eligibility sets are not narrowing the model"
    )


# --------------------------------------------------------------------------------------
# The pathway, and what drives it (§4.2)
# --------------------------------------------------------------------------------------


def _grade_two_dispatch(run: Run) -> pd.DataFrame:
    """z on ``process_hot_water_and_steam``'s grade-2 duty, which is §4.2's contest exactly.

    Not every ``heat_60_100`` row: ``mvp-dairy``'s ``site_services`` duty has a heat pump
    as its *incumbent* (the README's one substitution, made when every SPC unit was
    ``grade_out`` 1), so including it would make "a heat pump runs at 2021" true for a
    reason that has nothing to do with the switch.
    """
    dispatch = run.tables.dispatch
    return dispatch[
        (dispatch["carrier_id"] == "heat_60_100")
        & (dispatch["process_id"] == "process_hot_water_and_steam")
    ]


# ``mvp-cement`` is out of this one and not by omission: the works has **no gradeable
# heat duty at all** — its only gradeable carrier, ``heat_lt60``, appears solely as the
# kilns' reject — so §4.2's contest does not exist there. That is the premise README's own
# statement and the structural point spec §13 makes about cement.
@pytest.mark.parametrize("premise_id", ("mvp-minimal", "mvp-dairy"))
def test_the_low_grade_heat_duty_switches_to_a_heat_pump_at_the_first_buildable_period(
    runs: dict[str, Run], premise_id: str
) -> None:
    """§4.2: the heat pump wins by 23% at the **first** opportunity, and C5 says when that is.

    The expected pathway is a step, not a ramp (§4.3): C4 and the vintages are mechanism,
    the incumbent's capex is sunk, and nothing waits for it to retire. So 2021 — the one
    period C5 (no building in the start year) closes — is served by the incumbents, and
    2025, the first buildable period, is served by heat pumps.
    """
    run = runs[premise_id]
    grade_two = _grade_two_dispatch(run)
    assert not grade_two.empty

    # C5: nothing is built in the start year. The dispatch is not the test of that: the
    # dairy's ``site_services`` incumbent is a heat pump, capacity is shared across a unit's
    # duties (C2), and since the space-heat boilers reach grade 2 (note 20 item 24,
    # 2026-09-25) a boiler takes the space-heat duty and frees that pump for this one.
    built = run.tables.build
    at_start = built[(built["period"] == 2021) & built["unit_id"].isin(HEAT_PUMPS)]
    assert at_start["new_capacity"].sum() == pytest.approx(0.0, abs=TOLERANCE), (
        "no heat pump can be built in the start year (C5)"
    )
    start = grade_two[grade_two["period"] == 2021]
    incumbent_pumps = start[start["unit_id"].isin(HEAT_PUMPS)]["activity"].sum()
    assert incumbent_pumps < start["activity"].sum(), "the incumbents are not all heat pumps"
    assert start["activity"].sum() > 0.0

    # At the dairy the 2025 duty is shared with ``recovery_engine_exhaust``, which recovers
    # the CHP's residual exhaust for the one period the CHP still runs (note 23): recovered
    # heat burns nothing, so it does not break the switch away from fuel.
    switched = grade_two[grade_two["period"] == 2025]
    served = switched["activity"].sum()
    by_pumps = switched[switched["unit_id"].isin(HEAT_PUMPS | HEAT_RECOVERY)]["activity"].sum()
    assert served > 0.0
    assert by_pumps == pytest.approx(served, abs=TOLERANCE), (
        f"{premise_id}: heat pumps and recovery take {by_pumps:.6f} of {served:.6f} PJ/yr at "
        "2025; §4.2 says they take all of it"
    )

    gas = switched[switched["unit_id"] == "boiler_lt_gas"]["activity"].sum()
    assert gas == pytest.approx(0.0, abs=TOLERANCE)


def test_no_heat_pump_serves_the_dairy_spray_dryer(runs: dict[str, Run]) -> None:
    """The 150-200 °C top of the spray dryer is served by a gas dryer throughout.

    ``dryer_heat_pump`` once served this grade-4 duty at a COP of 3 with no heat source,
    making two-thirds of its output from nothing; it is grade 2 since note 20 item 69. The
    2019 dryer retires in 2044 and a new gas dryer replaces it: at 2045 prices
    ``dryer_electric`` costs more per PJ of heat, and ``resistance_heater_lt``, which took
    it before, makes heat and not drying air, so it does not reach a drying duty (§3.4).
    """
    dispatch = runs["mvp-dairy"].tables.dispatch
    drying = dispatch[
        (dispatch["carrier_id"] == "drying_150_400") & (dispatch["activity"] > TOLERANCE)
    ]
    assert not drying["unit_id"].isin(HEAT_PUMPS).any()
    assert set(drying["unit_id"]) == {"dryer_direct_gas"}
    assert set(drying["period"]) == set(PERIOD_YEARS)


def test_only_dryers_serve_the_dairy_spray_dryer(
    reference: ReferenceTables, runs: dict[str, Run]
) -> None:
    """§3.4: every unit dispatched to a ``DRY`` duty is a ``DRY`` unit, in every period."""
    dispatch = runs["mvp-dairy"].tables.dispatch
    drying = dispatch[
        (dispatch["process_id"] == "direct_heating") & (dispatch["activity"] > TOLERANCE)
    ]
    family = reference.unit.set_index("unit_id")["duty_family"]
    assert not drying.empty
    assert set(family.loc[sorted(set(drying["unit_id"]))]) == {"DRY"}


#: The three objectives, £m, as ``carb3/README.md``'s "State of the three premises" table
#: quotes them. Note 25 moved drying onto its own carriers and deleted the two rules in code
#: that did the same job; it had to leave all three unchanged (its check 1). A data change
#: that moves one updates both places together.
OBJECTIVES: dict[str, float] = {
    "mvp-minimal": 37.7867,
    "mvp-dairy": 139.9592,
    "mvp-cement": 3640.0994,
}


def test_the_objectives_are_the_ones_the_readme_quotes(runs: dict[str, Run]) -> None:
    for premise_id, objective in OBJECTIVES.items():
        assert runs[premise_id].result.objective == pytest.approx(objective, abs=5e-5)


def test_nothing_is_built_in_the_start_year(runs: dict[str, Run]) -> None:
    """C5, read off the ledger rather than off the constraint."""
    for run in runs.values():
        built = run.tables.build
        start = built[built["period"] == PERIOD_YEARS[0]]["new_capacity"].abs().max()
        assert start < TOLERANCE, f"{run.premise_id} built capacity in {PERIOD_YEARS[0]}"


def _without_carbon(reference: ReferenceTables) -> ReferenceTables:
    """``reference`` with ``carbon_price`` zeroed, in a copy.

    Nothing under ``docs/notes/data/`` is touched: the frame is copied and the
    :class:`ReferenceTables` record rebuilt around it.
    """
    parameters = reference.scenario_parameters.copy()
    zeroed = parameters["parameter_id"] == "carbon_price"
    assert zeroed.any()
    parameters.loc[zeroed, "value"] = 0.0
    return dataclasses.replace(reference, scenario_parameters=parameters)


def _pump_share(run: Run) -> float:
    """The heat pumps' share of the grade-2 duty from the first buildable period on."""
    late = _grade_two_dispatch(run)
    late = late[late["period"] >= 2025]
    return late[late["unit_id"].isin(HEAT_PUMPS)]["activity"].sum() / late["activity"].sum()


def test_carbon_off_inverts_the_boiler_versus_heat_pump_ranking(
    reference: ReferenceTables, screen: AdmissionScreen, axis: parameters.PeriodAxis
) -> None:
    """§4.2's contest, run as the two-unit contest §4.2 actually describes.

    §4.2 ranks one new ``heat_pump_lt_air`` against the avoidable cost of one incumbent
    ``boiler_lt_gas`` and puts the pump ahead by 23% at 2025, entirely on the carbon charge:
    §4.1 establishes there is no price crossover anywhere in the horizon, so with
    ``carbon_price`` at zero the pump's 16.12 £m/yr of electricity must lose to the
    boiler's 11.97 £m/yr of gas and no annuity can close the gap.

    U_q is narrowed to those two units, because at ``mvp-minimal`` it really holds thirteen
    and the wider contest has a different winner — see
    :func:`test_carbon_off_switches_the_premise_to_on_site_generation_not_to_the_boiler`.
    Narrowing it is what makes this a test of §4.2's arithmetic rather than of the
    eligibility tables.
    """
    contenders = frozenset({"boiler_lt_gas", "heat_pump_lt_air"})

    def head_to_head(source: ReferenceTables) -> Run:
        premise = load_premise_tables("mvp-minimal")
        sets = _screened_sets(source, premise, screen)
        sets = dataclasses.replace(
            sets,
            units=contenders,
            eligible={key: units & contenders for key, units in sets.eligible.items()},
        )
        # Narrowing changes which units draw which carriers, so the z° columns follow.
        sets = dataclasses.replace(sets, released=released_supply(source, sets))
        vintages = survival.vintage_capacity(premise, source.unit)
        surviving = survival.surviving_capacity(vintages, source.unit, PERIOD_YEARS)
        model = build.build_model(sets, surviving, axis, source)
        result = solve.solve(model)
        return Run(
            "mvp-minimal", sets, model, result,
            ledger.build_ledger(result, sets, axis, source),
        )

    with_carbon = head_to_head(reference)
    without_carbon = head_to_head(_without_carbon(reference))
    assert with_carbon.result.termination_condition == "optimal"
    assert without_carbon.result.termination_condition == "optimal"

    assert _pump_share(with_carbon) == pytest.approx(1.0, abs=TOLERANCE)
    assert _pump_share(without_carbon) == pytest.approx(0.0, abs=TOLERANCE)

    built = without_carbon.tables.build
    pumps = built[built["unit_id"].isin(HEAT_PUMPS)]["new_capacity"]
    assert pumps.abs().max() < TOLERANCE if len(pumps) else True

    # The objective falls, because a cost was removed rather than shuffled.
    assert without_carbon.result.objective < with_carbon.result.objective


def test_carbon_off_switches_the_premise_to_on_site_generation_not_to_the_boiler(
    reference: ReferenceTables, screen: AdmissionScreen, axis: parameters.PeriodAxis
) -> None:
    """**On-site generation is live in this slice, and note 21 says three times that it is not.**

    §2.1 drops Z^exp because "no on-site generation, so nothing to export"; §6.3 says
    ``MF-79`` "cannot bite here: it exists because on-site generation makes consumption
    exceed import, and there is no on-site generation"; §9 lists on-site generation, CHP
    and PV among the exclusions. None of that is enforced anywhere. ``unit_input_output``
    carries **23 ``coproduct`` rows**, four gas CHPs clear the §3.2 screen, and
    ``chp_gas_ccgt`` is eligible for ``process_hot_water_and_steam`` at ``Food Processing
    Centre`` with ``electricity`` at ``+1.3`` per PJ of grade-3 heat. C8 credits that
    coproduct like any other flow, so the site generates.

    With the carbon charge removed the model does not fall back on the gas boiler as §4.2
    predicts. It builds a gas CHP for the grade-3 duty, spends the coproduct electricity on
    heat pumps for the grade-2 duty, and **imports no electricity at all** — consumption
    exceeds import, which is exactly the condition ``MF-79`` exists for. The switch §4.2
    describes is real (the test above proves it head to head); it is simply not the whole
    contest at a premise whose U_q holds thirteen units (eleven before the 2026-09-25 rebuild
    added the two space-heat boilers, now grade 2).
    """
    with_carbon = _solve("mvp-minimal", reference, screen, axis)
    without_carbon = _solve("mvp-minimal", _without_carbon(reference), screen, axis)
    assert without_carbon.result.termination_condition == "optimal"
    assert without_carbon.result.objective < with_carbon.result.objective

    def imported(run: Run, carrier_id: str) -> float:
        mix = run.tables.carrier_mix
        late = mix[(mix["carrier_id"] == carrier_id) & (mix["period"] >= 2025)]
        return float(late["imported"].sum())

    assert imported(with_carbon, "electricity") > 0.0
    assert imported(without_carbon, "electricity") == pytest.approx(0.0, abs=TOLERANCE)

    generated = without_carbon.tables.carrier_mix
    electricity = generated[generated["carrier_id"] == "electricity"]
    late = electricity[electricity["period"] >= 2025]
    assert late["produced"].sum() > 0.0, "the CHP's coproduct must reach the balance"
    assert late["consumed"].sum() > 0.0

    chp = without_carbon.tables.build
    chp = chp[chp["unit_id"].str.startswith("chp_")]
    assert chp["new_capacity"].max() > 0.0, "no CHP was built, so nothing generates"

    # ...and the heat pumps still win the grade-2 duty, powered by the CHP rather than the
    # grid. That is the finding: carbon off changes where the electricity comes from.
    assert _pump_share(without_carbon) == pytest.approx(1.0, abs=TOLERANCE)


# --------------------------------------------------------------------------------------
# Disposal — a reported quantity, not a residual
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_disposal_is_reported_and_is_what_carbon_is_charged_on(
    runs: dict[str, Run], premise_id: str
) -> None:
    """Plan §2.2 and spec §5.4: carbon is charged on venting, never on fuel consumed.

    Every premise fires fuel in 2021, so ``co2_fuel_fossil``, the row A6 derives at build
    time rather than reads, must be vented and charged, and the reject heat no unit recovers
    must be dumped: 62 ``reject`` rows run into ``heat_lt60`` or a reject source class (§3.4,
    note 23), two of whose classes nothing draws, and without the disposal variable C8 would
    force the rejecting units to zero. The minimal premise's boiler rejects onto
    ``reject_flue_clean``, the dairy's chiller onto ``reject_chiller_condenser`` and the
    cement kilns onto ``heat_lt60``.
    """
    disposal = runs[premise_id].tables.disposal
    assert not disposal.empty

    fossil = disposal[disposal["carrier_id"] == "co2_fuel_fossil"]
    assert float(fossil[fossil["period"] == 2021]["quantity"].iloc[0]) > 0.0
    assert set(fossil["carbon_charge"]) == {"charged"}
    assert float(fossil[fossil["period"] == 2021]["carbon_cost"].iloc[0]) > 0.0

    carrier = {
        "mvp-minimal": "reject_flue_clean",
        "mvp-dairy": "reject_chiller_condenser",
        "mvp-cement": "heat_lt60",
    }[premise_id]
    reject = disposal[disposal["carrier_id"] == carrier]
    assert float(reject[reject["period"] == 2021]["quantity"].iloc[0]) > 0.0
    # A reject carrier carries no carbon_charge, and a blank must read as a blank rather
    # than as the string "nan": it is printed beside the quantity in the run report.
    assert set(reject["carbon_charge"]) == {""}
    assert reject["carbon_cost"].abs().max() < TOLERANCE

    biogenic = disposal[disposal["carrier_id"] == "co2_fuel_biogenic"]
    assert set(biogenic["carbon_charge"]) == {"zero_rated"}
    assert biogenic["carbon_cost"].abs().max() < TOLERANCE


@pytest.mark.parametrize("premise_id", SOLVING_PREMISES)
def test_the_carbon_term_equals_the_disposal_charge_less_the_biogenic_credit(
    runs: dict[str, Run], reference: ReferenceTables, premise_id: str
) -> None:
    """§5.4 has two legs, and ``disposal`` can only ever hold one of them.

    Z^carbon charges the venting **and** credits back the zero-rated CO2 an abatement unit
    captures. A captured stream is a flow *into* a unit, not a disposal, so it appears in no
    row of the disposal table, and the identity is

        Z^carbon_t  =  sum_c d_{c,t} on the charged carriers  -  credit_t

    Asserting the two tables equal outright was only ever true while nothing captured any
    biogenic CO2 anywhere, which held until note 20 item 56 put the three dry cement kilns'
    ``co2_process`` back on the kt-per-Mt basis spec 3.6 states and ``ccs_amine`` became
    worth building at ``mvp-cement``.

    Since note 24 a capture train's ``emission_input`` row is a rate, and what it captures is
    Γ_{u,c,t} = ν × its hosts' gross production of c over the share of their activity it
    treats (C14, a capture train treats its hosts' flue gas). The credit is recomputed here
    from the solved flows and the reference CSVs, not from any ``build`` function, so the two
    sides of the identity stay independent: the ledger reads the build's links, this reads
    ``unit_flow`` and the data. Each captured biogenic stream is also held to ν times what
    the train's hosts make, so a credit cannot pass here by crediting CO₂ nobody produced.
    """
    run = runs[premise_id]
    costs = run.tables.cost_by_term
    carbon = costs[costs["term"] == "carbon"].set_index("period")["annual"]
    charged = (
        run.tables.disposal.groupby("period")["carbon_cost"].sum().reindex(carbon.index)
    )

    price = (
        reference.scenario_parameters.loc[
            reference.scenario_parameters["parameter_id"].astype(str) == "carbon_price"
        ]
        .astype({"period": int, "value": float})
        .set_index("period")["value"]
        .reindex(carbon.index)
    )
    assert not price.isna().any(), "carbon_price is missing a period"

    zero_rated = set(
        reference.carrier.loc[
            reference.carrier["carbon_charge"].astype(str).str.strip() == "zero_rated",
            "carrier_id",
        ].astype(str)
    )
    abatement = set(
        reference.unit.loc[
            reference.unit["unit_class"].astype(str).str.strip() == "abatement",
            "unit_id",
        ].astype(str)
    )
    io = reference.unit_input_output
    rates = io[
        io["unit_id"].astype(str).isin(abatement)
        & (io["role"].astype(str).str.strip() == "emission_input")
        & io["carrier_id"].astype(str).isin(zero_rated)
    ]
    rate = {
        (str(u), str(c)): abs(float(v))
        for u, c, v in zip(rates["unit_id"], rates["carrier_id"], rates["coefficient"],
                           strict=True)
    }
    hosts = reference.unit_abatement_host

    flow = run.tables.unit_flow
    credit = pd.Series(0.0, index=carbon.index)
    for (unit_id, carrier_id), nu in rate.items():
        taken = flow[
            (flow["unit_id"] == unit_id)
            & (flow["carrier_id"] == carrier_id)
            & (flow["role"] == "emission_input")
        ]
        if taken.empty:
            continue
        captured = -taken.groupby("period")["flow"].sum().reindex(carbon.index).fillna(0.0)
        host_ids = set(hosts.loc[hosts["unit_id"] == unit_id, "host_unit_id"].astype(str))
        made = (
            flow[
                flow["unit_id"].isin(host_ids)
                & (flow["carrier_id"] == carrier_id)
                & flow["role"].isin(["emission", schema.A6_ROLE])
            ]
            .groupby("period")["flow"]
            .sum()
            .reindex(carbon.index)
            .fillna(0.0)
        )
        assert (captured <= nu * made + TOLERANCE).all(), (unit_id, carrier_id)
        credit = credit + captured * parameters.CARBON_UNIT_CONVERSION * price

    assert (carbon - (charged - credit)).abs().max() < TOLERANCE
    # The premise that pays for the leg above: without it this test cannot tell a correct
    # ledger from one that dropped the credit.
    if premise_id == "mvp-cement":
        assert credit.abs().max() > TOLERANCE


# --------------------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------------------


def test_the_ledger_round_trips_through_parquet(
    runs: dict[str, Run], screen: AdmissionScreen, tmp_path: Path
) -> None:
    """§3.4 and §7: hand-authored inputs stay CSV, outputs are parquet."""
    run = runs["mvp-dairy"]
    report = ledger.RunReport(
        premise_id=run.premise_id,
        screen=screen,
        n_variables=run.result.n_variables,
        n_constraints=run.result.n_constraints,
        wall_clock_seconds=run.result.wall_clock_seconds,
        status=run.result.termination_condition,
        objective=run.result.objective,
    )
    written = ledger.write_parquet(run.tables, report, tmp_path)
    assert all(path.suffix == ".parquet" and path.is_file() for path in written)

    for table in ledger.LEDGER_TABLES:
        original = getattr(run.tables, table)
        restored = pd.read_parquet(tmp_path / run.premise_id / f"{table}.parquet")
        pd.testing.assert_frame_equal(original, restored)

    run_report = pd.read_parquet(tmp_path / run.premise_id / "run_report.parquet")
    assert run_report.loc[0, "objective"] == pytest.approx(run.result.objective)

    dropped = pd.read_parquet(tmp_path / run.premise_id / "screen_dropped.parquet")
    assert len(dropped) == len(screen.dropped)
    assert "heat_exchanger_lt_steam" in set(dropped["unit_id"])
    assert "boiler_lt_hydrogen" in set(dropped["unit_id"])


# --------------------------------------------------------------------------------------
# The entry point
# --------------------------------------------------------------------------------------


def test_the_cli_runs_every_premise_and_all_three_now_solve(
    tmp_path: Path, capsys
) -> None:
    """``python -m carb3`` end to end. All three premises solve, and the run says so.

    The previous form of this test asserted the opposite — exit status 1 and "2 of 3
    premises solved" — because ``mvp-cement`` was blocked by note 20 item 51. Both causes
    are closed, so the assertion is inverted rather than relaxed: a run that still reported
    a blocked premise would now be the failure.
    """
    from carb3.__main__ import main

    status = main(["--out-dir", str(tmp_path)])
    captured = capsys.readouterr().out

    assert status == 0, "all three premises solve; a non-zero status means one did not"
    for premise_id in SOLVING_PREMISES:
        assert f"premise {premise_id}" in captured
    assert "NOT SOLVED" not in captured
    assert "§3.2 admission screen" in captured
    assert "objective decomposition" in captured
    assert "3 of 3 premises solved to optimality" in captured
    # The two findings the run now has to surface beside the screen's dropped units.
    assert "export x_c,t: co2_captured available 2030" in captured
    assert "export refused: electricity" in captured

    for premise_id in SOLVING_PREMISES:
        assert (tmp_path / premise_id / "cost_by_term.parquet").is_file()
        assert (tmp_path / premise_id / "disposal.parquet").is_file()


def test_the_tariff_override_reprices_the_export_and_says_so(tmp_path: Path, capsys) -> None:
    """``--co2-tariff`` is a scenario knob, and a run under one must never be silent.

    The tariff is an assumption, so the number it produces is only readable beside the
    value it assumed. The report prints the override and the ledger's export term moves
    with it; ``scenario_parameters.csv`` is untouched on disk either way.
    """
    from carb3.__main__ import main

    status = main(["mvp-cement", "--co2-tariff", "60"])
    captured = capsys.readouterr().out
    assert status == 0
    assert "OVERRIDDEN to £60.00/t flat" in captured
    assert "scenario_parameters.csv is unchanged on disk" in captured


# --------------------------------------------------------------------------------------
# The export variable, end to end on the real cement premise
# --------------------------------------------------------------------------------------


def _cement_with_export(
    reference: ReferenceTables,
    screen: AdmissionScreen,
    axis: parameters.PeriodAxis,
    tariff: float,
) -> Run:
    """``mvp-cement`` solved at a stated CO₂ transport tariff.

    The tests below pass a **negative** tariff, which is a subsidy and not a forecast. It
    is how the export path is exercised on the real tables rather than on a fixture: with
    the reference data as it stands the capture route never pays at any positive tariff
    (note 20 item 55), so a positive-tariff test would assert an all-zero column and prove
    nothing about the mechanism. What is asserted here is the mechanism — the sign in C8,
    the C9 window, and that an exported tonne is not a vented tonne — none of which
    depends on the price being realistic.
    """
    premise = load_premise_tables("mvp-cement")
    sets = _screened_sets(reference, premise, screen)
    vintages = survival.vintage_capacity(premise, reference.unit)
    surviving = survival.surviving_capacity(vintages, reference.unit, PERIOD_YEARS)
    model = build.build_model(sets, surviving, axis, reference, tariff)
    result = solve.solve(model)
    tables = ledger.build_ledger(result, sets, axis, reference, tariff)
    return Run("mvp-cement", sets, model, result, tables)


@pytest.fixture(scope="session")
def cement_exporting(
    reference: ReferenceTables, screen: AdmissionScreen, axis: parameters.PeriodAxis
) -> Run:
    return _cement_with_export(reference, screen, axis, -1000.0)


def test_the_export_variable_respects_c9_and_earliest_year_together(
    cement_exporting: Run,
) -> None:
    """Export is positive only where **both** gates are open, and they are different gates.

    C9 (infrastructure availability) opens ``humber`` at 2030; ``unit_eligibility``'s
    ``earliest_year`` holds ``ccs_amine`` shut until 2035. At an available cluster the
    eligibility gate binds first, which is worth stating plainly: the two are both live and
    the later one wins. Neither was applied before — C9 was out of the slice, and
    ``earliest_year`` never reached a unit with no duty.
    """
    assert cement_exporting.result.termination_condition == "optimal"
    mix = cement_exporting.tables.carrier_mix
    exported = {
        int(row.period): float(row.exported)
        for row in mix[mix["carrier_id"] == "co2_captured"].itertuples()
    }
    assert exported[2021] == pytest.approx(0.0, abs=TOLERANCE)
    assert exported[2025] == pytest.approx(0.0, abs=TOLERANCE)
    assert exported[2030] == pytest.approx(0.0, abs=TOLERANCE), (
        "C9 opens humber at 2030, but earliest_year holds ccs_amine until 2035"
    )
    assert exported[2035] > TOLERANCE
    assert exported[2050] > TOLERANCE


def test_exported_co2_is_not_vented_and_so_is_not_charged(cement_exporting: Run) -> None:
    """**The sign that inverts the result if it is got wrong.**

    §5.4 charges carbon on ``d_{c,t}``, what is vented. A tonne that left through the pipe
    is not vented, so it attracts nothing — that is the entire economic case for capture.
    The statement is algebraic rather than comparative on purpose: a subsidised run
    *raises* total emissions, because being paid per tonne captured makes producing more
    of them worth while, so "carbon falls" would be the wrong assertion and would fail for
    a right reason. What must hold at every node is that the charge lands on the disposal
    and on nothing else.

    At the ``co2_process`` node, production splits into what ``ccs_amine`` draws and what
    is vented. Only the vented half is charged, and ``co2_captured`` itself carries no
    disposal variable at all: §5.2 forbids disposing of a ``product``, so the pipe is the
    only way out and it is priced by the tariff rather than by the carbon price.
    """
    tables = cement_exporting.tables
    disposal = tables.disposal
    assert "co2_captured" not in set(disposal["carrier_id"]), (
        "co2_captured is a `product`; §5.2's may_dispose gate forbids a disposal variable "
        "for it, and one would be a second, uncharged way out of the model"
    )

    mix = tables.carrier_mix
    charged = {
        (row.carrier_id, int(row.period)): row
        for row in mix.itertuples()
        if row.carrier_id in {"co2_process", "co2_fuel_fossil"}
    }
    vented = {
        (row.carrier_id, int(row.period)): row
        for row in disposal.itertuples()
    }
    captured_somewhere = False
    for key, row in charged.items():
        node = vented[key]
        assert node.carbon_charge == "charged"
        # produced = captured + vented, and the charge is on the vented half alone.
        assert row.produced - row.consumed == pytest.approx(
            node.quantity, abs=TOLERANCE
        )
        assert node.carbon_cost == pytest.approx(
            node.quantity * 1e-3 * node.carbon_price, rel=1e-9
        )
        if row.consumed > TOLERANCE:
            captured_somewhere = True
    assert captured_somewhere, (
        "the subsidised run must draw some CO₂ into ccs_amine, or this asserts nothing"
    )


def test_c8_still_closes_at_every_node_with_the_export_term(cement_exporting: Run) -> None:
    """The matrix check of §5.4, re-run with x in the balance.

    Nothing here asks the solver whether it was right: A and b come from the built model
    and the residual is computed against the returned solution, so a carrier node whose
    export term carries the wrong sign is caught even when HiGHS reports ``optimal``.
    """
    violations = solve.check_constraint_rows(
        cement_exporting.model, cement_exporting.result
    )
    assert violations == ()


def test_the_export_term_sums_into_the_reported_objective(cement_exporting: Run) -> None:
    """``cost_by_term`` has to sum to the objective, and the export term is a fifth row.

    It was also the first thing to break the sum: giving ``ccs_amine`` an activity variable
    made §5.4's biogenic credit live for the first time, and a ledger that omitted it was
    out by exactly the credit.
    """
    by_term = cement_exporting.tables.cost_by_term.groupby("term")["discounted"].sum()
    assert set(by_term.index) == set(ledger.COST_TERMS)
    assert float(by_term["export"]) < 0.0, "a negative tariff is a revenue, so the term is negative"
    assert float(by_term.sum()) == pytest.approx(
        cement_exporting.result.objective, rel=1e-9
    )


def test_export_unit_cost_is_the_tariff_less_the_export_price(
    reference: ReferenceTables,
) -> None:
    """§5.4 writes export as a revenue; §3.7 gives CO₂ a tariff. The unit cost is both.

    For ``co2_captured`` there is no ``export_price``, so the cost is the tariff alone and
    the objective term is positive — the site pays to be rid of it.
    """
    cost = parameters.export_unit_cost(reference, "co2_captured", PERIOD_YEARS)
    assert cost == [pytest.approx(40.0)] * len(PERIOD_YEARS), (
        "the synthetic co2_transport_tariff is £40/t flat across the horizon"
    )
    assert parameters.export_unit_cost(reference, "co2_captured", PERIOD_YEARS, 62.5) == [
        pytest.approx(62.5)
    ] * len(PERIOD_YEARS)


def test_an_export_with_no_price_at_all_fails_loud(reference: ReferenceTables) -> None:
    """The screen is the guard, and this is what happens if something gets past it.

    ``carb3.export.export_windows`` refuses an unpriced carrier, so this path should be
    unreachable. It raises rather than returning zeros because a zero-cost export is free
    disposal, and a silent zero is the failure the §3.2 screen exists to prevent one table
    earlier.
    """
    with pytest.raises(ValueError, match="unpriced export is free disposal"):
        parameters.export_unit_cost(reference, "clinker", PERIOD_YEARS)


def test_mvp_cement_known_activity_matches_the_throughput_that_sizes_its_duties() -> None:
    """``known_activity`` is the annual activity, ``known_capacity`` the nameplate.

    The kiln's activity is the clinker throughput 0.85 Mt/yr (cement worked example §5.1:
    utilisation 0.89474 on the 0.95 Mt/yr permit capacity), the grinder's is the cement
    throughput 1.13 Mt/yr, and the kiln's capacity stays the permit's 0.95.
    """
    premise = load_premise_tables("mvp-cement")
    detail = premise.premise_process_detail.set_index(["process_id", "valid_from_year"])
    kiln = detail.loc[("kiln_pyroprocessing", 2004)]
    assert float(kiln["known_capacity"]) == pytest.approx(0.95)
    assert float(kiln["known_activity"]) == pytest.approx(0.85)
    assert float(kiln["known_activity"]) <= float(kiln["known_capacity"])
    grinder = detail.loc[("cement_grinding", 1957)]
    assert float(grinder["known_activity"]) == pytest.approx(1.13)
    assert pd.isna(grinder["known_capacity"])
    throughput = premise.premise_throughput.set_index("carrier_id")["quantity"]
    assert float(kiln["known_activity"]) == pytest.approx(float(throughput["clinker"]))
    assert float(grinder["known_activity"]) == pytest.approx(float(throughput["cement"]))
