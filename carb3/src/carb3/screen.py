"""The premise screen: units that can never run at this premise leave before the LP is built.

The §3.2 admission screen (:func:`carb3.load.screen_units`) runs once, on the reference
tables alone. This one runs per premise, because whether a non-importable input can be
sourced depends on which other units the premise's model holds.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from carb3.balance import balance_parts, balance_terms, candidate_pairs, supplied
from carb3.capture import capture_hosts, capture_rates
from carb3.load import ReferenceTables, UnitDrop
from carb3.parameters import abatement_units, carrier_facts
from carb3.schema import GROSS_EMISSION_ROLES, PRIMARY_OUTPUT_ROLE
from carb3.sets import ModelSets, released_supply


#: The leg a unit dropped by :func:`screen_premise` is reported under, beside the §3.2
#: screen's six legs (:class:`carb3.load.UnitDrop`) in ``screen_dropped.parquet``.
UNREACHABLE_INPUT_LEG: str = "unreachable_input"


#: The leg a capture train is dropped under when no host in the model makes any carrier it
#: captures: C14 (a capture train treats its hosts' flue gas) would hold it at zero.
NO_CAPTURE_HOST_LEG: str = "no_capture_host"


def screen_premise(
    sets: ModelSets,
    reference: ReferenceTables,
    incumbents: frozenset[str] | set[str] = frozenset(),
) -> tuple[ModelSets, tuple[UnitDrop, ...]]:
    """Drop the units whose input this premise can never source, before the LP is built.

    The §3.2 admission screen runs once, before any premise is loaded, so it cannot ask
    whether a non-importable carrier is made *here*: that depends on which other units the
    premise's model holds. ``chp_bfg_gas_turbine`` is offered to the dairy by the grade join
    in ``unit_eligibility.csv``, burns ``blast_furnace_gas``, and nothing at a dairy makes
    it, so C8 (carrier balance) pins it to zero and it fills the ledger with zero rows.

    A carrier is sourceable for a consumer if it may be imported, or if some *other* model
    unit has a positive C8 coefficient on it. A duty unit's output counts, because z° puts it
    in C8 wherever another unit draws it (``released``): ``heat_pump_ht`` drawing
    ``heat_60_100`` is fed by the low-grade heat pumps and boilers. A unit is never its own
    source: one drawing the carrier it makes is pinned at zero by C8 exactly as one drawing a
    carrier nobody makes.

    A unit with a negative coefficient on an unsourceable carrier is dropped, and the rule
    repeats until nothing changes, since a dropped producer can strand its consumers.

    **A capture train is judged by its hosts, not by its draws.** Its ``emission_input`` rows
    are rates on its hosts' streams (§3.6) and are not C8 draws, so they never strand it here.
    A train is dropped instead when no host it names in ``unit_abatement_host`` is in the
    model and makes a carrier it captures, under :data:`NO_CAPTURE_HOST_LEG`; a host dropped
    in one round can strand its train in the next.

    ``incumbents`` names the units with surviving capacity, and they are never dropped. The
    site owns them and pays their fixed opex whether they run or not, so removing one would
    lower the objective by a cost that is real. An incumbent with an unsourceable input stays
    in the model, held at zero by C8, as every such unit was before this screen existed.

    The screen reads only the *sign* of each C8 coefficient, so A6 (the fuel-CO₂ derivation)
    runs here without its emission-factor and ``biogenic_fraction`` checks: a unit burning a
    fuel with no ``ef_`` series must reach this screen to be dropped by it. A unit that
    survives with such a fuel still fails loud in :func:`carb3.build.build_model`.
    """
    periods = tuple(int(year) for year in sets.periods)
    facts = carrier_facts(reference)
    # z° puts a duty unit's output in C8 wherever another unit draws it, so C8's own signs
    # say which carriers are made here; hand-built sets get their z° columns here too.
    sets = replace(sets, released=released_supply(reference, sets))

    candidates, _ = candidate_pairs(sets)
    present = {pair.unit_id for pair in candidates}
    # A unit's coefficients do not depend on which other units are present, so one build
    # serves every round: each round only reads them over the units still standing.
    # Read C8 split as the LP builds it: a primary output scales with z°, every other role
    # with total activity, so a unit's +1 output cannot net away its own draw here either.
    terms = balance_terms(
        reference, sorted(present), periods, facts, supplied(sets), screening=True
    )
    parts = balance_parts(terms, len(periods))
    # A host's flue carries its gross production (§5.3, ι^gross), not its net C8 coefficient:
    # a host that both emits and draws a carrier still has a stream to treat. The same rows
    # capture_links reads, so the screen and C14 agree on who can feed a train.
    gross_makers: dict[str, set[str]] = {
        carrier_id: {
            unit_id
            for unit_id, by_role in by_unit.items()
            if any(
                np.any(np.asarray(values) > 0.0)
                for role, values in by_role.items()
                if role in GROSS_EMISSION_ROLES
            )
        }
        for carrier_id, by_unit in terms.items()
    }
    producers: dict[str, set[str]] = {
        carrier_id: {
            unit_id
            for half in (by_activity, by_release)
            for unit_id, values in half.items()
            if np.any(values > 0.0)
        }
        for carrier_id, (by_activity, by_release) in parts.items()
    }
    # A draw is always a role scaled by total activity.
    coefficients = {carrier_id: by_activity for carrier_id, (by_activity, _) in parts.items()}
    # Only for the reason text: a unit whose primary output is the carrier it lacks.
    io = reference.unit_input_output
    self_made = {
        (str(unit_id), str(carrier_id))
        for unit_id, carrier_id, role in zip(io["unit_id"], io["carrier_id"], io["role"], strict=True)
        if str(role).strip() == PRIMARY_OUTPUT_ROLE
    }

    rates = capture_rates(reference)
    hosts_of = capture_hosts(reference)
    abatement = abatement_units(reference)

    drops: list[UnitDrop] = []
    dropped: set[str] = set()
    while True:
        hostless: dict[str, str] = {}
        for train in sorted(abatement & present - set(incumbents)):
            if not rates.get(train):
                hostless[train] = (
                    "abatement unit with no capture rate: no emission_input row, so it "
                    "captures nothing (V37, a capture rate is a fraction of its hosts' streams)"
                )
                continue
            feeding = {
                host
                for host in hosts_of.get(train, frozenset()) & present - {train}
                if any(
                    host in gross_makers.get(carrier_id, set()) for carrier_id in rates[train]
                )
            }
            if not feeding:
                named = ", ".join(sorted(hosts_of.get(train, frozenset()))) or "none"
                hostless[train] = (
                    f"capture train with no host here making a stream it captures; its hosts "
                    f"are {named} (C14, a capture train treats its hosts' flue gas)"
                )
        reasons: dict[str, list[str]] = {}
        for carrier_id, by_unit in sorted(coefficients.items()):
            if facts[carrier_id].may_import:
                continue
            makers = producers[carrier_id] & present
            for unit_id, values in sorted(by_unit.items()):
                if (
                    unit_id in present
                    and unit_id not in incumbents
                    and np.any(values < 0.0)
                    and not makers - {unit_id}
                ):
                    reasons.setdefault(unit_id, []).append(carrier_id)
        if not reasons and not hostless:
            break
        for unit_id in sorted(reasons):
            drops.append(
                UnitDrop(
                    unit_id,
                    UNREACHABLE_INPUT_LEG,
                    _unreachable_detail(
                        unit_id, reasons[unit_id], producers, dropped, self_made
                    ),
                )
            )
        for unit_id in sorted(set(hostless) - set(reasons)):
            drops.append(UnitDrop(unit_id, NO_CAPTURE_HOST_LEG, hostless[unit_id]))
        dropped |= set(reasons) | set(hostless)
        present -= set(reasons) | set(hostless)
    if dropped:
        sets = _without_units(sets, dropped)
        # A maker whose only drawer was dropped keeps no z° column.
        sets = replace(sets, released=released_supply(reference, sets))
    return sets, tuple(drops)


def _unreachable_detail(
    unit_id: str,
    carriers: list[str],
    producers: dict[str, set[str]],
    earlier: set[str],
    self_made: set[tuple[str, str]],
) -> str:
    parts: list[str] = []
    for carrier_id in carriers:
        text = f"consumes {carrier_id}, which this premise can neither import nor produce"
        # Every other maker still present would have made the carrier sourceable, so any
        # other maker that was here at all is one an earlier round dropped.
        gone = sorted(producers.get(carrier_id, set()) & earlier)
        if (unit_id, carrier_id) in self_made or unit_id in producers.get(carrier_id, set()):
            text += "; only this unit makes it, and a unit cannot feed itself"
        elif len(gone) == 1:
            text += f"; its only producer here, {gone[0]}, was dropped"
        elif gone:
            text += f"; its producers here, {', '.join(gone)}, were dropped"
        parts.append(text)
    return "; ".join(parts)


def _without_units(sets: ModelSets, drop: set[str]) -> ModelSets:
    """``sets`` with ``drop`` removed from U, every U_q, every supply set and every bound.

    ``released`` is not recomputed here; :func:`screen_premise` does it once the drops settle.
    """
    return replace(
        sets,
        units=sets.units - drop,
        eligible={key: units - drop for key, units in sets.eligible.items()},
        # An emptied U_q stays, so diagnose_unservable_duties can name the duty; an emptied
        # supply set goes, since no constraint or report needs a carrier nobody supplies.
        supply={
            carrier_id: units - drop
            for carrier_id, units in sets.supply.items()
            if units - drop
        },
        earliest_year={k: v for k, v in sets.earliest_year.items() if k[1] not in drop},
        max_share={k: v for k, v in sets.max_share.items() if k[1] not in drop},
        min_duty={k: v for k, v in sets.min_duty.items() if k[1] not in drop},
        supply_earliest_year={
            k: v for k, v in sets.supply_earliest_year.items() if k[1] not in drop
        },
    )
