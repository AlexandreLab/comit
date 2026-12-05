"""Capture trains and the hosts whose flue gas they treat (C14, §5.5).

A capture train's ``emission_input`` row is a **rate**: the fraction of its hosts' stream it
captures (§3.6, V37). This module turns ``unit_abatement_host`` and those rates into
:class:`CaptureLink` records, one per (train, host, carrier), which the LP builds C14 from
and the ledger reads the captured flows back through.

Nothing here knows about linopy.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from carb3.balance import BalanceTerms
from carb3.cells import as_float
from carb3.load import ReferenceTables
from carb3.parameters import CarrierFacts, abatement_units
from carb3.schema import EMISSION_INPUT_ROLE, GROSS_EMISSION_ROLES


#: A train's captured kt become Mt of ``co2_captured``, the unit its activity is in (C14).
CAPTURE_MASS_CONVERSION: float = 1e-3


def biogenic_capture_links(
    links: Sequence[CaptureLink], carrier_facts: dict[str, CarrierFacts]
) -> tuple[CaptureLink, ...]:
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


def capture_rates(reference: ReferenceTables) -> dict[str, dict[str, float]]:
    """Train → carrier → ν_{u,c}, read from an ``abatement`` unit's ``emission_input`` rows.

    A row on a train is −ν_{u,c} (§3.6): the fraction of that carrier the train captures from
    its hosts. Anything outside [−1, 0) is a row written on the kt-per-output basis that every
    other unit's ``emission_input`` keeps, and read as a rate it would capture more than the
    host makes; V37 (a capture rate is a fraction of its hosts' streams) refuses it at load,
    and this refuses it again rather than build a train that creates CO₂.
    """
    abatement = abatement_units(reference)
    rates: dict[str, dict[str, float]] = {}
    io = reference.unit_input_output
    for row in io.itertuples(index=False):
        unit_id = str(row.unit_id)
        if unit_id not in abatement or str(row.role or "").strip() != EMISSION_INPUT_ROLE:
            continue
        value = as_float(row.coefficient)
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
    terms: BalanceTerms,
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
    return tuple(sorted(abatement_units(reference) & present))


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
