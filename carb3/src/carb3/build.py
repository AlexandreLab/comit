"""The LP: variables, C1-C5, C8, C10 via eligibility, C14 and the objective.

:func:`build_model` reads as the list of what it adds. C13 (a cap is not routed through a
consumer) lives in :mod:`carb3.cap_tracing`, and the solve in :mod:`carb3.solve`.

The model is the live spec §5 with terms switched off (plan §2). Nothing is invented;
features are removed, never added.

Variables in: n_{u,t} new capacity, a_{u,t} capacity available, z_{u,q,t} activity
dispatched to duty, e_{u,t} surviving incumbent capacity, m_{c,t} / m_{c,k,t} import,
d_{c,t} **disposal** and x_{c,t} **export**. Out: h_{c->c',t} cascade (C10 is enforced by
eligibility instead), r_{u,t} early retirement, w_{k,t} reinforcement.

**x_{c,t} is back, narrowly, and without it no capture train can ever be built.**
``co2_captured`` appears exactly once in ``unit_input_output.csv``, as the capture train's
``primary_output``, and nothing consumes it. It is ``carrier_kind`` ``product``, so §5.2's
safety gate forbids disposing of it; its ``may_export`` is TRUE and the slice had dropped
the export variable, so C8 pinned the node — and every capture train — to zero however
cheap it was. The variable is declared where ``carrier.may_export`` is true, a
``premise_connection`` row carries the carrier, and a complete price series exists; C9
(infrastructure availability) bounds it to zero where §3.7 says the premise's cluster
cannot take the carrier. Exporting CO₂ is a **cost**, not a revenue: the site pays a
transport-and-storage tariff. What leaves through the pipe was not vented, so it never
reaches Z^carbon, and getting that sign wrong inverts the whole result.

**z°_{u,t} is in, but only for the D16 carriers, and note 21 §2.2 lists it as In on that
basis.** The first draft of §2.2 put it out, because "no internal ``product`` carriers in the
synthetic premises", and ``mvp-cement``'s kilns make ``clinker`` – a ``product`` with
``may_export`` false, whose premise-level duty row §3.9 therefore removes. The plan says C8
pins those kilns through the ``clinker`` balance, which is right, but a unit serving no duty
has no z_{u,q,t} to be pinned: without a variable the node has no producer, the grinder is
forced to zero and the 1.13 Mt cement duty is infeasible. :func:`carb3.sets.undutied_supply` names those units and
they take a column on the ``dispatch`` dimension that C1 does not select.

**A duty unit has a z° column too, where another model unit draws its output.**
``heat_pump_ht`` lifts 60-100 °C heat that ``heat_pump_lt_air`` and the space-heating boilers
make for their own duties; with z° limited to D16 nothing put that heat in C8 and the lift
pump was held at zero. :func:`carb3.sets.released_supply` names those makers and they take a
``supply:`` column beside their duty columns. C8 reads a primary output through that column
only, never through total activity, so the same PJ cannot both meet a duty in C1 and feed
another unit in C8 (§5.5).

**d_{c,t} is not optional** (note 21 §2.2). 62 ``reject`` rows from 62 distinct units run into
carriers that nothing need consume: 34 into ``heat_lt60``, which is grade 1, the bottom of the
cascade, and 28 into the five reject source classes of §3.4, each drawn by at most one recovery
unit and two by none (note 23). Without a disposal variable C8 forces every fuel-fired
low-temperature boiler to zero. It is gated on ``carrier_kind``, and the gate is the whole safety argument:
``intermediate`` and ``emission`` carriers may be disposed of, ``primary`` and ``product``
may not, or the model could import gas and dump it.

**Carbon is charged on venting, not on fuel.** Z^carbon reads d_{c,t} over carriers whose
``carrier.carbon_charge`` is ``charged``, less the biogenic credit, exactly as §5.4 writes it.

Constraints in: C1 (duty satisfaction), C2 (activity limited by available capacity), C3
(capacity transfer between periods), C4 (incumbent ageing, tier 1 only: a cohort stands
whole to its known end of life, see ``survival``), C5 (no building in the start year), C8
(carrier balance), C10 (the grade cascade, via eligibility), C13 (a cap is not routed through a
consumer) and C14 (a capture train treats its hosts' flue gas). Out: C6, C7, C11, C12. **C9 (infrastructure availability) is partially in**
— for the export of CO₂ only, as a bound of zero on x_{c,t} in every period the premise's
cluster cannot take it. The 63 ``co2_transport`` rows of §3.7 are real, sourced data: four
clusters turn available at 2030 and five never do.

**The problem is a pure LP and must stay one** (§2.3). No binaries: minimum viable scale is
the ``min_duty`` screen at load, never a fixed-charge binary.

**A6 (the problem builder) lives here.** §3.6's D15 rule is that process CO₂ is *declared* in
``unit_input_output`` and fuel CO₂ is *derived at build time*, because the emission factor is
a ``scenario_parameters`` series that varies by period. Without A6 the carbon term would read
an empty ``co2_fuel_fossil`` node and every fuel-fired unit would vent nothing. A6 fires on
the **carrier**, not on the role: the burnable set is the carriers a unit consumes that are
``primary`` and not ``is_indirect``, summed over every consuming role, so a second fuel
sitting in ``aux_input`` still burns carbon and ``electricity`` and ``hydrogen`` still emit
nothing on site.

**Sparsity is structural here, not a mask.** linopy #248 documents that an ineffective mask
silently builds a dense model rather than raising, and at three premises HiGHS solves either
version in under a second, so the mistake would not surface until M5. z_{u,q,t} is therefore
declared over a **flattened ``dispatch`` dimension** whose coordinates are the eligible
(unit, duty) pairs and the internal-supply columns above — no mask is involved, and a pair
that is not eligible has no coordinate to be masked out of. C1 and C2 recover the two
groupings with ``groupby`` (C1 selecting only the real duty labels), and C8 selects
only the units that carry a coefficient on the carrier. The counts are asserted in the tests
against the set sizes and printed per premise by :func:`carb3.solve.solve`.

**Two deliberate departures from §5.2, both forced by the frozen contract.** First, the
import variable is site-level ``m_{c,t}`` only: :func:`build_model` is handed ``ModelSets``
and ``ReferenceTables`` and neither carries ``premise_connection`` (§3.1.3), so which
carriers are networked is not knowable here and ``m_{c,k,t}`` cannot be declared. Note 21 §9
already records that the connection index carries no information while C11 (connection
capacity) and Z^net are out and export is site-level, and ``import_price`` has no connection
dimension, so the two forms are numerically identical in this slice – but restoring the
index needs a connections argument, not a change here. **x_{c,t} is site-level for the same reason and no
other**: §5.2 indexes every export by connection, and the index would carry no information
while C11 is out and the tariff has no connection dimension. Which carriers *have* a
connection is knowable, because :class:`~carb3.sets.ModelSets` now carries the windows
:func:`carb3.export.export_windows` derived from ``premise_connection``; only the index is
collapsed.

Second, ``z°`` is restored for the carriers that carry **no duty**, which is now two
families rather than one: the kilns making ``clinker``, an internal ``product``, and
``ccs_amine`` making ``co2_captured``, an exportable one that no premise states a
throughput of. A unit that serves no duty and supplies no such carrier still has no
activity variable at all. One consequence is that §5.4's biogenic credit, structurally
zero while no abatement unit could take a column, is now live — and
:func:`carb3.capture.biogenic_capture_links` is shared with the ledger so the cost decomposition still
sums to the reported objective.

**A capture train's ``emission_input`` rows are rates, and C14 is how they enter.** On an
``abatement`` unit the row is −ν_{u,c}, the fraction of carrier c the train captures from its
hosts (§3.6), not kt per Mt of ``co2_captured``. A variable z^host_{u,u',t} says how much of
host u''s activity the train treats; the train captures Γ_{u,c,t} = Σ_{u'} ν_{u,c} ι^gross_{u',c,t}
z^host_{u,u',t}, which enters C8 as −Γ, and its activity is 10⁻³ Σ_c Γ. The trains on one host
share its activity, so one flue is treated once. The train is never its own host, so its
reboiler's CO₂ vents. Read as a fixed blend, the rows made the scarcest stream cap the train:
at ``mvp-cement`` the biogenic one, at 0.0228 Mt/yr of a 568 kt stack (note 24).

Owed by T3, T6 and T7.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import reduce

import linopy
import numpy as np
import pandas as pd
import xarray as xr

from carb3.balance import (
    BalanceParts,
    DispatchPair,
    balance_parts,
    duty_label,
    release_coordinate,
)
from carb3.cap_tracing import add_c13
from carb3.capture import (
    CAPTURE_MASS_CONVERSION,
    CaptureLink,
    biogenic_capture_links,
)
from carb3.inputs import ModelInputs, prepare_inputs
from carb3.load import ReferenceTables
from carb3.parameters import (
    CARBON_UNIT_CONVERSION,
    DISPOSABLE_KINDS,
    CarrierFacts,
    PeriodAxis,
    UnitParameters,
    annuity_factor,
    check_axis_rate,
    export_unit_cost,
    lifetime_in_periods,
    scalar_parameter,
    scenario_series,
)
from carb3.sets import ModelSets, released_supply
from carb3.variables import (
    VAR_BUILT,
    VAR_CAPACITY,
    VAR_DISPATCH,
    VAR_DISPOSAL,
    VAR_EXPORT,
    VAR_HOST_TREATED,
    VAR_IMPORT,
    VAR_SURVIVING,
    Variables,
)


def build_model(
    sets: ModelSets,
    surviving: pd.DataFrame,
    axis: PeriodAxis,
    reference: ReferenceTables,
    tariff_override: float | None = None,
) -> linopy.Model:
    """Build the LP: the variables of note 21 §2.2, C1-C5, C8, C10 via eligibility, and the objective.

    The objective is min Z = sum_t delta_t (Z^capex + Z^opex + Z^fuel + Z^carbon), with capex
    annuitised over each unit's ``lifetime``. Z^exp is in, for the carriers the premise may
    export; Z^infra, Z^net and Z^strand are out.

    Sparsity is load-bearing: linopy #248 documents that an ineffective mask silently builds
    a dense model rather than raising, and at three premises HiGHS solves either version in
    under a second, so the mistake would not surface until M5. Variable and constraint counts
    are asserted in the tests and printed per premise.

    ``surviving`` is :func:`carb3.survival.surviving_capacity`'s long frame — ``unit_id``,
    ``period``, ``capacity`` — and a unit absent from it carries no incumbent capacity.

    ``tariff_override`` replaces the ``co2_transport_tariff`` series with one flat value in
    £/t, for the sensitivity the tariff's own provenance asks for. It is a scenario knob,
    not a data edit: nothing under the reference root is written, and the run report prints
    the override whenever it is set so no number is ever quoted without it.
    """
    periods = tuple(int(year) for year in sets.periods)
    if tuple(axis.years) != periods:
        raise ValueError(
            f"the period axis {axis.years} does not match the model sets' periods {periods}; "
            "both read the same year vector (§5.1)"
        )
    check_axis_rate(reference, axis)
    _check_released(sets, reference)

    inputs = prepare_inputs(sets, reference)
    parts = balance_parts(inputs.terms, len(periods))
    incumbent = _incumbent_capacity(surviving, inputs.model_units, periods)

    model = linopy.Model()
    variables = _add_variables(model, sets, inputs, incumbent, c8_carriers=frozenset(parts))
    demand = _add_c1(model, sets, inputs, variables)
    _add_c2(model, inputs, variables)
    built_standing = _add_c3_to_c5(model, axis, inputs, variables, incumbent)
    _add_c8(model, inputs, parts, variables)
    _add_c14(model, inputs.links, inputs.trains, variables)
    add_c13(
        model,
        sets=sets,
        reference=reference,
        parts=parts,
        pairs=inputs.pairs,
        variables=variables,
        demand=demand,
    )
    model.add_objective(
        _objective(reference, axis, inputs, variables, built_standing, tariff_override)
    )
    return model


def _add_variables(
    model: linopy.Model,
    sets: ModelSets,
    inputs: ModelInputs,
    incumbent: dict[str, dict[int, float]],
    *,
    c8_carriers: frozenset[str],
) -> Variables:
    """Declare every variable, each over the coordinates it is needed on and no others.

    Import, disposal and export exist only for carriers with a C8 (carrier balance) row.
    """
    periods = inputs.periods
    pairs = inputs.pairs
    model_units = list(inputs.model_units)
    facts = inputs.carrier_facts
    period_index = pd.Index(periods, name="period")
    dispatch_index = pd.Index([pair.coordinate for pair in pairs], name="dispatch")
    unit_index = pd.Index(model_units, name="unit")
    duty_by_key = {duty.key: duty for duty in sets.duties}

    # z_{u,q,t}, declared over the eligible pairs only, with max_share as an upper bound
    # rather than a constraint row: D_{q,t} is a parameter, so the cap is a bound on the
    # variable and costs the LP nothing.
    dispatch = model.add_variables(
        lower=0.0,
        upper=_dispatch_upper_bounds(
            sets, pairs, duty_by_key, periods, dispatch_index, period_index
        ),
        coords=[dispatch_index, period_index],
        name=VAR_DISPATCH,
    )
    # n_{u,t}, with earliest_year as an upper bound of zero before the year (§3.1).
    built = model.add_variables(
        lower=0.0,
        upper=_build_upper_bounds(sets, model_units, periods, unit_index, period_index),
        coords=[unit_index, period_index],
        name=VAR_BUILT,
    )
    capacity = model.add_variables(
        lower=0.0, coords=[unit_index, period_index], name=VAR_CAPACITY
    )

    def over_carriers(name: str, carriers: tuple[str, ...], upper=np.inf):
        """One variable per (carrier, period), or ``None`` where no carrier needs it."""
        if not carriers:
            return None
        return model.add_variables(
            lower=0.0,
            upper=upper,
            coords=[pd.Index(carriers, name="carrier"), period_index],
            name=name,
        )

    incumbent_units = sorted(incumbent)
    surviving = None
    if incumbent_units:
        surviving = model.add_variables(
            lower=0.0,
            coords=[pd.Index(incumbent_units, name="unit"), period_index],
            name=VAR_SURVIVING,
        )

    import_carriers = tuple(sorted(c for c in c8_carriers if facts[c].may_import))
    disposal_carriers = tuple(
        sorted(
            c
            for c in c8_carriers
            if facts[c].may_dispose and facts[c].kind in DISPOSABLE_KINDS
        )
    )
    # x_{c,k,t}, site-level for the same reason m is (see the module docstring): C11
    # (connection capacity) is out, so the connection index carries no information and
    # neither price series has one. C9 (infrastructure availability) arrives as an upper
    # bound of zero in every period the premise's cluster cannot take the carrier.
    export_carriers = tuple(
        sorted(
            window.carrier_id
            for window in sets.export_windows
            if window.carrier_id in c8_carriers
        )
    )
    export_bounds = (
        _export_upper_bounds(sets, export_carriers, periods, period_index)
        if export_carriers
        else np.inf
    )

    # z^host_{u,u',t}: the share of host u''s activity whose flue gas train u treats (C14).
    # One column per (train, host) that has a stream to capture; none at a premise with no
    # capture train, so the model there is exactly what it was.
    host_treated = None
    capture_coordinates = sorted({link.coordinate for link in inputs.links})
    if capture_coordinates:
        host_treated = model.add_variables(
            lower=0.0,
            coords=[pd.Index(capture_coordinates, name="capture"), period_index],
            name=VAR_HOST_TREATED,
        )

    # z° adds no column beyond the supply columns already in the dispatch index, so the
    # groupby is the whole of a unit's activity; it keeps the sum sparse, one term per
    # eligible pair, never |U| x |Q|.
    unit_of = xr.DataArray(
        [pair.unit_id for pair in pairs], coords=[dispatch_index], name="unit"
    )
    total_activity = dispatch.to_linexpr().groupby(unit_of).sum().sel(unit=model_units)

    return Variables(
        period_index=period_index,
        dispatch=dispatch,
        built=built,
        capacity=capacity,
        surviving=surviving,
        imports=over_carriers(VAR_IMPORT, import_carriers),
        import_carriers=import_carriers,
        disposal=over_carriers(VAR_DISPOSAL, disposal_carriers),
        disposal_carriers=disposal_carriers,
        exports=over_carriers(VAR_EXPORT, export_carriers, upper=export_bounds),
        export_carriers=export_carriers,
        host_treated=host_treated,
        total_activity=total_activity,
    )


def _add_c1(
    model: linopy.Model, sets: ModelSets, inputs: ModelInputs, variables: Variables
) -> xr.DataArray:
    """C1 (duty satisfaction): the dispatch to each duty equals its demand. Returns D_{q,t}."""
    periods = inputs.periods
    pairs = inputs.pairs
    period_index = variables.period_index
    z = variables.dispatch
    duty_by_key = {duty.key: duty for duty in sets.duties}
    duty_labels = [duty_label(duty.key) for duty in sets.duties]
    if len(set(duty_labels)) != len(duty_labels):
        raise ValueError("two duties share a (premise, process, carrier) key; Q must be a set")
    duty_of = xr.DataArray(
        [pair.label for pair in pairs], coords=[z.indexes["dispatch"]], name="duty"
    )
    demand = xr.DataArray(
        [
            [_duty_quantity(duty_by_key[duty.key], year) for year in periods]
            for duty in sets.duties
        ],
        coords=[pd.Index(duty_labels, name="duty"), period_index],
    )
    by_duty = z.to_linexpr().groupby(duty_of).sum().sel(duty=duty_labels)
    c1 = model.add_constraints(by_duty == demand, name="C1")
    if c1.size != len(duty_labels) * len(periods):
        raise ValueError(
            f"C1 built {c1.size} rows for {len(duty_labels)} duties over {len(periods)} "
            "periods; a duty was dropped by alignment rather than constrained"
        )

    return demand


def _add_c2(model: linopy.Model, inputs: ModelInputs, variables: Variables) -> None:
    """C2: a unit's activity is limited by its available capacity."""
    model_units = list(inputs.model_units)
    parameters = inputs.parameters
    deliverable = xr.DataArray(
        [parameters[unit_id].gamma * parameters[unit_id].alpha for unit_id in model_units],
        coords=[pd.Index(model_units, name="unit")],
    )
    model.add_constraints(
        variables.total_activity - variables.capacity * deliverable <= 0, name="C2"
    )


def _add_c3_to_c5(
    model: linopy.Model,
    axis: PeriodAxis,
    inputs: ModelInputs,
    variables: Variables,
    incumbent: dict[str, dict[int, float]],
):
    """C3 (capacity transfer), C4 (incumbent ageing) and C5 (no building in the start year).

    Returns the new capacity standing in each period, Σ over vintages of n within its
    lifetime window, which the objective charges capex on.
    """
    periods = inputs.periods
    model_units = list(inputs.model_units)
    parameters = inputs.parameters
    period_index = variables.period_index
    unit_index = pd.Index(model_units, name="unit")
    incumbent_units = sorted(incumbent)
    n, a, e = variables.built, variables.capacity, variables.surviving

    # --- C3 capacity transfer between periods --------------------------------------------
    window = _build_window(axis, periods, parameters, model_units, unit_index, period_index)
    built_standing = (n.rename({"period": "vintage"}) * window).sum("vintage")
    if e is None:
        model.add_constraints(a - built_standing == 0, name="C3")
    else:
        model.add_constraints(
            a.sel(unit=incumbent_units)
            - built_standing.sel(unit=incumbent_units)
            - e
            == 0,
            name="C3_incumbent",
        )
        greenfield = [unit_id for unit_id in model_units if unit_id not in incumbent]
        if greenfield:
            model.add_constraints(
                a.sel(unit=greenfield) - built_standing.sel(unit=greenfield) == 0,
                name="C3_new",
            )

    # --- C4 incumbent ageing ---------------------------------------------------------------
    if e is not None:
        # An equality, not a bound: early retirement (r_{u,t}) and the stranding charge are
        # out, so surviving capacity is pinned to the D11 survival parameter. Mechanism, not
        # driver (note 21 §4.3) — C2 is an inequality, so nothing compels the incumbent to run.
        surviving_da = xr.DataArray(
            [[incumbent[unit_id][year] for year in periods] for unit_id in incumbent_units],
            coords=[pd.Index(incumbent_units, name="unit"), period_index],
        )
        model.add_constraints(e == surviving_da, name="C4")

    # --- C5 no building in the start year --------------------------------------------------
    model.add_constraints(n.sel(period=periods[0]) == 0, name="C5")

    return built_standing


def _add_c8(
    model: linopy.Model,
    inputs: ModelInputs,
    parts: BalanceParts,
    variables: Variables,
) -> None:
    """C8 (carrier balance), one row per carrier and period, with import, export and disposal."""
    links = inputs.links
    period_index = variables.period_index
    z = variables.dispatch
    total_activity = variables.total_activity
    host_treated = variables.host_treated
    m_import, import_carriers = variables.imports, variables.import_carriers
    x_export, export_carriers = variables.exports, variables.export_carriers
    d_disposal, disposal_carriers = variables.disposal, variables.disposal_carriers

    for carrier_id in sorted(parts):
        by_activity, by_release = parts[carrier_id]
        terms_c8 = []
        if by_activity:
            contributors = sorted(by_activity)
            weights = xr.DataArray(
                np.array([by_activity[unit_id] for unit_id in contributors]),
                coords=[pd.Index(contributors, name="unit"), period_index],
            )
            terms_c8.append((total_activity.sel(unit=contributors) * weights).sum("unit"))
        if by_release:
            # A primary output enters through the unit's z° column alone: its duty columns
            # are already settled by C1 (§5.5).
            columns = [release_coordinate(unit_id, carrier_id) for unit_id in sorted(by_release)]
            weights = xr.DataArray(
                np.array([by_release[unit_id] for unit_id in sorted(by_release)]),
                coords=[pd.Index(columns, name="dispatch"), period_index],
            )
            terms_c8.append((z.sel(dispatch=columns) * weights).sum("dispatch"))
        balance = reduce(lambda left, right: left + right, terms_c8)
        captured_here = [link for link in links if link.carrier_id == carrier_id]
        if captured_here:
            # −Γ_{u,c,t}: what the capture trains take from this node (C14, §5.5), in place of
            # a coefficient × activity term, which a rate cannot be.
            balance = balance - _captured_expression(
                captured_here, host_treated, period_index
            ).sum("capture")
        if m_import is not None and carrier_id in import_carriers:
            balance = balance + m_import.sel(carrier=carrier_id, drop=True)
        if x_export is not None and carrier_id in export_carriers:
            # §5.5's −x term. What leaves the site is not vented, so it never reaches
            # Z^carbon; that is the whole point of the capture route and the sign that
            # inverts the result if it is got wrong.
            balance = balance - x_export.sel(carrier=carrier_id, drop=True)
        if d_disposal is not None and carrier_id in disposal_carriers:
            balance = balance - d_disposal.sel(carrier=carrier_id, drop=True)
        model.add_constraints(balance == 0, name=f"C8_{carrier_id}")



def _add_c14(
    model: linopy.Model,
    links: Sequence[CaptureLink],
    trains: Sequence[str],
    variables: Variables,
) -> None:
    """C14 (a capture train treats its hosts' flue gas), §5.5.

    Two families of rows. ``C14_capture``: a train's activity is what it captures,
    z_{u,t} = 10⁻³ Σ_c Γ_{u,c,t}, so it makes a Mt of ``co2_captured`` per 1000 kt taken. And
    ``C14_host``: the trains on one host share its activity, Σ_u z^host_{u,u',t} ≤ z_{u',t},
    so one flue is treated once (note 24, Decision 7). A train in the model with no host
    making any of its carriers is held at zero by ``C14_unhosted``: it has nothing to treat,
    and without the row it would make ``co2_captured`` from nothing.
    """
    total_activity = variables.total_activity
    host_treated = variables.host_treated
    period_index = variables.period_index
    linked = sorted({link.train for link in links})
    unhosted = [train for train in trains if train not in linked]
    if unhosted:
        model.add_constraints(total_activity.sel(unit=unhosted) == 0, name="C14_unhosted")
    if not linked:
        return
    captured = _captured_expression(links, host_treated, period_index)
    coordinates = list(captured.coords["capture"].values)
    train_of = {link.coordinate: link.train for link in links}
    host_of = {link.coordinate: link.host for link in links}
    by_train = captured.groupby(
        xr.DataArray(
            [train_of[c] for c in coordinates],
            coords=[pd.Index(coordinates, name="capture")],
            name="unit",
        )
    ).sum()
    model.add_constraints(
        total_activity.sel(unit=linked) - CAPTURE_MASS_CONVERSION * by_train.sel(unit=linked)
        == 0,
        name="C14_capture",
    )
    hosts = sorted(set(host_of.values()))
    by_host = host_treated.to_linexpr().groupby(
        xr.DataArray(
            [host_of[c] for c in host_treated.coords["capture"].values],
            coords=[host_treated.indexes["capture"]],
            name="unit",
        )
    ).sum()
    model.add_constraints(
        by_host.sel(unit=hosts) - total_activity.sel(unit=hosts) <= 0, name="C14_host"
    )


def _export_upper_bounds(
    sets: ModelSets,
    export_carriers: Sequence[str],
    periods: Sequence[int],
    period_index: pd.Index,
) -> xr.DataArray:
    """C9 (infrastructure availability) as an upper bound of zero on x_{c,t} (§5.5), and
    the connection's export capacity as an upper bound in the periods it is open.

    §3.7's rows are the sourced statement of when a network reaches a cluster, and they are
    better evidence than the ``earliest_year`` column: four clusters take CO₂ from 2030 and
    five never do. Written as a bound rather than a constraint row because the window is a
    parameter — the LP has no decision to make about whether a pipeline exists. The capacity
    (:attr:`carb3.export.ExportWindow.capacity`) keeps a z° release from exporting without
    limit; where it is ``None`` the open periods stay unbounded, as before.
    """
    windows = {window.carrier_id: window for window in sets.export_windows}
    bounds = np.full((len(export_carriers), len(periods)), np.inf)
    for row, carrier_id in enumerate(export_carriers):
        window = windows.get(carrier_id)
        open_periods = set(window.periods) if window else set()
        cap = window.capacity if window and window.capacity is not None else np.inf
        for column, year in enumerate(periods):
            bounds[row, column] = cap if year in open_periods else 0.0
    return xr.DataArray(
        bounds, coords=[pd.Index(list(export_carriers), name="carrier"), period_index]
    )


# --------------------------------------------------------------------------------------
# Internals
# --------------------------------------------------------------------------------------


def _check_released(sets: ModelSets, reference: ReferenceTables) -> None:
    """Refuse sets whose z° columns disagree with the units they hold.

    ``released`` is derived from the model units, so sets built or narrowed by hand can carry
    a stale one, and a stale one fails silently: a unit whose input comes only from another
    unit's primary output is held at zero by C8 and the solve still reports optimal. A D16
    supplier with a duty column is refused too, because C8 reads its primary output through
    z° alone and would then miss whatever its duty columns made.
    """
    expected = released_supply(reference, sets)
    if {k: frozenset(v) for k, v in sets.released.items() if v} != expected:
        raise ValueError(
            f"ModelSets.released is {dict(sets.released)} but the model units imply "
            f"{expected}; set it with carb3.sets.released_supply after narrowing the sets"
        )
    dutied = {
        unit_id for duty in sets.duties for unit_id in sets.eligible.get(duty.key, ())
    } & sets.units
    both = sorted({unit_id for units in sets.supply.values() for unit_id in units} & dutied)
    if both:
        raise ValueError(
            f"{both} supply a D16 carrier and also serve a duty; C8 reads a D16 supplier's "
            "output through z° alone, so its duty output would be lost"
        )


def _duty_quantity(duty, year: int) -> float:
    """D_{q,t}. A period the duty does not quote is an input error, not a zero demand."""
    quantity = duty.quantity
    if year in quantity:
        return float(quantity[year])
    raise ValueError(
        f"duty {duty.key} quotes no quantity for {year}; D_{{q,t}} must cover every period"
    )


def _dispatch_upper_bounds(
    sets: ModelSets,
    pairs: Sequence[DispatchPair],
    duty_by_key: dict[tuple[str, str, str], object],
    periods: Sequence[int],
    dispatch_index: pd.Index,
    period_index: pd.Index,
) -> xr.DataArray:
    """``max_share`` as an upper bound on z_{u,q,t}: the unit's share of that duty (§3.1).

    Four rows carry one, and one of them is ``boiler_lt_coal`` at ``Food Processing Centre``
    at 0.00 — a hard prohibition, which this turns into an upper bound of exactly zero. An
    internal-supply column has no duty and so no share: it is bounded by C2 and C8 alone.
    """
    bounds = np.full((len(pairs), len(periods)), np.inf)
    for row, pair in enumerate(pairs):
        if pair.duty_key is None:
            continue
        share = sets.max_share.get((pair.duty_key, pair.unit_id))
        if share is None:
            continue
        duty = duty_by_key[pair.duty_key]
        for column, year in enumerate(periods):
            bounds[row, column] = float(share) * _duty_quantity(duty, year)
    return xr.DataArray(bounds, coords=[dispatch_index, period_index])


def _build_upper_bounds(
    sets: ModelSets,
    model_units: Sequence[str],
    periods: Sequence[int],
    unit_index: pd.Index,
    period_index: pd.Index,
) -> xr.DataArray:
    """``earliest_year`` as an upper bound of zero on n_{u,t} before the year (§3.1).

    The column is keyed by duty and n_{u,t} is not, so a unit eligible for two duties with
    different ``earliest_year`` values takes the **earliest** of them: the column gates when
    the technology may be built at all, and the nine rows carrying one are a hydrogen boiler,
    a high-temperature heat pump and the capture trains, none of which is eligible on two
    duties at two different years today.

    **Supply units carry a gate too, and reading only the duty-keyed map missed it.** A
    unit D16 leaves with no duty sits in no U_q, so ``ccs_amine``'s ``earliest_year`` 2035 —
    the only row in the table that gates a capture train at a premise that can host one —
    arrives through :attr:`~carb3.sets.ModelSets.supply_earliest_year` instead. Both
    sources are merged and the earliest wins.
    """
    wanted = set(model_units)
    earliest: dict[str, int] = {}
    gates = [
        (unit_id, year) for (_duty_key, unit_id), year in sets.earliest_year.items()
    ] + [
        (unit_id, year)
        for (_carrier_id, unit_id), year in sets.supply_earliest_year.items()
    ]
    for unit_id, year in gates:
        if unit_id in wanted:
            earliest[unit_id] = min(earliest.get(unit_id, int(year)), int(year))
    bounds = np.full((len(model_units), len(periods)), np.inf)
    for row, unit_id in enumerate(model_units):
        gate = earliest.get(unit_id)
        if gate is None:
            continue
        for column, year in enumerate(periods):
            if year < gate:
                bounds[row, column] = 0.0
    return xr.DataArray(bounds, coords=[unit_index, period_index])


def _build_window(
    axis: PeriodAxis,
    periods: Sequence[int],
    parameters: dict[str, UnitParameters],
    model_units: Sequence[str],
    unit_index: pd.Index,
    period_index: pd.Index,
) -> xr.DataArray:
    """C3's indicator 1[s ≤ t ≤ s + ℓ_{u,s} − 1], over (unit, build period, period).

    The window is keyed on the **build** period, not on the unit alone (§5.1): on the
    reference vector a 25-year life built in 2021 covers six periods and the same life built
    in 2025 covers five, and dividing by a nominal step gets both wrong.
    """
    index_of = {year: position for position, year in enumerate(axis.years)}
    values = np.zeros((len(model_units), len(periods), len(periods)))
    for row, unit_id in enumerate(model_units):
        lifetime = parameters[unit_id].lifetime
        for built_at, built in enumerate(periods):
            last = index_of[built] + lifetime_in_periods(axis, lifetime, built)
            for standing_at, standing in enumerate(periods):
                if built <= standing and index_of[standing] < last:
                    values[row, built_at, standing_at] = 1.0
    return xr.DataArray(
        values, coords=[unit_index, pd.Index(list(periods), name="vintage"), period_index]
    )


def _incumbent_capacity(
    surviving: pd.DataFrame, model_units: Sequence[str], periods: Sequence[int]
) -> dict[str, dict[int, float]]:
    """e_{u,t}'s right-hand side, read from :func:`carb3.survival.surviving_capacity`.

    A unit absent from the frame carries no incumbent capacity (§survival). A unit present in
    it but eligible for no duty is skipped: unless it is a supply unit (z°) it has no activity variable, so
    standing capacity for it would only carry fixed opex for a unit that cannot run.
    """
    if surviving is None or len(surviving) == 0:
        return {}
    required = {"unit_id", "period", "capacity"}
    missing = required - set(surviving.columns)
    if missing:
        raise ValueError(
            f"the surviving-capacity frame is missing {sorted(missing)}; "
            "carb3.survival.surviving_capacity returns unit_id, period and capacity"
        )
    wanted = set(model_units)
    standing: dict[str, dict[int, float]] = {}
    for row in surviving.itertuples(index=False):
        unit_id = str(row.unit_id)
        if unit_id not in wanted:
            continue
        standing.setdefault(unit_id, {})[int(row.period)] = float(row.capacity)
    for unit_id, by_period in standing.items():
        absent = [year for year in periods if year not in by_period]
        if absent:
            raise ValueError(
                f"surviving capacity for {unit_id!r} is missing periods {absent}; "
                "e_{u,t} is declared over every period"
            )
    return standing


def _objective(
    reference: ReferenceTables,
    axis: PeriodAxis,
    inputs: ModelInputs,
    variables: Variables,
    built_standing,
    tariff_override: float | None = None,
):
    """min Z = Σ_t δ_t (Z^capex + Z^opex + Z^fuel + Z^carbon + Z^exp).

    Z^infra, Z^net and Z^strand are out.

    Capex is annuitised over each unit's lifetime and charged on the **new** capacity standing
    in the period, which is exactly C3's build convolution: an incumbent's capex is sunk and
    must not reappear (note 21 §4.2). ``scenario_parameters.csv`` carries no ``interest_rate`` row, so
    §5.4's annuity rate *i* is taken as the ``discount_rate``, which is what note 21 §4.2's own
    arithmetic does at 3.5%.
    """
    periods = inputs.periods
    model_units = list(inputs.model_units)
    parameters = inputs.parameters
    facts = inputs.carrier_facts
    period_index = variables.period_index
    unit_index = pd.Index(model_units, name="unit")
    imports, import_carriers = variables.imports, variables.import_carriers
    disposal, disposal_carriers = variables.disposal, variables.disposal_carriers
    exports, export_carriers = variables.exports, variables.export_carriers

    rate = scalar_parameter(reference, "discount_rate")
    delta = xr.DataArray(list(axis.discount_factors), coords=[period_index])

    annuitised = xr.DataArray(
        [
            parameters[unit_id].kappa * annuity_factor(rate, parameters[unit_id].lifetime)
            for unit_id in model_units
        ],
        coords=[unit_index],
    )
    fixed_opex = xr.DataArray(
        [parameters[unit_id].phi for unit_id in model_units], coords=[unit_index]
    )
    terms = [
        (built_standing * annuitised).sum("unit"),
        (variables.capacity * fixed_opex).sum("unit"),
    ]

    if imports is not None and import_carriers:
        prices = xr.DataArray(
            np.array(
                [
                    scenario_series(reference, "import_price", carrier_id, periods)
                    for carrier_id in import_carriers
                ]
            ),
            coords=[pd.Index(list(import_carriers), name="carrier"), period_index],
        )
        terms.append((imports * prices).sum("carrier"))

    carbon_price = xr.DataArray(
        scenario_series(reference, "carbon_price", None, periods), coords=[period_index]
    )
    charged = [
        carrier_id
        for carrier_id in disposal_carriers
        if facts[carrier_id].carbon_charge == "charged"
    ]
    if disposal is not None and charged:
        vented = disposal.sel(carrier=charged).sum("carrier")
        terms.append(vented * (CARBON_UNIT_CONVERSION * carbon_price))

    credit = _biogenic_credit(
        links=inputs.links,
        carrier_facts=facts,
        period_index=period_index,
        host_treated=variables.host_treated,
    )
    if credit is not None:
        terms.append(credit * (-CARBON_UNIT_CONVERSION * carbon_price))

    if exports is not None and export_carriers:
        prices = xr.DataArray(
            np.array(
                [
                    export_unit_cost(reference, carrier_id, periods, tariff_override)
                    for carrier_id in export_carriers
                ]
            ),
            coords=[pd.Index(list(export_carriers), name="carrier"), period_index],
        )
        terms.append((exports * prices).sum("carrier"))

    annual = reduce(lambda left, right: left + right, terms)
    return (annual * delta).sum()


def _biogenic_credit(
    *,
    links: Sequence[CaptureLink],
    carrier_facts: dict[str, CarrierFacts],
    period_index: pd.Index,
    host_treated,
):
    """§5.4's subtrahend: Σ_{c zero_rated} Σ_{u ∈ U^abate} Γ_{u,c,t}, kt/yr.

    The only negative emission the model can produce. Γ is the capture C14 (a capture train
    treats its hosts' flue gas) builds, ν_{u,c} ι^gross_{u',c,t} z^host_{u,u',t} summed over the
    hosts, so the credit is the rate times the biogenic CO₂ the treated share of each host
    makes. ``None`` rather than a zero term keeps the objective free of a row that carries
    nothing, which is the answer at a premise with no capture train.

    The links are shared with :func:`carb3.ledger._cost_table` through
    :func:`carb3.capture.biogenic_capture_links`, because a ledger that computed the credit separately, or
    not at all, stops summing to the reported objective.
    """
    credited = biogenic_capture_links(links, carrier_facts)
    if not credited or host_treated is None:
        return None
    return _captured_expression(credited, host_treated, period_index).sum("capture")


def _captured_expression(links: Sequence[CaptureLink], host_treated, period_index: pd.Index):
    """Σ over ``links`` of ν ι^gross z^host, as a linopy expression on (capture, period).

    Links sharing a z^host column (one train and host, several carriers) are summed into one
    weight first, so the ``capture`` coordinate stays unique.
    """
    summed: dict[str, np.ndarray] = {}
    for link in links:
        summed[link.coordinate] = summed.get(link.coordinate, 0.0) + link.weight
    coordinates = sorted(summed)
    weights = xr.DataArray(
        np.array([summed[coordinate] for coordinate in coordinates]),
        coords=[pd.Index(coordinates, name="capture"), period_index],
    )
    return host_treated.sel(capture=coordinates) * weights
