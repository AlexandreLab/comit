"""C13 (a cap is not routed through a consumer): tracing a capped unit's energy.

``max_share`` caps a unit's own dispatch to a duty. Once units feed each other through C8
(carrier balance), a consumer could lift a capped unit's output into the very duty it is
capped on. :func:`c13_tracking` works out which capped units need a tracer and through which
carriers; :func:`add_c13` adds the tracer variables and rows to the model.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce

import linopy
import numpy as np
import pandas as pd
import xarray as xr

from carb3.balance import (
    BalanceParts,
    DispatchPair,
    candidate_pairs,
    duty_label,
    release_coordinate,
    z_release_columns,
)
from carb3.cells import as_text
from carb3.load import ReferenceTables
from carb3.schema import PRIMARY_OUTPUT_ROLE
from carb3.sets import ModelSets
from carb3.variables import Variables


@dataclass(frozen=True)
class C13Tracking:
    """What C13 (a cap is not routed through a consumer) traces at a premise.

    ``capped`` holds each (unit, duty) under a ``max_share`` cap s. ``unit_eligibility``
    states a cap per process, so it covers the process's duties in the same carrier family
    as the unit's own output (a heat boiler's cap reaches the process's heat duties, not its
    motive power), and a 0.00 prohibition, which removes the unit from U_q, is a cap of 0.
    ``traced`` holds the capped units whose energy reaches C8 (carrier balance) and is drawn
    by another model unit: those get a tracer.
    """

    capped: dict[tuple[str, tuple[str, str, str]], float]
    traced: tuple[str, ...]


def c13_tracking(
    sets: ModelSets,
    reference: ReferenceTables,
    parts: BalanceParts,
    pairs: tuple[DispatchPair, ...] | None = None,
) -> C13Tracking:
    """The capped (unit, duty) pairs and the units C13 traces; empty where nothing is capped
    or no capped unit's energy is drawn, and then C13 builds nothing."""
    if pairs is None:
        pairs, _ = candidate_pairs(sets)
    held = {pair.unit_id for pair in pairs}
    family = _carrier_family(reference)
    primary = _primary_carrier(reference)
    by_process: dict[tuple[str, str, str], float] = {}
    for (duty_key, unit_id), share in sets.max_share.items():
        if unit_id in held:
            key = (unit_id, duty_key[0], duty_key[1])
            by_process[key] = min(float(share), by_process.get(key, float(share)))
    for drop in sets.eligibility_dropped:
        if drop.reason == "max_share" and drop.unit_id in held:
            by_process[(drop.unit_id, drop.premise_id, drop.process_id)] = 0.0
    capped: dict[tuple[str, tuple[str, str, str]], float] = {}
    for (unit_id, premise_id, process_id), share in sorted(by_process.items()):
        own = family.get(primary.get(unit_id, ""), primary.get(unit_id, ""))
        for duty in sets.duties:
            if (duty.premise_id, duty.process_id) != (premise_id, process_id):
                continue
            if family.get(duty.carrier_id, duty.carrier_id) == own:
                capped[(unit_id, duty.key)] = share

    energy = _energy_carriers(reference)
    drawn = {
        carrier_id
        for carrier_id, (by_activity, _) in parts.items()
        if carrier_id in energy and any(np.any(w < 0.0) for w in by_activity.values())
    }
    traced = tuple(
        sorted(
            unit_id
            for unit_id in {u for u, _ in capped}
            if any(
                carrier_id in drawn and _drawers_other_than(parts[carrier_id][0], unit_id)
                for carrier_id in _energy_outputs(parts, unit_id, energy)
            )
        )
    )
    return C13Tracking(capped=capped, traced=traced)


def _carrier_family(reference: ReferenceTables) -> dict[str, str]:
    """carrier → its grade family, or itself where it has none."""
    table = reference.carrier
    out: dict[str, str] = {}
    for carrier_id, grade_family in zip(
        table["carrier_id"],
        table["grade_family"] if "grade_family" in table.columns else [None] * len(table),
        strict=True,
    ):
        text = as_text(grade_family)
        out[str(carrier_id)] = text or str(carrier_id)
    return out


def _energy_carriers(reference: ReferenceTables) -> frozenset[str]:
    table = reference.carrier
    if "denominator_kind" not in table.columns:
        return frozenset(str(c) for c in table["carrier_id"])
    return frozenset(
        str(c)
        for c, kind in zip(table["carrier_id"], table["denominator_kind"], strict=True)
        if as_text(kind) in ("", "energy")
    )


def _primary_carrier(reference: ReferenceTables) -> dict[str, str]:
    io = reference.unit_input_output
    rows = io[io["role"].astype(str).str.strip() == PRIMARY_OUTPUT_ROLE]
    return {str(u): str(c) for u, c in zip(rows["unit_id"], rows["carrier_id"], strict=True)}


def _energy_outputs(parts, unit_id: str, energy: frozenset[str]) -> list[str]:
    """Energy carriers a unit puts on C8, net: a by-product, or a z° release."""
    out = []
    for carrier_id, (by_activity, by_release) in parts.items():
        if carrier_id not in energy:
            continue
        weight = by_activity.get(unit_id)
        if (weight is not None and np.any(weight > 0.0)) or unit_id in by_release:
            out.append(carrier_id)
    return out


def _drawers_other_than(by_activity: dict[str, np.ndarray], unit_id: str) -> bool:
    return any(u != unit_id and np.any(w < 0.0) for u, w in by_activity.items())


def _sum(terms: list):
    return reduce(lambda left, right: left + right, terms)


def add_c13(
    model: linopy.Model,
    *,
    sets: ModelSets,
    reference: ReferenceTables,
    parts: BalanceParts,
    pairs: tuple[DispatchPair, ...],
    variables: Variables,
    demand: xr.DataArray,
) -> None:
    """C13 (a cap is not routed through a consumer), by tracing each capped unit's energy.

    ``max_share`` caps a unit's own dispatch to a duty. Once units feed each other through C8
    (carrier balance), a consumer can lift a capped unit's output – z° release, reject heat,
    a co-product – into the very duty the unit is capped on, directly or several units on.
    So each capped unit k gets a **tracer**: its energy, followed through every unit and
    energy carrier on the premise (implementation spec §5.5). Per k and period:

    * pool, per energy carrier c: what k's energy enters c = what leaves it, into a drawer
      (``tr_in``) or off site (``tr_leave``, within d_c + x_c). k itself puts all of its net
      output on c; another unit w puts the share its inputs carried.
    * through a unit w: k's energy out = η_w · k's energy in, η_w = min(1, O_w / I_w) with
      I_w and O_w its energy drawn and made per unit of activity. A unit never creates k's
      energy, and a heat pump's ambient gain is not credited to k. It leaves on w's outputs
      in the fixed proportions w makes them, so a by-product carries its share: the turbine
      fed by a capped boiler sends that boiler's energy into its reject heat as well.
    * w's primary output share is split between its duty columns (``tr_duty``) and its z°
      release (``tr_rel``), each within the column it rides on.
    * C13: z_kq + Σ_w tr_duty_kwq ≤ s·D_q for every capped (k, q).

    Across tracers, k's share of a draw, a duty column, a release or what leaves the site
    never exceeds the thing itself. The LP still chooses which drawer of a pooled carrier,
    and which of a unit's duty columns, carries k's energy: pooled heat carries no source, so
    the cap holds when some attribution respects it. It never leaks, and an export or an
    uncapped duty absorbs a capped unit's energy rather than barring it. Nothing is built
    where nothing is traced.
    """
    tracking = c13_tracking(sets, reference, parts, pairs)
    if not tracking.traced:
        return
    z = variables.dispatch
    total_activity = variables.total_activity
    period_index = variables.period_index
    disposal, disposal_carriers = variables.disposal, variables.disposal_carriers
    exports, export_carriers = variables.exports, variables.export_carriers
    energy = _energy_carriers(reference)
    primary = _primary_carrier(reference)
    released = z_release_columns(sets)
    duties_of: dict[str, list[tuple[str, str, str]]] = {}
    for pair in pairs:
        if pair.duty_key is not None:
            duties_of.setdefault(pair.unit_id, []).append(pair.duty_key)
    n_periods = len(period_index)
    zeros = np.zeros(n_periods)

    # Per unit: energy drawn per carrier, by-products made per carrier, primary energy.
    draws: dict[str, dict[str, np.ndarray]] = {}
    makes: dict[str, dict[str, np.ndarray]] = {}
    for carrier_id, (by_activity, _by_release) in parts.items():
        if carrier_id not in energy:
            continue
        for unit_id, weight in by_activity.items():
            if np.any(weight < 0.0):
                draws.setdefault(unit_id, {})[carrier_id] = np.clip(-weight, 0.0, None)
            if np.any(weight > 0.0):
                makes.setdefault(unit_id, {})[carrier_id] = np.clip(weight, 0.0, None)

    def primary_energy(unit_id: str) -> bool:
        return primary.get(unit_id, "") in energy

    def throughput(unit_id: str) -> tuple[np.ndarray, np.ndarray]:
        """(I_w, O_w) per period, per unit of activity."""
        made = sum(makes.get(unit_id, {}).values(), zeros.copy())
        if primary_energy(unit_id):
            made = made + 1.0
        return sum(draws.get(unit_id, {}).values(), zeros.copy()), made

    def series(values) -> xr.DataArray:
        return xr.DataArray(np.asarray(values, dtype=float), coords=[period_index])

    def column(unit_id: str, duty_key) -> str:
        return DispatchPair(duty_key=duty_key, label=duty_label(duty_key), unit_id=unit_id).coordinate

    def name(*parts_: object) -> str:
        return "|".join(duty_label(p) if isinstance(p, tuple) else str(p) for p in parts_)

    # The units and carriers each tracer can reach, from its source outward.
    drawers_of: dict[str, set[str]] = {}
    for unit_id, by_carrier in draws.items():
        for carrier_id in by_carrier:
            drawers_of.setdefault(carrier_id, set()).add(unit_id)

    def outputs_of(unit_id: str) -> set[str]:
        out = set(makes.get(unit_id, {}))
        carrier_id = primary.get(unit_id, "")
        if carrier_id in energy and unit_id in released.get(carrier_id, frozenset()):
            out.add(carrier_id)
        return out

    reach: dict[str, tuple[set[str], set[str]]] = {}
    for source in tracking.traced:
        carriers = set(outputs_of(source))
        units: set[str] = set()
        frontier = set(carriers)
        while frontier:
            carrier_id = frontier.pop()
            for unit_id in drawers_of.get(carrier_id, set()):
                if unit_id in units:
                    continue
                units.add(unit_id)
                if unit_id == source:
                    continue  # k's own output is all k's already
                for onward in outputs_of(unit_id) - carriers:
                    carriers.add(onward)
                    frontier.add(onward)
        reach[source] = (carriers, units)

    in_keys = [
        (k, w, c)
        for k in tracking.traced
        for w in sorted(reach[k][1])
        for c in sorted(set(draws.get(w, {})) & reach[k][0])
    ]
    rel_keys = [
        (k, w)
        for k in tracking.traced
        for w in sorted(reach[k][1] - {k})
        if primary_energy(w) and w in released.get(primary[w], frozenset())
    ]
    duty_keys = [
        (k, w, q)
        for k in tracking.traced
        for w in sorted(reach[k][1] - {k})
        if primary_energy(w)
        for q in duties_of.get(w, [])
    ]
    leave_keys = [
        (k, c)
        for k in tracking.traced
        for c in sorted(reach[k][0])
        if c in disposal_carriers or c in export_carriers
    ]

    def declare(keys: list[tuple], var: str):
        if not keys:
            return None
        return model.add_variables(
            lower=0.0,
            coords=[pd.Index([name(*key) for key in keys], name=f"{var}_key"), period_index],
            name=var,
        )

    tr_in = declare(in_keys, "tr_in")
    tr_rel = declare(rel_keys, "tr_rel")
    tr_duty = declare(duty_keys, "tr_duty")
    tr_leave = declare(leave_keys, "tr_leave")

    def get(var, var_name: str, key: tuple):
        return var.sel({f"{var_name}_key": name(*key)})

    in_by_unit: dict[tuple[str, str], list[tuple]] = {}
    in_by_pool: dict[tuple[str, str], list[tuple]] = {}
    for key in in_keys:
        in_by_unit.setdefault((key[0], key[1]), []).append(key)
        in_by_pool.setdefault((key[0], key[2]), []).append(key)

    def energy_in(k: str, w: str):
        return _sum([get(tr_in, "tr_in", key) for key in in_by_unit[(k, w)]])

    for k in tracking.traced:
        carriers, units = reach[k]
        # Through each unit w != k: η_w · in, on w's outputs in fixed proportion.
        carried: dict[str, list] = {}
        for w in sorted(units - {k}):
            if (k, w) not in in_by_unit:
                continue
            drawn, made = throughput(w)
            if not np.any(made > 0.0):
                continue
            scale = np.divide(
                np.minimum(1.0, np.divide(made, drawn, out=np.ones(n_periods), where=drawn > 0)),
                made,
                out=zeros.copy(),
                where=made > 0,
            )  # η_w / O_w: k's energy per unit of w's output energy, per unit k-energy in
            for c, per_unit in makes.get(w, {}).items():
                carried.setdefault(c, []).append(energy_in(k, w) * series(scale * per_unit))
            if primary_energy(w):
                share = energy_in(k, w) * series(scale)
                split = [get(tr_duty, "tr_duty", (k, w, q)) for q in duties_of.get(w, [])]
                if (k, w) in rel_keys:
                    rel = get(tr_rel, "tr_rel", (k, w))
                    split.append(rel)
                    carried.setdefault(primary[w], []).append(1.0 * rel)
                if split:
                    model.add_constraints(
                        _sum(split) - share == 0, name=f"C13_primary|{name(k, w)}"
                    )
                else:
                    model.add_constraints(share == 0, name=f"C13_primary|{name(k, w)}")
        # The pools: what k's energy brings to c leaves it into drawers or off site.
        for c in sorted(carriers):
            sources = list(carried.get(c, []))
            by_activity, by_release = parts.get(c, ({}, {}))
            own = by_activity.get(k)
            if own is not None and np.any(own > 0.0):
                sources.append(total_activity.sel(unit=k) * series(np.clip(own, 0.0, None)))
            if k in by_release:
                sources.append(
                    z.sel(dispatch=release_coordinate(k, c)) * series(by_release[k])
                )
            sinks = [get(tr_in, "tr_in", key) for key in in_by_pool.get((k, c), [])]
            if (k, c) in leave_keys:
                sinks.append(1.0 * get(tr_leave, "tr_leave", (k, c)))
            if not sources and not sinks:
                continue
            if not sources:
                lhs = _sum(sinks)  # nothing of k's reaches c, so nothing of k's leaves it
            else:
                lhs = _sum(sources) - _sum(sinks) if sinks else _sum(sources)
            model.add_constraints(lhs == 0, name=f"C13_pool|{name(k, c)}")

    # Across tracers: a share never exceeds the thing it rides on.
    for w, c in sorted({(key[1], key[2]) for key in in_keys}):
        shared = _sum([get(tr_in, "tr_in", key) for key in in_keys if key[1:] == (w, c)])
        model.add_constraints(
            shared - total_activity.sel(unit=w) * series(draws[w][c]) <= 0,
            name=f"C13_draw|{name(w, c)}",
        )
    for (w, q) in sorted({(key[1], key[2]) for key in duty_keys}, key=lambda i: name(*i)):
        shared = _sum([get(tr_duty, "tr_duty", key) for key in duty_keys if key[1:] == (w, q)])
        model.add_constraints(shared - z.sel(dispatch=column(w, q)) <= 0, name=f"C13_duty|{name(w, q)}")
    for w in sorted({key[1] for key in rel_keys}):
        shared = _sum([get(tr_rel, "tr_rel", key) for key in rel_keys if key[1] == w])
        rel = z.sel(dispatch=release_coordinate(w, primary[w]))
        model.add_constraints(shared - rel <= 0, name=f"C13_rel|{w}")
    for c in sorted({key[1] for key in leave_keys}):
        shared = _sum([get(tr_leave, "tr_leave", key) for key in leave_keys if key[1] == c])
        node = []
        if disposal is not None and c in disposal_carriers:
            node.append(disposal.sel(carrier=c, drop=True))
        if exports is not None and c in export_carriers:
            node.append(exports.sel(carrier=c, drop=True))
        model.add_constraints(shared - _sum(node) <= 0, name=f"C13_leave|{c}")

    # C13 itself.
    for (k, q), share in sorted(tracking.capped.items(), key=lambda i: name(*i[0])):
        if k not in reach:
            continue
        routed = [get(tr_duty, "tr_duty", key) for key in duty_keys if key[0] == k and key[2] == q]
        if not routed:
            continue  # the max_share bound on z already says it
        lhs = list(routed)
        if q in duties_of.get(k, []):
            lhs.append(1.0 * z.sel(dispatch=column(k, q)))
        cap = share * demand.sel(duty=duty_label(q), drop=True)
        model.add_constraints(_sum(lhs) - cap <= 0, name=f"C13|{name(k, q)}")
