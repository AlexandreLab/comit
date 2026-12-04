"""Source configs and the fetcher.

Each source is one TOML file in ``config/sources/``. ``fetch`` downloads a source into
``$UKIS_DATA_ROOT/raw/<id>/<vintage>/`` and records every file's size and SHA-256 in
``$UKIS_DATA_ROOT/raw/manifest.lock.json``. It is all or nothing (eng review D11): files land
in ``raw/.partial/`` first, are checked, and the directory is renamed into place in one step,
so an interrupted download leaves no vintage behind. A per-source lock file stops two
worktrees fetching the same source at once (eng review D7). Steps read only vintages that
the lock lists.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import tempfile
import tomllib
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ukis import paths

TIERS = ("open", "restricted", "excluded")
METHODS = ("http", "os_downloads", "manual")
OS_DOWNLOADS_API = "https://api.os.uk/downloads/v1/products"

#: ``downloader(url, dest)`` writes ``url`` to ``dest`` and returns the size the server
#: announced (``Content-Length``), or ``None`` when it announced none.
Downloader = Callable[[str, Path], "int | None"]


class FetchError(RuntimeError):
    """A download failed a check; nothing was kept."""


class ManualSource(RuntimeError):
    """The source has no scripted download; the message says where to get it."""


class TierError(RuntimeError):
    """A source's licence tier is not allowed in this build."""


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    publisher: str
    licence: str
    tier: str
    url: str
    method: str
    vintage: str = "auto"
    download_url: str | None = None
    filename: str | None = None
    product: str | None = None
    format: str | None = None
    areas: tuple[str, ...] = ()
    file_contains: str | None = None
    notes: str = ""
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class RemoteFile:
    url: str
    name: str
    size: int | None = None
    md5: str | None = None


def load_source(path: Path) -> Source:
    data = tomllib.loads(path.read_text())
    known = {f for f in Source.__dataclass_fields__ if f not in ("id", "extra")}
    extra = {k: v for k, v in data.items() if k not in known}
    kwargs = {k: v for k, v in data.items() if k in known}
    if "areas" in kwargs:
        kwargs["areas"] = tuple(kwargs["areas"])
    source = Source(id=path.stem, extra=extra, **kwargs)
    if source.tier not in TIERS:
        raise ValueError(f"{path}: tier {source.tier!r} is not one of {TIERS}")
    if source.method not in METHODS:
        raise ValueError(f"{path}: method {source.method!r} is not one of {METHODS}")
    return source


def load_sources(directory: Path | None = None) -> dict[str, Source]:
    directory = directory or paths.SOURCES_DIR
    return {p.stem: load_source(p) for p in sorted(directory.glob("*.toml"))}


def require_tier(build_tier: str, source: Source) -> None:
    """Refuse a source this build may not load (eng review D6).

    ``open`` builds load open sources only; ``full`` builds also load restricted ones;
    nothing loads an excluded source.
    """
    allowed = {"open": ("open",), "full": ("open", "restricted")}[build_tier]
    if source.tier not in allowed:
        raise TierError(
            f"source {source.id!r} has tier {source.tier!r}; a {build_tier!r} build "
            f"loads only {', '.join(allowed)}"
        )


# --- the lock file ---------------------------------------------------------------------


def read_lock() -> dict:
    path = paths.manifest_lock_path()
    return json.loads(path.read_text()) if path.exists() else {"sources": {}}


def _write_lock(data: dict) -> None:
    path = paths.manifest_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


@contextmanager
def _file_lock(name: str):
    locks = paths.raw_dir() / ".locks"
    locks.mkdir(parents=True, exist_ok=True)
    with open(locks / f"{name}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def latest_vintage_dir(source_id: str) -> Path:
    """The newest vintage of a source that the lock lists. Stray directories are ignored."""
    vintages = read_lock()["sources"].get(source_id, {})
    if not vintages:
        raise FileNotFoundError(f"source {source_id!r} has no locked vintage; run `ukis fetch {source_id}`")
    return paths.raw_dir() / source_id / max(vintages)


# --- fetching --------------------------------------------------------------------------


def _http_download(url: str, dest: Path) -> int | None:
    import requests

    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        announced = response.headers.get("Content-Length")
        with open(dest, "wb") as out:
            for chunk in response.iter_content(chunk_size=1 << 20):
                out.write(chunk)
    return int(announced) if announced else None


def _os_resolve(source: Source) -> list[RemoteFile]:
    import requests

    listing = requests.get(f"{OS_DOWNLOADS_API}/{source.product}/downloads", timeout=60)
    listing.raise_for_status()
    files = [
        RemoteFile(url=item["url"], name=item["fileName"], size=item.get("size"), md5=item.get("md5"))
        for item in listing.json()
        if item["format"] == source.format
        and item["area"] in source.areas
        and (source.file_contains is None or source.file_contains in item["fileName"])
    ]
    if not files:
        raise FetchError(f"{source.id}: the OS listing has no {source.format} file for {source.areas}")
    return sorted(files, key=lambda f: f.name)


def remote_files(source: Source, os_resolver: Callable[[Source], list[RemoteFile]] | None = None) -> list[RemoteFile]:
    if source.method == "manual":
        raise ManualSource(
            f"{source.id} ({source.name}) has no scripted download. Get it from {source.url} "
            f"then run `ukis register {source.id} <file>...` to place it in the raw store. "
            f"{source.notes}".strip()
        )
    if source.method == "http":
        return [RemoteFile(url=source.download_url, name=source.filename)]
    return (os_resolver or _os_resolve)(source)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _md5(path: Path) -> str:
    digest = hashlib.md5()  # noqa: S324 - matching the publisher's checksum, not security
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _resolve_vintage(source: Source, vintage: str | None) -> str:
    if vintage:
        return vintage
    return source.vintage if source.vintage != "auto" else datetime.now(UTC).strftime("%Y-%m-%d")


def fetch(
    source: Source | str,
    *,
    downloader: Downloader | None = None,
    os_resolver: Callable[[Source], list[RemoteFile]] | None = None,
) -> list[Path]:
    """Download ``source`` if its vintage is not already locked; return the file paths."""
    if isinstance(source, str):
        source = load_sources()[source]
    return _store(
        source,
        _resolve_vintage(source, None),
        lambda: remote_files(source, os_resolver),
        downloader or _http_download,
    )


def _copy_local(url: str, dest: Path) -> int | None:
    shutil.copyfile(Path(url.removeprefix("file://")), dest)
    return None


def register(source: Source | str, files: list[Path], *, vintage: str | None = None) -> list[Path]:
    """Place files downloaded by hand (a manual source) into the raw store, through the lock.

    The files are copied, not moved, and go through the same atomic, checksummed path as a
    download, so a manual source is read exactly like a fetched one.
    """
    if isinstance(source, str):
        source = load_sources()[source]
    remotes = [RemoteFile(url=f"file://{Path(f).resolve()}", name=Path(f).name) for f in files]
    return _store(source, _resolve_vintage(source, vintage), lambda: remotes, _copy_local)


def _store(
    source: Source,
    vintage: str,
    resolve: Callable[[], list[RemoteFile]],
    downloader: Downloader,
) -> list[Path]:
    target = paths.raw_dir() / source.id / vintage

    with _file_lock(source.id):
        locked = read_lock()["sources"].get(source.id, {}).get(vintage)
        if locked and target.is_dir():
            return [target / f["name"] for f in locked["files"]]
        if target.exists():
            raise FetchError(f"{target} exists but is not in the lock; move it aside before fetching")

        files = resolve()
        partial_root = paths.raw_dir() / ".partial"
        partial_root.mkdir(parents=True, exist_ok=True)
        partial = Path(tempfile.mkdtemp(prefix=f"{source.id}-", dir=partial_root))
        try:
            records = []
            for remote in files:
                dest = partial / remote.name
                announced = downloader(remote.url, dest)
                size = dest.stat().st_size
                expected = remote.size if remote.size is not None else announced
                if expected is not None and size != expected:
                    raise FetchError(f"{source.id}/{remote.name}: size {size} bytes, expected {expected}")
                if remote.md5 and _md5(dest) != remote.md5:
                    raise FetchError(f"{source.id}/{remote.name}: md5 does not match the publisher's")
                records.append({"name": remote.name, "url": remote.url, "size": size, "sha256": _sha256(dest)})
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(partial, target)
        except BaseException:
            shutil.rmtree(partial, ignore_errors=True)
            raise

        # Still inside the source lock, so no other fetch of this source can see the
        # directory before its lock entry exists.
        with _file_lock("_manifest"):
            lock = read_lock()
            lock["sources"].setdefault(source.id, {})[vintage] = {
                "retrieved": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "licence": source.licence,
                "tier": source.tier,
                "files": records,
            }
            _write_lock(lock)
    return [target / r["name"] for r in records]
