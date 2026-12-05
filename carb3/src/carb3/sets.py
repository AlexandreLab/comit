"""The model sets of one premise: Q (duties), U (units) and U_q (eligible units per duty).

:func:`build_sets` assembles a :class:`ModelSets` from the pieces the other modules derive:
duties (:mod:`carb3.duties`), eligibility (:mod:`carb3.eligibility`) and export windows
(:mod:`carb3.export`). What is worked out here is the supply that sits outside any duty:

* **D16 supply** (:func:`undutied_supply`): units that make a carrier no duty row asks for,
  such as the kilns' ``clinker``.
* **Released supply** (:func:`released_supply`): duty units whose output another model unit
  draws, so it must also reach C8 (carrier balance).
"""


from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

import pandas as pd

from carb3.duties import (
    Duty,
    DutyKey,
    DutyScale,
    derive_duties,
    makes_only_a_product,
    processes_with_capacity_only,
    processes_without_activity,
    resolve_duty_scale,
    units_run_by,
)
from carb3.eligibility import (
    EligibilityDrop,
    eligible_with_drops,
    recovery_refusals,
    scan_recovery,
)
from carb3.export import ExportRefusal, ExportWindow, export_windows
from carb3.load import (
    AdmissionScreen,
    PremiseTables,
    ReferenceTables,
    resolve_premise_references,
)
from carb3.lookups import activity_and_set, duty_profile_for, eligibility_rows, processes_at
from carb3.schema import INPUT_ROLES, PRIMARY_OUTPUT_ROLE


@dataclass(frozen=True)
class ModelSets:
    """Q, U and U_q, plus the three eligibility columns the LP turns into bounds."""

    periods: tuple[int, ...]
    duties: tuple[Duty, ...]
    #: U — the admitted units, after the §3.2 screen.
    units: frozenset[str]
    #: U_q — eligible units per duty, already widened for C10 (the grade cascade).
    eligible: Mapping[DutyKey, frozenset[str]]
    #: Upper bound of zero on new capacity before this year. 9 rows; 2030, 2035, 2040.
    earliest_year: Mapping[tuple[DutyKey, str], int]
    #: Upper bound on a unit's share of the duty in C1 (duty satisfaction). 4 rows, one of
    #: them ``boiler_lt_coal`` at ``Food Processing Centre`` at 0.00 — a hard prohibition.
    max_share: Mapping[tuple[DutyKey, str], float]
    #: Floor below which the unit is screened out of the duty. 15 rows, 0.01 to 0.50.
    min_duty: Mapping[tuple[DutyKey, str], float]
    #: Carrier -> the units that may supply it although it carries **no duty**. See
    #: :func:`undutied_supply`: without this the cement kilns have no activity variable and
    #: the ``clinker`` node can never be met, and ``ccs_amine`` has none either.
    supply: Mapping[str, frozenset[str]] = field(default_factory=dict)
    #: Processes valid at the base year that yielded no duty because ``known_activity`` is
    #: blank. Reported by the run report rather than silently absorbed — see
    #: :func:`carb3.duties.derive_duties`.
    no_activity: tuple[str, ...] = ()
    #: The subset of ``no_activity`` whose ``known_capacity`` is stated: they size an
    #: incumbent but derive no duty.
    capacity_only: tuple[str, ...] = ()
    #: ``earliest_year`` for the supply units above. They sit in no U_q, so the duty-keyed
    #: mapping cannot hold them, and without this ``ccs_amine``'s 2035 gate would not be
    #: applied to the one unit it exists for.
    supply_earliest_year: Mapping[tuple[str, str], int] = field(default_factory=dict)
    #: Carriers the premise may export, and in which periods (§5.2, C9). Empty where the
    #: premise has no exportable carrier with a connection and a price.
    export_windows: tuple[ExportWindow, ...] = ()
    #: Carriers refused an export variable, with the reason. The run report prints these
    #: beside the §3.2 screen's dropped units.
    export_refused: tuple[ExportRefusal, ...] = ()
    #: Units removed from a process by ``min_duty``, a 0.00 ``max_share`` or a recovery
    #: unit's ``min_viable_scale``. Reported beside the §3.2 screen's drops, since otherwise
    #: these vanish from U_q without a trace.
    eligibility_dropped: tuple[EligibilityDrop, ...] = ()
    #: Carrier -> the model units that may release their primary output to C8 (carrier
    #: balance) through z° because another model unit draws that carrier, although the
    #: carrier carries a duty. ``heat_pump_lt_air`` serves the 60-100 °C duty and also feeds
    #: ``heat_pump_ht``, which lifts that heat. Kept apart from ``supply``, which is D16 (the
    #: site boundary is a property of the carrier) supply only. See :func:`released_supply`.
    released: Mapping[str, frozenset[str]] = field(default_factory=dict)
    #: Process -> the duty scale index it resolved to (§3.8.1). Every process with a duty
    #: has an entry; a process no row reaches carries :data:`carb3.duties.NO_SCALE_TIER` and 1.0 throughout.
    duty_scale: Mapping[str, DutyScale] = field(default_factory=dict)


def undutied_supply(
    reference: ReferenceTables,
    premise: PremiseTables,
    admitted: frozenset[str],
    dutied_carriers: frozenset[str] = frozenset(),
) -> tuple[dict[str, frozenset[str]], dict[tuple[str, str], int]]:
    """Carrier -> the units that may supply it although it carries **no duty** (§3.9).

    The reasoning is in :func:`_undutied_supply`'s docstring; this returns its supply sets
    and ``earliest_year`` and leaves out the ``min_duty`` drops, which :func:`build_sets`
    collects through the private form.
    """
    supply, earliest, _dropped = _undutied_supply(
        reference, premise, admitted, dutied_carriers
    )
    return supply, earliest


def _undutied_supply(
    reference: ReferenceTables,
    premise: PremiseTables,
    admitted: frozenset[str],
    dutied_carriers: frozenset[str] = frozenset(),
) -> tuple[
    dict[str, frozenset[str]], dict[tuple[str, str], int], tuple[EligibilityDrop, ...]
]:
    """Carrier -> the units that may supply it although it carries **no duty** (§3.9).

    **The D16 branch of :func:`carb3.duties.derive_duties` needs a matching branch here, and the plan
    missed it.** Note 21 §2.2 puts z° (undispatched primary output) out of scope because
    "no internal ``product`` carriers in the synthetic premises", and that premise is false:
    ``mvp-cement``'s kilns make ``clinker``, a ``product`` with ``may_export`` false, and
    §3.9 therefore removes its premise-level duty row. The plan's own words are that "C8
    (carrier balance) pins the kiln through the ``clinker`` balance instead" — but a unit
    that serves no duty has no z_{u,q,t} and so has no activity to pin. Without the set
    returned here the ``clinker`` node has no producer, the grinder is forced to zero and C1
    (duty satisfaction) on the 1.13 Mt cement duty is infeasible.

    The set is the same three-table join U_q is: the eligible, admitted units of a
    product-making process, narrowed to those whose own primary output is a ``product``
    carrier that ``dutied_carriers`` does not name. The premise's own §3.10.2 children are
    unioned in, so named plant is never lost to an eligibility gap.

    **``ccs_amine`` is now here, and that is the second defect closed.** Its
    ``co2_captured`` is a ``product`` with ``may_export`` true and no duty — no premise
    states a throughput of captured CO₂ — so the train serves nothing and, before this,
    took no activity variable at all. It sits in the ``kiln_pyroprocessing`` eligibility
    set, so it arrives here with the kilns, and C8 (carrier balance) plus the export
    variable settle its level. ``cement`` is excluded by ``dutied_carriers``, because the
    grinder *is* dispatched — to the §3.1.2 throughput duty — and giving it a second,
    undispatched column would let one Mt of cement satisfy C1 and enter C8 as well.

    Returns the supply sets and, beside them, the ``earliest_year`` of each supply unit.
    These units sit in no U_q, so the duty-keyed mapping cannot carry their gate, and
    ``ccs_amine``'s 2035 row is the only one in the table that binds on a capture train.
    """
    activity, set_id = activity_and_set(reference, premise)
    record = premise.premise_record.iloc[0]
    processes = processes_at(premise, int(record["data_year"]))
    if processes.empty:
        return {}, {}, ()

    carrier = reference.carrier.set_index("carrier_id")
    io = reference.unit_input_output
    outputs = io[io["role"] == PRIMARY_OUTPUT_ROLE]
    primary_by_unit: dict[str, set[str]] = {}
    for unit_id, carrier_id in zip(outputs["unit_id"], outputs["carrier_id"], strict=True):
        primary_by_unit.setdefault(str(unit_id), set()).add(str(carrier_id))

    supply: dict[str, set[str]] = {}
    earliest: dict[tuple[str, str], int] = {}
    refused: list[EligibilityDrop] = []
    premise_id = str(record["premise_id"])
    for _, process in processes.iterrows():
        process_id = str(process["process_id"])
        if duty_profile_for(reference, activity, set_id, process_id).empty:
            continue
        runs = units_run_by(
            reference, premise, activity, process_id, int(process["valid_from_year"])
        )
        if not makes_only_a_product(reference, runs):
            continue
        rows = eligibility_rows(reference, activity, process_id)
        gate = {
            str(row["unit_id"]): int(row["earliest_year"])
            for _, row in rows.iterrows()
            if not pd.isna(row["earliest_year"])
        }
        floor = {
            str(row["unit_id"]): float(row["min_duty"])
            for _, row in rows.iterrows()
            if not pd.isna(row["min_duty"])
        }
        # min_duty is a floor on a duty magnitude, and this process has no duty. The
        # premise's own known_activity for it is the nearest thing the data holds, so it is
        # what a duty would have been sized at — so the floor is applied against that where
        # it exists, rather than dropped. ccs_amine's 0.25 clears the kiln's 0.85 Mt/yr.
        magnitude = process["known_activity"]
        candidates = {str(unit_id) for unit_id in rows["unit_id"]} | runs
        for unit_id in sorted(candidates & admitted):
            made = {
                carrier_id
                for carrier_id in primary_by_unit.get(unit_id, set())
                if carrier_id in carrier.index
                and str(carrier.loc[carrier_id, "carrier_kind"]) == "product"
                and carrier_id not in dutied_carriers
            }
            if not made:
                continue
            if unit_id in floor and pd.isna(magnitude):
                # Not a drop: the unit still supplies. The floor just cannot be read.
                refused.append(EligibilityDrop(
                    premise_id, process_id, unit_id, "min_duty_unchecked",
                    f"known_activity is blank, so min_duty {floor[unit_id]:g} was not checked; "
                    f"the unit is kept as a supplier of {', '.join(sorted(made))}",
                ))
            if (
                unit_id in floor
                and not pd.isna(magnitude)
                and float(magnitude) < floor[unit_id]
            ):
                refused.append(EligibilityDrop(
                    premise_id, process_id, unit_id, "min_duty",
                    f"known_activity {float(magnitude):g} is below min_duty "
                    f"{floor[unit_id]:g}; the unit supplies {', '.join(sorted(made))} "
                    "with no duty",
                ))
                continue
            for carrier_id in sorted(made):
                supply.setdefault(carrier_id, set()).add(unit_id)
            if unit_id in gate:
                for carrier_id in sorted(made):
                    key = (carrier_id, unit_id)
                    earliest[key] = min(earliest.get(key, gate[unit_id]), gate[unit_id])
    return (
        {carrier_id: frozenset(units) for carrier_id, units in sorted(supply.items())},
        earliest,
        tuple(refused),
    )


def build_sets(
    reference: ReferenceTables,
    premise: PremiseTables,
    screen: AdmissionScreen,
    periods: Sequence[int],
) -> ModelSets:
    """Assemble Q, U, U_q and the three eligibility columns for one premise.

    Two fields beyond Q, U and U_q: ``supply`` carries the producers D16 (the site boundary
    on the carrier) leaves without a duty, which :func:`undutied_supply` finds, and
    ``no_activity`` the processes :func:`carb3.duties.processes_without_activity` could not size.

    ``min_duty`` is applied against the duty's largest quantity over the horizon: "below this
    the unit is not offered at all" (§3.5.1) is a statement about the duty, and U_q is not
    period-indexed. A recovery unit's ``min_viable_scale`` is applied against the premise
    instead: :func:`carb3.eligibility.recovery_refusals` runs once per call, on one scan of
    ``unit_input_output``, and :func:`carb3.eligibility.eligible_with_drops` applies its answer beside
    ``max_share`` and ``min_duty``, so a refused unit leaves every U_q it reached with an
    ``eligibility_dropped`` row per process, never through the admission screen: it might
    have paid, so it was not held at zero. The screen checks the incumbents' base-year reject
    only, so a recovery unit may be offered on a source that later retires or is replaced;
    the optimiser then weighs that with full foresight, and a unit it builds below the floor
    is reported after the solve (§5.7). ``earliest_year`` and ``max_share`` are carried out
    to the LP instead, where the period index exists; only the 0.00 ``max_share`` is resolved
    here, because a zero cap is a prohibition rather than a bound.
    """
    resolve_premise_references(reference, premise)
    periods = tuple(int(p) for p in periods)
    activity, _set_id = activity_and_set(reference, premise)
    duties = derive_duties(reference, premise, periods)

    eligible: dict[DutyKey, frozenset[str]] = {}
    earliest_year: dict[tuple[DutyKey, str], int] = {}
    max_share: dict[tuple[DutyKey, str], float] = {}
    min_duty: dict[tuple[DutyKey, str], float] = {}

    eligibility_dropped: list[EligibilityDrop] = []
    too_small = recovery_refusals(reference, premise, scan=scan_recovery(reference))

    for duty in duties:
        units, refused = eligible_with_drops(
            reference, duty, screen.admitted, carb3_activity=activity, too_small=too_small
        )
        eligibility_dropped.extend(refused)
        eligible[duty.key] = units
        rows = eligibility_rows(reference, activity, duty.process_id)
        for _, row in rows.iterrows():
            unit_id = str(row["unit_id"])
            if unit_id not in units:
                continue
            if not pd.isna(row["earliest_year"]):
                earliest_year[(duty.key, unit_id)] = int(row["earliest_year"])
            if not pd.isna(row["max_share"]):
                max_share[(duty.key, unit_id)] = float(row["max_share"])
            if not pd.isna(row["min_duty"]):
                min_duty[(duty.key, unit_id)] = float(row["min_duty"])

    supply, supply_earliest_year, supply_dropped = _undutied_supply(
        reference,
        premise,
        screen.admitted,
        dutied_carriers=frozenset(duty.carrier_id for duty in duties),
    )
    windows, refused = export_windows(reference, premise, periods)
    duty_scale = resolve_duty_scale(
        reference, premise, periods, sorted({duty.process_id for duty in duties})
    )
    sets = ModelSets(
        periods=periods,
        duties=duties,
        units=screen.admitted,
        eligible=eligible,
        earliest_year=earliest_year,
        max_share=max_share,
        min_duty=min_duty,
        supply=supply,
        no_activity=processes_without_activity(premise),
        capacity_only=processes_with_capacity_only(premise),
        supply_earliest_year=supply_earliest_year,
        export_windows=windows,
        export_refused=refused,
        eligibility_dropped=tuple(dict.fromkeys((*eligibility_dropped, *supply_dropped))),
        duty_scale=duty_scale,
    )
    return replace(sets, released=released_supply(reference, sets))


def model_units(sets: ModelSets) -> frozenset[str]:
    """The units the LP holds: every unit in some U_q or supply set, intersected with U.

    Never ``sets.units`` alone, which is the global admitted set and would include units a
    process refused by ``min_duty`` or a 0.00 ``max_share``.
    """
    held = {unit_id for duty in sets.duties for unit_id in sets.eligible.get(duty.key, ())}
    held |= {unit_id for units in sets.supply.values() for unit_id in units}
    return frozenset(held & sets.units)


def released_supply(reference: ReferenceTables, sets: ModelSets) -> dict[str, frozenset[str]]:
    """Carrier -> the model units given a z° column on it: their primary output is that
    carrier and some *other* model unit draws it.

    The spec defines z° for any unit (implementation spec §5.2): activity whose primary
    output is released into the carrier balance rather than dispatched to a duty. Without it
    a unit drawing a carrier that other units make only as primary output has no source in
    C8 (carrier balance) and is held at zero, as ``heat_pump_ht`` was on ``heat_60_100``. A
    unit never feeds itself, and a carrier nobody else draws gets no column, so a premise
    with no such chain builds exactly the model it did before.

    **A dryer's hot air is never released, and no rule here says so** (§3.4). A dryer's
    primary output is a ``drying`` carrier, and no unit draws one (load refuses a unit that
    does), so it has no drawer and gets no column. Its output reaches a drying duty through
    z and nothing else: a gas dryer's hot air cannot feed the steam coil of ``dryer_steam``,
    which draws ``heat_150_400``, nor a heat-pump dryer's feed ``heat_pump_ht``'s water
    circuit, which draws ``heat_60_100``.

    A pure function of the model units, so :func:`carb3.screen.screen_premise` recomputes it
    after dropping units and :func:`carb3.build.build_model` can refuse sets that are stale.
    """
    present = model_units(sets)
    io = reference.unit_input_output
    makers: dict[str, set[str]] = {}
    drawers: dict[str, set[str]] = {}
    for unit_id, carrier_id, role in zip(io["unit_id"], io["carrier_id"], io["role"], strict=True):
        unit_id, carrier_id, role = str(unit_id), str(carrier_id), str(role).strip()
        if unit_id not in present:
            continue
        if role == PRIMARY_OUTPUT_ROLE:
            makers.setdefault(carrier_id, set()).add(unit_id)
        elif role in INPUT_ROLES:
            drawers.setdefault(carrier_id, set()).add(unit_id)
    released: dict[str, frozenset[str]] = {}
    for carrier_id in sorted(makers):
        # A D16 supplier already has its z° column on this carrier through ``supply``.
        d16 = sets.supply.get(carrier_id, frozenset())
        feeding = frozenset(
            unit_id
            for unit_id in makers[carrier_id] - d16
            if drawers.get(carrier_id, set()) - {unit_id}
        )
        if feeding:
            released[carrier_id] = feeding
    return released
