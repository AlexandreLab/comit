"""Reading one cell of a reference or premise table.

A blank arrives as ``None``, ``NaN``, ``pd.NA`` or an empty string, depending on the column's
type and on whether a test built the frame by hand. These helpers give every module the same
answer to "is this blank?" and never turn a blank into a silent zero.
"""

from __future__ import annotations

import math

import pandas as pd


def as_float(value: object) -> float | None:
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


def as_text(value: object) -> str:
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


def as_bool(value: object) -> bool:
    """Coerce a CSV flag to a bool, whatever the loader made of it. A blank is ``False``."""
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().upper() in {"TRUE", "T", "YES", "Y", "1"}
    number = as_float(value)
    return bool(number) if number is not None else False


def is_blank(value: object) -> bool:
    """True for ``None``, ``NaN``, ``pd.NA`` and an empty or whitespace-only string."""
    return value is None or pd.isna(value) or not str(value).strip()
