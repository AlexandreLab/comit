"""Everything the LP and the ledger both read, derived once from the sets and the tables.

:func:`carb3.build.build_model` turns these into variables and constraint rows;
:func:`carb3.ledger.build_ledger` reads the solved variables back through the same columns,
coefficients and capture links. Both call :func:`prepare_inputs`, so neither depends on the
other's internals and the two cannot disagree about what the model held.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from carb3.balance import BalanceTerms, DispatchPair, balance_terms, dispatch_pairs, supplied
from carb3.capture import CaptureLink, capture_links, capture_trains
from carb3.load import ReferenceTables
from carb3.parameters import CarrierFacts, UnitParameters, carrier_facts, unit_parameters
from carb3.sets import ModelSets


@dataclass(frozen=True)
class ModelInputs:
    """One premise's model, as data: its columns, units, parameters and coefficients."""

    periods: tuple[int, ...]
    #: The columns of the ``dispatch`` dimension: eligible (duty, unit) pairs and z° releases.
    pairs: tuple[DispatchPair, ...]
    #: Every unit with at least one dispatch column, sorted.
    model_units: tuple[str, ...]
    #: Unit -> its §5.3 parameters (κ, φ, lifetime, α, γ).
    parameters: Mapping[str, UnitParameters]
    #: Carrier -> the §3.4 columns C8 (carrier balance), the disposal gate and A6 read.
    carrier_facts: Mapping[str, CarrierFacts]
    #: The C8 coefficients: carrier -> unit -> role -> one value per period.
    terms: BalanceTerms
    #: One link per (capture train, host, carrier), for C14 (a capture train treats its
    #: hosts' flue gas).
    links: tuple[CaptureLink, ...]
    #: The capture trains among ``model_units``.
    trains: tuple[str, ...]


def prepare_inputs(sets: ModelSets, reference: ReferenceTables) -> ModelInputs:
    """Derive the model's columns and coefficients for one premise.

    Raises ``ValueError`` where a duty has no eligible unit: §5.2 makes that an expected
    outcome, reported by :func:`carb3.diagnose.diagnose_unservable_duties` before this is called.
    """
    periods = tuple(int(year) for year in sets.periods)
    pairs = dispatch_pairs(sets)
    model_units = tuple(sorted({pair.unit_id for pair in pairs}))
    facts = carrier_facts(reference)
    terms = balance_terms(reference, model_units, periods, facts, supplied(sets))
    return ModelInputs(
        periods=periods,
        pairs=pairs,
        model_units=model_units,
        parameters=unit_parameters(reference, model_units),
        carrier_facts=facts,
        terms=terms,
        links=capture_links(reference, model_units, terms),
        trains=capture_trains(reference, model_units),
    )
