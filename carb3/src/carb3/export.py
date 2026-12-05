"""Which carriers a premise may export, in which periods, and how much (§5.2, C9).

**Export, and C9's gate, are assembled by** :func:`export_windows`. §5.2 declares
x_{c,k,t} where ``carrier.may_export`` is true and a ``premise_connection`` row carries the
carrier, which is premise-side knowledge, so the joins belong with the other set
derivations rather than in ``build.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import pandas as pd

from carb3.load import PremiseTables, ReferenceTables


@dataclass(frozen=True)
class ExportWindow:
    """One carrier the premise may export, and when (§5.2's x_{c,k,t}, C9's gate).

    ``periods`` is the subset of the horizon in which the export variable may be positive.
    An empty tuple means the variable is declared and bounded to zero throughout, which is
    what a premise in a cluster CO₂ transport never reaches looks like.
    """

    carrier_id: str
    periods: tuple[int, ...]
    #: The §3.7 network this carrier rides on, or ``""`` where C9 does not gate it.
    network: str
    #: Most the connection can carry in a year, PJ/yr: ``premise_connection.export_capacity``
    #: (MW) run flat out, a blank row counting as 0. ``None`` only where the carrier is not
    #: measured in energy (``co2_captured`` is mass). A loose first piece of C11 (connection capacity):
    #: without it a unit releasing output through z° could export without limit whenever
    #: the export price beats its cost, and the LP would be unbounded.
    capacity: float | None = None


#: PJ a 1 MW flow carries in a year: 1 MW × 8,760 h = 31.536 TJ.
PJ_PER_MW_YEAR: float = 0.031536


@dataclass(frozen=True)
class ExportRefusal:
    """A carrier the premise could have exported and may not, with the reason.

    The same shape of finding as :class:`~carb3.load.UnitDrop`, and for the same reason: an
    export with no price is free disposal, and free disposal of a `primary` carrier is the
    hole §5.2's ``may_dispose`` gate exists to close. Refusing it loudly is what stops a CHP
    building itself an electricity sink.
    """

    carrier_id: str
    reason: str


#: §3.4's carrier → the §3.7 network it rides on. The two vocabularies differ on purpose and
#: only here: ``carrier.csv`` names the substance, ``infrastructure_scenario.csv`` names the
#: network, and for CO₂ they are ``co2_captured`` and ``co2_transport``. C9 (infrastructure
#: availability) gates a carrier only where this map has an entry; ``electricity`` has none,
#: because §3.7's ``grid_headroom`` rows are about connection capacity, which is C11's
#: business and out of this slice.
EXPORT_NETWORK: Mapping[str, str] = {
    "co2_captured": "co2_transport",
    "hydrogen": "hydrogen",
}


#: The two ``scenario_parameters`` series that can price an export. At least one must cover
#: every period or the carrier is refused an export variable: an unpriced export is free
#: disposal, and a `primary` carrier may not be disposed of at all (§5.2).
EXPORT_PRICE_PARAMETERS: tuple[str, ...] = ("export_price", "co2_transport_tariff")


def export_windows(
    reference: ReferenceTables, premise: PremiseTables, periods: Sequence[int]
) -> tuple[tuple[ExportWindow, ...], tuple[ExportRefusal, ...]]:
    """Which carriers the premise may export, and when — §5.2's x_{c,k,t} and C9's gate.

    §5.2 declares an export "where ``carrier.may_export`` is true **and** a
    ``premise_connection`` row carries that carrier", because "leaving the site means going
    onto a network". Three further tests apply here, and each removes a way the variable
    would otherwise be a hole in the model:

    * **C9 (infrastructure availability), for the carriers §3.7 gates.** The 63
      ``co2_transport`` rows are real, sourced data: four clusters turn available at 2030
      and five never do. The export is bounded to zero in every period the premise's
      cluster is unavailable. A premise with no ``cluster_id`` is outside every cluster,
      which is §3.7's beyond-the-radius case, and exports nothing.
    * **A price, for every period.** An export with no price is free disposal. ``primary``
      carriers may not be disposed of (§5.2's gate), so an unpriced export variable would
      reintroduce exactly what that gate forbids — a CHP could overbuild and dump the
      electricity. ``export_price`` covers ``electricity`` at six of the seven periods, not
      2021, so electricity is refused: the partial case is the dangerous one, and it is the
      same failure mode as ``heavy_fuel_oil``'s single ``import_price`` row one table away.
    * **The carrier must be one a unit at this premise can make.** Not tested here — C8
      (carrier balance) settles it, since a carrier nothing produces has an export pinned to
      zero by its own node.

    Returns the windows and the refusals. A refusal is a finding, not an error: the run
    report prints it beside the §3.2 screen's dropped units.
    """
    periods = tuple(int(period) for period in periods)
    record = premise.premise_record.iloc[0]
    cluster = record.get("cluster_id")
    cluster = "" if cluster is None or pd.isna(cluster) else str(cluster).strip()

    carrier = reference.carrier.set_index("carrier_id")
    connected = sorted({str(c) for c in premise.premise_connection["carrier_id"]})

    windows: list[ExportWindow] = []
    refused: list[ExportRefusal] = []
    for carrier_id in connected:
        if carrier_id not in carrier.index:
            continue
        if bool(carrier.loc[carrier_id, "may_export"]) is not True:
            continue

        priced, missing = _export_price_cover(reference, carrier_id, periods)
        if priced is None:
            refused.append(ExportRefusal(
                carrier_id,
                "no export_price and no co2_transport_tariff at "
                + (", ".join(str(period) for period in missing) if missing else "any period")
                + "; an unpriced export is free disposal (§5.2)",
            ))
            continue

        capacity = export_capacity(
            premise.premise_connection,
            carrier_id,
            str(carrier.loc[carrier_id, "denominator_kind"]),
        )
        network = EXPORT_NETWORK.get(carrier_id, "")
        if not network:
            windows.append(ExportWindow(carrier_id, periods, "", capacity))
            continue
        if not cluster or cluster == "none":
            refused.append(ExportRefusal(
                carrier_id,
                f"the premise states no cluster, so §3.7 marks {network} unavailable "
                "(C9, beyond the cluster radius)",
            ))
            continue
        available = _available_periods(reference, network, cluster, periods)
        windows.append(ExportWindow(carrier_id, available, network, capacity))
    return tuple(windows), tuple(refused)


def export_capacity(
    connection: pd.DataFrame, carrier_id: str, denominator_kind: str
) -> float | None:
    """The PJ/yr a premise's connections can export of an energy carrier, or ``None``.

    The sum over the carrier's ``premise_connection`` rows of ``export_capacity`` (MW) times
    :data:`PJ_PER_MW_YEAR`. **A blank is 0**: a connection states the export it allows, and
    one that states none allows none. ``None`` (no cap) only where the carrier is not
    measured in energy, since a capacity in MW cannot bound a mass flow such as
    ``co2_captured``.
    """
    if denominator_kind != "energy":
        return None
    rows = connection[connection["carrier_id"].astype(str) == carrier_id]
    values = pd.to_numeric(rows["export_capacity"], errors="coerce").fillna(0.0)
    return float(values.sum()) * PJ_PER_MW_YEAR


def _export_price_cover(
    reference: ReferenceTables, carrier_id: str, periods: Sequence[int]
) -> tuple[str | None, tuple[int, ...]]:
    """The first :data:`EXPORT_PRICE_PARAMETERS` series covering every period, and the gaps.

    Completeness, not presence — the same test the §3.2 screen applies to ``import_price``.
    Where no series is complete the returned gap list is the **shortest** one, because that
    is the series closest to being usable and so the one worth reporting.
    """
    parameters = reference.scenario_parameters
    shortest: tuple[int, ...] = tuple(int(period) for period in periods)
    for parameter_id in EXPORT_PRICE_PARAMETERS:
        rows = parameters[
            (parameters["parameter_id"] == parameter_id)
            & (parameters["carrier_id"] == carrier_id)
        ]
        covered = {
            int(period) for period in rows["period"] if not pd.isna(period)
        }
        missing = tuple(period for period in periods if period not in covered)
        if not missing:
            return parameter_id, ()
        if len(missing) < len(shortest):
            shortest = missing
    return None, shortest


def _available_periods(
    reference: ReferenceTables, network: str, cluster: str, periods: Sequence[int]
) -> tuple[int, ...]:
    """C9: the periods §3.7 marks ``network`` available at ``cluster``.

    A period with no row is **unavailable**. §3.7 makes ``available`` required, so a gap is
    an absent statement rather than a permissive one, and reading it the other way would
    turn a missing row into an open pipeline.
    """
    rows = reference.infrastructure_scenario
    rows = rows[(rows["carrier"] == network) & (rows["cluster_id"] == cluster)]
    available = {
        int(period)
        for period, flag in zip(rows["period"], rows["available"], strict=True)
        if not pd.isna(period) and bool(flag) is True
    }
    return tuple(period for period in periods if period in available)
