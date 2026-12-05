"""The duty scale index (spec §3.8.1): one table, resolved most specific first.

The premises are the three MVP premises under ``carb3/data/premises/`` and the reference
tables are the real ones; only the index rows are written here, so the tests say what a row
does to a premise a reader can open.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pandas as pd
import pytest

from carb3 import __main__ as cli
from carb3 import build, diagnose, duties, ledger, load, parameters, sets, survival

YEARS = load.PERIOD_YEARS
HEADER = "carb3_activity,premise_id,process_id,period,scale_index,provenance,confidence"
EXAMPLE = load.REPO_ROOT / "carb3" / "data" / "scenarios" / "duty_scale_index_example.csv"

FOOD = "Food Processing Centre"
CEMENT = "Cement Works"


def series(activity: str, premise_id: str, process_id: str, values) -> list[str]:
    """One scope's rows, one per period."""
    return [
        f"{activity},{premise_id},{process_id},{year},{value},test,low"
        for year, value in zip(YEARS, values, strict=True)
    ]


def write_index(path: Path, *scopes: list[str]) -> Path:
    path.write_text("\n".join([HEADER, *(row for scope in scopes for row in scope)]) + "\n")
    return path


@pytest.fixture(scope="module")
def reference() -> load.ReferenceTables:
    return load.load_reference_tables()


@pytest.fixture(scope="module")
def screen(reference: load.ReferenceTables) -> load.AdmissionScreen:
    return load.screen_units(reference)


def with_index(reference: load.ReferenceTables, tmp_path: Path, *scopes) -> load.ReferenceTables:
    """The real reference tables with the index replaced, read through the loader's checks."""
    path = write_index(tmp_path / "duty_scale_index.csv", *scopes)
    frame = load._coerce(
        load._read_table(path, *load.REFERENCE_SCHEMA["duty_scale_index"]), "duty_scale_index"
    )
    load._check_duty_scale_index(frame, reference.activity_process_register, path)
    return dataclasses.replace(reference, duty_scale_index=frame)


def model_sets(reference, screen, premise_id: str) -> sets.ModelSets:
    premise = load.load_premise_tables(premise_id)
    return sets.build_sets(reference, premise, screen, YEARS)


def ratios(model: sets.ModelSets, process_id: str) -> set[tuple[float, ...]]:
    """Each duty of the process as a series relative to its first period."""
    return {
        tuple(round(duty.quantity[year] / duty.quantity[YEARS[0]], 9) for year in YEARS)
        for duty in model.duties
        if duty.process_id == process_id
    }


RISE = (1, 1.02, 1.04, 1.06, 1.08, 1.1, 1.1)
SITE = (1, 1, 1.15, 1.15, 1.15, 1.15, 1.15)
COLD = (1, 1, 1.2, 1.2, 1.2, 1.2, 1.2)
FALL = (1, 1, 0.95, 0.9, 0.9, 0.85, 0.85)
FLAT = (1.0,) * len(YEARS)


# ------------------------------------------------------------------------- resolution


def test_the_shipped_index_is_empty_and_every_duty_is_flat(reference, screen) -> None:
    """The reference table carries no rows, so the three premises solve as they did."""
    assert reference.duty_scale_index.empty
    for premise_id in cli.DEFAULT_PREMISES:
        model = model_sets(reference, screen, premise_id)
        assert model.duties
        assert {scale.tier for scale in model.duty_scale.values()} == {duties.NO_SCALE_TIER}
        for duty in model.duties:
            assert len(set(duty.quantity.values())) == 1


def test_an_activity_row_scales_every_duty_but_a_standing_process(
    reference, screen, tmp_path
) -> None:
    """``refrigeration`` and ``site_services`` are ``standing`` at a Food Processing Centre
    (§3.13): they run whatever the plant makes, so a blank-process row leaves them flat."""
    scaled = with_index(reference, tmp_path, series(FOOD, "", "", RISE))
    model = model_sets(scaled, screen, "mvp-dairy")
    for process_id in ("process_hot_water_and_steam", "direct_heating", "machinery_motors"):
        assert ratios(model, process_id) == {RISE}
        assert model.duty_scale[process_id].tier == "activity"
    for process_id in ("refrigeration", "site_services"):
        assert ratios(model, process_id) == {FLAT}
        assert model.duty_scale[process_id].tier == duties.NO_SCALE_TIER


def test_a_premise_row_replaces_the_activity_series_whole(reference, screen, tmp_path) -> None:
    """The override wins in every period, including those where it restates 1.0: the
    activity's 1.02 at 2025 does not leak into the site's series."""
    scaled = with_index(
        reference, tmp_path, series(FOOD, "", "", RISE), series("", "mvp-dairy", "", SITE)
    )
    dairy = model_sets(scaled, screen, "mvp-dairy")
    assert ratios(dairy, "direct_heating") == {SITE}
    assert dairy.duty_scale["direct_heating"].tier == "premise"
    # The other premise of the same activity still reads the activity series.
    minimal = model_sets(scaled, screen, "mvp-minimal")
    assert ratios(minimal, "process_hot_water_and_steam") == {RISE}


def test_a_standing_process_is_scaled_only_by_a_row_that_names_it(
    reference, screen, tmp_path
) -> None:
    scaled = with_index(
        reference,
        tmp_path,
        series("", "mvp-dairy", "", SITE),
        series("", "mvp-dairy", "refrigeration", COLD),
    )
    model = model_sets(scaled, screen, "mvp-dairy")
    assert ratios(model, "refrigeration") == {COLD}
    assert model.duty_scale["refrigeration"].tier == "premise_process"
    assert ratios(model, "site_services") == {FLAT}


def test_the_four_rungs_resolve_most_specific_first(reference, screen, tmp_path) -> None:
    """premise+process, then premise, then activity+process, then activity."""
    a, ap, p, pp = RISE, FALL, SITE, COLD
    activity_only = with_index(reference, tmp_path, series(FOOD, "", "", a))
    assert model_sets(activity_only, screen, "mvp-dairy").duty_scale["direct_heating"].tier == (
        "activity"
    )
    with_process = with_index(
        reference, tmp_path, series(FOOD, "", "", a), series(FOOD, "", "direct_heating", ap)
    )
    model = model_sets(with_process, screen, "mvp-dairy")
    assert ratios(model, "direct_heating") == {ap}
    assert model.duty_scale["direct_heating"].tier == "activity_process"
    assert ratios(model, "machinery_motors") == {a}

    with_premise = with_index(
        reference,
        tmp_path,
        series(FOOD, "", "", a),
        series(FOOD, "", "direct_heating", ap),
        series("", "mvp-dairy", "", p),
    )
    model = model_sets(with_premise, screen, "mvp-dairy")
    assert ratios(model, "direct_heating") == {p}
    assert model.duty_scale["direct_heating"].tier == "premise"

    with_both = with_index(
        reference,
        tmp_path,
        series(FOOD, "", "direct_heating", ap),
        series("", "mvp-dairy", "", p),
        series("", "mvp-dairy", "direct_heating", pp),
    )
    model = model_sets(with_both, screen, "mvp-dairy")
    assert ratios(model, "direct_heating") == {pp}
    assert model.duty_scale["direct_heating"].tier == "premise_process"


def test_a_product_duty_follows_the_process_that_makes_it(reference, screen, tmp_path) -> None:
    """The cement works' 1.13 Mt/yr is read from ``premise_throughput`` and scaled by
    ``cement_grinding``'s series. ``raw_meal_homogenisation`` is ``standing`` there."""
    scaled = with_index(reference, tmp_path, series(CEMENT, "", "", FALL))
    model = model_sets(scaled, screen, "mvp-cement")
    cement = next(duty for duty in model.duties if duty.carrier_id == "cement")
    assert [cement.quantity[year] for year in YEARS] == pytest.approx(
        [1.13 * value for value in FALL]
    )
    assert ratios(model, "raw_grinding_blending") == {FALL}
    assert ratios(model, "raw_meal_homogenisation") == {FLAT}


# ----------------------------------------------------------------------------- refusals


@pytest.mark.parametrize(
    ("rows", "code"),
    [
        ([f"{FOOD},mvp-dairy,,2021,1,test,low"], "duty_scale_scope"),
        ([",,,2021,1,test,low"], "duty_scale_scope"),
        ([f"{FOOD},,,2021,-0.1,test,low"], "duty_scale_value"),
        ([f"{FOOD},,,2021,,test,low"], "duty_scale_value"),
        ([f"{FOOD},,,,1,test,low"], "duty_scale_period"),
        ([f"{FOOD},,,2021,1,test,low", f"{FOOD},,,2021,1,test,low"], "duty_scale_duplicate"),
        (["Dairy,,,2021,1,test,low"], "duty_scale_activity"),
        ([f"{FOOD},,kiln_pyroprocessing,2021,1,test,low"], "duty_scale_process"),
    ],
)
def test_the_loader_refuses_a_malformed_row(reference, tmp_path, rows, code) -> None:
    with pytest.raises(load.ResolutionError, match=code):
        with_index(reference, tmp_path, rows)


def test_a_scope_must_cover_every_period(reference, screen, tmp_path) -> None:
    short = series(FOOD, "", "", RISE)[:-1]
    with pytest.raises(load.ResolutionError, match="duty_scale_incomplete.*missing 2050"):
        model_sets(with_index(reference, tmp_path, short), screen, "mvp-dairy")
    extra = [*series(FOOD, "", "", RISE), f"{FOOD},,,2032,1.05,test,low"]
    with pytest.raises(load.ResolutionError, match="duty_scale_incomplete.*not a period: 2032"):
        model_sets(with_index(reference, tmp_path, extra), screen, "mvp-dairy")


def test_the_first_period_must_be_one(reference, screen, tmp_path) -> None:
    """The base-year duty sizes the incumbents, and C5 (no building in the start year)
    allows nothing more to be built to meet a larger one."""
    high = series(FOOD, "", "", (1.05, *RISE[1:]))
    with pytest.raises(load.ResolutionError, match="duty_scale_base"):
        model_sets(with_index(reference, tmp_path, high), screen, "mvp-dairy")


def test_a_shadowed_scope_is_still_checked(reference, screen, tmp_path) -> None:
    scaled = with_index(
        reference,
        tmp_path,
        series(FOOD, "", "", RISE)[:-1],
        series("", "mvp-dairy", "", SITE),
    )
    with pytest.raises(load.ResolutionError, match="duty_scale_incomplete"):
        model_sets(scaled, screen, "mvp-dairy")


def test_a_premise_row_must_name_a_process_the_premise_runs(reference, screen, tmp_path) -> None:
    scaled = with_index(reference, tmp_path, series("", "mvp-dairy", "cement_grinding", SITE))
    with pytest.raises(load.ResolutionError, match="duty_scale_unknown_process"):
        model_sets(scaled, screen, "mvp-dairy")


def test_a_premise_row_on_a_process_with_no_duty_is_refused(reference, screen, tmp_path) -> None:
    """The kiln makes clinker, an internal product with no duty (D16, an internal product is
    a carrier and not a duty). A row naming it would scale nothing."""
    scaled = with_index(
        reference, tmp_path, series("", "mvp-cement", "kiln_pyroprocessing", FALL)
    )
    with pytest.raises(load.ResolutionError, match="duty_scale_no_duty"):
        model_sets(scaled, screen, "mvp-cement")


def test_an_index_does_not_change_the_incumbent_plant(reference, screen, tmp_path) -> None:
    """Incumbent capacity is sized on the base-year activity, which the index does not touch."""
    scaled = with_index(reference, tmp_path, series(FOOD, "", "", RISE))
    premise = load.load_premise_tables("mvp-dairy")
    for tables in (reference, scaled):
        vintages = survival.vintage_capacity(premise, tables.unit)
        surviving = survival.surviving_capacity(vintages, tables.unit, YEARS)
        model = sets.build_sets(tables, premise, screen, YEARS)
        assert diagnose.diagnose_start_year_shortfall(model, surviving, tables.unit) is None


# ------------------------------------------------------------------------ through the LP


def solve(reference, screen, premise_id: str):
    axis = parameters.period_axis(YEARS, parameters.scalar_parameter(reference, "discount_rate"))
    run = cli.run_premise(premise_id, reference, screen, axis, load.DEFAULT_PREMISE_ROOT, None)
    assert run.ok, run.blocked
    return run


def test_clinker_follows_the_scaled_cement_duty_through_the_balance(
    reference, screen, tmp_path
) -> None:
    """Only cement carries a duty. The kiln has none, so C8 (carrier balance) is what makes
    its clinker fall in step: scaling one duty scales the works."""
    base = solve(reference, screen, "mvp-cement").tables.carrier_mix
    scaled_run = solve(
        with_index(reference, tmp_path, series(CEMENT, "", "", FALL)), screen, "mvp-cement"
    )
    scaled = scaled_run.tables.carrier_mix

    def column(frame: pd.DataFrame, carrier_id: str, name: str) -> list[float]:
        rows = frame[frame["carrier_id"] == carrier_id].set_index("period")
        return [float(rows.loc[year, name]) for year in YEARS]

    assert column(scaled, "cement", "dispatched") == pytest.approx(
        [1.13 * value for value in FALL]
    )
    for before, after, value in zip(
        column(base, "clinker", "produced"), column(scaled, "clinker", "produced"), FALL,
        strict=True,
    ):
        assert after == pytest.approx(before * value, rel=1e-6)

    duty = scaled_run.tables.duty
    assert list(duty.columns) == list(ledger.DUTY_COLUMNS)
    cement = duty[duty["carrier_id"] == "cement"].set_index("period")
    assert [cement.loc[year, "scale_index"] for year in YEARS] == pytest.approx(list(FALL))
    assert set(cement["scale_tier"]) == {"activity"}


def test_the_example_scenario_solves_all_three_premises(tmp_path, capsys) -> None:
    """``carb3/data/scenarios/duty_scale_index_example.csv`` exercises all four rungs, and
    the CLI flag reads it without touching the reference root."""
    assert cli.main(["--duty-scale-index", str(EXAMPLE), "--out-dir", str(tmp_path),
                     "--no-report"]) == 0
    printed = capsys.readouterr().out
    assert "3 of 3 premises solved to optimality" in printed
    assert "duty scale index (§3.8.1)" in printed

    duty = pd.read_parquet(tmp_path / "mvp-dairy" / "duty.parquet")
    tiers = duty.groupby("process_id")["scale_tier"].agg(lambda s: set(s).pop()).to_dict()
    assert tiers == {
        "process_hot_water_and_steam": "premise_process",
        "compressed_air": "premise_process",
        "direct_heating": "premise",
        "machinery_motors": "premise",
        "refrigeration": "premise_process",
        "site_services": "none",
    }
    minimal = pd.read_parquet(tmp_path / "mvp-minimal" / "duty.parquet")
    assert set(minimal["scale_tier"]) == {"activity"}
