"""Read and write interim tables.

Every write is validated against :mod:`ukis.schemas` and fails loudly (eng review D9):
missing or unknown columns, a type that will not cast, a value outside an enum, or a
duplicate key all raise :class:`ukis.schemas.SchemaError` naming the problem.

Tables with geometry are written as GeoParquet 1.1: WKB geometry in EPSG:27700 plus a
``bbox`` covering column, rows sorted by Hilbert distance and then by key. Every write is
byte-identical for the same rows in any order (03 §2 principle 5).

An ``open`` build refuses any row whose ``licence_tier`` is ``restricted`` (eng review D6).
"""

from __future__ import annotations

import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
from pyproj import CRS

from ukis import paths
from ukis.manifest import TierError
from ukis.schemas import EXCEPTIONS, TABLES, SchemaError, Table

WORKING_CRS = CRS.from_epsg(27700)
_WRITE_OPTIONS = dict(compression="zstd", compression_level=3, row_group_size=100_000, write_statistics=True)
_HILBERT_LEVEL = 16


def _check_columns(frame: pd.DataFrame, table: Table) -> None:
    present = [c for c in frame.columns if c != "geometry"]
    missing = [c for c in table.column_names if c not in present]
    unknown = [c for c in present if c not in table.column_names]
    if missing:
        raise SchemaError(f"{table.name}: missing column(s) {', '.join(missing)}")
    if unknown:
        raise SchemaError(f"{table.name}: unknown column(s) {', '.join(unknown)}")
    if table.geometry and "geometry" not in frame.columns:
        raise SchemaError(f"{table.name}: missing column(s) geometry")
    if not table.geometry and "geometry" in frame.columns:
        raise SchemaError(f"{table.name}: unknown column(s) geometry")


def _check_values(frame: pd.DataFrame, table: Table) -> None:
    for column, allowed in table.enums.items():
        values = frame[column].dropna()
        bad = sorted(set(values) - set(allowed))
        if bad:
            raise SchemaError(f"{table.name}.{column}: value(s) {bad} not in {list(allowed)}")
    for column in table.key:
        if frame[column].isna().any():
            raise SchemaError(f"{table.name}: key column {column} has nulls")
    duplicated = frame.duplicated(subset=list(table.key), keep=False)
    if duplicated.any():
        example = frame.loc[duplicated, list(table.key)].iloc[0].tolist()
        raise SchemaError(f"{table.name}: duplicate key {example}")


def _to_arrow(frame: pd.DataFrame, table: Table) -> pa.Table:
    plain = frame[table.column_names].copy()
    for name, kind in table.columns:
        if pa.types.is_integer(kind):
            plain[name] = plain[name].astype("Int64")
        plain[name] = plain[name].astype(object).where(plain[name].notna(), None)
    try:
        return pa.Table.from_pandas(plain, schema=table.arrow_schema, preserve_index=False)
    except (pa.ArrowInvalid, pa.ArrowTypeError, TypeError, ValueError) as exc:
        raise SchemaError(f"{table.name}: {exc}") from exc


def _sort(frame: pd.DataFrame, table: Table) -> pd.DataFrame:
    order = list(table.key)
    if table.geometry:
        series = gpd.GeoSeries(frame.geometry, crs=WORKING_CRS)
        frame = frame.assign(_hilbert=series.hilbert_distance(level=_HILBERT_LEVEL).to_numpy())
        order = ["_hilbert", *order]
    frame = frame.sort_values(order, kind="mergesort").reset_index(drop=True)
    return frame.drop(columns=["_hilbert"], errors="ignore")


def _geo_metadata(geometry: np.ndarray) -> dict:
    types = sorted({shapely.get_type_id(g) for g in geometry if g is not None})
    names = {0: "Point", 1: "LineString", 3: "Polygon", 4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon", 7: "GeometryCollection"}
    bounds = shapely.total_bounds(geometry)
    return {
        "version": "1.1.0",
        "primary_column": "geometry",
        "columns": {
            "geometry": {
                "encoding": "WKB",
                "geometry_types": [names[t] for t in types],
                "crs": WORKING_CRS.to_json_dict(),
                "bbox": [float(b) for b in bounds],
                "covering": {
                    "bbox": {
                        "xmin": ["bbox", "xmin"],
                        "ymin": ["bbox", "ymin"],
                        "xmax": ["bbox", "xmax"],
                        "ymax": ["bbox", "ymax"],
                    }
                },
            }
        },
    }


def _geometry_columns(frame: gpd.GeoDataFrame) -> tuple[pa.Array, pa.Array, dict]:
    if frame.crs is None or CRS(frame.crs) != WORKING_CRS:
        raise SchemaError(f"geometry must be in EPSG:27700, not {frame.crs}")
    geometry = frame.geometry.to_numpy()
    if any(g is None or g.is_empty for g in geometry):
        raise SchemaError("geometry has null or empty values; send those rows to write_exceptions")
    wkb = pa.array(shapely.to_wkb(geometry, output_dimension=2), type=pa.binary())
    bounds = shapely.bounds(geometry)
    bbox = pa.StructArray.from_arrays(
        [pa.array(bounds[:, i], type=pa.float64()) for i in range(4)],
        names=["xmin", "ymin", "xmax", "ymax"],
    )
    return wkb, bbox, _geo_metadata(geometry)


def _write(arrow: pa.Table, path, geo: dict | None = None) -> None:
    metadata = {b"ukis": json.dumps({"format": 1}).encode()}
    if geo is not None:
        metadata[b"geo"] = json.dumps(geo, sort_keys=True).encode()
    arrow = arrow.replace_schema_metadata(metadata)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    pq.write_table(arrow, tmp, **_WRITE_OPTIONS)
    tmp.replace(path)


def write_table(frame: pd.DataFrame, name: str, tier: str):
    """Validate ``frame`` against table ``name`` and write it to ``interim/<tier>/<name>.parquet``."""
    table = TABLES[name]
    _check_columns(frame, table)
    if tier == "open" and "licence_tier" in table.column_names and (frame["licence_tier"] == "restricted").any():
        raise TierError(f"{name}: restricted rows cannot be written by an open build")
    _check_values(frame, table)
    frame = _sort(frame, table)
    arrow = _to_arrow(frame, table)
    geo = None
    if table.geometry:
        wkb, bbox, geo = _geometry_columns(gpd.GeoDataFrame(frame, geometry="geometry"))
        arrow = arrow.append_column("geometry", wkb).append_column("bbox", bbox)
    path = paths.interim_dir(tier) / f"{name}.parquet"
    _write(arrow, path, geo)
    return path


def read_table(name: str, tier: str) -> pd.DataFrame:
    """Read an interim table; geometry tables come back as GeoDataFrames without ``bbox``."""
    table = TABLES[name]
    path = paths.interim_dir(tier) / f"{name}.parquet"
    if table.geometry:
        return gpd.read_parquet(path).drop(columns=["bbox"], errors="ignore")
    return pq.read_table(path).to_pandas()


def write_exceptions(step: str, frame: pd.DataFrame, tier: str):
    """Write the rows a step could not use to ``exceptions/<tier>/<step>.parquet`` (eng review D9)."""
    _check_columns(frame, EXCEPTIONS)
    frame = frame.sort_values(["subject_id", "reason", "detail"], kind="mergesort").reset_index(drop=True)
    arrow = _to_arrow(frame, EXCEPTIONS)
    path = paths.exceptions_dir(tier) / f"{step}.parquet"
    _write(arrow, path)
    return path
