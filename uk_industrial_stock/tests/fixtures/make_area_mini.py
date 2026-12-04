"""Write the synthetic end-to-end area ``area_mini`` (task 3b, eng review D10).

Usage: ``uv run python tests/fixtures/make_area_mini.py tests/fixtures/area_mini``

Everything here is invented. The area is 300 m by 200 m of British National Grid with 13
footprints, 30 UPRNs, 15 records and two MSOAs. Running the script twice writes identical
bytes, and ``tests/test_e2e.py`` checks the committed copy against a fresh run.

``scenario.json`` is the ground truth every step's expectations read. Raw files are written in
each source's real layout under ``raw/<source_id>/`` with the real file names, so a step reads
them through ``ctx.raw(source_id)`` exactly as it reads real data. Only layouts already
confirmed against the real files are written so far: the OSM extract, UK PRTR (header read
from the 2023 file on 2026-12-04) and the LiDAR rasters. A lane whose loader needs another
source's raw layout asks the primary session to add a writer here (outside voice O9); the
semantic content for it is already in ``scenario.json``.

The four named buildings carry the end-to-end assertions:

- ``shed_prtr``: a single-occupier cement shed with a UK PRTR facility (NACE 23.51), the same
  site in NAEI and UK ETS (the installation dedupe must merge them), and one roof-plant
  pixel 3 m above its 10 m roof.
- ``terrace_voa``: a 90 m by 20 m multi-let workshop terrace with three VOA records, which
  only the ``full`` tier may load.
- ``works_levels``: a three-storey works tagged ``building:levels=3`` at 12.5 m; one of its
  UPRN points sits 3 m outside it, so only the TOID route links it.
- ``unrecorded_shed``: a ``building=yes`` shed inside ``landuse=industrial`` with no record.
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

import numpy as np
import osmium
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import Point, box, mapping

X0, Y0 = 510000.0, 410000.0  # south-west corner, EPSG:27700
WIDTH, HEIGHT = 300, 200  # metres; also the raster size at 1 m
GROUND = 5.0  # flat terrain height for the DTM, metres
LAD = "E06000013"
MSOA_WEST, MSOA_EAST = "E02000001", "E02000002"
LSOA_WEST, LSOA_EAST = "E01000001", "E01000002"
TO_WGS84 = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)

# (building_id suffix, role, (x0, y0, x1, y1) relative to the origin, height m, OSM tags or
# None when the footprint is only in OS OpenMap Local, extra facts for scenario.json)
BUILDINGS = [
    (1, "shed_prtr", (20, 20, 80, 60), 10.0, {"building": "industrial", "name": "Humber Clinker Works"}, {}),
    (2, "terrace_voa", (100, 20, 190, 40), 7.0, {"building": "industrial", "name": "Riverside Units"}, {}),
    (3, "works_levels", (20, 100, 50, 120), 12.5, {"building": "industrial", "building:levels": "3"}, {}),
    (4, "unrecorded_shed", (100, 100, 150, 130), 9.0, {"building": "yes"}, {}),
    (5, "warehouse_epc", (220, 20, 280, 70), 11.0, {"building": "warehouse"}, {}),
    (6, "food_factory", (220, 100, 270, 140), 8.0, {"building": "industrial", "name": "Wold Dairy"}, {}),
    (7, "house_a", (210, 160, 220, 170), 6.0, {"building": "house"}, {}),
    (8, "house_b", (225, 160, 235, 170), 6.0, {"building": "house"}, {}),
    (9, "office", (160, 160, 190, 190), 9.0, {"building": "office", "building:levels": "2"}, {}),
    (10, "os_only_shed", (60, 160, 90, 180), 7.5, None, {"footprint_source": "os_openmap_local"}),
    (11, "scu_pair_west", (100, 160, 120, 180), 6.0, {"building": "industrial"}, {"scu_with": 12}),
    (12, "scu_pair_east", (120, 160, 140, 180), 6.0, {"building": "industrial"}, {"scu_with": 11}),
    (13, "hut", (190, 100, 194, 104), 3.0, {"building": "shed"}, {}),
]
LANDUSE = (0, 0, 200, 150)  # landuse=industrial, holds buildings 1 to 4 and the hut's west edge
ROOF_PLANT = (50, 40, 3.0)  # one pixel on building 1, metres above its roof

# UPRNs per building; building 3's second UPRN point lies 3 m outside it (TOID route only).
UPRNS_PER_BUILDING = {1: 1, 2: 4, 3: 2, 4: 1, 5: 4, 6: 1, 7: 1, 8: 1, 9: 10, 10: 1, 11: 2, 12: 2}


def _bid(n: int) -> str:
    return f"osm:w{1000 + n}" if BUILDINGS[n - 1][4] is not None else f"osmap:{n:04d}"


def _abs(rect):
    x0, y0, x1, y1 = rect
    return (X0 + x0, Y0 + y0, X0 + x1, Y0 + y1)


def _lonlat(x, y):
    lon, lat = TO_WGS84.transform(x, y)
    return round(lon, 7), round(lat, 7)


def _uprns():
    rows, uprn = [], 100000000001
    for n, count in UPRNS_PER_BUILDING.items():
        x0, y0, x1, y1 = _abs(BUILDINGS[n - 1][2])
        for i in range(count):
            fx = (i + 1) / (count + 1)
            x, y = x0 + fx * (x1 - x0), (y0 + y1) / 2
            if n == 3 and i == 1:
                y = y1 + 3.0  # outside the building: only the TOID route links it
            rows.append(
                {
                    "uprn": uprn,
                    "x": round(x, 2),
                    "y": round(y, 2),
                    "toid": f"osgb{5000000000000 + n}",
                    "building_id": _bid(n),
                    "point_inside_building": not (n == 3 and i == 1),
                }
            )
            uprn += 1
    return rows


def _records(uprns):
    by_building = {}
    for u in uprns:
        by_building.setdefault(u["building_id"], []).append(u["uprn"])

    def centre(n):
        x0, y0, x1, y1 = _abs(BUILDINGS[n - 1][2])
        return round((x0 + x1) / 2, 2), round((y0 + y1) / 2, 2)

    def rec(rid, source, tier, n, scheme, code, text, **extra):
        x, y = centre(n)
        row = {
            "record_id": rid, "source": source, "licence_tier": tier, "building_id": _bid(n),
            "activity_scheme": scheme, "activity_code": code, "activity_text": text,
            "x": x, "y": y, "postcode": "DN40 1AA" if n <= 4 else "DN40 2BB",
        }
        row.update(extra)
        return row

    voa = "voa_rating_list_2023"
    return [
        rec("prtr:UK_MINI_0001", "uk_prtr_2023", "open", 1, "nace", "23.51", "Manufacture of cement", employees=85, co2_t=410000.0),
        rec("naei:MINI1", "naei_point_sources_2023", "open", 1, "naei_sector", "Cement", "Humber Clinker Works", co2_t=405000.0),
        rec("ets:MINI-1", "uk_ets_allocation", "open", 1, "naei_sector", "Cement", "Humber Clinker Works"),
        rec("voa:1001", voa, "restricted", 2, "scat_pd", "096/IF3", "Workshop and premises", floor_area_m2=560.0),
        rec("voa:1002", voa, "restricted", 2, "scat_pd", "096/IF3", "Workshop and premises", floor_area_m2=575.0),
        rec("voa:1003", voa, "restricted", 2, "scat_pd", "096/IF3", "Workshop and premises", floor_area_m2=575.0),
        rec("voa:1004", voa, "restricted", 5, "scat_pd", "217/IW", "Warehouse and premises", floor_area_m2=2850.0),
        rec("voa:1005", voa, "restricted", 6, "scat_pd", "095/IF", "Factory and premises", floor_area_m2=1900.0),
        rec("voa:1006", voa, "restricted", 9, "scat_pd", "203/CO", "Offices and premises", floor_area_m2=1710.0),
        rec("epc:B8-0001", "epc_nondomestic", "open", 5, "epc_type", "B8 Storage or Distribution", "Warehouse",
            uprn=by_building[_bid(5)][0], floor_area_m2=2800.0),
        rec("epc:B2-0002", "epc_nondomestic", "open", 6, "epc_type", "B2 to B7 General Industrial and Special Industrial Groups", "Dairy",
            uprn=by_building[_bid(6)][0], floor_area_m2=1950.0),
        rec("epc:B2-0003", "epc_nondomestic", "open", 3, "epc_type", "B2 to B7 General Industrial and Special Industrial Groups", "Works",
            uprn=by_building[_bid(3)][1], floor_area_m2=1700.0),
        rec("fsa:approved:UK-MINI-001", "fsa_approved_establishments", "open", 6, "fsa", "Milk and milk products", "Wold Dairy"),
        rec("fsa:fhrs:9001", "fsa_fhrs", "open", 6, "fsa", "Manufacturers/packers", "Wold Dairy"),
        rec("fsa:fhrs:9002", "fsa_fhrs", "open", 9, "fsa", "Restaurant/Cafe/Canteen", "Office canteen"),
    ]


def _business_counts():
    # Local units by SIC 2007 and size band per MSOA (Nomis layout to be written by the records lane).
    return [
        {"msoa_code": MSOA_WEST, "sic_code": "23510", "size_band": "50-99", "count": 1},
        {"msoa_code": MSOA_WEST, "sic_code": "25620", "size_band": "0-4", "count": 10},
        {"msoa_code": MSOA_WEST, "sic_code": "10510", "size_band": "0-4", "count": 5},
        {"msoa_code": MSOA_EAST, "sic_code": "10510", "size_band": "20-49", "count": 1},
        {"msoa_code": MSOA_EAST, "sic_code": "52103", "size_band": "10-19", "count": 1},
    ]


def _geography():
    west = box(X0, Y0, X0 + 150, Y0 + HEIGHT)
    east = box(X0 + 150, Y0, X0 + WIDTH, Y0 + HEIGHT)
    return {
        "lad": {"code": LAD, "wkt": box(X0, Y0, X0 + WIDTH, Y0 + HEIGHT).wkt},
        "msoa": [{"code": MSOA_WEST, "wkt": west.wkt}, {"code": MSOA_EAST, "wkt": east.wkt}],
        "lsoa": [
            {"code": LSOA_WEST, "msoa": MSOA_WEST, "wkt": west.wkt},
            {"code": LSOA_EAST, "msoa": MSOA_EAST, "wkt": east.wkt},
        ],
    }


def write_osm(path: Path) -> None:
    """Buildings in OSM (all but the OS-only one), the landuse polygon and one POI node."""
    if path.exists():
        path.unlink()
    writer = osmium.SimpleWriter(str(path))
    node_id, way_id = 1, 1000
    try:
        def ring(rect):
            nonlocal node_id
            x0, y0, x1, y1 = _abs(rect)
            ids = []
            for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                writer.add_node(osmium.osm.mutable.Node(id=node_id, location=_lonlat(x, y), version=1))
                ids.append(node_id)
                node_id += 1
            return ids + [ids[0]]

        for n, _role, rect, _h, tags, _extra in BUILDINGS:
            if tags is None:
                continue
            writer.add_way(osmium.osm.mutable.Way(id=way_id + n, nodes=ring(rect), tags=tags, version=1))
        writer.add_way(
            osmium.osm.mutable.Way(id=2000, nodes=ring(LANDUSE), tags={"landuse": "industrial", "name": "Riverside Estate"}, version=1)
        )
        cafe_x, cafe_y = _abs(BUILDINGS[8][2])[0] + 5, _abs(BUILDINGS[8][2])[1] + 5
        writer.add_node(
            osmium.osm.mutable.Node(id=node_id, location=_lonlat(cafe_x, cafe_y), tags={"amenity": "cafe", "name": "Office canteen"}, version=1)
        )
    finally:
        writer.close()


PRTR_HEADER = [
    "NationalID", "ReportingYear", "ParentCompanyName", "FacilityName", "StreetName", "BuildingNumber", "CityName",
    "PostcodeCode", "LongitudeMeasure", "LatitudeMeasure", "RiverBasinDistrictID", "NACEMainEconomicActivityCode",
    "MainEconomicActivityName", "CompetentAuthorityPartyName", "NutsRegionID", "ConfidentialIndicator",
    "ProtectVoluntaryData", "RankingNumeric", "AnnexIActivityCode", "WasteTypeCode", "WasteTreatmentCode", "Quantity",
    "MethodBasisCode", "MethodTypeCode", "Designation", "RemarkText", "OperationHours", "TotalEmployeeQuantity",
    "MediumCode", "PollutantCode", "TotalQuantity", "AccidentalQuantity", "Name", "CountryID",
    "TotalIPPCInstallationQuantity", "WebsiteURIID",
]


def write_prtr(path: Path, record: dict) -> None:
    lon, lat = _lonlat(record["x"], record["y"])
    base = dict.fromkeys(PRTR_HEADER, "")
    base.update(
        NationalID="England_MINI0001", ReportingYear="2022", ParentCompanyName="Humber Clinker Ltd",
        FacilityName="Humber Clinker Works", StreetName="Riverside Road", BuildingNumber="--", CityName="Immingham",
        PostcodeCode=record["postcode"], LongitudeMeasure=f"{lon:.6f}", LatitudeMeasure=f"{lat:.6f}",
        NACEMainEconomicActivityCode="23.51", MainEconomicActivityName="Manufacture of cement",
        CompetentAuthorityPartyName="EA", NutsRegionID="UKE13", ConfidentialIndicator="0", ProtectVoluntaryData="0",
        RankingNumeric="1", AnnexIActivityCode="3.(c).(i)", OperationHours="8000", TotalEmployeeQuantity="85",
        MediumCode="AIR", CountryID="UK", TotalIPPCInstallationQuantity="1",
    )
    rows = [
        {**base, "PollutantCode": "CO2", "TotalQuantity": "410000000", "AccidentalQuantity": "0", "Name": "Carbon dioxide (CO2)"},
        {**base, "PollutantCode": "NOX", "TotalQuantity": "350000", "AccidentalQuantity": "0", "Name": "Nitrogen oxides (NOx/NO2)"},
    ]
    buffer = io.StringIO()
    out = csv.DictWriter(buffer, fieldnames=PRTR_HEADER, lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    path.write_text(buffer.getvalue())


def write_lidar(directory: Path) -> None:
    dtm = np.full((HEIGHT, WIDTH), GROUND, dtype="float32")
    dsm = dtm.copy()
    for _n, _role, (x0, y0, x1, y1), h, _tags, _extra in BUILDINGS:
        # Row 0 is the northern edge.
        dsm[HEIGHT - y1 : HEIGHT - y0, x0:x1] = GROUND + h
    px, py, plant = ROOF_PLANT
    dsm[HEIGHT - 1 - py, px] += plant
    transform = from_origin(X0, Y0 + HEIGHT, 1.0, 1.0)
    for name, data in (("dsm.tif", dsm), ("dtm.tif", dtm)):
        with rasterio.open(
            directory / name, "w", driver="GTiff", height=HEIGHT, width=WIDTH, count=1, dtype="float32",
            crs="EPSG:27700", transform=transform, compress="deflate", nodata=-9999.0,
        ) as dst:
            dst.write(data, 1)
            dst.update_tags(TIFFTAG_DATETIME="2026:01:01 00:00:00", TIFFTAG_SOFTWARE="make_area_mini")


def main(out: Path) -> None:
    raw = out / "raw"
    for sub in ("geofabrik_lincolnshire", "uk_prtr_2023", "ea_lidar_composite"):
        (raw / sub).mkdir(parents=True, exist_ok=True)

    uprns = _uprns()
    records = _records(uprns)
    buildings = []
    for n, role, rect, height, tags, extra in BUILDINGS:
        footprint = box(*_abs(rect))
        buildings.append(
            {
                "building_id": _bid(n), "role": role, "footprint_wkt": footprint.wkt,
                "footprint_area_m2": footprint.area, "height_m": height, "osm_tags": tags,
                "in_osm": tags is not None, "inside_landuse_industrial": box(*_abs(LANDUSE)).contains(footprint),
                "toid": f"osgb{5000000000000 + n}", "toid_point": list(footprint.centroid.coords[0]), **extra,
            }
        )
    area = box(X0, Y0, X0 + WIDTH, Y0 + HEIGHT).buffer(50, join_style="mitre")
    scenario = {
        "description": "Synthetic end-to-end area; see tests/fixtures/make_area_mini.py",
        "crs": "EPSG:27700",
        "area_wkt": area.wkt,
        "ground_m": GROUND,
        "roof_plant": {"building_id": _bid(1), "x": X0 + ROOF_PLANT[0] + 0.5, "y": Y0 + ROOF_PLANT[1] + 0.5, "above_roof_m": ROOF_PLANT[2]},
        "landuse": [{"landuse_id": "osm:w2000", "kind": "industrial", "wkt": box(*_abs(LANDUSE)).wkt}],
        "geography": _geography(),
        "buildings": buildings,
        "uprns": uprns,
        "records": records,
        "business_counts": _business_counts(),
    }
    (out / "scenario.json").write_text(json.dumps(scenario, indent=2, sort_keys=True) + "\n")
    write_osm(raw / "geofabrik_lincolnshire" / "lincolnshire-latest.osm.pbf")
    write_prtr(raw / "uk_prtr_2023" / "uk_prtr_dataset_2023.csv", records[0])
    write_lidar(raw / "ea_lidar_composite")
    # A point and polygon sanity check: every UPRN flagged inside is inside its building.
    shapes = {b["building_id"]: box(*_abs(r)) for b, (_n, _r, r, *_rest) in zip(buildings, BUILDINGS, strict=True)}
    for u in uprns:
        assert shapes[u["building_id"]].contains(Point(u["x"], u["y"])) == u["point_inside_building"], u
    _ = mapping  # kept for writers added by lanes


if __name__ == "__main__":
    main(Path(sys.argv[1]))
