"""Where things live.

Raw downloads are shared by every worktree and live outside the repo, under
``$UKIS_DATA_ROOT`` (default ``~/data/ukis``; eng review D7). Interim tables, exceptions and
outputs live inside the checkout, split by build tier so the ``open`` and ``full`` builds
never share a file (eng review D6).
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_DIR / "config"
SOURCES_DIR = CONFIG_DIR / "sources"
LOOKUPS_DIR = PROJECT_DIR / "lookups"


def data_root() -> Path:
    return Path(os.environ.get("UKIS_DATA_ROOT", Path.home() / "data" / "ukis")).expanduser()


def raw_dir() -> Path:
    return data_root() / "raw"


def manifest_lock_path() -> Path:
    return raw_dir() / "manifest.lock.json"


def duckdb_extension_dir() -> Path:
    return data_root() / "duckdb_ext"


def quackosm_cache_dir() -> Path:
    return data_root() / "cache" / "quackosm"


def work_dir() -> Path:
    """The checkout's own data folder. Overridable for tests with ``UKIS_WORK_DIR``."""
    return Path(os.environ.get("UKIS_WORK_DIR", PROJECT_DIR / "data"))


def interim_dir(tier: str) -> Path:
    return work_dir() / "interim" / tier


def exceptions_dir(tier: str) -> Path:
    return work_dir() / "exceptions" / tier


def output_dir(area: str, tier: str) -> Path:
    return work_dir() / "output" / area / tier
