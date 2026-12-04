"""Every interim table's columns, types, key and allowed values.

This is the contract between the parallel lanes (docs/04_implementation_plan.md, "Interim
schemas"). A change here is its own small PR, made before any lane depends on it.

Geometry is not listed as a column: tables with ``geometry`` set carry a ``geometry`` column
in EPSG:27700, written as GeoParquet 1.1 by :mod:`ukis.io`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pyarrow as pa

STR = pa.string()
F64 = pa.float64()
I32 = pa.int32()
I64 = pa.int64()
STR_LIST = pa.list_(pa.string())

# --- enums -------------------------------------------------------------------------------

LICENCE_TIERS = ("open", "restricted")
FOOTPRINT_SOURCES = ("osm", "os_openmap_local", "overture", "microsoft")
NATIONS = ("England", "Wales", "Scotland", "Northern Ireland")
GEO_LEVELS = ("lsoa21", "dz22", "dz21_ni")
ACTIVITY_SCHEMES = ("scat_pd", "nace", "sic", "fsa", "epc_type", "naei_sector")
LANDUSE_KINDS = ("industrial", "quarry", "works")
SITE_SOURCES = ("osm_landuse", "inspire", "installation")
HEIGHT_SOURCES = ("lidar_ea", "lidar_wales", "lidar_scotland", "lidar_ni", "osm_tag", "modelled", "none")
SUBJECT_KINDS = ("building", "premise")
# 03 §3.2, the output enums.
CARBE_GROUPS = ("FA_A", "FA_B", "FA_C", "FA_D", "FA_E", "FA_F", "FA_O", "unknown")
GIA_SOURCES = ("voa", "epc", "geometric")
STOREYS_SOURCES = ("osm_tag", "height_rule", "epc", "assumed_single")
ENERGY_METHODS = ("reported_site", "epc", "group_benchmark", "calibrated")
ENERGY_UNCERTAINTY = ("low", "medium", "high")


class SchemaError(ValueError):
    """A frame does not match its table's schema. The message names what is wrong."""


@dataclass(frozen=True)
class Table:
    name: str
    key: tuple[str, ...]
    columns: tuple[tuple[str, pa.DataType], ...]
    geometry: bool = False
    enums: dict[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def column_names(self) -> list[str]:
        return [name for name, _ in self.columns]

    @property
    def arrow_schema(self) -> pa.Schema:
        return pa.schema([pa.field(name, kind) for name, kind in self.columns])


OSM_TAGS: tuple[tuple[str, pa.DataType], ...] = (
    ("building", STR),
    ("building_levels", I32),
    ("height_tag", F64),
    ("name", STR),
    ("operator", STR),
    ("addr_housenumber", STR),
    ("addr_street", STR),
    ("addr_postcode", STR),
    ("industrial", STR),
    ("man_made", STR),
    ("craft", STR),
    ("product", STR),
)

_TABLES = [
    Table(
        "osm_buildings",
        key=("building_id",),
        columns=(("building_id", STR), ("osm_id", I64), ("osm_type", STR), *OSM_TAGS),
        geometry=True,
        enums={"osm_type": ("way", "relation")},
    ),
    Table(
        "osm_landuse",
        key=("landuse_id",),
        columns=(("landuse_id", STR), ("kind", STR), ("name", STR), ("operator", STR)),
        geometry=True,
        enums={"kind": LANDUSE_KINDS},
    ),
    Table("osm_pois", key=("poi_id",), columns=(("poi_id", STR), *OSM_TAGS), geometry=True),
    Table(
        "footprints",
        key=("building_id",),
        columns=(
            ("building_id", STR),
            ("footprint_source", STR),
            ("footprint_area_m2", F64),
            ("scu_id", STR),
            *OSM_TAGS,
        ),
        geometry=True,
        enums={"footprint_source": FOOTPRINT_SOURCES},
    ),
    Table(
        "uprn_spine",
        key=("uprn",),
        columns=(
            ("uprn", I64),
            ("x", F64),
            ("y", F64),
            ("toid", STR),
            ("toid_x", F64),
            ("toid_y", F64),
            ("oa_code", STR),
            ("lsoa_code", STR),
            ("msoa_code", STR),
            ("lad_code", STR),
            ("postcode", STR),
        ),
    ),
    Table(
        "building_geo",
        key=("building_id",),
        columns=(
            ("building_id", STR),
            ("oa_code", STR),
            ("lsoa_code", STR),
            ("msoa_code", STR),
            ("lad_code", STR),
            ("nation", STR),
            ("geo_level", STR),
        ),
        enums={"nation": NATIONS, "geo_level": GEO_LEVELS},
    ),
    Table(
        "records",
        key=("record_id",),
        columns=(
            ("record_id", STR),
            ("source", STR),
            ("source_ref", STR),
            ("licence_tier", STR),
            ("name", STR),
            ("address_line", STR),
            ("housenumber", STR),
            ("street", STR),
            ("town", STR),
            ("postcode", STR),
            ("uprn", I64),
            ("x", F64),
            ("y", F64),
            ("activity_scheme", STR),
            ("activity_code", STR),
            ("activity_text", STR),
            ("floor_area_m2", F64),
            ("floor_area_basis", STR),
            ("employees", I64),
            ("co2_t", F64),
            ("data_year", I32),
        ),
        enums={"licence_tier": LICENCE_TIERS, "activity_scheme": ACTIVITY_SCHEMES},
    ),
    Table(
        "installations",
        key=("installation_id",),
        columns=(
            ("installation_id", STR),
            ("x", F64),
            ("y", F64),
            ("name", STR),
            ("operator", STR),
            ("postcode", STR),
            ("nace_code", STR),
            ("sector", STR),
            ("co2_t", F64),
            ("member_record_ids", STR_LIST),
        ),
    ),
    Table(
        "sites",
        key=("site_id",),
        columns=(("site_id", STR), ("site_source", STR), ("name", STR), ("installation_id", STR)),
        geometry=True,
        enums={"site_source": SITE_SOURCES},
    ),
    Table(
        "premises",
        key=("premise_id",),
        columns=(
            ("premise_id", STR),
            ("record_ids", STR_LIST),
            ("source_tier", STR),
            ("carb3_activity_code", STR),
            ("floor_area_m2", F64),
            ("floor_area_source", STR),
            ("postcode", STR),
        ),
        enums={"source_tier": LICENCE_TIERS},
    ),
    Table(
        "area_activity_counts",
        key=("msoa_code", "sic_code", "size_band"),
        columns=(
            ("msoa_code", STR),
            ("sic_code", STR),
            ("size_band", STR),
            ("count", I64),
            ("data_year", I32),
        ),
    ),
    Table(
        "building_premise",
        key=("building_id", "premise_id"),
        columns=(
            ("building_id", STR),
            ("premise_id", STR),
            ("link_method", STR),
            ("link_score", F64),
            ("area_share", F64),
        ),
    ),
    Table(
        "evidence",
        key=("subject_id", "source", "source_ref"),
        columns=(
            ("subject_id", STR),
            ("source", STR),
            ("source_ref", STR),
            ("subject_kind", STR),
            ("raw_value", STR),
            ("carbe_class", STR),
            ("carbe_group", STR),
            ("carb3_activity_code", STR),
            ("weight", F64),
        ),
        enums={"subject_kind": SUBJECT_KINDS, "carbe_group": CARBE_GROUPS},
    ),
    Table(
        "heights",
        key=("building_id",),
        columns=(
            ("building_id", STR),
            ("height_p50_m", F64),
            ("height_p90_m", F64),
            ("height_max_m", F64),
            ("height_source", STR),
            ("lidar_year", I32),
            ("pixel_count", I64),
        ),
        enums={"height_source": HEIGHT_SOURCES},
    ),
]

TABLES: dict[str, Table] = {t.name: t for t in _TABLES}

EXCEPTIONS = Table(
    "exceptions",
    key=("subject_id", "reason"),
    columns=(("subject_id", STR), ("reason", STR), ("detail", STR)),
)
