"""sets.py — minimal A2; Q, U, U_q via the three-table join; C10 widening; diagnosis.

The premise side is a fixture written here, not Lane D's ``carb3/data/premises/*.csv``: the
duty *structure* under test is read from the real reference tables either way, and only the
magnitude is synthetic, so nothing is weakened by owning the premise rows locally.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pandas as pd
import pytest
from test_load import write_premise_fixture

from carb3 import diagnose, duties, eligibility, load, sets

# The two duties of ``process_hot_water_and_steam`` at the dairy fixture, whose shares are read
# from ``activity_process_duty_profile``: LTH on heat_60_100 at grade 2, STM on heat_100_150
# at grade 3. ``known_activity`` is 1.0 PJ/yr, so quantity is the share itself.
DAIRY_G2 = ("fx-dairy", "process_hot_water_and_steam", "heat_60_100")
DAIRY_G3 = ("fx-dairy", "process_hot_water_and_steam", "heat_100_150")
# The spray dryer's top segment, 150 to 200 °C: a drying duty, so it sits on a drying band
# (§3.4), not on a heat band. It is the dairy's only grade-4 duty.
DAIRY_DRY_G4 = ("fx-dairy", "direct_heating", "drying_150_400")
# The spray dryer's air heating, 10.3 to 200 °C, split at the band edges it crosses (§3.4's
# rule on a stream heated once through): one duty per band, each sized by the span it adds.
DAIRY_DRY_SEGMENTS = {
    ("fx-dairy", "direct_heating", "drying_lt60"): (1, 0.261993),
    ("fx-dairy", "direct_heating", "drying_60_100"): (2, 0.210859),
    ("fx-dairy", "direct_heating", "drying_100_150"): (3, 0.263574),
    DAIRY_DRY_G4: (4, 0.263574),
}
# A real heat duty at grade 4 (PHEAT, process heat, at 150-400 °C), where the options join
# offers two grade-3 heat units. The dairy has no grade-4 heat duty, so the refusal side of
# C10 (the grade cascade) for heat is pinned here.
HEAT_G4_ACTIVITY = "Aircraft works"
HEAT_G4 = ("fx", "process_heating", "heat_150_400")
DAIRY_MOT = ("fx-dairy", "site_services", "motive_power")


@pytest.fixture(scope="module")
def reference() -> load.ReferenceTables:
    return load.load_reference_tables()


@pytest.fixture(scope="module")
def screen(reference: load.ReferenceTables) -> load.AdmissionScreen:
    return load.screen_units(reference)


@pytest.fixture
def premise_root(tmp_path: Path) -> Path:
    return write_premise_fixture(tmp_path / "premises")


def build(
    reference: load.ReferenceTables,
    screen: load.AdmissionScreen,
    root: Path,
    premise_id: str = "fx-dairy",
) -> sets.ModelSets:
    premise = load.load_premise_tables(premise_id, root)
    return sets.build_sets(reference, premise, screen, load.PERIOD_YEARS)


@pytest.fixture
def dairy(reference, screen, premise_root: Path) -> sets.ModelSets:
    return build(reference, screen, premise_root)


# ------------------------------------------------------------------ the frozen contract


def test_duty_carries_the_derived_structure() -> None:
    """Plan §3.3: which duty, on which carrier, at which grade_rank; only quantity is hand-written."""
    fields = {f.name for f in dataclasses.fields(duties.Duty)}
    assert fields == {
        "premise_id",
        "process_id",
        "carrier_id",
        "grade_rank",
        "quantity",
    }


def test_model_sets_carry_the_three_eligibility_columns() -> None:
    """Plan §3.1: earliest_year, max_share and min_duty are all live and all honoured."""
    fields = {f.name for f in dataclasses.fields(sets.ModelSets)}
    assert {"earliest_year", "max_share", "min_duty"} <= fields
    assert {"periods", "duties", "units", "eligible"} <= fields


def test_unservable_duty_names_premise_and_period() -> None:
    """Plan §5.2: infeasibility is diagnosed by name, not raised."""
    fields = {f.name for f in dataclasses.fields(diagnose.UnservableDuty)}
    assert fields == {"duty", "period", "removed"}


def test_signatures(assert_signature) -> None:
    assert_signature(duties, "derive_duties", ("reference", "premise", "periods"))
    assert_signature(sets, "build_sets", ("reference", "premise", "screen", "periods"))
    assert_signature(diagnose, "diagnose_unservable_duties", ("sets", "screen"))
    # ``carb3_activity`` is the one addition to the scaffolded signatures. See the module
    # header: unit_eligibility is keyed on the activity and Duty carries none, and 29 of the
    # 215 process_id values appear under more than one activity. ``premise`` is the second,
    # optional: the recovery unit size screen (§3.5) is judged against the premise's
    # incumbents, and without it eligible_units and build_sets would disagree.
    assert_signature(eligibility, "eligible_units", ("reference", "duty", "admitted", "carb3_activity", "premise")
    )


def test_duty_key_is_premise_process_carrier() -> None:
    duty = duties.Duty("p", "proc", "heat_60_100", 2, {2021: 1.0})
    assert duty.key == ("p", "proc", "heat_60_100")


# ------------------------------------------------------------------- the minimal A2


def test_a2_derives_structure_from_the_duty_profile(dairy: sets.ModelSets) -> None:
    """Plan §3.3: the duty profile is genuinely read, so grade bands and carriers resolve."""
    by_key = {d.key: d for d in dairy.duties}
    assert DAIRY_G2 in by_key and DAIRY_G3 in by_key
    assert by_key[DAIRY_G2].carrier_id == "heat_60_100"
    assert by_key[DAIRY_G2].grade_rank == 2
    assert by_key[DAIRY_G3].grade_rank == 3
    assert by_key[DAIRY_DRY_G4].grade_rank == 4


def test_a2_grade_rank_is_none_only_where_the_carrier_is_not_gradeable(
    reference: load.ReferenceTables, dairy: sets.ModelSets
) -> None:
    """§3.3's rule: a heat duty with no grade is invisible to C10 and fails silently."""
    carrier = reference.carrier.set_index("carrier_id")
    for duty in dairy.duties:
        gradeable = bool(carrier.loc[duty.carrier_id, "is_gradeable"]) is True
        assert (duty.grade_rank is not None) == gradeable


def test_a2_takes_only_the_magnitude_from_the_premise(dairy: sets.ModelSets) -> None:
    """quantity = known_activity x duty_share: §3.3 makes the share one of useful energy."""
    by_key = {d.key: d for d in dairy.duties}
    assert by_key[DAIRY_G2].quantity[2021] == pytest.approx(1.0 * 0.57446)
    assert by_key[DAIRY_G3].quantity[2021] == pytest.approx(1.0 * 0.42554)
    assert by_key[DAIRY_DRY_G4].quantity[2021] == pytest.approx(0.4 * 0.263574)
    # Flat across the horizon: the slice models no demand growth.
    assert set(by_key[DAIRY_G2].quantity) == set(load.PERIOD_YEARS)
    assert len(set(by_key[DAIRY_G2].quantity.values())) == 1


def test_a2_resolves_both_worked_example_activities(
    reference, screen, premise_root: Path
) -> None:
    """Plan §3.3: both are in the register, of 55."""
    register = reference.activity_process_register["carb3_activity"]
    assert {"Cement Works", "Food Processing Centre"} <= set(register)
    assert build(reference, screen, premise_root, "fx-dairy").duties
    assert build(reference, screen, premise_root, "fx-cement").duties


def test_d16_removes_the_kiln_duty_and_keeps_the_grinder(
    reference, screen, premise_root: Path
) -> None:
    """The cement worked example §3.2: "kiln_pyroprocessing is not one of them".

    Its units make ``clinker``, a ``product`` with ``may_export`` false, so D16 (the site
    boundary on the carrier) removes the premise-level duty row and C8 (carrier balance)
    pins the kilns' activity instead. ``cement_grinding``'s row remains, which is what
    V32(b) checks.
    """
    cement = build(reference, screen, premise_root, "fx-cement")
    processes = {d.process_id for d in cement.duties}
    assert "kiln_pyroprocessing" not in processes
    assert "cement_grinding" in processes


def test_a2_reports_a_process_it_cannot_size_rather_than_raising(
    reference, premise_root: Path
) -> None:
    """A blank ``known_activity`` yields no duty, and the process is **named**.

    This test asserted a raise until the synthetic premises met it. §3.10 requires
    ``known_activity > 0 if present``, so the column cannot state a *known* zero, and two
    ``mvp-cement`` processes — ``clinker_cooling`` and ``site_services`` — have a genuine
    duty of 0.00000 PJ/yr and are written blank with the reason in ``provenance``
    (the premise README's finding 5). Raising made a legitimate premise unloadable, and
    reading the blank as zero is the failure the §3.2 screen exists to prevent one table
    along. The third answer is the one here: derive no duty, and make the silence
    impossible by naming every process it happened to.
    """
    root = write_premise_fixture(
        premise_root,
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,known_activity,provenance,confidence\n"
            "fx-dairy,process_hot_water_and_steam,2021,,fixture,high\n"
        ),
    )
    premise = load.load_premise_tables("fx-dairy", root)
    assert duties.derive_duties(reference, premise, load.PERIOD_YEARS) == ()
    assert duties.processes_without_activity(premise) == ("process_hot_water_and_steam",)


_UNITS_HEADER = (
    "premise_id,process_id,valid_from_year,cohort_id,unit_id,commissioned_year,"
    "capacity_share,provenance,confidence\n"
)


def test_a2_refuses_a_product_process_that_names_no_unit(
    reference, premise_root: Path
) -> None:
    """A process whose eligible units make a product must name the unit it runs (§3.10.2).

    With no ``premise_process_unit`` row the product test falls back to every eligible
    unit, and one that makes no product turns a mass into an energy duty. The slice has no
    A4 (the back-solve of installed capacity) to resolve unknown plant, so it refuses.
    """
    root = write_premise_fixture(
        premise_root,
        premise_process_unit=(
            _UNITS_HEADER
            + "fx-cement,kiln_pyroprocessing,2021,1,kiln_dry_gas,,,fixture,high\n"
        ),
    )
    premise = load.load_premise_tables("fx-cement", root)
    with pytest.raises(
        duties.DutyDerivationError,
        match="product_process_names_no_unit.*'cement_grinding'.*'cement'",
    ):
        duties.derive_duties(reference, premise, load.PERIOD_YEARS)


def test_a2_refuses_an_unnamed_maker_of_an_internal_product(
    reference, premise_root: Path
) -> None:
    """The refusal is on the carrier kind, not the export flag: ``clinker`` counts too."""
    root = write_premise_fixture(
        premise_root,
        premise_process_unit=(
            _UNITS_HEADER
            + "fx-cement,cement_grinding,2021,1,grinder_mixer_elec,,,fixture,high\n"
        ),
    )
    premise = load.load_premise_tables("fx-cement", root)
    with pytest.raises(
        duties.DutyDerivationError,
        match="product_process_names_no_unit.*'kiln_pyroprocessing'.*'clinker'",
    ):
        duties.derive_duties(reference, premise, load.PERIOD_YEARS)


def test_a2_lets_an_energy_process_name_no_unit(reference, premise_root: Path) -> None:
    """A process none of whose eligible units makes a product is not refused.

    ``fx-dairy`` names a unit on its boiler house only; ``direct_heating`` and
    ``site_services`` name none and still derive their energy duties.
    """
    premise = load.load_premise_tables("fx-dairy", premise_root)
    derived = {d.process_id for d in duties.derive_duties(reference, premise, load.PERIOD_YEARS)}
    assert {"direct_heating", "site_services"} <= derived


def test_a2_fails_loud_with_no_process_valid_at_the_base_year(
    reference, premise_root: Path
) -> None:
    """§3.10's completeness rule: an interval that closed before the base year is history."""
    root = write_premise_fixture(
        premise_root,
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,valid_to_year,known_activity,"
            "provenance,confidence\n"
            "fx-dairy,process_hot_water_and_steam,1990,2010,1.0,fixture,high\n"
        ),
    )
    premise = load.load_premise_tables("fx-dairy", root)
    with pytest.raises(duties.DutyDerivationError, match="no_process_valid_in_base_year"):
        duties.derive_duties(reference, premise, load.PERIOD_YEARS)


# --------------------------------------------------- U_q and C10, in both directions


def test_a2_splits_the_spray_dryer_at_the_band_edges(dairy: sets.ModelSets) -> None:
    """§3.4's band segments: four duties on four bands, each its temperature rise's share of the air's
    heat, and together the whole drying duty (0.4 PJ/yr in the fixture)."""
    by_key = {d.key: d for d in dairy.duties}
    dry = {key: d for key, d in by_key.items() if key[1] == "direct_heating"}
    assert set(dry) == set(DAIRY_DRY_SEGMENTS)
    for key, (rank, share) in DAIRY_DRY_SEGMENTS.items():
        assert dry[key].grade_rank == rank
        assert dry[key].quantity[2021] == pytest.approx(0.4 * share)
    assert sum(d.quantity[2021] for d in dry.values()) == pytest.approx(0.4)


def test_c10_a_heat_pump_dryer_serves_the_low_segments_only(dairy: sets.ModelSets) -> None:
    """``dryer_heat_pump`` is grade 2 (note 20 item 69), so C10 (the grade cascade) admits
    it to the two band segments below 100 °C and refuses it the two above, while the incumbent
    grade-4 gas dryer still reaches every segment."""
    low = [key for key, (rank, _) in DAIRY_DRY_SEGMENTS.items() if rank <= 2]
    high = [key for key, (rank, _) in DAIRY_DRY_SEGMENTS.items() if rank > 2]
    for key in low:
        assert "dryer_heat_pump" in dairy.eligible[key]
    for key in high:
        assert "dryer_heat_pump" not in dairy.eligible[key]
    for key in DAIRY_DRY_SEGMENTS:
        assert "dryer_direct_gas" in dairy.eligible[key]


def test_only_a_dryer_serves_a_drying_duty(reference, screen) -> None:
    """§3.4: for every ``DRY`` row of the duty profile, U_q holds ``DRY`` units only.

    ``unit_eligibility`` is keyed by process, so a row offering a hot-water heat pump, a
    boiler or a furnace at a drying process reaches the drying duty. A drying duty sits on a
    drying band and only a dryer's output is one, so C10's (the grade cascade's) family test
    refuses the rest; this checks it does on every drying row, and that each row keeps at
    least one dryer. It reads the carrier from the data, so it held unchanged when drying
    moved off the heat bands (note 25).
    """
    profile = reference.activity_process_duty_profile
    family = reference.unit.set_index("unit_id")["duty_family"]
    rows = profile[profile["duty_family"] == "DRY"]
    assert len(rows) > 0
    for _, row in rows.iterrows():
        duty = duties.Duty(
            "fx", str(row["process_id"]), str(row["carrier_id"]), int(row["grade_rank"]),
            {2021: 1.0},
        )
        units = eligibility.eligible_units(
            reference, duty, screen.admitted, carb3_activity=str(row["carb3_activity"])
        )
        assert units, (row["carb3_activity"], row["process_id"], row["carrier_id"])
        assert set(family.loc[sorted(units)]) == {"DRY"}, (
            row["carb3_activity"], row["process_id"], sorted(units),
        )


def test_c10_a_grade_3_unit_serves_a_grade_2_duty(dairy: sets.ModelSets) -> None:
    """C10 (the grade cascade) widens U_q downwards: heat made hotter still serves cooler."""
    assert "boiler_lt_gas" in dairy.eligible[DAIRY_G2]
    assert "boiler_lt_gas" in dairy.eligible[DAIRY_G3]


def test_c10_a_grade_3_unit_is_refused_a_grade_4_duty(reference, screen) -> None:
    """The direction that matters. Nothing raises heat to a grade the plant cannot make.

    Getting this inequality backwards is a silent wrong answer, not a crash, which is why
    both directions are asserted rather than one. The duty is heat, not drying: the dairy's
    grade-4 duty is the spray dryer's top segment, where a boiler is refused by family before
    its grade is read, so it would pass for the wrong reason (note 25 check 10).
    """
    elig = reference.unit_eligibility
    offered = set(elig.loc[
        (elig["carb3_activity"] == HEAT_G4_ACTIVITY) & (elig["process_id"] == HEAT_G4[1]),
        "unit_id",
    ])
    grade = reference.unit.set_index("unit_id")["grade_out"]
    refused = {"boiler_lt_biomethane", "heat_pump_ht"}
    assert refused <= offered
    assert {int(grade[u]) for u in refused} == {3}
    duty = duties.Duty(*HEAT_G4, 4, {2021: 1.0})
    units = eligibility.eligible_units(
        reference, duty, screen.admitted, carb3_activity=HEAT_G4_ACTIVITY
    )
    assert units, "the duty keeps a grade-4 unit, so the refusal is not vacuous"
    assert not refused & units
    assert all(int(grade[u]) >= 4 for u in units)


def test_c10_never_crosses_heat_and_drying(reference) -> None:
    """§3.4: drying is a grade family of its own, so C10's (the grade cascade's) family test
    keeps a boiler off a spray dryer and a dryer off a steam duty, whatever the grades. A
    grade-4 heat unit (``resistance_heater_lt``, the electrode steam boiler) would reach the
    spray dryer's top segment by grade alone, and a grade-4 dryer a 150-400 °C steam duty."""
    families = eligibility._grade_families(reference)
    assert families["drying_150_400"] == "drying"
    assert not eligibility._serves(_unit(4), {"heat_150_400"}, _duty("drying_150_400", 4), families)
    assert not eligibility._serves(_unit(4), {"heat_150_400"}, _duty("drying_lt60", 1), families)
    assert not eligibility._serves(_unit(4), {"drying_150_400"}, _duty("heat_150_400", 4), families)
    assert not eligibility._serves(_unit(4), {"drying_150_400"}, _duty("heat_lt60", 1), families)


def test_c10_drying_runs_as_heat_does(reference) -> None:
    """Note 25 check 7, on carb3's side: a hotter drying band serves a cooler drying duty, and
    a grade-2 dryer is refused a grade-3 one."""
    families = eligibility._grade_families(reference)
    assert eligibility._serves(_unit(4), {"drying_150_400"}, _duty("drying_60_100", 2), families)
    assert eligibility._serves(_unit(2), {"drying_60_100"}, _duty("drying_60_100", 2), families)
    assert not eligibility._serves(_unit(2), {"drying_60_100"}, _duty("drying_100_150", 3), families)


def test_no_dryer_serves_a_duty_that_is_not_drying(reference, screen) -> None:
    """Note 25 check 5: over the whole duty profile, no dryer is in U_q of a duty that is not
    ``DRY``. Before drying had its own carriers, 11 options rows let a dryer serve hot water,
    process heat or steam, among them two at Paper Mill ``paper_machine_drying``."""
    profile = reference.activity_process_duty_profile
    family = reference.unit.set_index("unit_id")["duty_family"]
    dryers = set(family[family == "DRY"].index)
    rows = profile[profile["duty_family"] != "DRY"]
    assert len(rows) > 0
    for _, row in rows.iterrows():
        rank = None if pd.isna(row["grade_rank"]) else int(row["grade_rank"])
        duty = duties.Duty(
            "fx", str(row["process_id"]), str(row["carrier_id"]), rank, {2021: 1.0}
        )
        units = eligibility.eligible_units(
            reference, duty, screen.admitted, carb3_activity=str(row["carb3_activity"])
        )
        assert not units & dryers, (row["carb3_activity"], row["process_id"], sorted(units))


def test_c10_a_grade_2_unit_is_refused_a_grade_3_duty(dairy: sets.ModelSets) -> None:
    assert "heat_pump_lt_air" in dairy.eligible[DAIRY_G2]
    assert "heat_pump_lt_air" not in dairy.eligible[DAIRY_G3]


def test_site_space_heat_takes_a_grade_1_unit(reference, dairy: sets.ModelSets) -> None:
    """``site_services`` space heating is ``heat_lt60`` (note 20 item 73), so the grade-1
    space-heat heat pump serves it beside the grade-2 boilers, which C10 lets serve a colder
    band. The refusal side of C10 is pinned at the boiler house's grade-3 duty above."""
    unit = reference.unit.set_index("unit_id")
    assert int(unit.loc["heat_pump_spc_air", "grade_out"]) == 1
    assert int(unit.loc["boiler_spc_gas", "grade_out"]) == 2
    service_g1 = dairy.eligible[("fx-dairy", "site_services", "heat_lt60")]
    assert {"heat_pump_spc_air", "boiler_spc_gas"} <= service_g1


def _duty(carrier_id: str, grade_rank: int | None) -> duties.Duty:
    return duties.Duty("fx", "p", carrier_id, grade_rank, {2021: 1.0})


def _unit(grade_out: int | None) -> pd.Series:
    return pd.Series({"grade_out": pd.NA if grade_out is None else grade_out})


def test_c10_cooling_runs_the_other_way(reference) -> None:
    """Note 22 Task 9. For cooling, rank 1 is the coldest band, so the cascade is reversed:
    a sub-zero plant (``grade_out`` 1) serves a chilled-water duty (rank 2), and a cooling
    tower (``grade_out`` 3, ambient heat rejection) is refused a sub-zero duty (rank 1)."""
    families = eligibility._grade_families(reference)
    chilled = _duty("cooling_0_15", 2)
    freezer = _duty("cooling_lt0", 1)
    assert eligibility._serves(_unit(1), {"cooling_lt0"}, chilled, families)
    assert eligibility._serves(_unit(2), {"cooling_0_15"}, chilled, families)
    assert not eligibility._serves(_unit(3), {"cooling_gt15"}, freezer, families)
    assert not eligibility._serves(_unit(2), {"cooling_0_15"}, freezer, families)


def test_c10_never_crosses_grade_families(reference) -> None:
    """A heat unit's ``grade_out`` 2 says nothing about cooling: before the family test,
    ``heat_pump_lt_reject`` (heat, ``grade_out`` 2) sat in U_q for a rank-2 chilled-water
    duty, and a chiller would have sat in U_q for a rank-2 heat duty."""
    families = eligibility._grade_families(reference)
    assert not eligibility._serves(_unit(2), {"heat_60_100"}, _duty("cooling_0_15", 2), families)
    assert not eligibility._serves(_unit(2), {"cooling_0_15"}, _duty("heat_60_100", 2), families)


def test_a_non_gradeable_duty_matches_on_the_carrier_instead(
    dairy: sets.ModelSets,
) -> None:
    """``motive_power`` has no cascade, so the test is the plain one: does the unit make it.

    Without this the eligibility row alone would let a gas boiler serve a motive-power duty,
    because ``site_services`` offers both and no grade constrains the match.
    """
    assert dairy.eligible[DAIRY_MOT] == {"motor_elec"}
    assert "boiler_spc_gas" not in dairy.eligible[DAIRY_MOT]


def test_u_q_is_restricted_to_the_admitted_set(
    dairy: sets.ModelSets, screen: load.AdmissionScreen
) -> None:
    """The §3.2 screen and the join compose: a dropped unit reaches no duty at all."""
    dropped = {d.unit_id for d in screen.dropped}
    for units in dairy.eligible.values():
        assert not (units & dropped)
        assert units <= screen.admitted
    assert "boiler_lt_hydrogen" not in dairy.eligible[DAIRY_G3]
    assert "heat_exchanger_lt_steam" not in dairy.eligible[DAIRY_G3]


def test_activity_level_rows_do_not_reach_a_duty_they_should_not(
    reference, dairy: sets.ModelSets
) -> None:
    """The documented rule for the 142 blank-``process_id`` rows (plan §10).

    They are activity-level supply and reach every process of the activity; what stops them
    reaching a duty they should not is the carrier and grade test, not the key. The three
    that reach the dairy are ``pv_rooftop``, ``pv_ground_mount`` and ``battery_2h``, none of
    which makes heat or motive power.
    """
    elig = reference.unit_eligibility
    blank = elig[elig["process_id"].isna()]
    assert len(blank) == 142
    activity_level = set(
        blank[blank["carb3_activity"] == "Food Processing Centre"]["unit_id"]
    )
    assert activity_level == {"pv_rooftop", "pv_ground_mount", "battery_2h"}
    for units in dairy.eligible.values():
        assert not (units & activity_level)


def test_eligible_units_needs_the_activity(reference, screen, dairy) -> None:
    """33 of the 228 process_id values with eligibility rows appear under more than one activity.

    29 of 215 until 2026-09-26, when the mobile-plant units gave the shared mobile-plant
    process_ids (``drilling``, ``haulage``, ``mobile_plant``, ``extraction_loading``) rows.
    """
    elig = reference.unit_eligibility
    named = elig[elig["process_id"].notna()]
    per_process = named.groupby("process_id")["carb3_activity"].nunique()
    assert int((per_process > 1).sum()) == 33
    assert "site_services" in set(per_process[per_process > 1].index)

    duty = next(d for d in dairy.duties if d.key == DAIRY_G2)
    with pytest.raises(TypeError):
        eligibility.eligible_units(reference, duty, screen.admitted)  # type: ignore[call-arg]


# ------------------------------------------------ the three eligibility columns


def test_earliest_year_is_carried_out_to_the_lp(dairy: sets.ModelSets) -> None:
    """9 rows, 2030/2035/2040. A bound of zero on new capacity before the year, not a drop."""
    assert dairy.earliest_year[(DAIRY_G2, "heat_pump_ht")] == 2030
    assert dairy.earliest_year[(DAIRY_G3, "heat_pump_ht")] == 2030
    assert "heat_pump_ht" in dairy.eligible[DAIRY_G2]


def test_max_share_zero_is_a_hard_prohibition(
    reference, dairy: sets.ModelSets
) -> None:
    """``boiler_lt_coal`` at ``Food Processing Centre`` carries max_share 0.00.

    It is removed from U_q rather than bounded inside it: a unit that may take no share of a
    duty is not eligible for it, and leaving it in would make the prohibition depend on C1
    (duty satisfaction) being written correctly downstream.
    """
    elig = reference.unit_eligibility
    row = elig[(elig["unit_id"] == "boiler_lt_coal")
               & (elig["carb3_activity"] == "Food Processing Centre")]
    assert float(row["max_share"].iloc[0]) == 0.0
    assert "boiler_lt_coal" in dairy.units, "it passes the §3.2 screen; eligibility stops it"
    assert "boiler_lt_coal" not in dairy.eligible[DAIRY_G2]
    assert "boiler_lt_coal" not in dairy.eligible[DAIRY_G3]
    assert (DAIRY_G2, "boiler_lt_coal") not in dairy.max_share


def test_a_positive_max_share_is_recorded_as_a_c1_cap(
    reference, screen, premise_root: Path
) -> None:
    """The cap itself, on a copy of the table: all four real rows are inert in this slice.

    Three sit on ``cement_grinding`` and ``kiln_pyroprocessing``, whose duties D16 removes or
    the carrier test empties, and the fourth is the 0.00 prohibition above — so the only way
    to exercise the bound is to state one.
    """
    elig = reference.unit_eligibility.copy()
    row = (
        (elig["unit_id"] == "boiler_lt_gas")
        & (elig["carb3_activity"] == "Food Processing Centre")
        & (elig["process_id"] == "process_hot_water_and_steam")
    )
    assert int(row.sum()) == 1
    elig.loc[row, "max_share"] = 0.35
    capped = dataclasses.replace(reference, unit_eligibility=elig)

    model = build(capped, screen, premise_root)
    assert model.max_share[(DAIRY_G2, "boiler_lt_gas")] == pytest.approx(0.35)
    assert "boiler_lt_gas" in model.eligible[DAIRY_G2]


def test_min_duty_screens_a_unit_out_below_its_floor(
    reference, screen, premise_root: Path
) -> None:
    """15 rows. ``heat_pump_lt_air`` carries 0.01 at the dairy, so a small duty loses it.

    Minimum viable scale is this screen and never a fixed-charge binary (§2.3): the decision
    is made outside the LP, in A2, exactly as §3.5.1 says.
    """
    root = write_premise_fixture(
        premise_root,
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,known_activity,provenance,confidence\n"
            "fx-dairy,process_hot_water_and_steam,2021,0.001,fixture,high\n"
        ),
    )
    small = build(reference, screen, root)
    assert "heat_pump_lt_air" not in small.eligible[DAIRY_G2]
    assert "heat_pump_lt_reject" not in small.eligible[DAIRY_G2]
    # boiler_lt_gas carries no min_duty row, so the floor removes nothing from it.
    assert "boiler_lt_gas" in small.eligible[DAIRY_G2]


def test_min_duty_admits_a_unit_that_clears_its_floor(dairy: sets.ModelSets) -> None:
    assert dairy.min_duty[(DAIRY_G2, "heat_pump_lt_air")] == pytest.approx(0.01)
    assert "heat_pump_lt_air" in dairy.eligible[DAIRY_G2]
    # The grade-3 duty is above heat_pump_lt_air's grade_out, so C10 removes it there and
    # no min_duty entry survives for it either.
    assert (DAIRY_G3, "heat_pump_lt_air") not in dairy.min_duty


def test_min_duty_reads_the_right_activitys_row(
    reference, screen, premise_root: Path
) -> None:
    """``heat_pump_lt_air`` carries a 0.01 floor at the dairy and none at site_services.

    The floor is keyed by process, so reading the wrong process's row would apply a floor the
    duty never had — the same failure the missing ``carb3_activity`` would cause one level up.
    """
    dairy = build(reference, screen, premise_root)
    assert (DAIRY_G2, "heat_pump_lt_air") in dairy.min_duty
    service_g1 = ("fx-dairy", "site_services", "heat_lt60")
    assert "heat_pump_lt_air" in dairy.eligible[service_g1]
    assert (service_g1, "heat_pump_lt_air") not in dairy.min_duty


# ------------------------------------------- units the eligibility columns drop, reported


def _dropped(model: sets.ModelSets, reason: str) -> list[eligibility.EligibilityDrop]:
    return [d for d in model.eligibility_dropped if d.reason == reason]


def test_a_zero_max_share_is_reported_not_silent(dairy: sets.ModelSets) -> None:
    """``boiler_lt_coal`` is removed from U_q by its 0.00 ``max_share``; the run report must
    be able to say so, because a unit that vanishes with no record reads as a data gap."""
    rows = [d for d in _dropped(dairy, "max_share") if d.unit_id == "boiler_lt_coal"]
    assert rows
    assert {d.premise_id for d in rows} == {"fx-dairy"}
    assert {d.process_id for d in rows} == {"process_hot_water_and_steam"}
    assert all("max_share 0.00" in d.detail for d in rows)


def test_a_unit_that_clears_its_floor_is_not_reported(dairy: sets.ModelSets) -> None:
    assert not [d for d in dairy.eligibility_dropped if d.unit_id == "heat_pump_lt_air"]


def test_a_min_duty_drop_is_reported_with_the_floor_and_the_duty(
    reference, screen, premise_root: Path
) -> None:
    root = write_premise_fixture(
        premise_root,
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,known_activity,provenance,confidence\n"
            "fx-dairy,process_hot_water_and_steam,2021,0.001,fixture,high\n"
        ),
    )
    small = build(reference, screen, root)
    rows = [d for d in _dropped(small, "min_duty") if d.unit_id == "heat_pump_lt_air"]
    assert rows
    assert {d.process_id for d in rows} == {"process_hot_water_and_steam"}
    assert "0.01" in rows[0].detail


def test_only_units_the_other_tests_would_admit_are_reported(
    dairy: sets.ModelSets, reference
) -> None:
    """A unit C10 (the grade cascade) or the §3.2 screen removed is already accounted for
    elsewhere; reporting it here as a ``min_duty`` or ``max_share`` drop would be false."""
    reported = {d.unit_id for d in dairy.eligibility_dropped}
    assert reported <= dairy.units
    assert "heat_pump_lt_air" not in reported


def test_a_supply_unit_dropped_by_min_duty_is_reported(reference, screen, tmp_path) -> None:
    """``ccs_amine`` is a supply unit (no duty) and carries a 0.25 floor, read against the
    kiln's ``known_activity``. Shrink the kiln below it and the train drops out of supply."""
    base = {
        d.unit_id for d in build(
            reference, screen, write_premise_fixture(tmp_path / "a"), "fx-cement"
        ).eligibility_dropped
    }
    assert "ccs_amine" not in base
    small_kiln = write_premise_fixture(
        tmp_path / "b",
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,known_activity,provenance,confidence\n"
            "fx-cement,kiln_pyroprocessing,2021,0.1,fixture,high\n"
            "fx-cement,cement_grinding,2021,0.3,fixture,high\n"
        ),
    )
    model = build(reference, screen, small_kiln, "fx-cement")
    rows = [d for d in model.eligibility_dropped if d.unit_id == "ccs_amine"]
    assert [(d.reason, d.process_id) for d in rows] == [("min_duty", "kiln_pyroprocessing")]
    assert "ccs_amine" not in model.supply.get("co2_captured", frozenset())


def test_a_supply_floor_that_cannot_be_read_is_reported_not_applied(
    reference, screen, tmp_path
) -> None:
    """A blank ``known_activity`` with a stated ``known_capacity`` leaves ``ccs_amine``'s
    0.25 floor unreadable. The unit is kept, and the skip is recorded as
    ``min_duty_unchecked`` rather than passing silently."""
    root = write_premise_fixture(
        tmp_path,
        premise_process_detail=(
            "premise_id,process_id,valid_from_year,known_capacity,known_activity,"
            "provenance,confidence\n"
            "fx-cement,kiln_pyroprocessing,2021,0.95,,fixture,high\n"
            "fx-cement,cement_grinding,2021,,0.3,fixture,high\n"
        ),
    )
    model = build(reference, screen, root, "fx-cement")
    rows = [d for d in model.eligibility_dropped if d.unit_id == "ccs_amine"]
    assert [(d.reason, d.process_id) for d in rows] == [
        ("min_duty_unchecked", "kiln_pyroprocessing")
    ]
    assert "0.25" in rows[0].detail
    assert "ccs_amine" in model.supply.get("co2_captured", frozenset())


def test_the_run_report_words_the_blank_activity_note(dairy: sets.ModelSets, capsys) -> None:
    import dataclasses

    from carb3.__main__ import PremiseRun, _print_premise

    model = dataclasses.replace(
        dairy, no_activity=("a_process", "b_process"), capacity_only=("b_process",)
    )
    _print_premise(PremiseRun(premise_id="fx-dairy", sets=model, blocked="stub"))
    out = capsys.readouterr().out
    assert "no known_activity" in out
    assert "b_process (capacity only)" in out
    assert "a_process (capacity only)" not in out


def test_the_run_report_prints_the_eligibility_drops(dairy: sets.ModelSets, capsys) -> None:
    from carb3.__main__ import PremiseRun, _print_premise

    _print_premise(PremiseRun(premise_id="fx-dairy", sets=dairy, blocked="stub"))
    out = capsys.readouterr().out
    assert "eligibility drop" in out
    assert "boiler_lt_coal" in out
    assert "max_share" in out


# --------------------------------------------------------- unservable-duty diagnosis


def test_a_servable_premise_diagnoses_nothing(
    dairy: sets.ModelSets, screen: load.AdmissionScreen
) -> None:
    assert diagnose.diagnose_unservable_duties(dairy, screen) == ()


def test_an_unservable_duty_is_named_with_premise_and_period(
    reference, screen, premise_root: Path
) -> None:
    """Plan §5.2: reported by name before the LP is built, not raised.

    The case is built by refusing every dryer at the admission screen, which empties U_q for
    ``fx-dairy``'s four drying duties. This test once used ``fx-cement``'s grinder, which
    named no unit: the product test fell back to every eligible unit, the activity's PV rows
    among them, read the grinder as an energy process and derived a ``motive_power`` duty
    nothing could serve. That is the misreading
    :func:`carb3.duties._refuse_unnamed_product_process` now refuses, so it cannot be the
    example.
    """
    dryers = {"dryer_direct_coal", "dryer_direct_gas", "dryer_electric", "dryer_heat_pump"}
    assert dryers <= screen.admitted
    no_dryers = load.AdmissionScreen(
        admitted=screen.admitted - dryers,
        dropped=screen.dropped
        + tuple(load.UnitDrop(unit_id=u, leg="capex", detail="fixture") for u in sorted(dryers)),
    )
    dairy = build(reference, no_dryers, premise_root)
    drying = {key for key in dairy.eligible if key[1] == "direct_heating"}
    assert len(drying) == 4
    assert all(dairy.eligible[key] == frozenset() for key in drying)

    reported = diagnose.diagnose_unservable_duties(dairy, no_dryers)
    assert reported
    assert {r.duty for r in reported} == drying
    assert {r.period for r in reported} == set(load.PERIOD_YEARS)
    assert all(r.removed for r in reported)
    assert all(isinstance(d, load.UnitDrop) for r in reported for d in r.removed)


def test_a_duty_gated_shut_by_earliest_year_is_diagnosed_per_period(
    reference, screen, premise_root: Path
) -> None:
    """A unit unavailable until 2030 leaves the duty unservable in 2021 and 2025.

    Built by shrinking U_q to ``heat_pump_ht`` alone, which carries ``earliest_year`` 2030.
    The fixture's incumbent is moved to ``heat_pump_ht`` as well, since the loader refuses an
    incumbent that ``unit_eligibility`` does not admit (V33, plant is named one unit at a
    time, leg a).
    """
    premise_root = write_premise_fixture(
        premise_root,
        premise_process_unit=(
            "premise_id,process_id,valid_from_year,cohort_id,unit_id,commissioned_year,"
            "capacity_share,provenance,confidence\n"
            "fx-dairy,process_hot_water_and_steam,2021,1,heat_pump_ht,2005,1.0,fixture,high\n"
        ),
    )
    elig = reference.unit_eligibility
    keep = ~(
        (elig["carb3_activity"] == "Food Processing Centre")
        & (elig["process_id"] == "process_hot_water_and_steam")
        & (elig["unit_id"] != "heat_pump_ht")
    )
    narrowed = dataclasses.replace(reference, unit_eligibility=elig[keep])

    model = build(narrowed, screen, premise_root)
    assert model.eligible[DAIRY_G2] == {"heat_pump_ht"}
    reported = diagnose.diagnose_unservable_duties(model, screen)
    gated = {r.period for r in reported if r.duty == DAIRY_G2}
    assert gated == {2021, 2025}
    assert 2030 not in gated


def test_diagnosis_is_data_not_an_exception(
    reference, screen, premise_root: Path
) -> None:
    """§5.2 keeps infeasibility an expected outcome; build_sets returns rather than raises."""
    cement = build(reference, screen, premise_root, "fx-cement")
    assert isinstance(cement, sets.ModelSets)
    assert isinstance(diagnose.diagnose_unservable_duties(cement, screen), tuple)


def test_sets_carry_the_periods_and_the_admitted_set(
    dairy: sets.ModelSets, screen: load.AdmissionScreen
) -> None:
    assert dairy.periods == load.PERIOD_YEARS
    assert dairy.units == screen.admitted
    assert set(dairy.eligible) == {d.key for d in dairy.duties}
    assert all(isinstance(k, tuple) and len(k) == 3 for k in dairy.eligible)


# ------------------------------------------------- the recovery unit size screen (§3.5)


def _real(premise_id: str) -> load.PremiseTables:
    return load.load_premise_tables(premise_id)


def _with_cohorts(premise: load.PremiseTables, cohorts: pd.DataFrame) -> load.PremiseTables:
    return dataclasses.replace(premise, premise_process_unit=cohorts)


def test_incumbent_reject_skips_a_cohort_with_no_commissioned_year(reference) -> None:
    """A cohort with a blank ``commissioned_year`` carries no incumbent capacity in the LP
    (:func:`carb3.survival.vintage_capacity` skips it), so it rejects nothing either. Before,
    the screen counted it and could offer a recovery unit on plant the LP does not hold."""
    dairy = _real("mvp-dairy")
    cohorts = dairy.premise_process_unit.copy()
    chiller = (cohorts["process_id"] == "refrigeration") & (
        cohorts["unit_id"] == "chiller_electric"
    )
    cohorts["commissioned_year"] = cohorts["commissioned_year"].astype("Float64")
    cohorts.loc[chiller, "commissioned_year"] = pd.NA
    source = eligibility.incumbent_reject(reference, _with_cohorts(dairy, cohorts))
    # Only the site-services chiller cohort is left on the condenser class.
    assert source["reject_chiller_condenser"] == pytest.approx(
        0.033661 * 0.027733 * 1.3333, rel=1e-6
    )


def test_incumbent_reject_reads_blank_shares_as_vintage_capacity_does(reference) -> None:
    """Two cohorts in one window with blank ``capacity_share`` make
    :func:`carb3.survival.vintage_capacity` raise, since A4 (the carrier-mix split) is not
    built. The screen must not read each blank as 1.0 and double the source instead."""
    from carb3 import survival

    dairy = _real("mvp-dairy")
    cohorts = dairy.premise_process_unit.copy()
    boilers = cohorts["process_id"] == "process_hot_water_and_steam"
    cohorts["capacity_share"] = cohorts["capacity_share"].astype("Float64")
    cohorts.loc[boilers, "capacity_share"] = pd.NA
    broken = _with_cohorts(dairy, cohorts)
    with pytest.raises(ValueError, match="capacity_share") as lp:
        survival.vintage_capacity(broken, reference.unit)
    with pytest.raises(ValueError, match="capacity_share") as screen_error:
        eligibility.incumbent_reject(reference, broken)
    assert str(screen_error.value) == str(lp.value)


def test_every_eligible_set_is_a_frozenset(reference, screen) -> None:
    """ModelSets.eligible is typed ``frozenset``; the recovery screen once left a ``set``
    behind wherever it removed a unit, which ``mvp-minimal`` does."""
    model = sets.build_sets(reference, _real("mvp-minimal"), screen, load.PERIOD_YEARS)
    assert {d.reason for d in model.eligibility_dropped} >= {"min_viable_scale"}
    assert all(type(units) is frozenset for units in model.eligible.values())


def test_eligible_units_applies_the_recovery_screen_as_build_sets_does(
    reference, screen
) -> None:
    """``min_viable_scale`` is applied beside ``max_share`` and ``min_duty``, so
    :func:`eligibility.eligible_units` and :func:`sets.build_sets` agree on every duty."""
    premise = _real("mvp-minimal")
    model = sets.build_sets(reference, premise, screen, load.PERIOD_YEARS)
    refused = set(eligibility.recovery_refusals(reference, premise))
    assert refused
    activity = str(premise.premise_record.iloc[0]["carb3_activity"])
    for duty in model.duties:
        units = eligibility.eligible_units(
            reference, duty, screen.admitted, carb3_activity=activity, premise=premise
        )
        assert not units & refused, duty.key
        assert units == model.eligible[duty.key], duty.key
