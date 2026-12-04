"""Source configs and the fetcher: atomic, locked, checksummed (task 2; eng review D7, D11)."""

import hashlib
import json
import threading
import time

import pytest

from ukis import manifest
from ukis.manifest import ManualSource, Source, fetch, load_sources, require_tier

ABC_SHA = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def _source(**overrides):
    fields = dict(
        id="toy",
        name="Toy source",
        publisher="Tests",
        licence="OGL-3.0",
        tier="open",
        url="https://example.org/toy",
        method="http",
        vintage="2026-01-01",
        download_url="https://example.org/toy.csv",
        filename="toy.csv",
    )
    fields.update(overrides)
    return Source(**fields)


def _writer(payload: bytes, *, content_length=None, delay=0.0, calls=None):
    def download(url, dest):
        if calls is not None:
            calls.append(url)
        time.sleep(delay)
        dest.write_bytes(payload)
        return len(payload) if content_length is None else content_length

    return download


def _lock(data_root):
    path = data_root / "raw" / "manifest.lock.json"
    return json.loads(path.read_text()) if path.exists() else {"sources": {}}


def test_every_source_has_licence_and_tier():
    sources = load_sources()
    assert len(sources) >= 20
    for source in sources.values():
        assert source.licence, source.id
        assert source.url.startswith("https://"), source.id
        assert source.tier in manifest.TIERS, source.id
        assert source.method in manifest.METHODS, source.id
        if source.method == "http":
            assert source.download_url and source.filename, source.id
        if source.method == "os_downloads":
            assert source.product and source.format and source.areas, source.id


def test_fetch_writes_new_vintage_dir_and_checksum(data_root):
    paths = fetch(_source(), downloader=_writer(b"abc"))
    target = data_root / "raw" / "toy" / "2026-01-01" / "toy.csv"
    assert paths == [target]
    assert target.read_bytes() == b"abc"
    entry = _lock(data_root)["sources"]["toy"]["2026-01-01"]
    assert entry["files"][0]["sha256"] == ABC_SHA
    assert entry["files"][0]["size"] == 3
    assert hashlib.sha256(b"abc").hexdigest() == ABC_SHA


def test_interrupted_fetch_leaves_nothing(data_root):
    def broken(url, dest):
        dest.write_bytes(b"ab")
        raise ConnectionError("dropped halfway")

    with pytest.raises(ConnectionError):
        fetch(_source(), downloader=broken)
    assert not (data_root / "raw" / "toy").exists()
    assert "toy" not in _lock(data_root)["sources"]
    assert not any((data_root / "raw" / ".partial").iterdir())

    paths = fetch(_source(), downloader=_writer(b"abc"))
    assert paths[0].read_bytes() == b"abc"


def test_size_mismatch_is_refused(data_root):
    with pytest.raises(manifest.FetchError, match="size"):
        fetch(_source(), downloader=_writer(b"abc", content_length=5))
    assert not (data_root / "raw" / "toy").exists()


def test_locked_vintage_is_not_refetched(data_root):
    fetch(_source(vintage="2026-01-01"), downloader=_writer(b"abc"))
    # Same vintage already locked: a second fetch returns it without downloading.
    calls = []
    fetch(_source(vintage="2026-01-01"), downloader=_writer(b"xyz", calls=calls))
    assert calls == []


def test_concurrent_fetch_single_dir(data_root):
    calls, results, errors = [], [], []

    def worker():
        try:
            results.append(fetch(_source(), downloader=_writer(b"abc", delay=0.2, calls=calls)))
        except Exception as exc:  # pragma: no cover - surfaced by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(calls) == 1
    assert [p.name for p in (data_root / "raw" / "toy").iterdir()] == ["2026-01-01"]
    assert list(_lock(data_root)["sources"]["toy"]) == ["2026-01-01"]
    assert results[0] == results[1]


def test_manual_source_explains_itself(data_root):
    with pytest.raises(ManualSource, match="https://example.org/toy"):
        fetch(_source(method="manual", download_url=None, filename=None))


def test_open_build_refuses_restricted():
    restricted = _source(tier="restricted")
    with pytest.raises(manifest.TierError):
        require_tier("open", restricted)
    require_tier("full", restricted)
    require_tier("open", _source())
    with pytest.raises(manifest.TierError):
        require_tier("full", _source(tier="excluded"))


def test_latest_vintage_reads_only_the_lock(data_root):
    fetch(_source(vintage="2026-01-01"), downloader=_writer(b"abc"))
    fetch(_source(vintage="2026-02-01"), downloader=_writer(b"abcd"))
    # A directory not in the lock (a stray copy) is never chosen.
    (data_root / "raw" / "toy" / "2026-03-01").mkdir()
    assert manifest.latest_vintage_dir("toy") == data_root / "raw" / "toy" / "2026-02-01"


def test_register_places_a_manual_download_through_the_lock(data_root, tmp_path):
    downloaded = tmp_path / "downloads" / "list_entries.csv"
    downloaded.parent.mkdir()
    downloaded.write_bytes(b"abc")
    manual = _source(method="manual", download_url=None, filename=None, vintage="auto")
    paths_ = manifest.register(manual, [downloaded], vintage="2023-04-01")
    target = data_root / "raw" / "toy" / "2023-04-01" / "list_entries.csv"
    assert paths_ == [target]
    assert target.read_bytes() == b"abc"
    assert downloaded.exists(), "register copies; the user's download is left alone"
    entry = _lock(data_root)["sources"]["toy"]["2023-04-01"]
    assert entry["files"][0]["sha256"] == ABC_SHA
    assert entry["files"][0]["url"].startswith("file://")
