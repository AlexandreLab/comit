"""The columns of the dispatch dimension, and the coefficients of C8 (carrier balance).

Two things the LP, the premise screen and the ledger must all agree on:

* **Which columns exist.** :func:`dispatch_pairs` lists the eligible (duty, unit) pairs and
  the z° release columns, so the screen never judges a different unit set from the model.
* **What each unit puts on, or draws from, each carrier.** :func:`balance_terms` reads
  ``unit_input_output`` into ``carrier -> unit -> role -> coefficient per period``, and A6
  (the problem builder) adds the fuel CO₂ derived from each fuel's emission factor.

Nothing here knows about linopy.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from carb3.cells import as_float
from carb3.load import ReferenceTables
from carb3.parameters import CarrierFacts, abatement_units, scenario_series
from carb3.schema import A6_ROLE, EMISSION_INPUT_ROLE, INPUT_ROLES, PRIMARY_OUTPUT_ROLE
from carb3.sets import ModelSets

#: The C8 (carrier balance) coefficients: ``carrier -> unit -> role -> one value per period``.
#: A positive value puts the carrier on its node; a negative one draws from it.
BalanceTerms = dict[str, dict[str, dict[str, np.ndarray]]]

#: One carrier's C8 row, split by the variable that scales it: ``(by_activity, by_release)``,
#: each ``unit -> one value per period``. See :func:`balance_parts`.
BalanceParts = dict[str, tuple[dict[str, np.ndarray], dict[str, np.ndarray]]]


#: The two carriers A6 derives (D15). Process CO₂ is declared in ``unit_input_output``.
FOSSIL_FUEL_CO2: str = "co2_fuel_fossil"


BIOGENIC_FUEL_CO2: str = "co2_fuel_biogenic"


#: Marks an internal-supply column on the ``dispatch`` dimension — a unit whose output D16
#: left with no duty row. A duty label is three ``|``-joined parts, so this cannot collide.
SUPPLY_PREFIX: str = "supply:"


@dataclass(frozen=True)
class DispatchPair:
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


def dispatch_pairs(sets: ModelSets) -> tuple[DispatchPair, ...]:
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
    pairs, unservable = candidate_pairs(sets)
    if unservable:
        raise ValueError(
            "these duties have an empty eligible-unit set and cannot be built into the LP: "
            f"{unservable}. §5.2 makes this an expected outcome — call "
            "carb3.diagnose.diagnose_unservable_duties before building"
        )
    if not pairs:
        raise ValueError("no duty has an eligible unit; there is no problem to build")
    return pairs


def candidate_pairs(
    sets: ModelSets,
) -> tuple[tuple[DispatchPair, ...], tuple[tuple[str, str, str], ...]]:
    """The dispatch columns, and the duties left with no eligible unit, without raising.

    :func:`dispatch_pairs` refuses the second; :func:`carb3.screen.screen_premise` reads the first while
    a duty it has emptied waits for :func:`carb3.diagnose.diagnose_unservable_duties`. One rule
    for which units the LP holds, so the screen never judges a different set from the model.
    """
    pairs: list[DispatchPair] = []
    unservable: list[tuple[str, str, str]] = []
    for duty in sets.duties:
        eligible = sorted(sets.eligible.get(duty.key, frozenset()) & sets.units)
        if not eligible:
            unservable.append(duty.key)
            continue
        pairs.extend(
            DispatchPair(duty_key=duty.key, label=duty_label(duty.key), unit_id=unit_id)
            for unit_id in eligible
        )
    for carrier_id, units in sorted(z_release_columns(sets).items()):
        pairs.extend(
            DispatchPair(duty_key=None, label=supply_label(carrier_id), unit_id=unit_id)
            for unit_id in sorted(units)
        )
    return tuple(pairs), tuple(unservable)


def z_release_columns(sets: ModelSets) -> dict[str, frozenset[str]]:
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


def release_coordinate(unit_id: str, carrier_id: str) -> str:
    return DispatchPair(duty_key=None, label=supply_label(carrier_id), unit_id=unit_id).coordinate


def supplied(sets: ModelSets) -> dict[str, frozenset[str]]:
    """Carrier → the units whose primary output C8 (carrier balance) reads, through z°.

    A D16 (the site boundary is a property of the carrier) supplier, and a duty unit whose
    output another unit draws (``released``). Every other primary output is settled by C1
    (duty satisfaction) alone. :func:`carb3.build.build_model`, :func:`carb3.screen.screen_premise` and the ledger all
    read this one map.
    """
    return z_release_columns(sets)


def duty_label(duty_key: tuple[str, str, str]) -> str:
    return "|".join(str(part) for part in duty_key)


def supply_label(carrier_id: str) -> str:
    """The label of an internal-supply column. ``|`` separates a duty key's three parts, so
    a single-segment label cannot collide with one however a duty is named."""
    return f"{SUPPLY_PREFIX}{carrier_id}"


def balance_coefficients(
    reference: ReferenceTables,
    model_units: Sequence[str],
    periods: Sequence[int],
    carrier_facts: dict[str, CarrierFacts],
    supplied: dict[str, frozenset[str]] | None = None,
    *,
    screening: bool = False,
) -> dict[str, dict[str, np.ndarray]]:
    """C8's coefficient set: carrier → unit → ι over the periods.

    The roles of :func:`balance_terms` summed. The ledger's ``unit_flow`` table reads the
    terms before the sum, so the two can never disagree about which rows C8 saw.
    ``screening`` is :func:`carb3.screen.screen_premise`'s sign-only mode; see :func:`_apply_a6`.
    """
    return {
        carrier_id: {
            unit_id: sum(by_role.values(), np.zeros(len(periods)))
            for unit_id, by_role in by_unit.items()
        }
        for carrier_id, by_unit in balance_terms(
            reference, model_units, periods, carrier_facts, supplied, screening=screening
        ).items()
    }


def balance_terms(
    reference: ReferenceTables,
    model_units: Sequence[str],
    periods: Sequence[int],
    carrier_facts: dict[str, CarrierFacts],
    supplied: dict[str, frozenset[str]] | None = None,
    *,
    screening: bool = False,
) -> BalanceTerms:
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
    unit draws (``released``) enters the same way. :func:`balance_parts` then scales that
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
    coefficients: BalanceTerms = {}
    burn: dict[str, dict[str, float]] = {}
    # A capture train's emission_input rows are rates, not per-output coefficients: they
    # enter C8 as −Γ_{u,c,t} through C14 (a capture train treats its hosts' flue gas), never
    # as coefficient × activity. See capture_links.
    abatement = abatement_units(reference)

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
        value = as_float(row.coefficient)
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
        if role in INPUT_ROLES and facts.kind == "primary" and not facts.is_indirect:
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


def balance_parts(
    terms: BalanceTerms, n_periods: int
) -> BalanceParts:
    """C8's terms split by the variable they multiply: carrier → (by activity, by z°).

    A primary output multiplies the unit's z° column on the carrier; every other role
    multiplies its total activity. Each half drops a unit whose sum is zero in every period on
    its own, so a +1 output cannot cancel a −1 draw that a different variable scales.
    """
    parts: BalanceParts = {}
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
    carrier_facts: dict[str, CarrierFacts],
    periods: Sequence[int],
    coefficients: BalanceTerms,
    *,
    screening: bool = False,
) -> None:
    """A6 (§3.6, D15): derive the two fuel-CO₂ ``emission`` rows, per period.

    They are filed under the role :data:`carb3.schema.A6_ROLE`, not ``emission``, so a declared process
    row and a derived fuel row on one carrier stay apart in the ledger's ``unit_flow``.

    ι_{u,co2_fuel_fossil} = Σ_c Σ_θ |ι_{u,c,θ}| f_{c,t} (1 − b_c), and the biogenic row the
    same with b_c. Both positive, because emissions are produced. The split happens here,
    **before** anything is captured, which is what makes capture of a co-fired stream
    net-negative rather than merely zero.

    With ``screening``, only the signs are wanted (:func:`carb3.screen.screen_premise`), so a fuel with no
    ``ef_`` series is given a factor of one and a fuel with no ``biogenic_fraction`` is
    counted on both streams. Neither value can reach the LP: :func:`carb3.build.build_model` calls this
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
                    scenario_series(reference, f"ef_{carrier_id}", carrier_id, periods)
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
