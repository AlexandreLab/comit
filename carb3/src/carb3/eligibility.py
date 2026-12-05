"""U_q, the units eligible for each duty, and the recovery-unit size screen (§3.5).

**U_q is a three-table join, not a lookup** (§3.1). ``unit_eligibility.csv`` is keyed
``(unit_id, carb3_activity, process_id)`` — by *process*, not by duty — with no carrier or
grade column, and 142 of its rows carry a blank ``process_id`` and are activity-level supply.
Building U_q means joining it to ``activity_process_duty_profile`` for the duty and to
``unit.grade_out`` for C10 (the grade cascade).

**C10 is enforced by widening U_q, not by a cascade variable** (§6.1). A unit is eligible for
any duty at or below its ``grade_out``. That is the ``MF-41`` Must form, not a debt.

**Contract note — nothing here carries ``carb3_activity``, and the join needs it.**
``unit_eligibility`` is keyed ``(unit_id, carb3_activity, process_id)``, but neither
:class:`carb3.duties.Duty` nor :class:`carb3.sets.ModelSets` holds an activity, and 29 of the table's 215
``process_id`` values appear under more than one activity. Matching on ``process_id`` alone
would therefore read another activity's rows — including its ``max_share`` and ``min_duty``
— which is how a hard prohibition gets silently lifted. Until a ``carb3_activity`` field is
added to :class:`carb3.duties.Duty`, the activity is threaded in explicitly: :func:`eligible_units` takes
it as a keyword-only argument and :func:`carb3.sets.build_sets` reads it from ``premise_record``. No
frozen dataclass field was changed to do this.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from carb3 import survival
from carb3.duties import Duty
from carb3.load import PremiseTables, ReferenceTables
from carb3.lookups import eligibility_rows, processes_at
from carb3.schema import INPUT_ROLES, PRIMARY_OUTPUT_ROLE, REJECT_ROLE


@dataclass(frozen=True)
class EligibilityDrop:
    """A unit that reached a process through ``unit_eligibility`` and was refused by one of
    its constraint columns, with the reason the run report prints.

    Unlike :class:`~carb3.load.UnitDrop` this is not an admission-screen finding: the unit is
    admitted to U and is refused only for this process. It is recorded only for a unit that
    would otherwise have been eligible, so a unit already refused by C10 (the grade cascade)
    or by the §3.2 screen is not reported here a second time.
    """

    premise_id: str
    process_id: str
    unit_id: str
    #: ``min_duty`` (the duty is below the unit's floor), ``max_share`` (a 0.00 cap, which
    #: is a prohibition and so removes the unit rather than bounding it),
    #: ``min_viable_scale`` (a recovery unit whose source class the premise's incumbents
    #: reject too little of, §3.5) or ``min_duty_unchecked`` (a supply unit's floor could not
    #: be read because ``known_activity`` is blank; the unit is kept, so this is a note and
    #: not a drop).
    reason: str
    detail: str


def _grade_families(reference: ReferenceTables) -> dict[str, str | None]:
    """carrier_id -> its ``grade_family`` (§3.4), ``None`` where it is not gradeable."""
    families: dict[str, str | None] = {}
    for carrier_id, gradeable, family in zip(
        reference.carrier["carrier_id"],
        reference.carrier["is_gradeable"],
        reference.carrier["grade_family"],
        strict=True,
    ):
        families[str(carrier_id)] = (
            str(family) if bool(gradeable) is True and not pd.isna(family) else None
        )
    return families


def _serves(
    unit: pd.Series,
    primary_outputs: set[str],
    duty: Duty,
    families: Mapping[str, str | None],
) -> bool:
    """Whether one unit can serve one duty: C10 (the grade cascade) for a graded duty, the
    carrier otherwise.

    **C10 reads its direction from the duty carrier's ``grade_family``, and never crosses
    families** (§5.5). A graded duty is served only by a unit whose primary output lies in
    the same family, and then:

    * **heat**: ``grade_out`` at or *above* the duty's ``grade_rank``: a grade-3 boiler
      serves a grade-2 duty by cascading down, and a grade-2 heat pump is refused a grade-3
      one, because nothing raises heat to a grade the plant cannot make;
    * **drying**: the same way as heat, since a drying band is hot air at the heat band's
      temperatures: a grade-4 gas dryer serves every segment of a spray dryer, and the
      grade-2 heat-pump dryer only the two below 100 °C;
    * **cooling**: ``grade_out`` at or *below* it, since rank 1 is the coldest band: a
      sub-zero plant serves a chilled-water duty, and a chilled-water chiller is refused a
      freezer store.

    Getting either inequality backwards, or letting a heat unit's ``grade_out`` stand in for
    a cooling one, is a silent wrong answer rather than a crash — before the family test a
    grade-2 heat pump sat in U_q for a grade-2 chilled-water duty.

    A non-gradeable duty — ``motive_power``, ``electric_service`` — has no cascade, so the
    test is the plain one: the unit's primary output is the duty's own carrier.

    **The family test is what keeps a boiler off a spray dryer** (§3.4). A drying duty sits
    on a ``drying`` band and only a dryer's primary output is one, so a hot-water heat pump,
    a boiler or a furnace offered at a drying process by an options row is refused here,
    before the eligibility columns, and is not reported as a ``max_share`` or ``min_duty``
    drop. The data carries the medium, so no test on ``duty_family`` is needed; load checks
    that a ``DRY`` duty and a ``DRY`` unit sit on a drying carrier and nothing else does.
    """
    if duty.grade_rank is None:
        return duty.carrier_id in primary_outputs
    family = families.get(duty.carrier_id)
    if family is None or not any(families.get(c) == family for c in primary_outputs):
        return False
    grade_out = unit["grade_out"]
    if pd.isna(grade_out):
        return False
    if family == "cooling":
        return int(grade_out) <= duty.grade_rank
    return int(grade_out) >= duty.grade_rank


def eligible_units(
    reference: ReferenceTables,
    duty: Duty,
    admitted: frozenset[str],
    *,
    carb3_activity: str,
    premise: PremiseTables | None = None,
) -> frozenset[str]:
    """U_q for one duty; see :func:`eligible_with_drops`, which also reports what it removed.

    ``premise`` is what the recovery unit size screen (§3.5) reads: with it, a recovery unit
    :func:`recovery_refusals` refuses at that premise is left out, exactly as
    :func:`carb3.sets.build_sets` leaves it out. Without it the screen cannot be applied, since a
    ``min_viable_scale`` is judged against the premise's incumbents, and only the unit-level
    columns (``max_share``, ``min_duty``) are.
    """
    too_small = recovery_refusals(reference, premise) if premise is not None else {}
    return eligible_with_drops(
        reference, duty, admitted, carb3_activity=carb3_activity, too_small=too_small
    )[0]


def eligible_with_drops(
    reference: ReferenceTables,
    duty: Duty,
    admitted: frozenset[str],
    *,
    carb3_activity: str,
    too_small: Mapping[str, str] | None = None,
) -> tuple[frozenset[str], tuple[EligibilityDrop, ...]]:
    """U_q for one duty: the three-table join, widened for C10 (the grade cascade).

    Joins ``unit_eligibility`` to ``activity_process_duty_profile`` for the duty and to
    ``unit.grade_out`` for the grade, admits a unit whose primary output is in the duty
    carrier's ``grade_family`` and whose ``grade_out`` reaches the duty's ``grade_rank`` in
    that family's direction (at or above it for heat and drying, at or below it for
    cooling), and applies the documented rule for the 142 activity-level rows whose
    ``process_id`` is blank.

    ``carb3_activity`` is keyword-only and required: ``unit_eligibility`` is keyed
    ``(unit_id, carb3_activity, process_id)`` and :class:`carb3.duties.Duty` carries no activity, so
    without it the join would have to match on ``process_id`` alone. 33 of the 228
    ``process_id`` values appear under more than one activity, so that would read another
    activity's rows — including its ``max_share`` and ``min_duty`` — for this duty.

    A unit whose ``max_share`` is 0.00 is removed here rather than bounded: the plan calls it
    "a hard prohibition", and a unit that may take no share of a duty is not eligible for it.
    Leaving it in U_q would make the prohibition depend on C1 (duty satisfaction) being
    written correctly downstream, which is the kind of single point of failure this screen
    exists to remove.

    ``too_small`` is :func:`recovery_refusals` for the premise: recovery unit -> the reason
    its ``min_viable_scale`` refuses it there (§3.5). It is applied last, beside the other
    two columns, so a unit already refused by ``max_share`` or ``min_duty`` is reported once.

    Returns U_q and, beside it, an :class:`EligibilityDrop` for each unit that passed the
    screen and the C10 test and was then removed by ``max_share``, ``min_duty`` or
    ``min_viable_scale``.
    """
    too_small = too_small or {}
    rows = eligibility_rows(reference, carb3_activity, duty.process_id)
    if rows.empty:
        return frozenset(), ()

    units = reference.unit.set_index("unit_id")
    io = reference.unit_input_output
    outputs = io[io["role"] == PRIMARY_OUTPUT_ROLE]
    primary_by_unit: dict[str, set[str]] = {}
    for unit_id, carrier_id in zip(outputs["unit_id"], outputs["carrier_id"], strict=True):
        primary_by_unit.setdefault(str(unit_id), set()).add(str(carrier_id))

    families = _grade_families(reference)
    ceiling = max(duty.quantity.values()) if duty.quantity else 0.0
    eligible: set[str] = set()
    refused: list[EligibilityDrop] = []
    for _, row in rows.iterrows():
        unit_id = str(row["unit_id"])
        if unit_id not in admitted or unit_id not in units.index:
            continue
        if not _serves(units.loc[unit_id], primary_by_unit.get(unit_id, set()), duty, families):
            continue
        max_share = row["max_share"]
        if not pd.isna(max_share) and float(max_share) <= 0.0:
            refused.append(EligibilityDrop(
                duty.premise_id, duty.process_id, unit_id, "max_share",
                f"max_share {float(max_share):.2f} is a prohibition on {duty.carrier_id}",
            ))
            continue
        floor = row["min_duty"]
        if not pd.isna(floor) and ceiling < float(floor):
            refused.append(EligibilityDrop(
                duty.premise_id, duty.process_id, unit_id, "min_duty",
                f"duty on {duty.carrier_id} peaks at {ceiling:g}, below min_duty "
                f"{float(floor):g}",
            ))
            continue
        if unit_id in too_small:
            refused.append(EligibilityDrop(
                duty.premise_id, duty.process_id, unit_id, "min_viable_scale",
                too_small[unit_id],
            ))
            continue
        eligible.add(unit_id)
    return frozenset(eligible), tuple(refused)


@dataclass(frozen=True)
class RecoveryScan:
    """What the recovery unit size screen needs from ``unit_input_output``, read in one pass.

    :func:`carb3.sets.build_sets` makes one and hands it to :func:`recovery_refusals` and
    :func:`incumbent_reject`, so the reject classes are computed once and the table is
    scanned once per premise rather than once per helper.
    """

    #: §3.4's reject source classes (see :func:`reject_classes`).
    classes: frozenset[str]
    #: Unit -> reject class -> its ``reject`` coefficient on that class.
    rejects: Mapping[str, Mapping[str, float]]
    #: Recovery unit -> the reject classes it draws (see :func:`recovery_units`).
    drawn: Mapping[str, frozenset[str]]


def scan_recovery(reference: ReferenceTables) -> RecoveryScan:
    """One pass over ``unit_input_output`` for :class:`RecoveryScan`."""
    io = reference.unit_input_output
    reject_rows: list[tuple[str, str, float]] = []
    input_rows: list[tuple[str, str]] = []
    for unit_id, carrier_id, role, coefficient in zip(
        io["unit_id"], io["carrier_id"], io["role"], io["coefficient"], strict=True
    ):
        role = str(role).strip()
        if role == REJECT_ROLE:
            reject_rows.append((str(unit_id), str(carrier_id), float(coefficient)))
        elif role in INPUT_ROLES:
            input_rows.append((str(unit_id), str(carrier_id)))
    gradeable = {
        str(carrier_id)
        for carrier_id, flag in zip(
            reference.carrier["carrier_id"], reference.carrier["is_gradeable"], strict=True
        )
        if bool(flag) is True
    }
    classes = frozenset({carrier_id for _, carrier_id, _ in reject_rows} - gradeable)
    rejects: dict[str, dict[str, float]] = {}
    for unit_id, carrier_id, coefficient in reject_rows:
        if carrier_id in classes:
            rejects.setdefault(unit_id, {})[carrier_id] = coefficient
    drawn: dict[str, set[str]] = {}
    for unit_id, carrier_id in input_rows:
        if carrier_id in classes:
            drawn.setdefault(unit_id, set()).add(carrier_id)
    return RecoveryScan(
        classes=classes,
        rejects=rejects,
        drawn={unit_id: frozenset(carriers) for unit_id, carriers in sorted(drawn.items())},
    )


def reject_classes(reference: ReferenceTables) -> frozenset[str]:
    """§3.4's reject source classes: every carrier a ``reject`` row lands on that is not
    gradeable. ``heat_lt60``, which the process-exhaust rows still land on, is a heat band and
    so is not one; a class carrier says what made the heat, a band only how hot it is."""
    return scan_recovery(reference).classes


def recovery_units(reference: ReferenceTables) -> dict[str, frozenset[str]]:
    """Recovery unit -> the reject classes it draws (§3.5): a unit with an input row on a
    reject class carrier. ``heat_pump_lt_reject`` draws the ``heat_lt60`` band and is not one."""
    return dict(scan_recovery(reference).drawn)


def incumbent_reject(
    reference: ReferenceTables,
    premise: PremiseTables,
    *,
    scan: RecoveryScan | None = None,
) -> dict[str, float]:
    """Reject class -> the PJ/yr the premise's incumbent plant rejects onto it at the base year.

    **The incumbents are the ones the LP holds, read by the same rules.** The cohorts are
    those :func:`carb3.survival.vintage_capacity` keeps (the window valid at the base year, a
    stated ``commissioned_year``), so a cohort that carries no incumbent capacity in the LP
    rejects nothing here, and a window with several cohorts and a blank ``capacity_share``
    raises exactly as it does there. Each kept cohort's share is read by
    :func:`carb3.survival._share`, and a cohort past its ``lifetime`` at the base year
    (:func:`carb3.survival.survival_fraction`) counts as gone.

    An incumbent's base-year activity is its process's ``known_activity`` (§3.10) times its
    cohort's ``capacity_share`` (§3.10.2), and its reject is that activity times its
    ``reject`` coefficient. A process with a blank ``known_activity`` contributes nothing,
    even where it states a ``known_capacity``, so the figure can only understate the source
    (note 23 decision 3).
    """
    scan = scan if scan is not None else scan_recovery(reference)
    data_year = int(premise.premise_record.iloc[0]["data_year"])
    vintages = survival.vintage_capacity(premise, reference.unit)
    if vintages is None or len(vintages) == 0:
        return {}
    activity_of = {
        (str(row.process_id), int(row.valid_from_year)): row.known_activity
        for row in processes_at(premise, data_year).itertuples(index=False)
    }
    lifetimes = survival._lifetimes(reference.unit)
    totals: dict[str, float] = {}
    for cohort in vintages.itertuples(index=False):
        unit_id = str(cohort.unit_id)
        coefficients = scan.rejects.get(unit_id)
        if not coefficients or unit_id not in lifetimes:
            continue
        activity = activity_of.get((str(cohort.process_id), int(cohort.valid_from_year)))
        if activity is None or pd.isna(activity):
            continue
        standing = survival.survival_fraction(
            int(cohort.commissioned_year), lifetimes[unit_id], data_year
        )
        share = survival._share(getattr(cohort, "capacity_share", None))
        base = float(activity) * share * standing
        for carrier_id, coefficient in coefficients.items():
            totals[carrier_id] = totals.get(carrier_id, 0.0) + base * coefficient
    return totals


def recovery_refusals(
    reference: ReferenceTables,
    premise: PremiseTables,
    *,
    scan: RecoveryScan | None = None,
) -> dict[str, str]:
    """Recovery unit -> why A2 (expanding the premise to duties and candidate units) does not
    offer it at this premise: its ``min_viable_scale`` (§3.5, PJ/yr of the class it draws)
    exceeds what the premise's incumbents reject onto that class at the base year. A recovery
    unit with a blank ``min_viable_scale`` is not screened.

    Like ``min_duty``, it is a decision made outside the LP, so the problem stays linear. It
    checks the incumbents' base-year reject only (note 23 decision 3), so it can refuse a
    unit that sources built later would have fed, and it can offer one on a source that later
    retires or is replaced; the optimiser then weighs that with full foresight. Nor does it
    stop the LP building an offered unit smaller than its floor: that is reported after the
    solve by :func:`carb3.ledger.check_recovery_scale` (§5.7).
    """
    scan = scan if scan is not None else scan_recovery(reference)
    scale = reference.unit.set_index("unit_id")["min_viable_scale"]
    available = incumbent_reject(reference, premise, scan=scan)
    refused: dict[str, str] = {}
    for unit_id, carriers in scan.drawn.items():
        if unit_id not in scale.index or pd.isna(scale.loc[unit_id]):
            continue
        floor = float(scale.loc[unit_id])
        source = sum(available.get(carrier_id, 0.0) for carrier_id in carriers)
        if source < floor:
            refused[unit_id] = (
                f"incumbents reject {source:g} PJ/yr of {', '.join(sorted(carriers))} at the "
                f"base year, below min_viable_scale {floor:g}"
            )
    return refused
