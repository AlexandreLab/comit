"""The study area: named local authorities, unioned and buffered.

The buffer (2 km for the pilot, ``config/pilot.toml``) keeps buildings on a boundary and the
sites that straddle it; outputs are later assigned to a LAD by point in polygon.
"""

from __future__ import annotations

import geopandas as gpd
from shapely.geometry.base import BaseGeometry


class AreaError(ValueError):
    """The area cannot be built as asked."""


def pilot_polygon(lads: gpd.GeoDataFrame, lad_codes: list[str], *, buffer_m: float, code_column: str = "lad_code") -> BaseGeometry:
    """Union the LADs named in ``lad_codes`` and buffer the result by ``buffer_m`` metres."""
    if lads.crs is None or lads.crs.to_epsg() != 27700:
        raise AreaError(f"LAD boundaries must be in EPSG:27700, not {lads.crs}")
    present = set(lads[code_column])
    missing = [code for code in lad_codes if code not in present]
    if missing:
        raise AreaError(f"LAD code(s) not in the boundary file: {', '.join(missing)}")
    chosen = lads[lads[code_column].isin(lad_codes)]
    return chosen.geometry.union_all().buffer(buffer_m)
