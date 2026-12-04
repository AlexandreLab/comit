"""Pipeline steps and the interface every step implements.

A step is a module ``ukis.steps.<name>_<topic>`` (for example ``step02_osm``) with a
``run(ctx: Context) -> None`` function that reads raw files through ``ctx.raw`` and earlier
steps' tables through :func:`ukis.io.read_table`, and writes its own tables with
:func:`ukis.io.write_table` and its dropped rows with :func:`ukis.io.write_exceptions`.

``ctx.raw(source_id)`` returns the directory holding that source's files. In a real run it
is the latest locked vintage under ``$UKIS_DATA_ROOT/raw``; in the end-to-end test it is
``tests/fixtures/area_mini/raw/<source_id>`` (task 3b), with the same file names.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from shapely.geometry.base import BaseGeometry

#: Execution order. ``step07`` (height) runs before ``step05`` (linking) because linking
#: uses a provisional floor area from height (eng review D8). ``records`` is the record
#: loaders and the installation dedupe (tasks 9 to 11).
STEP_ORDER = ("step02", "step03", "step04", "records", "step07", "step05", "step06", "step08", "step09", "step10")


@dataclass(frozen=True)
class Context:
    tier: str
    area: BaseGeometry
    raw: Callable[[str], Path]


def _modules() -> dict[str, str]:
    found = {}
    for info in pkgutil.iter_modules(__path__):
        prefix = info.name.split("_", 1)[0]
        if prefix in STEP_ORDER:
            found[prefix] = f"{__name__}.{info.name}"
    return found


def available_steps() -> list[str]:
    """The steps implemented so far, in execution order."""
    modules = _modules()
    return [step for step in STEP_ORDER if step in modules]


def run_step(step: str, ctx: Context) -> None:
    importlib.import_module(_modules()[step]).run(ctx)
