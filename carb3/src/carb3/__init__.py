"""CaRB3 site energy system — the pre-M2 demonstration slice.

A least-cost industrial decarbonisation pathway over three synthetic premises, built on the
real reference tables under ``docs/notes/data/``. The specification is the live
implementation spec §5; the build is planned in ``docs/notes/21_mvp_slice_implementation_plan.md``.

The modules, in the order a premise passes through them. Each has one subject, and imports
only run downwards in this list. ``tests/test_package.py`` holds the list, so adding a module
is a deliberate edit there (plan §5.1 first fixed the package at five files; the cap was
lifted on 2026-12-05, when ``build.py`` had reached 2,489 lines).

Vocabulary and reading
    ``schema``
        The ``unit_input_output`` role names, spelled once.
    ``cells``
        Reading one table cell: what counts as blank, and never a silent zero.
    ``load``
        Reference + premise tables -> typed frames; the §3.2 admission screen.
    ``lookups``
        One premise's rows in a reference table.

The model sets
    ``survival``
        D11 (existing plant has an age) survival function, computed before the LP.
    ``duties``
        Q: the minimal A2 and the duty scale index.
    ``eligibility``
        U_q via the three-table join; C10 (the grade cascade) widening; ``earliest_year`` /
        ``max_share`` / ``min_duty``; the recovery-unit size screen.
    ``export``
        Which carriers a premise may export, when, and how much (C9).
    ``sets``
        ``ModelSets`` and ``build_sets``, which assembles it; D16 and released supply.
    ``diagnose``
        The two §5.2 pre-solve checks: unservable duties and the start-year shortfall.

The model as data
    ``parameters``
        The period axis, unit parameters, carrier facts and scenario series.
    ``balance``
        The dispatch columns and the C8 (carrier balance) coefficients, with A6's fuel CO₂.
    ``capture``
        Capture trains and their hosts (C14).
    ``inputs``
        ``ModelInputs``: the three above, derived once, read by both the LP and the ledger.
    ``screen``
        The premise screen: units that can never run here leave before the LP is built.

The LP and its answer
    ``variables``
        The LP's variable names, and one object to hold them.
    ``cap_tracing``
        C13 (a cap is not routed through a consumer).
    ``build``
        Variables, C1 (duty satisfaction) to C5 (no building in the start year), C8, C14
        and the objective.
    ``solve``
        HiGHS, the solver status, and the row-by-row check of the solution.
    ``ledger``
        Cost by term, carrier mix, dispatch, build, disposal, unit flow -> parquet.

``carb3.__main__`` is the entry point — ``python -m carb3``, or ``make carb3-run`` — and holds
no model code, only the order the stages run in and the run report §5.2 and §5.3 ask to be
printed. ``carb3.report`` turns the ledger's parquet into a page and imports nothing from the
modules above.
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
