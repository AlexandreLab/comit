"""Variables, C1-C5, C8, C10, C13, C14, objective, solve.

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
against the set sizes and printed per premise by :func:`solve`.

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
:func:`carb3.sets.export_windows` derived from ``premise_connection``; only the index is
collapsed.

Second, ``z°`` is restored for the carriers that carry **no duty**, which is now two
families rather than one: the kilns making ``clinker``, an internal ``product``, and
``ccs_amine`` making ``co2_captured``, an exportable one that no premise states a
throughput of. A unit that serves no duty and supplies no such carrier still has no
activity variable at all. One consequence is that §5.4's biogenic credit, structurally
zero while no abatement unit could take a column, is now live — and
:func:`biogenic_capture_links` is shared with the ledger so the cost decomposition still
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

import math
import time
import warnings
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import reduce

import linopy
import numpy as np
import pandas as pd
import xarray as xr

from carb3.load import ReferenceTables, UnitDrop
from carb3.sets import ModelSets, released_supply

#: §3.6's three consuming roles. A6 sums over these, never over ``fuel_input`` alone: 84 rows
#: draw a ``primary`` carrier as ``aux_input`` and a secondary fuel is still a fuel.
CONSUMING_ROLES: frozenset[str] = frozenset({"fuel_input", "aux_input", "emission_input"})

#: The one role C8 reads through z° rather than through z (§5.5). A unit's primary output is
#: settled by C1 where it is dispatched to a duty, so these rows enter the balance only for a
#: unit with a z° column on the carrier – a D16 supplier, or a duty unit whose output another
#: unit draws – and then they multiply that column alone. See ``supplied`` in
#: :func:`_balance_terms` and :func:`_balance_parts`.
PRIMARY_OUTPUT_ROLE: str = "primary_output"

#: The disposal gate of §5.2. ``intermediate`` and ``emission`` carriers may be disposed of;
#: ``primary`` and ``product`` may not, or the model could import gas and dump it.
DISPOSABLE_KINDS: frozenset[str] = frozenset({"intermediate", "emission"})

#: The role A6 files its derived fuel-CO₂ rows under. ``unit_input_output`` never uses it,
#: so a derived row cannot be confused with a declared ``emission`` row.
A6_ROLE: str = "emission_derived"

#: The two carriers A6 derives (D15). Process CO₂ is declared in ``unit_input_output``.
FOSSIL_FUEL_CO2: str = "co2_fuel_fossil"
BIOGENIC_FUEL_CO2: str = "co2_fuel_biogenic"

#: §5.4's unit conversion: emission factors are kt/PJ and the carbon price is £/t, and the
#: objective is £m.
CARBON_UNIT_CONVERSION: float = 1e-3

#: §3.6's role for an emission carrier a unit consumes. On an ``abatement`` unit the row is a
#: **capture rate**, −ν_{u,c}, a fraction of its hosts' stream (§3.6, V37); on any other unit
#: it stays kt per unit of the unit's output and enters C8 like any other draw.
EMISSION_INPUT_ROLE: str = "emission_input"

#: The ``unit_class`` whose ``emission_input`` rows are rates and whose capture C14 (a capture
#: train treats its hosts' flue gas) builds.
ABATEMENT_CLASS: str = "abatement"

#: The roles that make up a host's **gross** production of an emission carrier, ι^gross (§5.3):
#: the declared ``emission`` row and A6's derived one, never net of the host's own
#: ``emission_input``. Netting would give ``tgr_blast_furnace_coke`` a negative production.
GROSS_EMISSION_ROLES: frozenset[str] = frozenset({"emission", A6_ROLE})

#: A train's captured kt become Mt of ``co2_captured``, the unit its activity is in (C14).
CAPTURE_MASS_CONVERSION: float = 1e-3

#: Marks an internal-supply column on the ``dispatch`` dimension — a unit whose output D16
#: left with no duty row. A duty label is three ``|``-joined parts, so this cannot collide.
SUPPLY_PREFIX: str = "supply:"


@dataclass(frozen=True)
class SolverSettings:
    """The pinned HiGHS settings from ``[tool.carb3]``.

    Cement worked example §12: HiGHS, version pinned in ``pyproject.toml``, presolve on,
    single-threaded, so V10 (determinism) can hold across machines. That example's §12 lexicographic
    tie-break over ``(unit_id, carrier_id, role)`` is deliberately out — note 21 §6.2 defers
    ``MF-45`` and ``MF-74`` to M2 and leaves degenerate optima visible.
    """

    solver: str = "highs"
    presolve: str = "on"
    threads: int = 1


@dataclass(frozen=True)
class PeriodAxis:
    """The explicit period year vector and what is derived from it (note 21 §6.4).

    The real periods are 2021, 2025, 2030, 2035, 2040, 2045, 2050 – a 4-year first gap and
    5-year gaps thereafter. Spec §5.1 reads them from a year vector rather than assuming a
    uniform timestep, so the axis is exactly what §5.1 defines; a uniform Δ is the special
    case, not the definition.
    """

    years: tuple[int, ...]
    #: Years each period stands for; ``spans[i]`` is the gap that period covers.
    spans: tuple[int, ...]
    #: delta_t, aggregated over each period's own span at the ``discount_rate``.
    discount_factors: tuple[float, ...]


@dataclass(frozen=True)
class SolveResult:
    """What the solve returned, including a non-optimal status (§5.2).

    A non-optimal status is reported and printed, never raised.
    """

    status: str
    termination_condition: str
    objective: float | None
    solution: xr.Dataset | None
    n_variables: int
    n_constraints: int
    wall_clock_seconds: float


@dataclass(frozen=True)
class RowViolation:
    """One constraint row that the returned solution does not satisfy."""

    constraint: str
    #: The row's coordinates, e.g. carrier and period for a C8 node.
    coords: tuple[object, ...]
    residual: float


def period_axis(years: Sequence[int], discount_rate: float) -> PeriodAxis:
    """Derive spans and delta_t from the explicit year vector, not from a uniform Δ (note 21 §6.4).

    Per §5.1: Δ_t = y_{t+1} − y_t for t < N, and Δ_N = Δ_{N−1}, the terminal period carrying
    the last observed gap forward as a stated convention. Every cost term in §5.4 is an
    annual **rate**, so δ_t sums the single-year factor over each of the years its period
    stands for::

        δ_t = Σ_{j=0}^{Δ_t − 1} (1 + r)^{−(y_t + j − y_{t_0})}

    Giving the start period five years instead of the four it spans overstates its whole cost
    by a quarter.
    """
    ordered = tuple(int(year) for year in years)
    if not ordered:
        raise ValueError("the period year vector is empty; §5.1 makes the years an input")
    if any(later <= earlier for earlier, later in zip(ordered, ordered[1:], strict=False)):
        raise ValueError(f"the period year vector must be strictly increasing, got {ordered}")
    if discount_rate <= -1:
        raise ValueError(f"discount_rate must exceed -1, got {discount_rate!r}")

    gaps = [later - earlier for earlier, later in zip(ordered, ordered[1:], strict=False)]
    # Δ_N = Δ_{N-1}; a single-period axis has no observed gap and stands for one year.
    spans = tuple(gaps + [gaps[-1] if gaps else 1])

    base = ordered[0]
    factors = tuple(
        sum(
            (1.0 + discount_rate) ** -(year + offset - base)
            for offset in range(span)
        )
        for year, span in zip(ordered, spans, strict=True)
    )
    return PeriodAxis(years=ordered, spans=spans, discount_factors=factors)


def lifetime_in_periods(axis: PeriodAxis, lifetime_years: int, built_at: int) -> int:
    """Convert a unit's ``lifetime`` in years to periods against the actual years remaining.

    The failure this exists to prevent is a 25-year life read as 25 periods (§10).

    §5.1's ℓ_{u,s} = |{t ∈ T : y_s ≤ y_t < y_s + L_u}|, which is why C3 (capacity transfer)
    keys its window on the build period and not on the unit alone: on the reference vector a
    25-year life built in 2021 covers six periods and the same life built in 2025 covers five.
    """
    if lifetime_years <= 0:
        raise ValueError(f"lifetime_years must be positive, got {lifetime_years!r}")
    start = int(built_at)
    end = start + int(lifetime_years)
    return sum(1 for year in axis.years if start <= year < end)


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

    _check_axis_rate(reference, axis)
    _check_released(sets, reference)

    pairs = _dispatch_pairs(sets)
    model_units = sorted({pair.unit_id for pair in pairs})
    parameters = _unit_parameters(reference, model_units)
    carrier_facts = _carrier_facts(reference)
    supplied = _supplied(sets)
    terms = _balance_terms(reference, model_units, periods, carrier_facts, supplied)
    parts = _balance_parts(terms, len(periods))
    # C14 (a capture train treats its hosts' flue gas): one link per (train, host, carrier).
    links = capture_links(reference, model_units, terms)
    trains = capture_trains(reference, model_units)
    # Import, disposal and export read only which carriers have a C8 row.
    c8_carriers = frozenset(parts)

    period_index = pd.Index(periods, name="period")
    dispatch_index = pd.Index([pair.coordinate for pair in pairs], name="dispatch")
    unit_index = pd.Index(model_units, name="unit")

    duty_by_key = {duty.key: duty for duty in sets.duties}
    duty_labels = [_duty_label(duty.key) for duty in sets.duties]
    if len(set(duty_labels)) != len(duty_labels):
        raise ValueError("two duties share a (premise, process, carrier) key; Q must be a set")

    model = linopy.Model()

    # --- variables ---------------------------------------------------------------------
    # z_{u,q,t}, declared over the eligible pairs only, with max_share as an upper bound
    # rather than a constraint row: D_{q,t} is a parameter, so the cap is a bound on the
    # variable and costs the LP nothing.
    z = model.add_variables(
        lower=0.0,
        upper=_dispatch_upper_bounds(
            sets, pairs, duty_by_key, periods, dispatch_index, period_index
        ),
        coords=[dispatch_index, period_index],
        name="z",
    )
    # n_{u,t}, with earliest_year as an upper bound of zero before the year (§3.1).
    n = model.add_variables(
        lower=0.0,
        upper=_build_upper_bounds(sets, model_units, periods, unit_index, period_index),
        coords=[unit_index, period_index],
        name="n",
    )
    a = model.add_variables(lower=0.0, coords=[unit_index, period_index], name="a")

    incumbent = _incumbent_capacity(surviving, model_units, periods)
    incumbent_units = sorted(incumbent)
    e = None
    if incumbent_units:
        e = model.add_variables(
            lower=0.0,
            coords=[pd.Index(incumbent_units, name="unit"), period_index],
            name="e",
        )

    import_carriers = sorted(
        carrier for carrier in c8_carriers if carrier_facts[carrier].may_import
    )
    disposal_carriers = sorted(
        carrier
        for carrier in c8_carriers
        if carrier_facts[carrier].may_dispose
        and carrier_facts[carrier].kind in DISPOSABLE_KINDS
    )
    m_import = None
    if import_carriers:
        m_import = model.add_variables(
            lower=0.0,
            coords=[pd.Index(import_carriers, name="carrier"), period_index],
            name="m",
        )
    d_disposal = None
    if disposal_carriers:
        d_disposal = model.add_variables(
            lower=0.0,
            coords=[pd.Index(disposal_carriers, name="carrier"), period_index],
            name="d",
        )

    # x_{c,k,t}, site-level for the same reason m is (see the module docstring): C11
    # (connection capacity) is out, so the connection index carries no information and
    # neither price series has one. C9 (infrastructure availability) arrives as an upper
    # bound of zero in every period the premise's cluster cannot take the carrier.
    export_carriers = sorted(
        window.carrier_id
        for window in sets.export_windows
        if window.carrier_id in c8_carriers
    )
    x_export = None
    if export_carriers:
        x_export = model.add_variables(
            lower=0.0,
            upper=_export_upper_bounds(
                sets, export_carriers, periods, period_index
            ),
            coords=[pd.Index(export_carriers, name="carrier"), period_index],
            name="x",
        )

    # z^host_{u,u',t}: the share of host u''s activity whose flue gas train u treats (C14).
    # One column per (train, host) that has a stream to capture; none at a premise with no
    # capture train, so the model there is exactly what it was.
    host_treated = None
    capture_coordinates = sorted({link.coordinate for link in links})
    if capture_coordinates:
        host_treated = model.add_variables(
            lower=0.0,
            coords=[pd.Index(capture_coordinates, name="capture"), period_index],
            name="z_host",
        )

    # --- groupings ---------------------------------------------------------------------
    unit_of = xr.DataArray(
        [pair.unit_id for pair in pairs], coords=[dispatch_index], name="unit"
    )
    duty_of = xr.DataArray(
        [pair.label for pair in pairs], coords=[dispatch_index], name="duty"
    )
    # z_{u,t} of §5.2, the total activity C2 reads and C8 scales a unit's draws, rejects and
    # co-products by. z° adds no column beyond the supply columns already in the dispatch
    # index, so this is the whole of it; groupby keeps the sum sparse, one term per eligible
    # pair, never |U| x |Q|.
    total_activity = z.to_linexpr().groupby(unit_of).sum().sel(unit=model_units)

    # --- C1 duty satisfaction ------------------------------------------------------------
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

    # --- C2 activity limited by available capacity ---------------------------------------
    deliverable = xr.DataArray(
        [parameters[unit_id].gamma * parameters[unit_id].alpha for unit_id in model_units],
        coords=[unit_index],
    )
    model.add_constraints(total_activity - a * deliverable <= 0, name="C2")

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

    # --- C8 carrier balance, with the disposal term ------------------------------------------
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
            columns = [_release_coordinate(unit_id, carrier_id) for unit_id in sorted(by_release)]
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

    # --- C14 a capture train treats its hosts' flue gas ------------------------------------
    _add_c14(model, links, trains, host_treated, total_activity, period_index)

    # --- C13 a cap is not routed through a consumer ---------------------------------------
    _add_c13(
        model,
        sets=sets,
        reference=reference,
        parts=parts,
        pairs=pairs,
        z=z,
        total_activity=total_activity,
        demand=demand,
        disposal=d_disposal,
        disposal_carriers=disposal_carriers,
        exports=x_export,
        export_carriers=export_carriers,
        period_index=period_index,
    )

    # --- objective -----------------------------------------------------------------------
    model.add_objective(
        _objective(
            reference=reference,
            axis=axis,
            periods=periods,
            period_index=period_index,
            unit_index=unit_index,
            model_units=model_units,
            parameters=parameters,
            carrier_facts=carrier_facts,
            built_standing=built_standing,
            capacity=a,
            total_activity=total_activity,
            imports=m_import,
            import_carriers=import_carriers,
            disposal=d_disposal,
            disposal_carriers=disposal_carriers,
            exports=x_export,
            export_carriers=export_carriers,
            tariff_override=tariff_override,
            links=links,
            host_treated=host_treated,
        )
    )
    return model


def _add_c14(
    model: linopy.Model,
    links: Sequence[CaptureLink],
    trains: Sequence[str],
    host_treated,
    total_activity,
    period_index: pd.Index,
) -> None:
    """C14 (a capture train treats its hosts' flue gas), §5.5.

    Two families of rows. ``C14_capture``: a train's activity is what it captures,
    z_{u,t} = 10⁻³ Σ_c Γ_{u,c,t}, so it makes a Mt of ``co2_captured`` per 1000 kt taken. And
    ``C14_host``: the trains on one host share its activity, Σ_u z^host_{u,u',t} ≤ z_{u',t},
    so one flue is treated once (note 24, Decision 7). A train in the model with no host
    making any of its carriers is held at zero by ``C14_unhosted``: it has nothing to treat,
    and without the row it would make ``co2_captured`` from nothing.
    """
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
    (:attr:`carb3.sets.ExportWindow.capacity`) keeps a z° release from exporting without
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


def solve(model: linopy.Model, settings: SolverSettings = SolverSettings()) -> SolveResult:
    """Solve with the pinned HiGHS settings, reporting a non-optimal status rather than
    raising (§5.2). Counts and solve time are recorded, which starts the G1 measurement."""
    n_variables = model.nvars
    n_constraints = model.ncons
    started = time.perf_counter()
    try:
        status, condition = model.solve(
            solver_name=settings.solver,
            presolve=settings.presolve,
            threads=settings.threads,
            # HiGHS' own log, suppressed so the run report below is the output. This is a
            # logging choice, not one of the three settings the cement worked example's §12 pins for determinism.
            output_flag=False,
            progress=False,
        )
    except Exception as error:  # noqa: BLE001 - a solver failure is reported, never raised
        elapsed = time.perf_counter() - started
        print(
            f"carb3: solve failed after {elapsed:.3f}s — {type(error).__name__}: {error}; "
            f"{n_variables} variables, {n_constraints} constraints"
        )
        return SolveResult(
            status="error",
            termination_condition=type(error).__name__,
            objective=None,
            solution=None,
            n_variables=n_variables,
            n_constraints=n_constraints,
            wall_clock_seconds=elapsed,
        )
    elapsed = time.perf_counter() - started

    optimal = condition == "optimal"
    objective = None
    solution = None
    if optimal:
        objective = float(model.objective.value)
        with warnings.catch_warnings():
            # linopy merges every variable into one Dataset here, and z, n, a, e, m and d
            # sit on four different dimensions by design, so the outer join it warns about
            # is the intended shape rather than a coordinate mismatch to fix.
            warnings.filterwarnings(
                "ignore", message="Coordinates across variables not equal"
            )
            solution = model.solution
    print(
        f"carb3: status={status} termination={condition} "
        f"variables={n_variables} constraints={n_constraints} "
        f"wall_clock={elapsed:.3f}s "
        + (f"objective={objective:.6g}" if objective is not None else "objective=none")
    )
    if not optimal:
        # §5.2: infeasibility is an expected outcome, not an error. It is reported here and
        # the caller reads the status; nothing is raised and no pathway is reported.
        print(
            f"carb3: the solve did not reach an optimum ({condition}); no pathway is "
            "reported. Run the pre-solve unservable-duty diagnosis for the likely cause"
        )
    return SolveResult(
        status=status,
        termination_condition=condition,
        objective=objective,
        solution=solution,
        n_variables=n_variables,
        n_constraints=n_constraints,
        wall_clock_seconds=elapsed,
    )


def check_constraint_rows(
    model: linopy.Model, result: SolveResult, tolerance: float = 1e-6
) -> tuple[RowViolation, ...]:
    """Multiply the built matrix by the returned solution and verify every row independently
    of the solver (§5.4). C8 must close at every carrier node in every period.

    The point is that nothing here asks the solver whether it was right. ``A`` and ``b`` come
    from the built model, the solution vector comes back from HiGHS, and the residual is
    computed here — so a carrier node that does not balance is caught even when the solver
    reports ``optimal``.
    """
    if result.solution is None:
        raise ValueError(
            "check_constraint_rows needs a solved model; the result carries no solution "
            f"(status={result.status!r}, termination={result.termination_condition!r})"
        )
    matrices = model.matrices
    residuals = np.asarray(matrices.A @ matrices.sol) - np.asarray(matrices.b)
    sense = np.asarray(matrices.sense)
    labels = np.asarray(matrices.clabels)
    rows = _constraint_rows(model)

    violations: list[RowViolation] = []
    for label, direction, residual in zip(labels, sense, residuals, strict=True):
        if direction == "=":
            violated = abs(residual) > tolerance
        elif direction == "<":
            violated = residual > tolerance
        else:
            violated = residual < -tolerance
        if violated:
            name, coords = rows.get(int(label), ("<unknown>", ()))
            violations.append(
                RowViolation(constraint=name, coords=coords, residual=float(residual))
            )
    return tuple(violations)


# --------------------------------------------------------------------------------------
# Internals
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Pair:
    """One column of the flattened ``dispatch`` dimension.

    ``duty_key`` is ``None`` for an internal-supply column — a unit producing a carrier D16
    left with no duty row — which is how C1 (duty satisfaction) tells the two apart.
    """

    duty_key: tuple[str, str, str] | None
    label: str
    unit_id: str

    @property
    def coordinate(self) -> str:
        return f"{self.unit_id}@{self.label}"


@dataclass(frozen=True)
class _UnitParameters:
    """The §5.3 parameters the objective and C2/C3 read, per unit.

    Every field is required. A blank is not read as zero: the §3.2 admission screen exists
    because a cost-minimiser reads a blank capex as free energy, and a unit that reached the
    LP without one is a screen failure, so this raises rather than defaulting.
    """

    kappa: float
    phi: float
    lifetime: int
    alpha: float
    gamma: float
    unit_class: str


@dataclass(frozen=True)
class _CarrierFacts:
    """The §3.4 columns C8, the disposal gate and A6 read."""

    kind: str
    is_indirect: bool
    biogenic_fraction: float | None
    carbon_charge: str
    may_dispose: bool
    may_import: bool


def _dispatch_pairs(sets: ModelSets) -> tuple[_Pair, ...]:
    """The coordinates of the flattened ``dispatch`` dimension.

    Two kinds of column sit on it. Most are the eligible **(duty, unit)** pairs and are
    summed into C1 (duty satisfaction) by ``groupby``. The rest are **z° columns**, labelled
    ``supply:<carrier>``: a unit's primary output released to C8 (carrier balance) rather
    than dispatched to a duty. They come from D16 supply (:func:`carb3.sets.undutied_supply`,
    a unit making a carrier that carries no duty row, such as the kilns' ``clinker``) and from
    duty units whose output another unit draws (:func:`carb3.sets.released_supply`). They
    carry ``duty_key`` ``None``, so C1 never selects them and C8 alone settles their level.

    A duty with an empty U_q is refused here rather than silently dropped. C1 built by
    ``groupby`` would simply not emit a row for it, and the duty would go unmet with the
    solver reporting ``optimal`` — the silent wrong answer §5.2 sends to the diagnosis step.
    """
    pairs, unservable = _candidate_pairs(sets)
    if unservable:
        raise ValueError(
            "these duties have an empty eligible-unit set and cannot be built into the LP: "
            f"{unservable}. §5.2 makes this an expected outcome — call "
            "carb3.sets.diagnose_unservable_duties before building"
        )
    if not pairs:
        raise ValueError("no duty has an eligible unit; there is no problem to build")
    return pairs


def _candidate_pairs(
    sets: ModelSets,
) -> tuple[tuple[_Pair, ...], tuple[tuple[str, str, str], ...]]:
    """The dispatch columns, and the duties left with no eligible unit, without raising.

    :func:`_dispatch_pairs` refuses the second; :func:`screen_premise` reads the first while
    a duty it has emptied waits for :func:`carb3.sets.diagnose_unservable_duties`. One rule
    for which units the LP holds, so the screen never judges a different set from the model.
    """
    pairs: list[_Pair] = []
    unservable: list[tuple[str, str, str]] = []
    for duty in sets.duties:
        eligible = sorted(sets.eligible.get(duty.key, frozenset()) & sets.units)
        if not eligible:
            unservable.append(duty.key)
            continue
        pairs.extend(
            _Pair(duty_key=duty.key, label=_duty_label(duty.key), unit_id=unit_id)
            for unit_id in eligible
        )
    for carrier_id, units in sorted(_z_release_columns(sets).items()):
        pairs.extend(
            _Pair(duty_key=None, label=_supply_label(carrier_id), unit_id=unit_id)
            for unit_id in sorted(units)
        )
    return tuple(pairs), tuple(unservable)


def _z_release_columns(sets: ModelSets) -> dict[str, frozenset[str]]:
    """Carrier -> the units with a z° column on it: D16 supply and released duty units.

    One union, because a unit can be both – a kiln supplies ``clinker`` under D16 and a
    grinder draws it – and two columns with one coordinate would fail in linopy.
    """
    columns: dict[str, frozenset[str]] = {}
    for carrier_id in sorted(set(sets.supply) | set(sets.released)):
        units = (
            sets.supply.get(carrier_id, frozenset()) | sets.released.get(carrier_id, frozenset())
        ) & sets.units
        if units:
            columns[carrier_id] = frozenset(units)
    return columns


def _release_coordinate(unit_id: str, carrier_id: str) -> str:
    return _Pair(duty_key=None, label=_supply_label(carrier_id), unit_id=unit_id).coordinate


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


def _supplied(sets: ModelSets) -> dict[str, frozenset[str]]:
    """Carrier → the units whose primary output C8 (carrier balance) reads, through z°.

    A D16 (the site boundary is a property of the carrier) supplier, and a duty unit whose
    output another unit draws (``released``). Every other primary output is settled by C1
    (duty satisfaction) alone. :func:`build_model`, :func:`screen_premise` and the ledger all
    read this one map.
    """
    return _z_release_columns(sets)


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
    survives with such a fuel still fails loud in :func:`build_model`.
    """
    periods = tuple(int(year) for year in sets.periods)
    carrier_facts = _carrier_facts(reference)
    # z° puts a duty unit's output in C8 wherever another unit draws it, so C8's own signs
    # say which carriers are made here; hand-built sets get their z° columns here too.
    sets = replace(sets, released=released_supply(reference, sets))

    candidates, _ = _candidate_pairs(sets)
    present = {pair.unit_id for pair in candidates}
    # A unit's coefficients do not depend on which other units are present, so one build
    # serves every round: each round only reads them over the units still standing.
    # Read C8 split as the LP builds it: a primary output scales with z°, every other role
    # with total activity, so a unit's +1 output cannot net away its own draw here either.
    terms = _balance_terms(
        reference, sorted(present), periods, carrier_facts, _supplied(sets), screening=True
    )
    parts = _balance_parts(terms, len(periods))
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
    abatement = _abatement_units(reference)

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
            if carrier_facts[carrier_id].may_import:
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


def _check_axis_rate(reference: ReferenceTables, axis: PeriodAxis) -> None:
    """Refuse an axis discounted at a different rate from the one the objective annuitises at.

    δ_t is built by the caller through :func:`period_axis` and the annuity below reads
    ``scenario_parameters``. Two rates would discount the pathway at one and price capital at
    another, and nothing downstream would say so — the objective would simply be wrong.
    """
    rate = _scalar_parameter(reference, "discount_rate")
    expected = period_axis(axis.years, rate).discount_factors
    if any(
        abs(left - right) > 1e-12
        for left, right in zip(expected, axis.discount_factors, strict=True)
    ):
        raise ValueError(
            f"the period axis was discounted at a different rate from scenario_parameters' "
            f"discount_rate of {rate}; δ_t and the capex annuity must read one rate"
        )


def _duty_label(duty_key: tuple[str, str, str]) -> str:
    return "|".join(str(part) for part in duty_key)


def _supply_label(carrier_id: str) -> str:
    """The label of an internal-supply column. ``|`` separates a duty key's three parts, so
    a single-segment label cannot collide with one however a duty is named."""
    return f"{SUPPLY_PREFIX}{carrier_id}"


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
    pairs: Sequence[_Pair],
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
    parameters: dict[str, "_UnitParameters"],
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


def _unit_parameters(
    reference: ReferenceTables, model_units: Sequence[str]
) -> dict[str, _UnitParameters]:
    """Read κ, φ, L, α and γ for every unit in the model, failing loud on a blank."""
    table = reference.unit
    required = {
        "unit_id",
        "capex",
        "fixed_opex",
        "lifetime",
        "availability_factor",
        "capacity_to_activity_factor",
    }
    missing = required - set(table.columns)
    if missing:
        raise ValueError(f"the reference unit table is missing {sorted(missing)}")
    indexed = table.set_index("unit_id")
    parameters: dict[str, _UnitParameters] = {}
    for unit_id in model_units:
        if unit_id not in indexed.index:
            raise ValueError(f"unit {unit_id!r} is eligible for a duty but absent from unit.csv")
        row = indexed.loc[unit_id]
        parameters[unit_id] = _UnitParameters(
            kappa=_required_float(row, "capex", unit_id),
            phi=_required_float(row, "fixed_opex", unit_id),
            lifetime=int(round(_required_float(row, "lifetime", unit_id))),
            alpha=_required_float(row, "availability_factor", unit_id),
            gamma=_required_float(row, "capacity_to_activity_factor", unit_id),
            unit_class=_as_text(row.get("unit_class")),
        )
    return parameters


def _required_float(row: pd.Series, column: str, unit_id: str) -> float:
    value = _as_float(row.get(column))
    if value is None:
        raise ValueError(
            f"unit {unit_id!r} has a blank {column!r} and reached the LP. The §3.2 admission "
            "screen exists to drop it: a blank is read as zero and the unit runs free"
        )
    return value


def _carrier_facts(reference: ReferenceTables) -> dict[str, _CarrierFacts]:
    table = reference.carrier
    required = {
        "carrier_id",
        "carrier_kind",
        "is_indirect",
        "biogenic_fraction",
        "carbon_charge",
        "may_dispose",
        "may_import",
    }
    missing = required - set(table.columns)
    if missing:
        raise ValueError(f"the reference carrier table is missing {sorted(missing)}")
    facts: dict[str, _CarrierFacts] = {}
    for row in table.itertuples(index=False):
        facts[str(row.carrier_id)] = _CarrierFacts(
            kind=_as_text(row.carrier_kind),
            is_indirect=_as_bool(row.is_indirect),
            biogenic_fraction=_as_float(row.biogenic_fraction),
            carbon_charge=_as_text(row.carbon_charge),
            may_dispose=_as_bool(row.may_dispose),
            may_import=_as_bool(row.may_import),
        )
    return facts


def _balance_coefficients(
    reference: ReferenceTables,
    model_units: Sequence[str],
    periods: Sequence[int],
    carrier_facts: dict[str, _CarrierFacts],
    supplied: dict[str, frozenset[str]] | None = None,
    *,
    screening: bool = False,
) -> dict[str, dict[str, np.ndarray]]:
    """C8's coefficient set: carrier → unit → ι over the periods.

    The roles of :func:`_balance_terms` summed. The ledger's ``unit_flow`` table reads the
    terms before the sum, so the two can never disagree about which rows C8 saw.
    ``screening`` is :func:`screen_premise`'s sign-only mode; see :func:`_apply_a6`.
    """
    return {
        carrier_id: {
            unit_id: sum(by_role.values(), np.zeros(len(periods)))
            for unit_id, by_role in by_unit.items()
        }
        for carrier_id, by_unit in _balance_terms(
            reference, model_units, periods, carrier_facts, supplied, screening=screening
        ).items()
    }


def _balance_terms(
    reference: ReferenceTables,
    model_units: Sequence[str],
    periods: Sequence[int],
    carrier_facts: dict[str, _CarrierFacts],
    supplied: dict[str, frozenset[str]] | None = None,
    *,
    screening: bool = False,
) -> dict[str, dict[str, dict[str, np.ndarray]]]:
    """C8's coefficient set by role: carrier → unit → role → ι over the periods.

    Every role except ``primary_output`` enters, because C8 reads a primary output through
    z°, and z° exists only for the units in ``supplied`` below – any other unit's output is
    dispatched to duties and settled by C1 instead. The inner sum is over
    **roles**, per §5.5: a store holding a charge row and a discharge row on one carrier sums
    both here. A capture train's ``emission_input`` rows are the exception: on an
    ``abatement`` unit they are rates (§3.6) and enter C8 as −Γ through C14 (a capture train
    treats its hosts' flue gas), so they are left out here; its derived reboiler row stays.

    **``supplied`` is the one exception: the units with a z° column.** A carrier D16 left with
    no duty row has no C1 row to settle its producers against, so the kiln's ``+1`` clinker
    against the grinder's ``−0.752212`` draw is the balance. A duty unit whose output another
    unit draws (``released``) enters the same way. :func:`_balance_parts` then scales that
    row by the z° column alone; scaling it by total activity would count duty output twice.

    A6's two derived rows (§3.6, D15) are added on top, and they are period-dependent because
    the emission factor is a ``scenario_parameters`` series.
    """
    table = reference.unit_input_output
    required = {"unit_id", "carrier_id", "coefficient", "role"}
    missing = required - set(table.columns)
    if missing:
        raise ValueError(f"unit_input_output is missing {sorted(missing)}")

    wanted = set(model_units)
    n_periods = len(periods)
    coefficients: dict[str, dict[str, dict[str, np.ndarray]]] = {}
    burn: dict[str, dict[str, float]] = {}
    # A capture train's emission_input rows are rates, not per-output coefficients: they
    # enter C8 as −Γ_{u,c,t} through C14 (a capture train treats its hosts' flue gas), never
    # as coefficient × activity. See capture_links.
    abatement = _abatement_units(reference)

    for row in table.itertuples(index=False):
        unit_id = str(row.unit_id)
        if unit_id not in wanted:
            continue
        if unit_id in abatement and str(row.role or "").strip() == EMISSION_INPUT_ROLE:
            continue
        carrier_id = str(row.carrier_id)
        if carrier_id not in carrier_facts:
            raise ValueError(
                f"unit_input_output row ({unit_id}, {carrier_id}) names a carrier absent "
                "from carrier.csv"
            )
        role = str(row.role or "").strip()
        value = _as_float(row.coefficient)
        if value is None:
            raise ValueError(
                f"unit_input_output row ({unit_id}, {carrier_id}, {role}) has a blank "
                "coefficient; a blank is read as zero and the flow becomes free"
            )
        reads_output = unit_id in (supplied or {}).get(carrier_id, frozenset())
        if role != PRIMARY_OUTPUT_ROLE or reads_output:
            slot = coefficients.setdefault(carrier_id, {}).setdefault(unit_id, {})
            slot[role] = slot.get(role, np.zeros(n_periods)) + value
        facts = carrier_facts[carrier_id]
        if role in CONSUMING_ROLES and facts.kind == "primary" and not facts.is_indirect:
            burn.setdefault(unit_id, {})[carrier_id] = (
                burn.setdefault(unit_id, {}).get(carrier_id, 0.0) + abs(value)
            )

    _apply_a6(reference, burn, carrier_facts, periods, coefficients, screening=screening)

    # Drop anything that is zero in every period: an all-zero row would add a term to C8 that
    # carries no flow, which is the dense-model habit #248 warns about. The test is per
    # variable: roles scaled by total activity cancel together, as they always did, but a
    # primary output is scaled by z° and cannot cancel a draw scaled by total activity.
    def _live(by_role: dict[str, np.ndarray]) -> bool:
        other = sum(
            (v for role, v in by_role.items() if role != PRIMARY_OUTPUT_ROLE),
            np.zeros(n_periods),
        )
        output = by_role.get(PRIMARY_OUTPUT_ROLE, np.zeros(n_periods))
        return bool(np.any(np.abs(other) > 0.0) or np.any(np.abs(output) > 0.0))

    return {
        carrier_id: {unit_id: by_role for unit_id, by_role in by_unit.items() if _live(by_role)}
        for carrier_id, by_unit in coefficients.items()
        if any(_live(by_role) for by_role in by_unit.values())
    }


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
    parts: dict[str, tuple[dict[str, np.ndarray], dict[str, np.ndarray]]],
    pairs: tuple[_Pair, ...] | None = None,
) -> C13Tracking:
    """The capped (unit, duty) pairs and the units C13 traces; empty where nothing is capped
    or no capped unit's energy is drawn, and then C13 builds nothing."""
    if pairs is None:
        pairs, _ = _candidate_pairs(sets)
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
        text = _as_text(grade_family)
        out[str(carrier_id)] = text or str(carrier_id)
    return out


def _energy_carriers(reference: ReferenceTables) -> frozenset[str]:
    table = reference.carrier
    if "denominator_kind" not in table.columns:
        return frozenset(str(c) for c in table["carrier_id"])
    return frozenset(
        str(c)
        for c, kind in zip(table["carrier_id"], table["denominator_kind"], strict=True)
        if _as_text(kind) in ("", "energy")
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


def _add_c13(
    model: linopy.Model,
    *,
    sets: ModelSets,
    reference: ReferenceTables,
    parts: dict[str, tuple[dict[str, np.ndarray], dict[str, np.ndarray]]],
    pairs: tuple[_Pair, ...],
    z,
    total_activity,
    demand: xr.DataArray,
    disposal,
    disposal_carriers: Sequence[str],
    exports,
    export_carriers: Sequence[str],
    period_index: pd.Index,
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
    energy = _energy_carriers(reference)
    primary = _primary_carrier(reference)
    released = _z_release_columns(sets)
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
        return _Pair(duty_key=duty_key, label=_duty_label(duty_key), unit_id=unit_id).coordinate

    def name(*parts_: object) -> str:
        return "|".join(_duty_label(p) if isinstance(p, tuple) else str(p) for p in parts_)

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
                    z.sel(dispatch=_release_coordinate(k, c)) * series(by_release[k])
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
        rel = z.sel(dispatch=_release_coordinate(w, primary[w]))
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
        cap = share * demand.sel(duty=_duty_label(q), drop=True)
        model.add_constraints(_sum(lhs) - cap <= 0, name=f"C13|{name(k, q)}")


def _balance_parts(
    terms: dict[str, dict[str, dict[str, np.ndarray]]], n_periods: int
) -> dict[str, tuple[dict[str, np.ndarray], dict[str, np.ndarray]]]:
    """C8's terms split by the variable they multiply: carrier → (by activity, by z°).

    A primary output multiplies the unit's z° column on the carrier; every other role
    multiplies its total activity. Each half drops a unit whose sum is zero in every period on
    its own, so a +1 output cannot cancel a −1 draw that a different variable scales.
    """
    parts: dict[str, tuple[dict[str, np.ndarray], dict[str, np.ndarray]]] = {}
    for carrier_id, by_unit in terms.items():
        by_activity: dict[str, np.ndarray] = {}
        by_release: dict[str, np.ndarray] = {}
        for unit_id, by_role in by_unit.items():
            other = sum(
                (v for role, v in by_role.items() if role != PRIMARY_OUTPUT_ROLE),
                np.zeros(n_periods),
            )
            if np.any(np.abs(other) > 0.0):
                by_activity[unit_id] = other
            output = by_role.get(PRIMARY_OUTPUT_ROLE)
            if output is not None and np.any(np.abs(output) > 0.0):
                by_release[unit_id] = output
        if by_activity or by_release:
            parts[carrier_id] = (by_activity, by_release)
    return parts


def _apply_a6(
    reference: ReferenceTables,
    burn: dict[str, dict[str, float]],
    carrier_facts: dict[str, _CarrierFacts],
    periods: Sequence[int],
    coefficients: dict[str, dict[str, dict[str, np.ndarray]]],
    *,
    screening: bool = False,
) -> None:
    """A6 (§3.6, D15): derive the two fuel-CO₂ ``emission`` rows, per period.

    They are filed under the role :data:`A6_ROLE`, not ``emission``, so a declared process
    row and a derived fuel row on one carrier stay apart in the ledger's ``unit_flow``.

    ι_{u,co2_fuel_fossil} = Σ_c Σ_θ |ι_{u,c,θ}| f_{c,t} (1 − b_c), and the biogenic row the
    same with b_c. Both positive, because emissions are produced. The split happens here,
    **before** anything is captured, which is what makes capture of a co-fired stream
    net-negative rather than merely zero.

    With ``screening``, only the signs are wanted (:func:`screen_premise`), so a fuel with no
    ``ef_`` series is given a factor of one and a fuel with no ``biogenic_fraction`` is
    counted on both streams. Neither value can reach the LP: :func:`build_model` calls this
    without ``screening``, and raises on the same gaps.
    """
    if not burn:
        return
    factors: dict[str, np.ndarray] = {}
    for by_carrier in burn.values():
        for carrier_id in by_carrier:
            if carrier_id in factors:
                continue
            try:
                factors[carrier_id] = np.array(
                    _scenario_series(reference, f"ef_{carrier_id}", carrier_id, periods)
                )
            except ValueError:
                if not screening:
                    raise
                factors[carrier_id] = np.ones(len(periods))
    for unit_id, by_carrier in burn.items():
        fossil = np.zeros(len(periods))
        biogenic = np.zeros(len(periods))
        for carrier_id, quantity in by_carrier.items():
            share = carrier_facts[carrier_id].biogenic_fraction
            if share is None and screening:
                emitted = quantity * factors[carrier_id]
                fossil += emitted
                biogenic += emitted
                continue
            if share is None:
                raise ValueError(
                    f"carrier {carrier_id!r} is burnt by {unit_id!r} and carries no "
                    "biogenic_fraction; A6 cannot split its CO₂ (§3.6)"
                )
            emitted = quantity * factors[carrier_id]
            fossil += emitted * (1.0 - share)
            biogenic += emitted * share
        for carrier_id, values in ((FOSSIL_FUEL_CO2, fossil), (BIOGENIC_FUEL_CO2, biogenic)):
            if carrier_id not in carrier_facts:
                raise ValueError(
                    f"A6 derives {carrier_id!r} and carrier.csv does not define it (§3.6)"
                )
            slot = coefficients.setdefault(carrier_id, {}).setdefault(unit_id, {})
            slot[A6_ROLE] = slot.get(A6_ROLE, np.zeros(len(periods))) + values


def _objective(
    *,
    reference: ReferenceTables,
    axis: PeriodAxis,
    periods: Sequence[int],
    period_index: pd.Index,
    unit_index: pd.Index,
    model_units: Sequence[str],
    parameters: dict[str, _UnitParameters],
    carrier_facts: dict[str, _CarrierFacts],
    built_standing,
    capacity,
    total_activity,
    imports,
    import_carriers: Sequence[str],
    disposal,
    disposal_carriers: Sequence[str],
    exports=None,
    export_carriers: Sequence[str] = (),
    tariff_override: float | None = None,
    links: Sequence[CaptureLink] = (),
    host_treated=None,
):
    """min Z = Σ_t δ_t (Z^capex + Z^opex + Z^fuel + Z^carbon + Z^exp).

    Z^infra, Z^net and Z^strand are out.

    Capex is annuitised over each unit's lifetime and charged on the **new** capacity standing
    in the period, which is exactly C3's build convolution: an incumbent's capex is sunk and
    must not reappear (note 21 §4.2). ``scenario_parameters.csv`` carries no ``interest_rate`` row, so
    §5.4's annuity rate *i* is taken as the ``discount_rate``, which is what note 21 §4.2's own
    arithmetic does at 3.5%.
    """
    rate = _scalar_parameter(reference, "discount_rate")
    delta = xr.DataArray(list(axis.discount_factors), coords=[period_index])

    annuitised = xr.DataArray(
        [
            parameters[unit_id].kappa * _annuity_factor(rate, parameters[unit_id].lifetime)
            for unit_id in model_units
        ],
        coords=[unit_index],
    )
    fixed_opex = xr.DataArray(
        [parameters[unit_id].phi for unit_id in model_units], coords=[unit_index]
    )
    terms = [
        (built_standing * annuitised).sum("unit"),
        (capacity * fixed_opex).sum("unit"),
    ]

    if imports is not None and import_carriers:
        prices = xr.DataArray(
            np.array(
                [
                    _scenario_series(reference, "import_price", carrier_id, periods)
                    for carrier_id in import_carriers
                ]
            ),
            coords=[pd.Index(list(import_carriers), name="carrier"), period_index],
        )
        terms.append((imports * prices).sum("carrier"))

    carbon_price = xr.DataArray(
        _scenario_series(reference, "carbon_price", None, periods), coords=[period_index]
    )
    charged = [
        carrier_id
        for carrier_id in disposal_carriers
        if carrier_facts[carrier_id].carbon_charge == "charged"
    ]
    if disposal is not None and charged:
        vented = disposal.sel(carrier=charged).sum("carrier")
        terms.append(vented * (CARBON_UNIT_CONVERSION * carbon_price))

    credit = _biogenic_credit(
        links=links,
        carrier_facts=carrier_facts,
        period_index=period_index,
        host_treated=host_treated,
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


def export_unit_cost(
    reference: ReferenceTables,
    carrier_id: str,
    periods: Sequence[int],
    tariff_override: float | None = None,
) -> list[float]:
    """What one unit of exported ``carrier_id`` costs the site, per period.

    §5.4 writes the export term as a **revenue**, $Z^{exp} = \\sum x\\,p^{exp}$, entering
    with a negative sign. Captured CO₂ inverts that: nobody buys it, the site pays a
    transport-and-storage tariff to be rid of it, and §3.7 already has a ``unit_tariff``
    column for exactly that — blank on all 63 ``co2_transport`` rows. So the cost per unit
    is the tariff less any export price, and the term enters the objective **positive**
    where the tariff dominates:

        cost = τ_{c,t} − p^exp_{c,t}

    with either side absent read as zero. :func:`carb3.sets.export_windows` has already
    refused any carrier where both are absent or partial, so at least one is complete here.

    **The carbon charge does not appear, and must not.** §5.4 charges carbon on d_{c,t},
    what is vented. Exported CO₂ went into a pipe, not up a stack, so it attracts nothing —
    which is the whole economic case for the capture route.
    """
    cost = [0.0] * len(periods)
    if tariff_override is not None and carrier_id in _TARIFFED_CARRIERS:
        tariff = [float(tariff_override)] * len(periods)
    else:
        tariff = _optional_series(reference, "co2_transport_tariff", carrier_id, periods)
    revenue = _optional_series(reference, "export_price", carrier_id, periods)
    if tariff is None and revenue is None:
        raise ValueError(
            f"carrier {carrier_id!r} has an export variable and neither a "
            "co2_transport_tariff nor an export_price covering every period; "
            "carb3.sets.export_windows should have refused it, because an unpriced "
            "export is free disposal (§5.2)"
        )
    for index in range(len(periods)):
        if tariff is not None:
            cost[index] += tariff[index]
        if revenue is not None:
            cost[index] -= revenue[index]
    return cost


#: Carriers the ``--co2-tariff`` sensitivity switch applies to. One today; the constant
#: exists so the switch cannot silently reprice an unrelated export.
_TARIFFED_CARRIERS: frozenset[str] = frozenset({"co2_captured"})


def _optional_series(
    reference: ReferenceTables,
    parameter_id: str,
    carrier_id: str,
    periods: Sequence[int],
) -> list[float] | None:
    """A ``scenario_parameters`` series, or ``None`` where it does not cover every period.

    A *partial* series returns ``None`` rather than being back-filled with zeros — the same
    reading the §3.2 screen takes of ``heavy_fuel_oil``'s single ``import_price`` row. A
    zero-filled price is a free flow in the periods it is missing from.
    """
    table = reference.scenario_parameters
    rows = table[
        (table["parameter_id"] == parameter_id) & (table["carrier_id"] == carrier_id)
    ]
    by_year: dict[int, float] = {}
    for row in rows.itertuples(index=False):
        year = _as_float(row.period)
        value = _as_float(row.value)
        if year is None or value is None:
            continue
        by_year[int(year)] = value
    if any(year not in by_year for year in periods):
        return None
    return [by_year[year] for year in periods]


def _biogenic_credit(
    *,
    links: Sequence["CaptureLink"],
    carrier_facts: dict[str, _CarrierFacts],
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
    :func:`biogenic_capture_links`, because a ledger that computed the credit separately, or
    not at all, stops summing to the reported objective.
    """
    credited = biogenic_capture_links(links, carrier_facts)
    if not credited or host_treated is None:
        return None
    return _captured_expression(credited, host_treated, period_index).sum("capture")


def biogenic_capture_links(
    links: Sequence["CaptureLink"], carrier_facts: dict[str, _CarrierFacts]
) -> tuple["CaptureLink", ...]:
    """The capture links on a ``zero_rated`` carrier: the terms of §5.4's biogenic credit.

    Shared with the ledger on purpose: the cost decomposition has to sum to the reported
    objective, and a term computed twice from one function is the only version of "the terms
    sum" that means anything.
    """
    return tuple(
        link
        for link in links
        if carrier_facts.get(link.carrier_id) is not None
        and carrier_facts[link.carrier_id].carbon_charge == "zero_rated"
    )


@dataclass(frozen=True)
class CaptureLink:
    """One (train, host, carrier) term of C14 (a capture train treats its hosts' flue gas).

    Γ_{u,c,t} = Σ_{u' ∈ H_u} ν_{u,c} ι^gross_{u',c,t} z^host_{u,u',t} (§5.5): the train ``train``
    captures ``rate`` of the ``carrier_id`` that ``host`` makes per unit of its activity,
    ``production``, over the share of that activity it treats.
    """

    train: str
    host: str
    carrier_id: str
    #: ν_{u,c}, the fraction of the host's stream the train captures, in (0, 1].
    rate: float
    #: ι^gross_{u',c,t} over the periods: the host's gross production of the carrier per unit
    #: of its activity, kt per unit.
    production: np.ndarray

    @property
    def coordinate(self) -> str:
        """The z^host column this link multiplies: one per (train, host)."""
        return capture_coordinate(self.train, self.host)

    @property
    def weight(self) -> np.ndarray:
        """ν_{u,c} ι^gross_{u',c,t}: kt of the carrier captured per unit of treated activity."""
        return self.rate * self.production


def capture_coordinate(train: str, host: str) -> str:
    """The ``capture`` coordinate of z^host_{u,u',t}."""
    return f"{train}@{host}"


def _abatement_units(reference: ReferenceTables) -> frozenset[str]:
    table = reference.unit
    if "unit_class" not in table.columns:
        return frozenset()
    return frozenset(
        str(unit_id)
        for unit_id, unit_class in zip(table["unit_id"], table["unit_class"], strict=True)
        if _as_text(unit_class) == ABATEMENT_CLASS
    )


def capture_rates(reference: ReferenceTables) -> dict[str, dict[str, float]]:
    """Train → carrier → ν_{u,c}, read from an ``abatement`` unit's ``emission_input`` rows.

    A row on a train is −ν_{u,c} (§3.6): the fraction of that carrier the train captures from
    its hosts. Anything outside [−1, 0) is a row written on the kt-per-output basis that every
    other unit's ``emission_input`` keeps, and read as a rate it would capture more than the
    host makes; V37 (a capture rate is a fraction of its hosts' streams) refuses it at load,
    and this refuses it again rather than build a train that creates CO₂.
    """
    abatement = _abatement_units(reference)
    rates: dict[str, dict[str, float]] = {}
    io = reference.unit_input_output
    for row in io.itertuples(index=False):
        unit_id = str(row.unit_id)
        if unit_id not in abatement or str(row.role or "").strip() != EMISSION_INPUT_ROLE:
            continue
        value = _as_float(row.coefficient)
        if value is None or not -1.0 <= value < 0.0:
            raise ValueError(
                f"capture train {unit_id!r} has emission_input {value!r} on "
                f"{row.carrier_id!r}; on an abatement unit the row is a capture rate, −ν in "
                "[−1, 0) (§3.6, V37)"
            )
        rates.setdefault(unit_id, {})[str(row.carrier_id)] = -value
    return rates


def capture_hosts(reference: ReferenceTables) -> dict[str, frozenset[str]]:
    """Train → its ``unit_abatement_host`` rows (§3.5.3): H_u before the premise narrows it."""
    table = reference.unit_abatement_host
    if table is None or "unit_id" not in table.columns:
        return {}
    hosts: dict[str, set[str]] = {}
    for train, host in zip(table["unit_id"], table["host_unit_id"], strict=True):
        hosts.setdefault(str(train), set()).add(str(host))
    return {train: frozenset(found) for train, found in hosts.items()}


def capture_links(
    reference: ReferenceTables,
    model_units: Sequence[str],
    terms: dict[str, dict[str, dict[str, np.ndarray]]],
) -> tuple[CaptureLink, ...]:
    """Every (train, host, carrier) C14 builds a term for, in a stable order.

    H_u is the train's host rows intersected with the model units, and a host enters only on
    the carriers it makes: ι^gross is read from ``terms``, the coefficient set C8 is built from,
    as the declared ``emission`` row plus A6's derived one. A host making none of the train's
    carriers contributes nothing, and a train whose hosts all do so has no link at all.
    """
    present = set(model_units)
    hosts = capture_hosts(reference)
    links: list[CaptureLink] = []
    for train, rates in sorted(capture_rates(reference).items()):
        if train not in present:
            continue
        for host in sorted(hosts.get(train, frozenset()) & present - {train}):
            for carrier_id, rate in sorted(rates.items()):
                by_role = terms.get(carrier_id, {}).get(host, {})
                gross = [
                    np.asarray(v, dtype=float)
                    for role, v in by_role.items()
                    if role in GROSS_EMISSION_ROLES
                ]
                if not gross:
                    continue
                production = np.sum(gross, axis=0)
                if not np.any(production > 0.0):
                    continue
                links.append(CaptureLink(train, host, carrier_id, rate, production))
    return tuple(links)


def capture_trains(reference: ReferenceTables, model_units: Sequence[str]) -> tuple[str, ...]:
    """The model's ``abatement`` units, which C14 governs whether or not they hold a rate.

    One with no rate has no link and C14 holds it at zero: without that it would make
    ``co2_captured`` from its reboiler and power alone, capturing nothing.
    """
    present = set(model_units)
    return tuple(sorted(_abatement_units(reference) & present))


def captured_flows(
    links: Sequence[CaptureLink], treated: dict[str, np.ndarray], n_periods: int
) -> dict[tuple[str, str], np.ndarray]:
    """(train, carrier) → Γ_{u,c,t}, kt/yr, from solved z^host values by coordinate.

    The ledger reads this, so ``unit_flow``, ``carrier_mix`` and the credit all take the same
    Γ the LP built.
    """
    flows: dict[tuple[str, str], np.ndarray] = {}
    for link in links:
        values = treated.get(link.coordinate, np.zeros(n_periods))
        key = (link.train, link.carrier_id)
        flows[key] = flows.get(key, np.zeros(n_periods)) + link.weight * values
    return flows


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


def _constraint_rows(model: linopy.Model) -> dict[int, tuple[str, tuple[object, ...]]]:
    """Constraint label → (name, coordinates), so a violated row names itself."""
    rows: dict[int, tuple[str, tuple[object, ...]]] = {}
    for name in model.constraints:
        labels = model.constraints[name].labels
        series = labels.to_series()
        for coords, label in series.items():
            if int(label) < 0:
                continue
            rows[int(label)] = (
                name,
                tuple(coords) if isinstance(coords, tuple) else (coords,),
            )
    return rows


def _annuity_factor(rate: float, lifetime_years: int) -> float:
    """The annual payment per unit of capex, over ``lifetime_years`` at ``rate``.

    A zero rate is straight-line: the limit of the annuity as i → 0 is 1/L, and writing it as
    a special case keeps a 0% sensitivity run from dividing by zero.
    """
    if lifetime_years <= 0:
        raise ValueError(f"lifetime must be positive to annuitise, got {lifetime_years!r}")
    if rate == 0.0:
        return 1.0 / lifetime_years
    return rate / (1.0 - (1.0 + rate) ** -lifetime_years)


def _scenario_series(
    reference: ReferenceTables,
    parameter_id: str,
    carrier_id: str | None,
    periods: Sequence[int],
) -> list[float]:
    """A ``scenario_parameters`` series over the period vector, failing loud on a gap.

    The partial case is the dangerous one (§3.2): ``heavy_fuel_oil`` carries exactly one
    ``import_price`` row, at 2021, and a test that asks only whether a carrier has *a* price
    misses it. Naming the missing periods is what note 20 records.
    """
    table = reference.scenario_parameters
    required = {"parameter_id", "carrier_id", "period", "value"}
    missing = required - set(table.columns)
    if missing:
        raise ValueError(f"scenario_parameters is missing {sorted(missing)}")
    rows = table[table["parameter_id"] == parameter_id]
    if carrier_id is not None:
        rows = rows[rows["carrier_id"] == carrier_id]
    by_year: dict[int, float] = {}
    for row in rows.itertuples(index=False):
        year = _as_float(row.period)
        value = _as_float(row.value)
        if year is None or value is None:
            continue
        by_year[int(year)] = value
    absent = [year for year in periods if year not in by_year]
    if absent:
        target = parameter_id if carrier_id is None else f"{parameter_id} for {carrier_id}"
        raise ValueError(
            f"scenario_parameters has no {target} at {absent}. A missing price or emission "
            "factor is read as free, which is the failure the §3.2 screen exists to prevent"
        )
    return [by_year[year] for year in periods]


def _scalar_parameter(reference: ReferenceTables, parameter_id: str) -> float:
    """A ``scenario_parameters`` row with no period, such as ``discount_rate``."""
    table = reference.scenario_parameters
    rows = table[table["parameter_id"] == parameter_id]
    values = [value for value in (_as_float(item) for item in rows["value"]) if value is not None]
    if not values:
        raise ValueError(f"scenario_parameters carries no {parameter_id!r} row")
    return values[0]


def _as_float(value: object) -> float | None:
    """Coerce a cell to a float, or ``None`` where it is blank. Never silently zero."""
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        return float(text)
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def _as_text(value: object) -> str:
    """A cell as stripped text, with a blank for a missing one.

    ``str(value or "")`` will not do: a blank ``carbon_charge`` arrives as ``float('nan')``,
    which is **truthy**, so the idiom yields the string ``"nan"``. It compares unequal to
    ``"charged"`` either way, so nothing was mispriced — but it reached the ledger, where a
    carrier's charge status is printed beside the quantity it was charged on.
    """
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    if value is pd.NA or (not isinstance(value, str) and pd.isna(value)):
        return ""
    return str(value).strip()


def _as_bool(value: object) -> bool:
    """Coerce a CSV flag to a bool, whatever the loader made of it. A blank is ``False``."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().upper() in {"TRUE", "T", "YES", "Y", "1"}
    number = _as_float(value)
    return bool(number) if number is not None else False
