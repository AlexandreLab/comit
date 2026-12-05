"""What the reference tables say, as numbers the model can use.

The period axis and its discount factors, each unit's §5.3 parameters, each carrier's §3.4
facts, and the ``scenario_parameters`` series (prices, emission factors, the CO₂ transport
tariff). Every reader here refuses a blank rather than reading it as zero: a cost minimiser
takes a blank price for free energy.

Nothing in this module knows about linopy. The LP (:mod:`carb3.build`) and the ledger
(:mod:`carb3.ledger`) both read these, which is why the two agree on every price.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd

from carb3.cells import as_bool, as_float, as_text
from carb3.load import ReferenceTables


#: The disposal gate of §5.2. ``intermediate`` and ``emission`` carriers may be disposed of;
#: ``primary`` and ``product`` may not, or the model could import gas and dump it.
DISPOSABLE_KINDS: frozenset[str] = frozenset({"intermediate", "emission"})


#: §5.4's unit conversion: emission factors are kt/PJ and the carbon price is £/t, and the
#: objective is £m.
CARBON_UNIT_CONVERSION: float = 1e-3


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


@dataclass(frozen=True)
class UnitParameters:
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
class CarrierFacts:
    """The §3.4 columns C8, the disposal gate and A6 read."""

    kind: str
    is_indirect: bool
    biogenic_fraction: float | None
    carbon_charge: str
    may_dispose: bool
    may_import: bool


def check_axis_rate(reference: ReferenceTables, axis: PeriodAxis) -> None:
    """Refuse an axis discounted at a different rate from the one the objective annuitises at.

    δ_t is built by the caller through :func:`period_axis` and the annuity below reads
    ``scenario_parameters``. Two rates would discount the pathway at one and price capital at
    another, and nothing downstream would say so — the objective would simply be wrong.
    """
    rate = scalar_parameter(reference, "discount_rate")
    expected = period_axis(axis.years, rate).discount_factors
    if any(
        abs(left - right) > 1e-12
        for left, right in zip(expected, axis.discount_factors, strict=True)
    ):
        raise ValueError(
            f"the period axis was discounted at a different rate from scenario_parameters' "
            f"discount_rate of {rate}; δ_t and the capex annuity must read one rate"
        )


def unit_parameters(
    reference: ReferenceTables, model_units: Sequence[str]
) -> dict[str, UnitParameters]:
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
    parameters: dict[str, UnitParameters] = {}
    for unit_id in model_units:
        if unit_id not in indexed.index:
            raise ValueError(f"unit {unit_id!r} is eligible for a duty but absent from unit.csv")
        row = indexed.loc[unit_id]
        parameters[unit_id] = UnitParameters(
            kappa=_required_float(row, "capex", unit_id),
            phi=_required_float(row, "fixed_opex", unit_id),
            lifetime=int(round(_required_float(row, "lifetime", unit_id))),
            alpha=_required_float(row, "availability_factor", unit_id),
            gamma=_required_float(row, "capacity_to_activity_factor", unit_id),
            unit_class=as_text(row.get("unit_class")),
        )
    return parameters


def _required_float(row: pd.Series, column: str, unit_id: str) -> float:
    value = as_float(row.get(column))
    if value is None:
        raise ValueError(
            f"unit {unit_id!r} has a blank {column!r} and reached the LP. The §3.2 admission "
            "screen exists to drop it: a blank is read as zero and the unit runs free"
        )
    return value


def carrier_facts(reference: ReferenceTables) -> dict[str, CarrierFacts]:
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
    facts: dict[str, CarrierFacts] = {}
    for row in table.itertuples(index=False):
        facts[str(row.carrier_id)] = CarrierFacts(
            kind=as_text(row.carrier_kind),
            is_indirect=as_bool(row.is_indirect),
            biogenic_fraction=as_float(row.biogenic_fraction),
            carbon_charge=as_text(row.carbon_charge),
            may_dispose=as_bool(row.may_dispose),
            may_import=as_bool(row.may_import),
        )
    return facts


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

    with either side absent read as zero. :func:`carb3.export.export_windows` has already
    refused any carrier where both are absent or partial, so at least one is complete here.

    **The carbon charge does not appear, and must not.** §5.4 charges carbon on d_{c,t},
    what is vented. Exported CO₂ went into a pipe, not up a stack, so it attracts nothing —
    which is the whole economic case for the capture route.
    """
    cost = [0.0] * len(periods)
    if tariff_override is not None and carrier_id in _TARIFFED_CARRIERS:
        tariff = [float(tariff_override)] * len(periods)
    else:
        tariff = optional_series(reference, "co2_transport_tariff", carrier_id, periods)
    revenue = optional_series(reference, "export_price", carrier_id, periods)
    if tariff is None and revenue is None:
        raise ValueError(
            f"carrier {carrier_id!r} has an export variable and neither a "
            "co2_transport_tariff nor an export_price covering every period; "
            "carb3.export.export_windows should have refused it, because an unpriced "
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


def optional_series(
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
        year = as_float(row.period)
        value = as_float(row.value)
        if year is None or value is None:
            continue
        by_year[int(year)] = value
    if any(year not in by_year for year in periods):
        return None
    return [by_year[year] for year in periods]


def annuity_factor(rate: float, lifetime_years: int) -> float:
    """The annual payment per unit of capex, over ``lifetime_years`` at ``rate``.

    A zero rate is straight-line: the limit of the annuity as i → 0 is 1/L, and writing it as
    a special case keeps a 0% sensitivity run from dividing by zero.
    """
    if lifetime_years <= 0:
        raise ValueError(f"lifetime must be positive to annuitise, got {lifetime_years!r}")
    if rate == 0.0:
        return 1.0 / lifetime_years
    return rate / (1.0 - (1.0 + rate) ** -lifetime_years)


def scenario_series(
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
        year = as_float(row.period)
        value = as_float(row.value)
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


def scalar_parameter(reference: ReferenceTables, parameter_id: str) -> float:
    """A ``scenario_parameters`` row with no period, such as ``discount_rate``."""
    table = reference.scenario_parameters
    rows = table[table["parameter_id"] == parameter_id]
    values = [value for value in (as_float(item) for item in rows["value"]) if value is not None]
    if not values:
        raise ValueError(f"scenario_parameters carries no {parameter_id!r} row")
    return values[0]


#: The ``unit_class`` whose ``emission_input`` rows are rates and whose capture C14 (a capture
#: train treats its hosts' flue gas) builds.
ABATEMENT_CLASS: str = "abatement"


def abatement_units(reference: ReferenceTables) -> frozenset[str]:
    table = reference.unit
    if "unit_class" not in table.columns:
        return frozenset()
    return frozenset(
        str(unit_id)
        for unit_id, unit_class in zip(table["unit_id"], table["unit_class"], strict=True)
        if as_text(unit_class) == ABATEMENT_CLASS
    )
