"""The package imports and holds exactly the modules ``conftest.MODULE_NAMES`` lists."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import carb3
from conftest import MODULE_NAMES


def test_package_version() -> None:
    assert carb3.__version__


def test_every_listed_module_imports() -> None:
    for name in MODULE_NAMES:
        assert importlib.import_module(f"carb3.{name}") is not None


def test_no_unlisted_module() -> None:
    """A new module is a deliberate edit to ``MODULE_NAMES``, not a side effect of a refactor.

    ``__main__`` is not listed: it is ``python -m carb3``, the entry point, and it holds no
    model code — argument parsing, the order the stages run in, and the run report §5.2 and
    §5.3 ask to be printed. Dunder modules are excluded by name rather than listed, so
    adding ``carb3/another.py`` still fails this.
    """
    package_dir = Path(carb3.__file__).parent
    modules = {
        path.stem
        for path in package_dir.glob("*.py")
        if not path.stem.startswith("__")
    }
    assert modules == set(MODULE_NAMES)


def test_imports_only_run_downwards() -> None:
    """A module imports only the modules listed before it, so the package has no cycles.

    The order of ``MODULE_NAMES`` is the order a premise passes through the model. A module
    that reached for a later one would be reading something that depends on its own output.
    """
    package_dir = Path(carb3.__file__).parent
    position = {name: index for index, name in enumerate(MODULE_NAMES)}
    for name in MODULE_NAMES:
        tree = ast.parse((package_dir / f"{name}.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if node.module == "carb3":
                imported = [alias.name for alias in node.names]
            elif node.module.startswith("carb3."):
                imported = [node.module.split(".")[1]]
            else:
                continue
            for other in imported:
                assert position[other] < position[name], f"{name} imports {other}"


def test_the_entry_point_is_runnable() -> None:
    """``python -m carb3`` needs a ``__main__`` with a ``main`` that returns an exit code."""
    entry = importlib.import_module("carb3.__main__")
    assert callable(entry.main)
    assert entry.DEFAULT_PREMISES == ("mvp-minimal", "mvp-dairy", "mvp-cement")
