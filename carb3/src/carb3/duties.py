"""Q, the duties of a premise: the minimal A2 and the duty scale index.

**Minimal A2** (§3.3). Spec §3.9 is explicit that ``process_duty`` is derived at run time
from ``activity_process_register`` and ``activity_process_duty_profile``; it is not an input
table. A2 here reads those two tables to determine which duties each premise has, on which
carrier, at which ``grade_rank``. Only ``quantity`` is hand-written, taken from the worked
examples. No premise energy allocation, no A3, no A4 back-solve, no D10 refinement ladder.

**The duty scale index moves a duty from period to period** (§3.8.1,
:func:`resolve_duty_scale`). The base year fixes each duty's size; ``duty_scale_index`` is a
multiplier per period, stated for an activity or for one premise, and the most specific
scope supplies the whole series. An empty table leaves every duty flat.

**It reads a third table, and note 21 §3.3 omitted it.** The duty profile carries no mass
carrier anywhere — 538 rows, 15 ``carrier_id`` values, neither ``cement`` nor ``clinker``
among them — so a mass duty cannot come from it. §3.1.2 already says where it comes from:
"Where the ``carrier_id`` is a product with ``may_export`` true, the row is the premise's
duty on that product under D5 — a cement works' 1.13 Mt/yr of cement is what C1 makes it
produce." So A2 reads ``premise_throughput`` too, for product duties only, at the base year
only (D12). Without it A2 read the cement works' ``MOT`` profile row against a
``known_activity`` that is 1.13 **Mt of cement** and produced a 1.13 **PJ** motive-power
duty no unit could serve.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import pandas as pd

from carb3.cells import is_blank
from carb3.load import PremiseTables, ReferenceTables, ResolutionError
from carb3.lookups import activity_and_set, duty_profile_for, eligibility_rows, processes_at
from carb3.schema import PRIMARY_OUTPUT_ROLE


#: A duty's identity: premise, process, the carrier it is served on.
DutyKey = tuple[str, str, str]


class DutyDerivationError(ValueError):
    """The minimal A2 cannot derive a duty it must derive (§3.3)."""


@dataclass(frozen=True)
class Duty:
    """One element of Q — a duty at a premise, derived by the minimal A2 (§3.3).

    Structure (which duty, on which carrier, at which ``grade_rank``) is read from
    ``activity_process_duty_profile``; only ``quantity`` is hand-written.
    """

    premise_id: str
    process_id: str
    carrier_id: str
    #: ``None`` where the duty's carrier is not gradeable.
    grade_rank: int | None
    #: PJ/yr by period year.
    quantity: Mapping[int, float]

    @property
    def key(self) -> DutyKey:
        return (self.premise_id, self.process_id, self.carrier_id)


#: ``process_load_shape.shape_class`` of a process that runs whatever the plant makes (§3.13).
STANDING_SHAPE: str = "standing"


#: The duty scale index's resolution order (§3.8.1), most specific first, and the name each
#: rung is reported under. ``none`` is the fifth: no row reaches the process and its duty is
#: flat.
SCALE_TIERS: tuple[str, ...] = ("premise_process", "premise", "activity_process", "activity")


NO_SCALE_TIER: str = "none"


#: How far the first period's index may sit from 1 before it is an error.
SCALE_BASE_TOLERANCE: float = 1e-9


@dataclass(frozen=True)
class DutyScale:
    """The duty scale index one process resolved to (§3.8.1).

    ``index`` multiplies the base-year duty in each period. ``tier`` is the rung of
    :data:`SCALE_TIERS` that supplied it, or :data:`NO_SCALE_TIER`.
    """

    tier: str
    #: Multiplier by period year; 1.0 in the first period.
    index: Mapping[int, float]


def standing_processes(reference: ReferenceTables, carb3_activity: str) -> frozenset[str]:
    """The activity's processes that ``process_load_shape`` classes ``standing`` (§3.13).

    A process with no load-shape row is not standing: standing is the exception a row has to
    state, so a missing row leaves the process following production.
    """
    shapes = reference.process_load_shape
    rows = shapes[
        (shapes["carb3_activity"] == carb3_activity)
        & (shapes["shape_class"] == STANDING_SHAPE)
    ]
    return frozenset(str(process_id) for process_id in rows["process_id"].dropna())


def resolve_duty_scale(
    reference: ReferenceTables,
    premise: PremiseTables,
    periods: Sequence[int],
    process_ids: Sequence[str],
) -> dict[str, DutyScale]:
    """The duty scale index each of ``process_ids`` resolves to at this premise (§3.8.1).

    The first rung with rows wins, and it supplies the whole series:

    1. the premise and the process;
    2. the premise, any process;
    3. the premise's activity and the process;
    4. the activity, any process;
    5. no row: 1.0 in every period.

    **A row with a blank ``process_id`` does not reach a ``standing`` process.** A cold store
    or a site's lighting runs whatever the plant makes (§3.13), so rungs 2 and 4 skip it and
    only a row naming the process scales it.

    **A scope is a whole series.** Every scope that reaches this premise (its own rows and
    its activity's) must carry one row per period and no other, and 1.0 in the first period.
    A scope stating some periods would otherwise be filled from a less specific rung without
    saying so, and a first period off 1 would move the duty away from the base-year
    measurement that sizes the incumbent plant, where C5 (no building in the start year)
    allows nothing to be built to meet it. Shadowed scopes are checked too.

    **A premise row must name a process of the premise.** A row naming a process the premise
    does not run at the base year would be read by nothing; raising is what stops a
    mistyped override passing as an applied one. :func:`derive_duties` adds the second half:
    a premise row naming a process that derives no duty.
    """
    periods = tuple(int(period) for period in periods)
    record = premise.premise_record.iloc[0]
    premise_id = str(record["premise_id"])
    activity = str(record["carb3_activity"])
    known = {str(p) for p in processes_at(premise, int(record["data_year"]))["process_id"]}

    index = reference.duty_scale_index
    rows = index[(index["premise_id"] == premise_id) | (index["carb3_activity"] == activity)]
    series: dict[tuple[str, str], dict[int, float]] = {}
    for row in rows.itertuples(index=False):
        level = "activity" if is_blank(row.premise_id) else "premise"
        process_id = "" if is_blank(row.process_id) else str(row.process_id)
        series.setdefault((level, process_id), {})[int(row.period)] = float(row.scale_index)

    for (level, process_id), values in sorted(series.items()):
        scope = f"{premise_id if level == 'premise' else activity!r}" + (
            f", process {process_id!r}" if process_id else ""
        )
        if level == "premise" and process_id and process_id not in known:
            raise ResolutionError(
                f"duty_scale_unknown_process: {premise_id}: duty_scale_index names process "
                f"{process_id!r}, which the premise does not run at the base year (§3.8.1)"
            )
        missing = [period for period in periods if period not in values]
        extra = sorted(set(values) - set(periods))
        if missing or extra:
            raise ResolutionError(
                f"duty_scale_incomplete: {premise_id}: duty_scale_index scope {scope} must "
                "carry one row per period"
                + (f"; missing {', '.join(map(str, missing))}" if missing else "")
                + (f"; not a period: {', '.join(map(str, extra))}" if extra else "")
                + " (§3.8.1)"
            )
        if abs(values[periods[0]] - 1.0) > SCALE_BASE_TOLERANCE:
            raise ResolutionError(
                f"duty_scale_base: {premise_id}: duty_scale_index scope {scope} is "
                f"{values[periods[0]]:g} at {periods[0]}, the first period; it must be 1, "
                "because the base-year duty sizes the incumbent plant and C5 (no building in "
                "the start year) allows no more to be built (§3.8.1)"
            )

    standing = standing_processes(reference, activity)
    flat = {period: 1.0 for period in periods}
    resolved: dict[str, DutyScale] = {}
    for process_id in process_ids:
        candidates = (
            ("premise", process_id),
            None if process_id in standing else ("premise", ""),
            ("activity", process_id),
            None if process_id in standing else ("activity", ""),
        )
        resolved[process_id] = DutyScale(NO_SCALE_TIER, flat)
        for tier, key in zip(SCALE_TIERS, candidates, strict=True):
            if key is not None and key in series:
                resolved[process_id] = DutyScale(
                    tier, {period: series[key][period] for period in periods}
                )
                break
    return resolved


def _unread_premise_scale_rows(
    reference: ReferenceTables, premise_id: str, dutied: set[str]
) -> list[str]:
    """Processes a premise row of the index names that derive no duty at the premise."""
    index = reference.duty_scale_index
    rows = index[index["premise_id"] == premise_id]
    named = {str(p) for p in rows["process_id"].dropna() if str(p).strip()}
    return sorted(named - dutied)


def units_run_by(
    reference: ReferenceTables,
    premise: PremiseTables,
    carb3_activity: str,
    process_id: str,
    valid_from_year: int,
) -> set[str]:
    """Which units a process runs: its §3.10.2 children, else its eligible candidates.

    §3.10's precedence rule — a parent row with children names the premise's existing plant;
    a parent with none means the plant is unknown and A4 resolves it from the candidate set.
    The minimal A2 has no A4, so the candidate set stands in for it, which is enough for the
    only question asked of it here: what kind of thing does this process make.
    """
    children = premise.premise_process_unit
    named = children[
        (children["process_id"] == process_id)
        & (children["valid_from_year"] == valid_from_year)
    ]
    if not named.empty:
        return {str(u) for u in named["unit_id"]}
    return {
        str(u)
        for u in eligibility_rows(reference, carb3_activity, process_id)["unit_id"]
    }


def _refuse_unnamed_product_process(
    reference: ReferenceTables,
    premise: PremiseTables,
    premise_id: str,
    process_id: str,
    valid_from_year: int,
    candidates: set[str],
) -> None:
    """Refuse a process that may make a product and names no unit (§3.10.2).

    :func:`units_run_by` falls back to the eligible candidates when a process has no
    ``premise_process_unit`` row, and :func:`makes_only_a_product` then asks whether *every*
    candidate makes a product. One eligible unit that does not is enough to answer no, and
    the process is read as an energy process: its ``known_activity``, a mass, becomes an
    energy duty, which is the ``cement_grinding`` defect again, reached by a missing row
    instead of a wrong test. A4 (the back-solve of installed capacity) is what resolves
    unknown plant, and the slice has no A4, so the premise must name the unit.

    A process none of whose candidates makes a product is not refused here: it is an energy
    process whatever it runs.
    """
    children = premise.premise_process_unit
    named = children[
        (children["process_id"] == process_id)
        & (children["valid_from_year"] == valid_from_year)
    ]
    if not named.empty:
        return
    carrier = reference.carrier.set_index("carrier_id")
    products = sorted(
        c
        for c in _primary_outputs(reference, candidates)
        if c in carrier.index and str(carrier.loc[c, "carrier_kind"]) == "product"
    )
    if products:
        raise DutyDerivationError(
            f"product_process_names_no_unit: {premise_id}: process {process_id!r} names no "
            f"unit in premise_process_unit, and units eligible there make "
            f"{', '.join(repr(c) for c in products)}. Whether the process states a mass duty "
            "or an energy duty depends on which unit it runs, so name the unit (§3.10.2). "
            "The slice has no A4 (the back-solve of installed capacity) to resolve it"
        )


def _primary_outputs(reference: ReferenceTables, unit_ids: set[str]) -> set[str]:
    """The ``primary_output`` carriers of a set of units — §5.1's c*_u, collected."""
    io = reference.unit_input_output
    outputs = io[(io["unit_id"].isin(unit_ids)) & (io["role"] == PRIMARY_OUTPUT_ROLE)]
    return {str(c) for c in outputs["carrier_id"]}


def makes_only_a_product(reference: ReferenceTables, unit_ids: set[str]) -> bool:
    """Every one of these units' primary output is a ``product`` carrier.

    **This is the test that decides whether a process states an energy duty at all**, and
    widening it from "an *internal* product" is what makes the cement works solvable. §3.9
    is written on the carrier, not on the export flag: a process whose unit's primary output
    is a `product` presents no *energy* duty, because what it makes is a substance and its
    heat and power need is a classification rather than a demand — "those classify the
    process's heat need for eligibility and grouping rather than stating a demand the LP
    must serve".

    The export flag then decides what happens next, exactly as §3.1.2 says:

    * ``may_export`` **false** — ``clinker`` — there is no duty at all, and C8 (carrier
      balance) pins the maker's activity through :func:`carb3.sets.undutied_supply`;
    * ``may_export`` **true** — ``cement`` — the duty exists and is stated by
      ``premise_throughput`` in Mt/yr (D5, hybrid denominators), not by the duty profile.

    Reading only the internal case was the first of the two defects that stopped
    ``mvp-cement``: ``cement_grinding`` makes an exportable product, so the old test let its
    ``MOT`` profile row through and A2 labelled 1.13 **Mt** of cement as 1.13 **PJ** of
    motive power — a weight read as an energy, servable by nothing.
    """
    carrier = reference.carrier.set_index("carrier_id")
    carriers = _primary_outputs(reference, unit_ids)
    if not carriers:
        return False
    return all(
        str(carrier.loc[c, "carrier_kind"]) == "product"
        for c in carriers
        if c in carrier.index
    )


def derive_duties(
    reference: ReferenceTables, premise: PremiseTables, periods: Sequence[int]
) -> tuple[Duty, ...]:
    """Minimal A2: derive Q for one premise from the register and the duty profile (§3.3).

    Structure is read, magnitude is hand-written. For each §3.10 process valid at the base
    year, every ``activity_process_duty_profile`` row of that process becomes a duty on that
    row's ``carrier_id`` at that row's ``grade_rank``, and its quantity is the premise's
    ``known_activity`` for the process split by the row's ``duty_share``, which is the
    arithmetic §3.3 defines for a share ("share of this process's useful energy that is
    this duty"); ``known_activity`` is in the process's output unit, so nothing is
    converted. That is the base-year magnitude. Each period's quantity is that magnitude times
    the duty scale index the process resolves to (§3.8.1, :func:`resolve_duty_scale`), which
    is 1.0 throughout where no row reaches the process, so the duty is then flat.

    **D16 (the site boundary on the carrier) removes the premise-level row, not the
    process.** A duty exists where the carrier is a service carrier — an ``intermediate``
    reached through a duty family — or a ``product`` that may be exported. A process whose
    output is a ``product`` the site cannot export keeps its register and profile entries and
    is fixed by C8 (carrier balance) instead, so it yields no duty here.

    **A product duty is a mass, and it comes from ``premise_throughput`` (§3.1.2).** The
    duty profile carries no mass carrier at all — its 538 rows name 15 carriers and neither
    ``cement`` nor ``clinker`` is among them — so a process that makes a substance has its
    magnitude nowhere else. §3.1.2 settles it: "Where the ``carrier_id`` is a product with
    ``may_export`` true, the row is the premise's duty on that product under D5 — a cement
    works' 1.13 Mt/yr of cement is what C1 makes it produce." Such a process therefore
    yields **no profile duty** — its ``MOT`` or ``HTH`` row classifies its energy need, and
    that need reaches C8 through the unit's own input coefficients — and exactly one
    throughput duty instead. Only the base year is read (D12); the rest is history.

    **A process with a blank ``known_activity`` yields no duty, and is reported rather than
    raised on.** §3.10 requires ``known_activity > 0 if present``, so the column cannot state
    a *known* zero, and two ``mvp-cement`` processes — ``clinker_cooling`` and
    ``site_services`` — have a genuine duty of 0.00000 PJ/yr and are written blank with the
    reason in ``provenance``. That is the premise README's finding 5 and §3.1.1's
    absence-is-not-zero trap in a table with no ``data_status`` column to resolve it. The
    minimal A2 has no A4 back-solve, so it cannot recover a magnitude it was not given; a
    duty it cannot size is one it must not invent. Silence is what would be wrong, so
    :func:`processes_without_activity` names every one of them and the run report prints
    them beside the screen's dropped units.

    Fails loud rather than yielding a thinner Q: an unknown activity, a process with no
    profile row, a gradeable carrier with no ``grade_rank`` (§3.3's rule — a heat duty with
    no grade is invisible to C10 and fails silently), and a duty key that collides with one
    already derived.
    """
    periods = tuple(int(p) for p in periods)
    activity, set_id = activity_and_set(reference, premise)
    record = premise.premise_record.iloc[0]
    premise_id = str(record["premise_id"])
    data_year = int(record["data_year"])

    carrier = reference.carrier.set_index("carrier_id")
    processes = processes_at(premise, data_year)
    if processes.empty:
        raise DutyDerivationError(
            f"{premise_id}: no premise_process_detail row valid at data_year {data_year} "
            f"(§3.10, reason no_process_valid_in_base_year)"
        )

    scale = resolve_duty_scale(
        reference, premise, periods, [str(p) for p in processes["process_id"]]
    )

    duties: dict[DutyKey, Duty] = {}
    for _, process in processes.iterrows():
        process_id = str(process["process_id"])
        rows = duty_profile_for(reference, activity, set_id, process_id)
        if rows.empty:
            raise DutyDerivationError(
                f"{premise_id}: process {process_id!r} has no "
                f"activity_process_duty_profile row for ({activity!r}, {set_id!r}) (§3.2)"
            )
        runs = units_run_by(
            reference, premise, activity, process_id, int(process["valid_from_year"])
        )
        _refuse_unnamed_product_process(
            reference, premise, premise_id, process_id, int(process["valid_from_year"]), runs
        )
        if makes_only_a_product(reference, runs):
            # The process makes a substance. Its duty, if it has one, is the mass stated by
            # premise_throughput below; its profile row is a classification (§3.1.2, §3.9).
            continue

        activity_size = process["known_activity"]
        if pd.isna(activity_size):
            continue  # no magnitude, so no duty; :func:`processes_without_activity` reports it

        for _, row in rows.iterrows():
            carrier_id = str(row["carrier_id"])
            if carrier_id not in carrier.index:
                raise ResolutionError(
                    f"{premise_id}: duty carrier {carrier_id!r} is not in carrier.csv"
                )
            spec = carrier.loc[carrier_id]
            kind = str(spec["carrier_kind"])
            exportable = bool(spec["may_export"]) is True
            if not (kind == "intermediate" or (kind == "product" and exportable)):
                continue  # D16: no premise-level duty row; C8 fixes its activity instead

            grade_rank: int | None = None
            if bool(spec["is_gradeable"]) is True:
                if pd.isna(row["grade_rank"]):
                    raise DutyDerivationError(
                        f"{premise_id}: duty {process_id!r} on gradeable carrier "
                        f"{carrier_id!r} has no grade_rank (§3.3); C10 cannot see it"
                    )
                grade_rank = int(row["grade_rank"])

            quantity = float(activity_size) * float(row["duty_share"])
            duty = Duty(
                premise_id=premise_id,
                process_id=process_id,
                carrier_id=carrier_id,
                grade_rank=grade_rank,
                quantity={
                    period: quantity * scale[process_id].index[period] for period in periods
                },
            )
            if duty.key in duties:
                raise DutyDerivationError(
                    f"{premise_id}: duty key {duty.key} is derived twice; DutyKey is "
                    f"(premise, process, carrier) and cannot separate them"
                )
            duties[duty.key] = duty

    for duty in _throughput_duties(reference, premise, processes, activity, periods, scale):
        if duty.key in duties:
            raise DutyDerivationError(
                f"{premise_id}: throughput duty {duty.key} collides with a duty the duty "
                "profile already stated; one process cannot state the same duty twice"
            )
        duties[duty.key] = duty

    unread = _unread_premise_scale_rows(
        reference, premise_id, {duty.process_id for duty in duties.values()}
    )
    if unread:
        raise ResolutionError(
            f"duty_scale_no_duty: {premise_id}: duty_scale_index names "
            f"{', '.join(repr(p) for p in unread)}, which derives no duty here, so the row "
            "would scale nothing. A process making an internal product follows the duty that "
            "draws it through C8 (carrier balance); scale that duty instead (§3.8.1, §3.9)"
        )

    return tuple(duties.values())


def _throughput_duties(
    reference: ReferenceTables,
    premise: PremiseTables,
    processes: pd.DataFrame,
    activity: str,
    periods: Sequence[int],
    scale: Mapping[str, DutyScale] | None = None,
) -> tuple[Duty, ...]:
    """The §3.1.2 product duties: one per base-year throughput row on an exportable product.

    ``scale`` is :func:`resolve_duty_scale`'s answer. A product duty takes the index of the
    process that makes it, so a cement works' 1.13 Mt/yr follows ``cement_grinding``'s
    series and the clinker behind it follows through C8 (carrier balance).

    "A row is a duty or it is evidence, and ``may_export`` decides which (D16)." An
    exportable product becomes a C1 (duty satisfaction) duty at the stated quantity, in
    Mt/yr because the carrier's ``denominator_kind`` is mass (D5, hybrid denominators). An
    internal product — ``clinker`` — becomes nothing here: §3.9 gives it no duty and
    :func:`carb3.sets.undutied_supply` hands its makers to C8 (carrier balance) instead.

    **The duty is attached to the process that makes the product**, found by asking which
    base-year process runs a unit whose ``primary_output`` is that carrier. DutyKey is
    ``(premise, process, carrier)`` and U_q is a join on ``(unit_id, carb3_activity,
    process_id)``, so a duty with no process would have no eligible-unit set to build. A
    throughput row naming a product no base-year process makes is an input error and raises:
    silently dropping it would delete the premise's whole reason for existing.

    Only the base year is read (D12). A row at another ``data_year`` is history and is
    skipped without comment, which is what §3.1.2's "the rest is history" means.
    """
    throughput = premise.premise_throughput
    if throughput is None or throughput.empty:
        return ()

    record = premise.premise_record.iloc[0]
    premise_id = str(record["premise_id"])
    data_year = int(record["data_year"])
    carrier = reference.carrier.set_index("carrier_id")

    maker_of: dict[str, str] = {}
    for _, process in processes.iterrows():
        process_id = str(process["process_id"])
        runs = units_run_by(
            reference, premise, activity, process_id, int(process["valid_from_year"])
        )
        for carrier_id in _primary_outputs(reference, runs):
            maker_of.setdefault(carrier_id, process_id)

    derived: list[Duty] = []
    for _, row in throughput.iterrows():
        if int(row["data_year"]) != data_year:
            continue  # D12: only the base year is read
        carrier_id = str(row["carrier_id"])
        spec = carrier.loc[carrier_id]
        if bool(spec["may_export"]) is not True:
            continue  # §3.1.2: an internal product's row is evidence, not a duty
        if carrier_id not in maker_of:
            raise DutyDerivationError(
                f"{premise_id}: premise_throughput states a duty on {carrier_id!r} and no "
                "process valid at the base year runs a unit whose primary_output is that "
                "carrier; C1 would have no eligible-unit set to satisfy it (§3.1.2)"
            )
        quantity = float(row["quantity"])
        if quantity <= 0:
            raise DutyDerivationError(
                f"{premise_id}: premise_throughput.quantity for {carrier_id!r} is "
                f"{quantity}; §3.1.2 requires > 0"
            )
        derived.append(
            Duty(
                premise_id=premise_id,
                process_id=maker_of[carrier_id],
                carrier_id=carrier_id,
                # A product carrier is not gradeable, so C10 (the grade cascade) has
                # nothing to say about it and _serves falls back to the carrier test.
                grade_rank=None,
                quantity={
                    period: quantity
                    * (scale[maker_of[carrier_id]].index[period] if scale else 1.0)
                    for period in periods
                },
            )
        )
    return tuple(derived)


def processes_without_activity(premise: PremiseTables) -> tuple[str, ...]:
    """Processes valid at the base year whose ``known_activity`` is blank (§3.10).

    :func:`derive_duties` derives no duty for these. They are named here so the run report
    can print them: a duty that quietly does not exist is the failure mode, not the blank.
    """
    record = premise.premise_record.iloc[0]
    processes = processes_at(premise, int(record["data_year"]))
    if processes.empty:
        return ()
    blank = processes[processes["known_activity"].isna()]
    return tuple(sorted({str(process_id) for process_id in blank["process_id"]}))


def processes_with_capacity_only(premise: PremiseTables) -> tuple[str, ...]:
    """The processes of :func:`processes_without_activity` that state a ``known_capacity``."""
    record = premise.premise_record.iloc[0]
    processes = processes_at(premise, int(record["data_year"]))
    if processes.empty:
        return ()
    capacity_only = processes[
        processes["known_activity"].isna() & processes["known_capacity"].notna()
    ]
    return tuple(sorted({str(process_id) for process_id in capacity_only["process_id"]}))
