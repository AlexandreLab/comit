"""Suite-wide rules: no test touches the network (eng review D12).

The ``slow`` marker is registered in ``pyproject.toml``; the pre-push gate runs
``pytest -m "not slow"`` and ``make ukis-all`` runs everything (eng review D18).
"""

import socket

import pytest


def _blocked(*_args, **_kwargs):
    raise RuntimeError("network is blocked in tests: use a fixture under tests/fixtures/")


@pytest.fixture(autouse=True, scope="session")
def _block_network():
    patcher = pytest.MonkeyPatch()
    patcher.setattr(socket.socket, "connect", _blocked)
    patcher.setattr(socket, "create_connection", _blocked)
    yield
    patcher.undo()


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    """Point UKIS_DATA_ROOT at a temporary directory for one test."""
    root = tmp_path / "data_root"
    root.mkdir()
    monkeypatch.setenv("UKIS_DATA_ROOT", str(root))
    return root
