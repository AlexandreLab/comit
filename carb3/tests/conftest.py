"""Shared fixtures for the carb3 tests.

``MODULE_NAMES`` is the package's module list, and ``assert_signature`` pins the public
signatures the modules expose to each other.
"""

from __future__ import annotations

import importlib.util
import inspect
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

#: Every model module, in the order a premise passes through them (see the package
#: docstring). Plan §5.1 first fixed the package at five files; the cap was lifted on
#: 2026-12-05 so each module could hold one subject. The list is still a guard: a new module
#: has to be added here, with its place in the order, before ``test_no_unlisted_module`` passes.
MODULE_NAMES: tuple[str, ...] = (
    # vocabulary and reading
    "schema",
    "cells",
    "load",
    "lookups",
    # the model sets
    "survival",
    "duties",
    "eligibility",
    "export",
    "sets",
    "diagnose",
    # the model as data
    "parameters",
    "balance",
    "capture",
    "inputs",
    "screen",
    # the LP and its answer
    "variables",
    "cap_tracing",
    "build",
    "solve",
    "ledger",
)


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """The comit repository root, derived from this file's location."""
    return Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def reference_root(repo_root: Path) -> Path:
    """``docs/notes/data/`` — read, never written (plan §3)."""
    return repo_root / "docs" / "notes" / "data"


@pytest.fixture
def assert_signature() -> Callable[[ModuleType, str, tuple[str, ...]], None]:
    """Assert a module exposes a callable with exactly the given parameter names."""

    def _assert(module: ModuleType, name: str, parameters: tuple[str, ...]) -> None:
        member = getattr(module, name, None)
        assert member is not None, f"{module.__name__}.{name} is missing"
        assert callable(member), f"{module.__name__}.{name} is not callable"
        actual = tuple(inspect.signature(member).parameters)
        assert actual == parameters, (
            f"{module.__name__}.{name}{actual} does not match the planned "
            f"signature {parameters}"
        )

    return _assert


@pytest.fixture
def assert_not_implemented() -> Callable[[Callable[..., object]], None]:
    """Assert a scaffolded function still raises ``NotImplementedError``."""

    def _assert(func: Callable[..., object]) -> None:
        with pytest.raises(NotImplementedError):
            func()

    return _assert


@pytest.fixture(scope="session")
def validator(repo_root: Path) -> ModuleType:
    """``docs/notes/examples/validate_carb3_data.py``, loaded by path.

    The validator is stdlib-only and runs outside the carb3 environment, so it is not an
    importable package and carb3 cannot import it either.
    """
    path = repo_root / "docs" / "notes" / "examples" / "validate_carb3_data.py"
    spec = importlib.util.spec_from_file_location("validate_carb3_data", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
