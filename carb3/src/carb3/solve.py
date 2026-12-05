"""Solving the built model with HiGHS, and checking the solution row by row.

A non-optimal status is a reported outcome, not an exception (§5.2): :func:`solve` returns
a :class:`SolveResult` whose ``solution`` is ``None``, and the caller decides what to print.
"""

from __future__ import annotations

import time
import warnings
from dataclasses import dataclass

import linopy
import numpy as np
import xarray as xr


@dataclass(frozen=True)
class SolverSettings:
    """The pinned HiGHS settings from ``[tool.carb3]``.

    Cement worked example §12: HiGHS, version pinned in ``pyproject.toml``, presolve on,
    single-threaded, so V10 (determinism) can hold across machines. That example's §12 lexicographic
    tie-break over ``(unit_id, carrier_id, role)`` is deliberately out — note 21 §6.2 defers
    ``MF-45`` and ``MF-74`` to M2 and leaves degenerate optima visible.
    """

    solver: str = "highs"
    presolve: str = "on"
    threads: int = 1


@dataclass(frozen=True)
class SolveResult:
    """What the solve returned, including a non-optimal status (§5.2).

    A non-optimal status is reported and printed, never raised.
    """

    status: str
    termination_condition: str
    objective: float | None
    solution: xr.Dataset | None
    n_variables: int
    n_constraints: int
    wall_clock_seconds: float


@dataclass(frozen=True)
class RowViolation:
    """One constraint row that the returned solution does not satisfy."""

    constraint: str
    #: The row's coordinates, e.g. carrier and period for a C8 node.
    coords: tuple[object, ...]
    residual: float


def solve(model: linopy.Model, settings: SolverSettings = SolverSettings()) -> SolveResult:
    """Solve with the pinned HiGHS settings, reporting a non-optimal status rather than
    raising (§5.2). Counts and solve time are recorded, which starts the G1 measurement."""
    n_variables = model.nvars
    n_constraints = model.ncons
    started = time.perf_counter()
    try:
        status, condition = model.solve(
            solver_name=settings.solver,
            presolve=settings.presolve,
            threads=settings.threads,
            # HiGHS' own log, suppressed so the run report below is the output. This is a
            # logging choice, not one of the three settings the cement worked example's §12 pins for determinism.
            output_flag=False,
            progress=False,
        )
    except Exception as error:  # noqa: BLE001 - a solver failure is reported, never raised
        elapsed = time.perf_counter() - started
        print(
            f"carb3: solve failed after {elapsed:.3f}s — {type(error).__name__}: {error}; "
            f"{n_variables} variables, {n_constraints} constraints"
        )
        return SolveResult(
            status="error",
            termination_condition=type(error).__name__,
            objective=None,
            solution=None,
            n_variables=n_variables,
            n_constraints=n_constraints,
            wall_clock_seconds=elapsed,
        )
    elapsed = time.perf_counter() - started

    optimal = condition == "optimal"
    objective = None
    solution = None
    if optimal:
        objective = float(model.objective.value)
        with warnings.catch_warnings():
            # linopy merges every variable into one Dataset here, and z, n, a, e, m and d
            # sit on four different dimensions by design, so the outer join it warns about
            # is the intended shape rather than a coordinate mismatch to fix.
            warnings.filterwarnings(
                "ignore", message="Coordinates across variables not equal"
            )
            solution = model.solution
    print(
        f"carb3: status={status} termination={condition} "
        f"variables={n_variables} constraints={n_constraints} "
        f"wall_clock={elapsed:.3f}s "
        + (f"objective={objective:.6g}" if objective is not None else "objective=none")
    )
    if not optimal:
        # §5.2: infeasibility is an expected outcome, not an error. It is reported here and
        # the caller reads the status; nothing is raised and no pathway is reported.
        print(
            f"carb3: the solve did not reach an optimum ({condition}); no pathway is "
            "reported. Run the pre-solve unservable-duty diagnosis for the likely cause"
        )
    return SolveResult(
        status=status,
        termination_condition=condition,
        objective=objective,
        solution=solution,
        n_variables=n_variables,
        n_constraints=n_constraints,
        wall_clock_seconds=elapsed,
    )


def check_constraint_rows(
    model: linopy.Model, result: SolveResult, tolerance: float = 1e-6
) -> tuple[RowViolation, ...]:
    """Multiply the built matrix by the returned solution and verify every row independently
    of the solver (§5.4). C8 must close at every carrier node in every period.

    The point is that nothing here asks the solver whether it was right. ``A`` and ``b`` come
    from the built model, the solution vector comes back from HiGHS, and the residual is
    computed here — so a carrier node that does not balance is caught even when the solver
    reports ``optimal``.
    """
    if result.solution is None:
        raise ValueError(
            "check_constraint_rows needs a solved model; the result carries no solution "
            f"(status={result.status!r}, termination={result.termination_condition!r})"
        )
    matrices = model.matrices
    residuals = np.asarray(matrices.A @ matrices.sol) - np.asarray(matrices.b)
    sense = np.asarray(matrices.sense)
    labels = np.asarray(matrices.clabels)
    rows = _constraint_rows(model)

    violations: list[RowViolation] = []
    for label, direction, residual in zip(labels, sense, residuals, strict=True):
        if direction == "=":
            violated = abs(residual) > tolerance
        elif direction == "<":
            violated = residual > tolerance
        else:
            violated = residual < -tolerance
        if violated:
            name, coords = rows.get(int(label), ("<unknown>", ()))
            violations.append(
                RowViolation(constraint=name, coords=coords, residual=float(residual))
            )
    return tuple(violations)


def _constraint_rows(model: linopy.Model) -> dict[int, tuple[str, tuple[object, ...]]]:
    """Constraint label → (name, coordinates), so a violated row names itself."""
    rows: dict[int, tuple[str, tuple[object, ...]]] = {}
    for name in model.constraints:
        labels = model.constraints[name].labels
        series = labels.to_series()
        for coords, label in series.items():
            if int(label) < 0:
                continue
            rows[int(label)] = (
                name,
                tuple(coords) if isinstance(coords, tuple) else (coords,),
            )
    return rows
