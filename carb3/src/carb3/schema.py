"""The vocabulary of ``unit_input_output.role``, in one place.

Every module that reads a role compares against these names, so a role is spelled once.
They are plain strings rather than an ``Enum`` on purpose: a role is read from a CSV cell,
used as a dictionary key and written back to parquet, and it has to stay a ``str`` at each
of those steps.
"""

from __future__ import annotations

# --- roles a unit_input_output row may carry (§3.6) ---------------------------------------

#: A unit's declared product. It is the one role C8 (carrier balance) reads through z° rather
#: than through z (§5.5): a primary output is settled by C1 (duty satisfaction) where it is
#: dispatched to a duty, so these rows enter the balance only for a unit with a z° column on
#: the carrier, and then they multiply that column alone.
PRIMARY_OUTPUT_ROLE: str = "primary_output"

#: The fuel a unit burns. The §3.2 admission screen needs it priced in every period.
FUEL_INPUT_ROLE: str = "fuel_input"

#: A draw that is not the declared fuel: electricity for a fan, steam for a dryer.
AUX_INPUT_ROLE: str = "aux_input"

#: §3.6's role for an emission carrier a unit consumes. On an ``abatement`` unit the row is a
#: **capture rate**, −ν_{u,c}, a fraction of its hosts' stream (§3.6, V37); on any other unit
#: it stays kt per unit of the unit's output and enters C8 like any other draw.
EMISSION_INPUT_ROLE: str = "emission_input"

#: Heat a unit rejects, which a recovery unit may pick up.
REJECT_ROLE: str = "reject"

#: A declared process emission, in kt per unit of output (§3.6).
EMISSION_ROLE: str = "emission"

#: The roles that draw a carrier *in*. A unit's fuel bill is the union of these and its
#: declared ``unit.fuel_carrier_id`` (§3.6). A6 (the problem builder) sums over all three,
#: never over ``fuel_input`` alone: 84 rows draw a ``primary`` carrier as ``aux_input``, and
#: a secondary fuel is still a fuel.
INPUT_ROLES: frozenset[str] = frozenset({FUEL_INPUT_ROLE, AUX_INPUT_ROLE, EMISSION_INPUT_ROLE})

# --- roles the model adds; no unit_input_output row carries them ---------------------------

#: The role A6 files its derived fuel-CO₂ rows under. ``unit_input_output`` never uses it,
#: so a derived row cannot be confused with a declared ``emission`` row.
A6_ROLE: str = "emission_derived"

#: The roles that make up a host's **gross** production of an emission carrier, ι^gross (§5.3):
#: the declared ``emission`` row and A6's derived one, never net of the host's own
#: ``emission_input``. Netting would give ``tgr_blast_furnace_coke`` a negative production.
GROSS_EMISSION_ROLES: frozenset[str] = frozenset({EMISSION_ROLE, A6_ROLE})

#: The role ``unit_flow`` files a unit's output to a duty under. C1 (duty satisfaction)
#: settles it, not C8 (carrier balance), and the carrier is the one the duty is on, which C10
#: (heat grade cascade) lets differ from the unit's declared primary output: a grade-3 boiler
#: serving a grade-2 duty.
DUTY_OUTPUT_ROLE: str = "duty_output"
