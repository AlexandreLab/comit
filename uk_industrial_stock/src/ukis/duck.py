"""DuckDB connections with the spatial extension loaded from a local directory.

The extension is installed once into ``$UKIS_DATA_ROOT/duckdb_ext`` by ``make ukis-setup``
(the root ``ukis`` target runs it before pytest), so tests never need the network for it
(outside voice O5).
"""

from __future__ import annotations

import sys

import duckdb

from ukis.paths import duckdb_extension_dir


def connect(database: str = ":memory:") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(database)
    con.execute(f"SET extension_directory = '{duckdb_extension_dir()}'")
    con.execute("SET autoinstall_known_extensions = false")
    con.execute("LOAD spatial")
    return con


def install() -> None:
    target = duckdb_extension_dir()
    target.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET extension_directory = '{target}'")
    con.execute("INSTALL spatial")
    con.execute("LOAD spatial")
    print(f"duckdb spatial extension ready in {target}")


if __name__ == "__main__" and sys.argv[1:] == ["install"]:
    install()
