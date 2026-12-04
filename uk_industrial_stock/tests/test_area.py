"""The pilot polygon: the named LADs, unioned and buffered (task 3)."""

import geopandas as gpd
import pytest
from shapely.geometry import Polygon, box

from ukis.area import AreaError, pilot_polygon


def _lads():
    return gpd.GeoDataFrame(
        {"lad_code": ["E06000012", "E06000013", "E09000001"]},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10), box(500, 500, 510, 510)],
        crs="EPSG:27700",
    )


def test_pilot_polygon_buffers_union():
    polygon = pilot_polygon(_lads(), ["E06000012", "E06000013"], buffer_m=1.0)
    assert isinstance(polygon, Polygon)
    expected = box(0, 0, 20, 10).buffer(1.0)
    assert polygon.area == pytest.approx(expected.area, rel=1e-9)
    assert not polygon.intersects(box(500, 500, 510, 510))


def test_missing_lad_fails_loudly():
    with pytest.raises(AreaError, match="E06000099"):
        pilot_polygon(_lads(), ["E06000012", "E06000099"], buffer_m=1.0)
