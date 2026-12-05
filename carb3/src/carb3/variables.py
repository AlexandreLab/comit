"""The LP's variables: their names, the dimension each sits on, and one object to hold them.

The names are a contract. :mod:`carb3.build` declares the variables under them and
:mod:`carb3.ledger` reads the solution back by them, so each is spelled here once.
"""

from __future__ import annotations

from dataclasses import dataclass

import linopy
import pandas as pd

#: z_{u,q,t}: activity a unit dispatches to a duty, or releases to C8 on a z° column.
VAR_DISPATCH: str = "z"
#: n_{u,t}: new capacity built.
VAR_BUILT: str = "n"
#: a_{u,t}: capacity available.
VAR_CAPACITY: str = "a"
#: e_{u,t}: surviving incumbent capacity.
VAR_SURVIVING: str = "e"
#: m_{c,t}: import of a carrier.
VAR_IMPORT: str = "m"
#: d_{c,t}: disposal of a carrier.
VAR_DISPOSAL: str = "d"
#: x_{c,t}: export of a carrier.
VAR_EXPORT: str = "x"
#: z^host_{u,u',t}: the share of a host's activity whose flue gas a capture train treats.
VAR_HOST_TREATED: str = "z_host"

#: The dimension each variable is indexed on, besides ``period``.
VARIABLE_DIMENSION: dict[str, str] = {
    VAR_DISPATCH: "dispatch",
    VAR_BUILT: "unit",
    VAR_CAPACITY: "unit",
    VAR_SURVIVING: "unit",
    VAR_IMPORT: "carrier",
    VAR_DISPOSAL: "carrier",
    VAR_EXPORT: "carrier",
    VAR_HOST_TREATED: "capture",
}


@dataclass(frozen=True)
class Variables:
    """The variables of one premise's LP.

    A variable is ``None`` where the premise needs none of that kind: ``surviving`` at a
    greenfield premise, ``host_treated`` where there is no capture train. Its carrier tuple
    is then empty.
    """

    period_index: pd.Index
    dispatch: linopy.Variable
    built: linopy.Variable
    capacity: linopy.Variable
    surviving: linopy.Variable | None
    imports: linopy.Variable | None
    import_carriers: tuple[str, ...]
    disposal: linopy.Variable | None
    disposal_carriers: tuple[str, ...]
    exports: linopy.Variable | None
    export_carriers: tuple[str, ...]
    host_treated: linopy.Variable | None
    #: z_{u,t} of §5.2: a unit's dispatch summed over its columns. C2 reads it, and C8
    #: (carrier balance) scales a unit's draws, rejects and co-products by it.
    total_activity: linopy.LinearExpression
