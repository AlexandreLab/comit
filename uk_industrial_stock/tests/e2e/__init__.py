"""Expected values for the end-to-end test, one module per step (``expected_step02.py`` ...).

Each module defines ``check(scenario: dict, tier: str) -> None``, which reads that step's
tables with :func:`ukis.io.read_table` and asserts the step's values for the four named
buildings in ``tests/fixtures/area_mini/scenario.json``. One file per step, so parallel lanes
never edit the same test file (outside voice O9).
"""
