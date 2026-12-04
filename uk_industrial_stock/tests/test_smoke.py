"""The CLI exists and names its three subcommands."""

import pytest

from ukis.cli import main


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for command in ("fetch", "run", "validate"):
        assert command in out


def test_sockets_are_blocked():
    """conftest.py blocks the network for the whole suite (eng review D12)."""
    import socket

    with pytest.raises(RuntimeError, match="network is blocked"):
        socket.create_connection(("example.com", 80), timeout=1)
