"""GeoParquet IO: schema validation, determinism, GeoParquet 1.1 bbox covering (task 3)."""

import json

import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq
import pytest
from shapely.geometry import box

from ukis import io, schemas
from ukis.manifest import TierError


@pytest.fixture
def work_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("UKIS_WORK_DIR", str(tmp_path / "work"))
    return tmp_path / "work"


def _buildings():
    columns = schemas.TABLES["osm_buildings"].column_names
    rows = []
    for i, (x, levels, height) in enumerate([(0, 2, 9.5), (500, None, None), (100, 1, 12.0)]):
        row = {c: None for c in columns}
        row.update(
            building_id=f"osm:w{100 + i}", osm_id=100 + i, osm_type="way", building="industrial",
            building_levels=levels, height_tag=height, name=f"Unit {i}",
        )
        rows.append(row)
    geometry = [box(x, 0, x + 20, 30) for x, _, _ in [(0, 0, 0), (500, 0, 0), (100, 0, 0)]]
    return gpd.GeoDataFrame(pd.DataFrame(rows), geometry=geometry, crs="EPSG:27700")


def test_roundtrip_preserves_schema(work_dir):
    frame = _buildings()
    path = io.write_table(frame, "osm_buildings", "open")
    back = io.read_table("osm_buildings", "open")
    assert path.exists()
    assert list(back.columns) == schemas.TABLES["osm_buildings"].column_names + ["geometry"]
    assert back.crs.to_epsg() == 27700
    back = back.set_index("building_id").sort_index()
    assert back.loc["osm:w100", "building_levels"] == 2
    assert pd.isna(back.loc["osm:w101", "building_levels"])
    assert back.loc["osm:w102", "height_tag"] == 12.0
    assert back.loc["osm:w101"].geometry.equals(box(500, 0, 520, 30))
    arrow = pq.read_schema(path)
    assert str(arrow.field("building_levels").type) == "int32"
    assert str(arrow.field("osm_id").type) == "int64"


def test_write_is_deterministic(work_dir):
    first = io.write_table(_buildings(), "osm_buildings", "open").read_bytes()
    shuffled = _buildings().sample(frac=1, random_state=3)
    second = io.write_table(shuffled, "osm_buildings", "open").read_bytes()
    assert first == second


def test_geoparquet_metadata_has_bbox_covering(work_dir):
    path = io.write_table(_buildings(), "osm_buildings", "open")
    geo = json.loads(pq.read_schema(path).metadata[b"geo"])
    assert geo["version"] == "1.1.0"
    column = geo["columns"]["geometry"]
    assert column["encoding"] == "WKB"
    assert column["covering"]["bbox"]["xmin"] == ["bbox", "xmin"]
    assert column["crs"]["id"]["code"] == 27700
    # GeoPandas reads it back as a GeoDataFrame without help.
    assert gpd.read_parquet(path).crs.to_epsg() == 27700


def test_wrong_columns_fail_loudly(work_dir):
    frame = _buildings().drop(columns=["name"])
    with pytest.raises(schemas.SchemaError, match="missing.*name"):
        io.write_table(frame, "osm_buildings", "open")
    frame = _buildings().assign(colour="red")
    with pytest.raises(schemas.SchemaError, match="unknown.*colour"):
        io.write_table(frame, "osm_buildings", "open")


def test_bad_enum_and_duplicate_key_fail_loudly(work_dir):
    frame = _buildings()
    frame.loc[0, "osm_type"] = "node"
    with pytest.raises(schemas.SchemaError, match="osm_type"):
        io.write_table(frame, "osm_buildings", "open")
    frame = _buildings()
    frame.loc[1, "building_id"] = "osm:w100"
    with pytest.raises(schemas.SchemaError, match="duplicate key"):
        io.write_table(frame, "osm_buildings", "open")


def test_restricted_rows_refused_in_open_build(work_dir):
    columns = schemas.TABLES["records"].column_names
    row = {c: None for c in columns}
    row.update(record_id="voa:1", source="voa_rating_list_2023", licence_tier="restricted", activity_scheme="scat_pd")
    frame = pd.DataFrame([row])
    with pytest.raises(TierError):
        io.write_table(frame, "records", "open")
    assert io.write_table(frame, "records", "full").exists()


def test_exceptions_are_written_per_step(work_dir):
    dropped = pd.DataFrame(
        {"subject_id": ["b2", "b1"], "reason": ["no_geometry", "no_geometry"], "detail": ["", "empty"]}
    )
    path = io.write_exceptions("step02", dropped, "open")
    back = pd.read_parquet(path)
    assert list(back["subject_id"]) == ["b1", "b2"]
    assert path == work_dir / "exceptions" / "open" / "step02.parquet"
