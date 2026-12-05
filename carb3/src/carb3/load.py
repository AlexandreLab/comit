"""Reference + premise tables -> typed records; the §3.2 screen.

The reference side is **read, not written** (plan §3). It is read from a configurable root
with a documented default resolved from the repo root — never a path literal, and never
relative to the caller's working directory. The premise side is synthetic CSV under
``carb3/data/premises/``.

The §3.2 admission screen is "the single most important guard in the build": a unit the
model cannot fully cost does not enter U, because a cost-minimiser reads a blank capex or an
unpriced fuel as free energy. Failures are dropped, not fatal; every drop is listed by
``unit_id`` with its reason in the run report.

Owed by T2.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

#: The repository root, derived from this file's own location
#: (``<repo>/carb3/src/carb3/load.py``), so the defaults below hold from any working
#: directory. An installed wheel has no repo above it and must pass the roots explicitly.
REPO_ROOT: Path = Path(__file__).resolve().parents[3]

#: Default reference root. CLAUDE.md's "COMIT never reads it" line is about the R model;
#: ``docs/notes/data/`` is an input to ``carb3`` (plan §3.1, T10).
DEFAULT_REFERENCE_ROOT: Path = REPO_ROOT / "docs" / "notes" / "data"

#: Default premise root — synthetic, CSV so every file a human edits stays diffable (§3.4).
DEFAULT_PREMISE_ROOT: Path = REPO_ROOT / "carb3" / "data" / "premises"

#: The real period vector (§6.4). A 4-year first gap and 5-year gaps thereafter, so Δt is not
#: uniform; spec §5.1 takes the periods from a year vector for exactly that reason.
PERIOD_YEARS: tuple[int, ...] = (2021, 2025, 2030, 2035, 2040, 2045, 2050)

#: The cost fields of §3.2's first two legs. A blank in any of them is read as zero: the unit
#: is built free, annuitised over an undefined life, or has an undefined C2 (activity limited
#: by available capacity). Named here in the order the screen reports them.
COST_FIELDS: tuple[str, ...] = (
    "capex",
    "lifetime",
    "fixed_opex",
    "availability_factor",
    "capacity_to_activity_factor",
)

#: The ``unit_input_output`` roles that draw a carrier *in*. A unit's fuel bill is the union
#: of these and its declared ``unit.fuel_carrier_id`` (§3.6).
INPUT_ROLES: frozenset[str] = frozenset({"fuel_input", "aux_input", "emission_input"})

#: V2's energy-closure leg (§3.6): a unit may put out at most this much more energy than it
#: takes in. ``validate_carb3_data.py`` carries the same figure; the two must agree.
ENERGY_CLOSURE_TOLERANCE: float = 1e-6

#: ``carrier.grade_family`` values (§3.4). Each decides which way C10 (the grade cascade)
#: runs: down the heat and drying bands, up the cooling bands. ``validate_carb3_data.py``
#: carries the same set; the two must agree.
GRADE_FAMILIES: frozenset[str] = frozenset({"heat", "cooling", "drying"})

#: The grade family of hot air in contact with the product (§3.4), and the duty family
#: whose duties and units sit on it and nowhere else.
DRYING_FAMILY: str = "drying"
DRYING_DUTY_FAMILY: str = "DRY"


class SchemaError(ValueError):
    """A table is missing, missing a required column, or carries an unknown one.

    Fail-loud, per plan §5.3's loader paths. An unknown column is as much an error as a
    missing one: it means the table's schema moved and nothing here has been told.
    """


class ResolutionError(ValueError):
    """A premise names a reference key that does not resolve (plan §10)."""


# --------------------------------------------------------------------------- schemas
#
# ``required`` is what the model reads or the spec marks non-nullable; ``optional`` is the
# rest of the published header. A column in neither is unknown and raises. Reference schemas
# list the whole header, because ``docs/notes/data/`` is a controlled, generated-or-reviewed
# tree and a new column there is a schema change carb3 must be shown rather than tolerate.

_ReferenceSchema = tuple[tuple[str, ...], tuple[str, ...]]

REFERENCE_SCHEMA: dict[str, _ReferenceSchema] = {
    "carrier": (
        (
            "carrier_id", "carrier_name", "carrier_kind", "is_gradeable", "grade_family",
            "grade_rank", "grade_label", "is_indirect", "biogenic_fraction",
            "carbon_charge", "denominator_kind", "may_dispose", "may_import", "may_export",
            "vector", "comit_commodity", "provenance",
        ),
        (),
    ),
    "unit": (
        (
            "unit_id", "unit_name", "unit_class", "spine", "duty_family",
            "fuel_carrier_id", "grade_out", "grade_in_max", "capex", "fixed_opex",
            "lifetime", "availability_factor", "capacity_to_activity_factor",
            "area_per_capacity", "min_viable_scale",
            "load_shape_override", "draws_ambient", "provenance",
            "confidence", "provenance_ref",
        ),
        (),
    ),
    "unit_input_output": (
        ("unit_id", "carrier_id", "coefficient", "role", "provenance", "confidence",
         "provenance_ref"),
        (),
    ),
    # §3.5.3, read for V33 (plant is named one unit at a time) leg (b): one row per capture
    # train per host converter.
    "unit_abatement_host": (
        ("unit_id", "host_unit_id", "provenance", "confidence"),
        (),
    ),
    "unit_eligibility": (
        ("unit_id", "carb3_activity", "process_id", "min_duty", "max_share",
         "earliest_year", "provenance", "notes", "provenance_ref"),
        (),
    ),
    "scenario_parameters": (
        ("parameter_id", "carrier_id", "period", "value", "unit", "provenance",
         "confidence"),
        (),
    ),
    "activity_process_duty_profile": (
        ("carb3_activity", "process_set_id", "process_id", "duty_family", "carrier_id",
         "grade_rank", "duty_share", "share_low", "share_high", "evidence_tier",
         "provenance", "confidence"),
        (),
    ),
    "activity_process_register": (
        ("carb3_activity", "process_set_id", "set_name", "is_default", "process_id",
         "process_name", "is_optional", "equipment_examples", "provenance"),
        (),
    ),
    # §3.7, read for C9 (infrastructure availability) on CO₂ transport only. Its 63
    # ``co2_transport`` rows carry a sourced availability by cluster and period — four
    # clusters turn available at 2030 and five never do — which is better evidence about
    # when a capture train can run than ``unit_eligibility.earliest_year`` alone.
    "infrastructure_scenario": (
        ("scenario_id", "carrier", "cluster_id", "period", "available", "capacity_limit",
         "unit_tariff", "provenance"),
        (),
    ),
    # §3.13, read for one column in this slice: ``shape_class``. A ``standing`` process runs
    # whatever the plant makes, so an index row with a blank ``process_id`` does not scale it
    # (§3.8.1). The peak arithmetic the other columns feed is C11's and out of the slice.
    "process_load_shape": (
        ("carb3_activity", "process_id", "shape_class", "duty_factor",
         "peak_to_mean", "seasonality", "provenance", "confidence"),
        (),
    ),
    # §3.8.1, the duty scale index: a multiplier on the base-year duty, per period, stated for
    # an activity or for one premise. An empty table leaves every duty flat.
    "duty_scale_index": (
        ("carb3_activity", "premise_id", "process_id", "period", "scale_index",
         "provenance", "confidence"),
        (),
    ),
}

#: Premise schemas are spec §3.1, §3.10 and §3.10.2. Unlike the reference side they
#: separate required from optional, because these files are hand-authored: a premise that
#: states no ``connection_id`` should not have to carry an empty column.
PREMISE_SCHEMA: dict[str, _ReferenceSchema] = {
    "premise_record": (
        ("premise_id", "carb3_activity", "latitude", "longitude", "nation", "data_year",
         "source"),
        ("floorspace", "process_set_id", "construction_year", "construction_year_band",
         "last_refurbishment_year", "cluster_id"),
    ),
    # §3.1.3. Read for one thing only in this slice: x_{c,k,t} is declared where
    # ``carrier.may_export`` is true **and** a connection row carries the carrier (§5.2),
    # because leaving the site means going onto a network. C11 (connection capacity) is
    # still out, so the capacity columns are carried and not read.
    "premise_connection": (
        ("premise_id", "connection_id", "carrier_id"),
        ("import_capacity", "export_capacity", "connection_voltage", "available_area"),
    ),
    # §3.1.2. "Where the carrier_id is a product with may_export true, the row is the
    # premise's duty on that product under D5 — a cement works' 1.13 Mt/yr of cement is
    # what C1 makes it produce." Where the product is internal (``may_export`` false) the
    # row is evidence and no duty (§3.9).
    "premise_throughput": (
        ("premise_id", "carrier_id", "quantity", "data_year", "data_status", "source"),
        (),
    ),
    "premise_process_detail": (
        ("premise_id", "process_id", "valid_from_year", "provenance", "confidence"),
        ("valid_to_year", "connection_id", "known_capacity", "known_activity"),
    ),
    "premise_process_unit": (
        ("premise_id", "process_id", "valid_from_year", "cohort_id", "unit_id",
         "provenance", "confidence"),
        ("commissioned_year", "capacity_share"),
    ),
}

#: Columns coerced away from ``str`` after the round-trip. ``period`` and every other year
#: land in ``Int64`` rather than ``int64`` so a blank stays missing instead of becoming 0 —
#: the same failure the screen exists to stop, one table earlier.
_INTEGER_COLUMNS: dict[str, tuple[str, ...]] = {
    "carrier": ("grade_rank",),
    "unit": ("grade_out", "grade_in_max", "lifetime"),
    "unit_eligibility": ("earliest_year",),
    "scenario_parameters": ("period",),
    "activity_process_duty_profile": ("grade_rank",),
    "infrastructure_scenario": ("period",),
    "duty_scale_index": ("period",),
    "premise_record": ("data_year", "construction_year", "last_refurbishment_year"),
    "premise_throughput": ("data_year",),
    "premise_process_detail": ("valid_from_year", "valid_to_year"),
    "premise_process_unit": ("valid_from_year", "commissioned_year"),
}

_FLOAT_COLUMNS: dict[str, tuple[str, ...]] = {
    "carrier": ("biogenic_fraction",),
    "unit": (
        "capex", "fixed_opex", "availability_factor", "capacity_to_activity_factor",
        "area_per_capacity", "min_viable_scale",
    ),
    "unit_input_output": ("coefficient",),
    "unit_eligibility": ("min_duty", "max_share"),
    "scenario_parameters": ("value",),
    "activity_process_duty_profile": ("duty_share", "share_low", "share_high"),
    "infrastructure_scenario": ("capacity_limit", "unit_tariff"),
    "process_load_shape": ("duty_factor", "peak_to_mean"),
    "duty_scale_index": ("scale_index",),
    "premise_record": ("latitude", "longitude", "floorspace"),
    "premise_throughput": ("quantity",),
    "premise_connection": (
        "import_capacity", "export_capacity", "connection_voltage", "available_area",
    ),
    "premise_process_detail": ("known_capacity", "known_activity"),
    "premise_process_unit": ("capacity_share",),
}

_BOOLEAN_COLUMNS: dict[str, tuple[str, ...]] = {
    "carrier": ("is_gradeable", "is_indirect", "may_dispose", "may_import", "may_export"),
    "unit": ("draws_ambient",),
    "activity_process_register": ("is_default", "is_optional"),
    "infrastructure_scenario": ("available",),
}


def _empty_reference_table(name: str) -> pd.DataFrame:
    """A table with its schema's columns and types and no rows."""
    required, optional = REFERENCE_SCHEMA[name]
    frame = pd.DataFrame({column: pd.Series(dtype="string") for column in (*required, *optional)})
    return _coerce(frame, name)


@dataclass(frozen=True)
class ReferenceTables:
    """The eleven reference tables the slice reads, unmodified (§3.1).

    ``infrastructure_scenario`` is the eighth, added when C9 (infrastructure availability)
    came partially back into scope for CO₂ transport. ``unit_abatement_host`` is the ninth,
    added for V33 (plant is named one unit at a time) leg (b). ``process_load_shape`` and
    ``duty_scale_index`` are the tenth and eleventh, read for the duty scale index (§3.8.1).
    Both default to an empty table, which leaves every duty flat across the horizon.
    """

    carrier: pd.DataFrame
    unit: pd.DataFrame
    unit_input_output: pd.DataFrame
    unit_eligibility: pd.DataFrame
    scenario_parameters: pd.DataFrame
    activity_process_duty_profile: pd.DataFrame
    activity_process_register: pd.DataFrame
    infrastructure_scenario: pd.DataFrame
    unit_abatement_host: pd.DataFrame
    process_load_shape: pd.DataFrame = field(
        default_factory=lambda: _empty_reference_table("process_load_shape")
    )
    duty_scale_index: pd.DataFrame = field(
        default_factory=lambda: _empty_reference_table("duty_scale_index")
    )


@dataclass(frozen=True)
class PremiseTables:
    """The five synthetic premise-side tables (§3.4).

    ``process_duty`` is deliberately absent: spec §3.9 derives it at run time from
    ``activity_process_register``, ``activity_process_duty_profile`` and — for a mass duty
    on an exportable product — ``premise_throughput`` (§3.1.2), which is
    :func:`carb3.sets.derive_duties`.

    ``premise_throughput`` and ``premise_connection`` were written by the premise lane and
    unread until now. The first carries the cement works' 1.13 Mt/yr duty; the second is
    what §5.2 requires before an export variable may be declared.
    """

    premise_record: pd.DataFrame
    premise_connection: pd.DataFrame
    premise_throughput: pd.DataFrame
    premise_process_detail: pd.DataFrame
    premise_process_unit: pd.DataFrame


@dataclass(frozen=True)
class UnitDrop:
    """One unit refused by a screen, with the reason the run report prints.

    The §3.2 admission screen refuses a unit for every premise; the per-premise screen
    (:func:`carb3.build.screen_premise`) refuses one at a single premise.
    """

    unit_id: str
    #: Which leg failed. The §3.2 screen's six: ``capex``, ``cost_columns``,
    #: ``coefficients``, ``fuel_input``, ``import_price`` and ``abatement_host``. The
    #: per-premise screen's one: ``unreachable_input``.
    leg: str
    #: Human-readable detail. For the price leg this names the carrier and the periods whose
    #: ``import_price`` is missing, which is what note 20 needs to record (§3.2).
    detail: str


@dataclass(frozen=True)
class AdmissionScreen:
    """The screen's output: the admitted set U, and the work list of what it removed."""

    admitted: frozenset[str]
    dropped: tuple[UnitDrop, ...]


# ----------------------------------------------------------------------------- reading


def _read_table(path: Path, required: Sequence[str], optional: Sequence[str]) -> pd.DataFrame:
    """Read one CSV as text, then check its header against the schema.

    Everything arrives as ``str`` so the column-level coercions below are the only place a
    type is decided. Fails loud on a missing file, a missing required column and an unknown
    column alike (§5.3).
    """
    if not path.is_file():
        raise SchemaError(f"{path}: no such table")
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    header = tuple(frame.columns)
    known = set(required) | set(optional)
    missing = [c for c in required if c not in header]
    unknown = [c for c in header if c not in known]
    if missing:
        raise SchemaError(f"{path}: missing required column(s) {', '.join(missing)}")
    if unknown:
        raise SchemaError(f"{path}: unknown column(s) {', '.join(unknown)}")
    for column in optional:
        if column not in header:
            frame[column] = pd.Series([pd.NA] * len(frame), dtype="string")
    return frame


def _coerce(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Give one table its types. Years and periods stay integral; blanks stay missing."""
    for column in _INTEGER_COLUMNS.get(name, ()):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="raise").astype("Int64")
    for column in _FLOAT_COLUMNS.get(name, ()):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="raise").astype("Float64")
    for column in _BOOLEAN_COLUMNS.get(name, ()):
        if column in frame.columns:
            frame[column] = (
                frame[column]
                .map({"TRUE": True, "FALSE": False, "true": True, "false": False})
                .astype("boolean")
            )
    return frame


def load_reference_tables(
    root: Path = DEFAULT_REFERENCE_ROOT, *, duty_scale_index: Path | None = None
) -> ReferenceTables:
    """Read the eleven reference tables from ``root``.

    Fails loud on a missing file, a missing column or an unknown column, and keeps ``period``
    an integer through the CSV round-trip (§5.3, loader paths). A ``unit_abatement_host``
    key that is not in ``unit`` raises :class:`ResolutionError`.

    ``duty_scale_index`` names a file to read in place of ``root``'s own
    ``duty_scale_index.csv``. The index is a scenario assumption, so a run can swap it
    without touching the reference tree.
    """
    root = Path(root)
    paths = {name: root / f"{name}.csv" for name in REFERENCE_SCHEMA}
    if duty_scale_index is not None:
        paths["duty_scale_index"] = Path(duty_scale_index)
    frames = {
        name: _coerce(_read_table(paths[name], required, optional), name)
        for name, (required, optional) in REFERENCE_SCHEMA.items()
    }
    _resolve_abatement_host_keys(
        frames["unit_abatement_host"], frames["unit"], frames["unit_eligibility"], root
    )
    _check_drying_carriers(
        frames["carrier"], frames["activity_process_duty_profile"], frames["unit"],
        frames["unit_input_output"], root,
    )
    _check_energy_closure(frames["unit"], frames["unit_input_output"], frames["carrier"], root)
    _check_duty_scale_index(
        frames["duty_scale_index"], frames["activity_process_register"],
        paths["duty_scale_index"],
    )
    return ReferenceTables(**frames)


def _check_drying_carriers(
    carriers: pd.DataFrame,
    profile: pd.DataFrame,
    units: pd.DataFrame,
    io: pd.DataFrame,
    root: Path,
) -> None:
    """Drying is a carrier family, and the data must say so everywhere (§3.4; V34, duties
    are services at a grade, legs e to g).

    Nothing in :mod:`carb3.sets` tests ``duty_family``: C10's (the grade cascade's) family
    test is what keeps a boiler off a spray dryer, and having no drawer is what keeps a
    dryer's hot air out of the carrier balance. Both hold only while the data puts every
    drying duty and every dryer's output on a ``drying`` band, and nothing draws one. This
    refuses a reference root that does not, since ``carb3`` can be pointed at any root:

    * a gradeable carrier whose ``grade_family`` is not one of :data:`GRADE_FAMILIES`;
    * a duty row that is ``DRY`` on a carrier outside the drying family, or not ``DRY`` on
      one inside it (leg e);
    * a unit that is ``DRY`` without a drying ``primary_output``, or has one without being
      ``DRY`` (leg f);
    * a ``unit_input_output`` input row on a drying carrier (leg g).

    Every offender is named in one error. Error code ``drying_carrier``, or
    ``grade_family_unknown`` for the first.
    """
    gradeable = carriers[carriers["is_gradeable"].astype(bool)]
    unknown = sorted(
        f"{carrier_id} ({family!r})"
        for carrier_id, family in zip(gradeable["carrier_id"], gradeable["grade_family"],
                                      strict=True)
        if pd.isna(family) or str(family) not in GRADE_FAMILIES
    )
    if unknown:
        raise ResolutionError(
            f"grade_family_unknown: {root}/carrier.csv: {', '.join(unknown)}; a gradeable "
            f"carrier's grade_family is one of {', '.join(sorted(GRADE_FAMILIES))} (§3.4)"
        )
    drying = set(gradeable.loc[gradeable["grade_family"] == DRYING_FAMILY, "carrier_id"])
    offenders: list[str] = []
    for line, row in enumerate(profile.itertuples(index=False), start=2):
        if (row.duty_family == DRYING_DUTY_FAMILY) != (row.carrier_id in drying):
            offenders.append(
                f"activity_process_duty_profile.csv:{line} {row.duty_family} on "
                f"{row.carrier_id} (leg e: a duty is DRY if and only if its carrier is a "
                "drying band)"
            )
    outputs = io[io["role"] == "primary_output"]
    primary: dict[str, set[str]] = {}
    for unit_id, carrier_id in zip(outputs["unit_id"], outputs["carrier_id"], strict=True):
        primary.setdefault(str(unit_id), set()).add(str(carrier_id))
    for unit_id, family in zip(units["unit_id"], units["duty_family"], strict=True):
        made = primary.get(str(unit_id), set())
        is_dryer = family == DRYING_DUTY_FAMILY
        if (is_dryer and not (made and made <= drying)) or (not is_dryer and made & drying):
            offenders.append(
                f"unit.csv {unit_id}: duty_family {family!r}, primary output "
                f"{', '.join(sorted(made)) or 'none'} (leg f: a unit is DRY if and only if "
                "its primary output is a drying band)"
            )
    inputs = io[io["role"].isin(INPUT_ROLES) & io["carrier_id"].isin(drying)]
    for unit_id, carrier_id, role in zip(
        inputs["unit_id"], inputs["carrier_id"], inputs["role"], strict=True
    ):
        offenders.append(
            f"unit_input_output.csv {unit_id}: {role} on {carrier_id} (leg g: hot air on "
            "the product is drawn by no unit)"
        )
    if offenders:
        raise ResolutionError(
            f"drying_carrier: {root}: " + "; ".join(offenders) + " (§3.4; V34)"
        )


def _check_duty_scale_index(index: pd.DataFrame, register: pd.DataFrame, path: Path) -> None:
    """The row-level rules of the duty scale index (§3.8.1).

    Each row states its scope once: exactly one of ``carb3_activity`` and ``premise_id``. A
    ``scale_index`` is a multiplier on a base-year duty, so it is present and not negative,
    and 0 means the duty is gone in that period. No two rows share
    ``(carb3_activity, premise_id, process_id, period)``. An activity row resolves against
    ``activity_process_register``, alone or with its ``process_id``; a premise row cannot be
    resolved here, because the reference side knows no premise, so
    :func:`carb3.sets.resolve_duty_scale` checks it against the premise it names.

    The rules that need the period vector (every scope covers every period, and the first
    period is 1) are checked there too.
    """
    if index.empty:
        return
    activities = set(register["carb3_activity"].dropna().astype(str))
    processes = set(
        zip(register["carb3_activity"].astype(str), register["process_id"].astype(str), strict=True)
    )
    seen: set[tuple[str, str, str, int]] = set()
    for line, row in enumerate(index.itertuples(index=False), start=2):
        where = f"{path}: line {line}"
        activity = "" if pd.isna(row.carb3_activity) else str(row.carb3_activity)
        premise_id = "" if pd.isna(row.premise_id) else str(row.premise_id)
        process_id = "" if pd.isna(row.process_id) else str(row.process_id)
        if bool(activity) == bool(premise_id):
            raise ResolutionError(
                f"duty_scale_scope: {where}: set exactly one of carb3_activity and premise_id "
                f"(got {activity!r} and {premise_id!r}) (§3.8.1)"
            )
        if pd.isna(row.period):
            raise ResolutionError(f"duty_scale_period: {where}: period is blank (§3.8.1)")
        if pd.isna(row.scale_index) or float(row.scale_index) < 0:
            raise ResolutionError(
                f"duty_scale_value: {where}: scale_index must be present and >= 0 (§3.8.1)"
            )
        key = (activity, premise_id, process_id, int(row.period))
        if key in seen:
            raise ResolutionError(
                f"duty_scale_duplicate: {where}: a second row for "
                f"{activity or premise_id!r}, process {process_id or '(all)'!r}, "
                f"period {int(row.period)} (§3.8.1)"
            )
        seen.add(key)
        if activity and activity not in activities:
            raise ResolutionError(
                f"duty_scale_activity: {where}: carb3_activity {activity!r} is not in "
                "activity_process_register (§3.8.1)"
            )
        if activity and process_id and (activity, process_id) not in processes:
            raise ResolutionError(
                f"duty_scale_process: {where}: {process_id!r} is not a process of "
                f"{activity!r} in activity_process_register (§3.8.1)"
            )


def _check_energy_closure(
    units: pd.DataFrame, io: pd.DataFrame, carriers: pd.DataFrame, root: Path
) -> None:
    """V2's energy-closure leg (§3.6): no unit makes energy. Error code ``unit_makes_energy``.

    Only ``energy``-denominated carriers count; a mass product and an emission row sit outside
    the sum. A positive coefficient on a cooling carrier is heat drawn *in* from the cooled
    stream, which is what lets a chiller's reject close. A unit with ``draws_ambient`` takes
    energy from outside the carrier set and is exempt. The test is the inequality
    ``energy out <= energy in + 1e-6``: flue and casing losses are no carrier, so a lossy
    boiler closes short and that is not a defect.

    This duplicates ``check_energy_closure`` in ``docs/notes/examples/validate_carb3_data.py``,
    which cannot be imported from here. **The two must agree**; change one, change the other.
    Every offender is named in one error, so a fix is one pass rather than one unit per run.
    """
    denominator = dict(zip(carriers["carrier_id"], carriers["denominator_kind"], strict=True))
    cooling = set(carriers.loc[carriers["grade_family"] == "cooling", "carrier_id"])
    # A blank or unreadable flag would otherwise reach astype(bool) as NA and fail naming
    # nothing, and an unknown carrier would be skipped as non-energy and hide its flow.
    unreadable = sorted(units.loc[units["draws_ambient"].isna(), "unit_id"])
    if unreadable:
        raise ResolutionError(
            f"unit_draws_ambient_unreadable: {root}/unit.csv: draws_ambient must be TRUE or "
            f"FALSE for {', '.join(unreadable)}"
        )
    unknown = sorted(set(io["carrier_id"]) - set(denominator))
    if unknown:
        raise ResolutionError(
            f"unit_input_output_unknown_carrier: {root}/unit_input_output.csv: "
            f"{', '.join(map(str, unknown))} not in carrier.csv"
        )
    ambient = set(units.loc[units["draws_ambient"].astype(bool), "unit_id"])

    energy_in: dict[str, float] = {}
    energy_out: dict[str, float] = {}
    for unit_id, carrier_id, coefficient in zip(
        io["unit_id"], io["carrier_id"], io["coefficient"], strict=True
    ):
        if pd.isna(coefficient) or denominator.get(carrier_id) != "energy":
            continue
        if coefficient < 0 or carrier_id in cooling:
            energy_in[unit_id] = energy_in.get(unit_id, 0.0) + abs(coefficient)
        else:
            energy_out[unit_id] = energy_out.get(unit_id, 0.0) + coefficient

    offenders = [
        f"{unit_id} puts out {energy_out.get(unit_id, 0.0):.5f} of energy for "
        f"{energy_in.get(unit_id, 0.0):.5f} in"
        for unit_id in sorted((set(energy_in) | set(energy_out)) - ambient)
        if energy_out.get(unit_id, 0.0) - energy_in.get(unit_id, 0.0) > ENERGY_CLOSURE_TOLERANCE
    ]
    if offenders:
        raise ResolutionError(
            f"unit_makes_energy: {root}/unit_input_output.csv: " + "; ".join(offenders)
            + ". Lower the output (a reject row is at most the unit's losses), add the input "
            "it draws, or flag draws_ambient in unit.csv only if the energy really comes from "
            "outside the carrier set (§3.6; V2 energy-closure leg)"
        )


def _resolve_abatement_host_keys(
    hosts: pd.DataFrame, units: pd.DataFrame, eligibility: pd.DataFrame, root: Path
) -> None:
    """Both keys of every ``unit_abatement_host`` row are units (§3.5.3, both ``→ unit``).

    V33 (plant is named one unit at a time) leg (b) then holds on each row: ``unit_id`` is an
    ``abatement`` unit, ``host_unit_id`` is a ``converter`` that runs the same process, and
    no unit hosts itself. "The same process" is read from ``unit_eligibility``, the one
    table that says where a unit sits: the host is eligible at one or more of the
    ``(carb3_activity, process_id)`` pairs the train is eligible at. A train with no
    eligibility row cannot be built anywhere and is not held to it.
    """
    reach: dict[str, set[tuple[str, str]]] = {}
    for unit_id, activity, process_id in zip(
        eligibility["unit_id"], eligibility["carb3_activity"], eligibility["process_id"],
        strict=True,
    ):
        if not pd.isna(process_id) and str(process_id):
            reach.setdefault(str(unit_id), set()).add((str(activity), str(process_id)))
    known = set(units["unit_id"])
    for column in ("unit_id", "host_unit_id"):
        for unit_id in sorted(set(hosts[column].dropna()) - known):
            raise ResolutionError(
                f"{root}/unit_abatement_host.csv: {column} {unit_id!r} is not in unit.csv "
                "(§3.5.3)"
            )
    by_id = units.set_index("unit_id")
    where = f"{root}/unit_abatement_host.csv"
    for train_id, host_id in zip(hosts["unit_id"], hosts["host_unit_id"], strict=True):
        train, host = by_id.loc[train_id], by_id.loc[host_id]
        if train_id == host_id:
            raise ResolutionError(
                f"{where}: {train_id!r} hosts itself (§3.5.3; V33, plant is named one unit "
                "at a time, leg b)"
            )
        if train["unit_class"] != "abatement":
            raise ResolutionError(
                f"{where}: unit_id {train_id!r} has unit_class {train['unit_class']!r}, "
                "not abatement (§3.5.3; V33 leg b)"
            )
        if host["unit_class"] != "converter":
            raise ResolutionError(
                f"{where}: host {host_id!r} of {train_id!r} has unit_class "
                f"{host['unit_class']!r}, not converter (§3.5.3; V33 leg b)"
            )
        train_reach = reach.get(str(train_id), set())
        if train_reach and not train_reach & reach.get(str(host_id), set()):
            raise ResolutionError(
                f"{where}: host {host_id!r} shares no process with {train_id!r}: "
                f"unit_eligibility.csv offers the train at {sorted(train_reach)} and the "
                "host at none of them (§3.5.3; V33 leg b)"
            )


def load_premise_tables(
    premise_id: str, root: Path = DEFAULT_PREMISE_ROOT
) -> PremiseTables:
    """Read one synthetic premise's five tables from ``root``.

    The five files hold every premise; this returns the slice of each keyed on
    ``premise_id``. A premise with no ``premise_record`` row is an error, not an empty
    result.

    The frozen signature takes no :class:`ReferenceTables`, so the cross-table checks the
    module owes — a ``carb3_activity`` absent from the register, a ``unit_id`` or
    ``process_id`` that does not resolve — live in :func:`resolve_premise_references`, which
    :func:`carb3.sets.build_sets` calls once it has both sides.
    """
    root = Path(root)
    frames: dict[str, pd.DataFrame] = {}
    for name, (required, optional) in PREMISE_SCHEMA.items():
        frame = _coerce(_read_table(root / f"{name}.csv", required, optional), name)
        frames[name] = (
            frame[frame["premise_id"] == premise_id].reset_index(drop=True).copy()
        )
    if frames["premise_record"].empty:
        raise ResolutionError(
            f"{root}/premise_record.csv: no row for premise_id {premise_id!r}"
        )
    if len(frames["premise_record"]) > 1:
        raise ResolutionError(
            f"{root}/premise_record.csv: {len(frames['premise_record'])} rows for "
            f"premise_id {premise_id!r}; §3.1 is one row per premise"
        )
    return PremiseTables(**frames)


def resolve_premise_references(
    reference: ReferenceTables, premise: PremiseTables
) -> None:
    """Check every premise key against the reference tables, and raise on the first gap.

    Plan §10 routes "a premise names an activity absent from the register" to *fail loud at
    load*. The same holds for a ``process_id`` outside the premise's own activity and set,
    and for a ``unit_id`` outside ``unit``: each is a synthetic-data typo that would
    otherwise become a silently missing duty or a silently missing incumbent.
    """
    record = premise.premise_record.iloc[0]
    premise_id = str(record["premise_id"])
    activity = str(record["carb3_activity"])

    register = reference.activity_process_register
    activity_rows = register[register["carb3_activity"] == activity]
    if activity_rows.empty:
        raise ResolutionError(
            f"{premise_id}: carb3_activity {activity!r} is not in "
            f"activity_process_register (§3.1, D1)"
        )

    set_id = record.get("process_set_id")
    if pd.isna(set_id) or not str(set_id):
        defaults = activity_rows[activity_rows["is_default"].fillna(False)]
        if defaults.empty:
            raise ResolutionError(
                f"{premise_id}: activity {activity!r} has no default process set (§3.2)"
            )
        set_id = str(defaults["process_set_id"].iloc[0])
    else:
        set_id = str(set_id)
        if set_id not in set(activity_rows["process_set_id"]):
            raise ResolutionError(
                f"{premise_id}: process_set_id {set_id!r} is not a set of activity "
                f"{activity!r} (§3.2)"
            )

    known_processes = set(
        activity_rows[activity_rows["process_set_id"] == set_id]["process_id"]
    )
    known_units = set(reference.unit["unit_id"])

    for table_name in ("premise_process_detail", "premise_process_unit"):
        frame = getattr(premise, table_name)
        for process_id in sorted(set(frame["process_id"].dropna())):
            if process_id not in known_processes:
                raise ResolutionError(
                    f"{premise_id}: {table_name}.process_id {process_id!r} is not a "
                    f"process of ({activity!r}, {set_id!r}) (§3.10, §3.10.2)"
                )
        if "unit_id" not in frame.columns:
            continue
        for unit_id in sorted(set(frame["unit_id"].dropna())):
            if unit_id not in known_units:
                raise ResolutionError(
                    f"{premise_id}: {table_name}.unit_id {unit_id!r} is not in unit.csv "
                    f"(§3.10.2)"
                )

    _check_premise_record(record, premise_id)
    _check_process_detail(premise, premise_id)
    _check_incumbents_eligible(reference, premise, premise_id, activity)
    _resolve_carrier_keys(reference, premise, premise_id)
    _resolve_cluster(reference, record, premise_id)


#: The nations §3.1 allows, and the Great Britain bounding box a premise must fall inside.
#: ``carb3/data/premises/verify_premise_keys.py`` keeps its own copy of both, because it is
#: stdlib-only and must not import this package; ``test_load.py`` feeds both the same broken
#: premise so that the copies stay in step.
NATIONS: frozenset[str] = frozenset({"England", "Wales", "Scotland"})
GB_LATITUDE: tuple[float, float] = (49.9, 60.9)
GB_LONGITUDE: tuple[float, float] = (-8.7, 1.8)


def _check_premise_record(record: pd.Series, premise_id: str) -> None:
    """The three premise-record rules the verifier script also enforces (§3.1).

    ``nation`` is in :data:`NATIONS`, the point lies inside the GB bounding box, and a stated
    ``construction_year`` is not after ``data_year``: a plant built after the year its data
    describes cannot be the plant that data describes.
    """
    nation = str(record["nation"])
    if nation not in NATIONS:
        raise ResolutionError(
            f"{premise_id}: nation {nation!r} is not one of {sorted(NATIONS)} (§3.1)"
        )
    latitude, longitude = float(record["latitude"]), float(record["longitude"])
    if not (
        GB_LATITUDE[0] <= latitude <= GB_LATITUDE[1]
        and GB_LONGITUDE[0] <= longitude <= GB_LONGITUDE[1]
    ):
        raise ResolutionError(
            f"{premise_id}: latitude/longitude ({latitude}, {longitude}) is outside the GB "
            f"bounding box, latitude {GB_LATITUDE} and longitude {GB_LONGITUDE} (§3.1)"
        )
    built = record.get("construction_year")
    if not pd.isna(built) and int(built) > int(record["data_year"]):
        raise ResolutionError(
            f"{premise_id}: construction_year {int(built)} is after data_year "
            f"{int(record['data_year'])} (§3.1)"
        )


def _check_process_detail(premise: PremiseTables, premise_id: str) -> None:
    """The three §3.10 magnitude rules the verifier script also enforces.

    ``known_capacity`` and ``known_activity`` are each ``> 0`` where present, and where both
    are stated the activity does not exceed the capacity (utilisation would be above 1).
    """
    for row in premise.premise_process_detail.itertuples(index=False):
        where = f"{premise_id}: premise_process_detail[{row.process_id}]"
        capacity, activity = row.known_capacity, row.known_activity
        if not pd.isna(capacity) and float(capacity) <= 0:
            raise ResolutionError(f"{where}: known_capacity must be > 0 if present (§3.10)")
        if not pd.isna(activity) and float(activity) <= 0:
            raise ResolutionError(f"{where}: known_activity must be > 0 if present (§3.10)")
        if not pd.isna(capacity) and not pd.isna(activity) and float(activity) > float(capacity):
            raise ResolutionError(
                f"{where}: known_activity exceeds known_capacity "
                "(utilisation would be above 1) (§3.10)"
            )


def incumbent_is_eligible(
    reference: ReferenceTables, unit_id: str, carb3_activity: str, process_id: str
) -> bool:
    """Whether ``unit_eligibility`` admits ``unit_id`` for the process at the activity.

    An exact ``(unit, activity, process)`` row counts, and so does an activity-level row for
    the unit, whose ``process_id`` is blank and reaches every process of the activity.
    """
    elig = reference.unit_eligibility
    rows = elig[(elig["unit_id"] == unit_id) & (elig["carb3_activity"] == carb3_activity)]
    blank = rows["process_id"].isna() | (rows["process_id"] == "")
    return bool(((rows["process_id"] == process_id) | blank).any())


def _check_incumbents_eligible(
    reference: ReferenceTables, premise: PremiseTables, premise_id: str, activity: str
) -> None:
    """V33 (plant is named one unit at a time) leg (a): each ``premise_process_unit`` row
    names a unit that ``unit_eligibility`` admits for that process at the premise's activity.
    """
    rows = premise.premise_process_unit
    for process_id, unit_id in sorted(set(zip(rows["process_id"], rows["unit_id"], strict=True))):
        if not incumbent_is_eligible(reference, str(unit_id), activity, str(process_id)):
            raise ResolutionError(
                f"{premise_id}: premise_process_unit names {unit_id!r} for {process_id!r}, "
                f"which is not eligible for ({activity!r}, {process_id!r}) in "
                "unit_eligibility.csv (V33, plant is named one unit at a time, leg a)"
            )


def _resolve_carrier_keys(
    reference: ReferenceTables, premise: PremiseTables, premise_id: str
) -> None:
    """Every ``carrier_id`` on the two §3.1 companion tables resolves, and with the right kind.

    §3.1.2 requires a throughput carrier to be ``denominator_kind = mass`` (D5, hybrid
    denominators); a throughput row on an energy carrier would state a duty in the wrong
    unit, which is precisely the failure that made the cement works unservable.
    """
    carrier = reference.carrier.set_index("carrier_id")
    for _, row in premise.premise_throughput.iterrows():
        carrier_id = str(row["carrier_id"])
        if carrier_id not in carrier.index:
            raise ResolutionError(
                f"{premise_id}: premise_throughput.carrier_id {carrier_id!r} is not in "
                "carrier.csv (§3.1.2)"
            )
        if str(carrier.loc[carrier_id, "denominator_kind"]) != "mass":
            raise ResolutionError(
                f"{premise_id}: premise_throughput names {carrier_id!r}, whose "
                "denominator_kind is not 'mass'; §3.1.2 requires one (D5)"
            )
    for _, row in premise.premise_connection.iterrows():
        carrier_id = str(row["carrier_id"])
        if carrier_id not in carrier.index:
            raise ResolutionError(
                f"{premise_id}: premise_connection.carrier_id {carrier_id!r} is not in "
                "carrier.csv (§3.1.3)"
            )


def _resolve_cluster(reference: ReferenceTables, record: pd.Series, premise_id: str) -> None:
    """The premise's ``cluster_id``, where it states one, is a cluster §3.7 knows.

    **``cluster_id`` is not a §3.1 field, and this slice carries it anyway.** §3.7's rule is
    that "a premise is assigned to the nearest in-scope cluster on ingest (A1)", and A1 is
    out of scope here, so the assignment has to be written down somewhere or C9
    (infrastructure availability) has nothing to read. It is optional: a premise with no
    ``cluster_id`` is treated as outside every cluster, which is §3.7's own
    beyond-the-radius case and the conservative reading. Recorded as a spec gap — §3 has no
    field for A1's output.
    """
    cluster_id = record.get("cluster_id")
    if cluster_id is None or pd.isna(cluster_id) or not str(cluster_id).strip():
        return
    cluster_id = str(cluster_id).strip()
    if cluster_id == "none":
        return
    known = {str(value) for value in reference.infrastructure_scenario["cluster_id"]}
    if cluster_id not in known:
        raise ResolutionError(
            f"{premise_id}: cluster_id {cluster_id!r} is not a cluster of "
            f"infrastructure_scenario.csv (§3.7); known clusters are {sorted(known)}"
        )


# ------------------------------------------------------------------- the §3.2 screen


def _unpriced_carriers(
    reference: ReferenceTables, periods: Sequence[int]
) -> dict[str, tuple[int, ...]]:
    """Importable carriers whose ``import_price`` does not cover every period.

    **The test is completeness, not presence.** ``heavy_fuel_oil`` carries exactly one
    ``import_price`` row, at 2021, and a check that asks only whether a carrier has *a*
    price counts it as priced and lets the model burn it free from 2025 on.
    """
    parameters = reference.scenario_parameters
    prices = parameters[parameters["parameter_id"] == "import_price"]
    priced: dict[str, set[int]] = {}
    for carrier_id, period in zip(prices["carrier_id"], prices["period"], strict=True):
        if pd.isna(period):
            continue
        priced.setdefault(str(carrier_id), set()).add(int(period))

    carrier = reference.carrier
    importable = carrier[carrier["may_import"].fillna(False)]["carrier_id"]
    gaps: dict[str, tuple[int, ...]] = {}
    for carrier_id in importable:
        missing = tuple(sorted(set(periods) - priced.get(str(carrier_id), set())))
        if missing:
            gaps[str(carrier_id)] = missing
    return gaps


def _fuel_input_leg(unit: pd.Series, roles: Iterable[str], declared_fuel: str) -> str:
    """Classify a unit with no ``fuel_input`` row. Empty string means the leg passes.

    Most units with no ``fuel_input`` row are not wrong, so this classifies rather than
    flagging blindly — the same reading ``validate_carb3_data.py`` takes. A store shifts a
    carrier it does not burn, a rooftop array draws ambient, and a heat exchanger or steam
    dryer is driven by an ``aux_input``. What is wrong is a unit that names the fuel it
    burns and then never consumes it, and a unit with no input row of any role at all: both
    produce output from nothing.
    """
    roles = set(roles)
    if "fuel_input" in roles:
        return ""
    if declared_fuel:
        return f"declares fuel_carrier_id {declared_fuel} but has no fuel_input row"
    if unit["unit_class"] == "storage":
        return ""
    if bool(unit["draws_ambient"]) is True:
        return ""
    if roles & INPUT_ROLES:
        return ""
    return "no fuel_input and no input row of any role"


def screen_units(
    reference: ReferenceTables, periods: Sequence[int] = PERIOD_YEARS
) -> AdmissionScreen:
    """Apply the §3.2 admission screen: a unit the model cannot fully cost does not enter U.

    A unit is admitted only if **all** of the following hold:

    * ``capex`` present and non-blank;
    * ``lifetime``, ``fixed_opex``, ``availability_factor`` and
      ``capacity_to_activity_factor`` all present;
    * at least one ``unit_input_output`` row;
    * a ``fuel_input`` row where its ``unit_class`` requires one;
    * every consumed carrier has an ``import_price`` for every period in ``periods``, or is
      produced on site;
    * an ``abatement`` unit has at least one ``unit_abatement_host`` row (§3.5.3): without a
      host there is no CO₂ stream, no process to site the train on and no life to inherit.
      This is V33 (plant is named one unit at a time) leg (b), refused here rather than
      raised because a capture train is a unit like any other that the screen may drop.

    ``heat_exchanger_lt_steam`` is the worked example of why — zero capex, zero opex and no
    coefficient rows at all, eligible on three of the dairy's own duties.

    **"or is produced on site" means the carrier is not importable.** A carrier with
    ``may_import`` false can only reach the site through C8 (carrier balance) from a unit
    that made it, and that unit pays for its own inputs, so nothing is free. A carrier with
    ``may_import`` true and an incomplete price is free *however* it is produced, because the
    LP will take the costless import in preference to making it — on-site production is no
    escape from that leg, which is why ``boiler_lt_hydrogen`` is dropped.

    A unit failing several legs is reported once per leg, so ``dropped`` is the whole work
    list note 20 needs; the admitted set is U and ``{d.unit_id for d in dropped}`` is its
    complement.
    """
    periods = tuple(int(p) for p in periods)
    unpriced = _unpriced_carriers(reference, periods)

    io = reference.unit_input_output
    roles_by_unit: dict[str, set[str]] = {}
    drawn_by_unit: dict[str, set[str]] = {}
    for unit_id, carrier_id, role in zip(
        io["unit_id"], io["carrier_id"], io["role"], strict=True
    ):
        roles_by_unit.setdefault(str(unit_id), set()).add(str(role))
        if str(role) in INPUT_ROLES:
            drawn_by_unit.setdefault(str(unit_id), set()).add(str(carrier_id))

    hosted = (
        set(reference.unit_abatement_host["unit_id"].astype(str))
        if "unit_id" in reference.unit_abatement_host.columns
        else set()
    )

    admitted: list[str] = []
    dropped: list[UnitDrop] = []
    for _, unit in reference.unit.iterrows():
        unit_id = str(unit["unit_id"])
        roles = roles_by_unit.get(unit_id, set())
        declared_fuel = "" if pd.isna(unit["fuel_carrier_id"]) else str(unit["fuel_carrier_id"])
        drops: list[UnitDrop] = []

        if pd.isna(unit["capex"]):
            drops.append(UnitDrop(unit_id, "capex", "capex is blank: the unit is built free"))
        blank = [c for c in COST_FIELDS[1:] if pd.isna(unit[c])]
        if blank:
            drops.append(UnitDrop(
                unit_id, "cost_columns",
                f"blank {', '.join(blank)}: annuitisation or C2 is undefined",
            ))
        if not roles:
            drops.append(UnitDrop(
                unit_id, "coefficients",
                "no unit_input_output rows: the output is produced from nothing",
            ))
        fuel_reason = _fuel_input_leg(unit, roles, declared_fuel)
        if fuel_reason:
            drops.append(UnitDrop(unit_id, "fuel_input", fuel_reason))

        drawn = set(drawn_by_unit.get(unit_id, set()))
        if declared_fuel:
            drawn.add(declared_fuel)
        for carrier_id in sorted(drawn & set(unpriced)):
            missing = unpriced[carrier_id]
            span = (
                "every period"
                if len(missing) == len(periods)
                else ", ".join(str(p) for p in missing)
            )
            drops.append(UnitDrop(
                unit_id, "import_price",
                f"consumes {carrier_id}, which has no import_price for {span}",
            ))

        if unit["unit_class"] == "abatement" and unit_id not in hosted:
            drops.append(UnitDrop(
                unit_id, "abatement_host",
                "abatement unit has no unit_abatement_host row: no CO2 stream, no process "
                "to site it on and no life to inherit (V33, plant is named one unit at a time, leg b)",
            ))

        if drops:
            dropped.extend(drops)
        else:
            admitted.append(unit_id)

    # A train whose every host the screen dropped has no admitted unit to site on (§3.5.3).
    gone = {d.unit_id for d in dropped}
    abatement_ids = set(reference.unit.loc[reference.unit["unit_class"] == "abatement", "unit_id"])
    hosts_of: dict[str, set[str]] = {}
    if "unit_id" in reference.unit_abatement_host.columns:
        for train_id, host_id in zip(
            reference.unit_abatement_host["unit_id"],
            reference.unit_abatement_host["host_unit_id"],
            strict=True,
        ):
            hosts_of.setdefault(str(train_id), set()).add(str(host_id))
    for train_id in sorted(abatement_ids & set(hosts_of)):
        if hosts_of[train_id] <= gone:
            dropped.append(UnitDrop(
                train_id, "abatement_host",
                f"no admitted host: every host ({', '.join(sorted(hosts_of[train_id]))}) "
                "was dropped by the screen, so there is nothing to site the train on "
                "(V33, plant is named one unit at a time, leg b)",
            ))
            if train_id in admitted:
                admitted.remove(train_id)

    return AdmissionScreen(frozenset(admitted), tuple(dropped))
