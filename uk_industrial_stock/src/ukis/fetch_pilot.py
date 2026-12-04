"""Fetch every source the pilot names in ``config/pilot.toml`` (``make fetch-pilot``).

Scripted sources are downloaded once into ``$UKIS_DATA_ROOT/raw`` (eng review D7). Manual
sources are listed with where to get them, and the command exits 3 if any are still missing,
so a lane never starts on a half-filled data root by mistake.
"""

from __future__ import annotations

import sys
import tomllib

from ukis import paths
from ukis.manifest import ManualSource, fetch, read_lock


def main() -> int:
    pilot = tomllib.loads((paths.CONFIG_DIR / "pilot.toml").read_text())
    missing = []
    for source_id in pilot["sources"]:
        try:
            for path in fetch(source_id):
                print(f"ok      {source_id}: {path}")
        except ManualSource as exc:
            if source_id in read_lock()["sources"]:
                print(f"ok      {source_id}: manual, already recorded in the lock")
            else:
                missing.append(source_id)
                print(f"manual  {exc}")
    if missing:
        print(f"\n{len(missing)} manual source(s) still to place: {', '.join(missing)}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
