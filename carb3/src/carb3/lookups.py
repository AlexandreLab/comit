"""Row lookups on one premise, shared by duty derivation and eligibility.

Each answers one question about a premise by reading one table: which activity and process
set it has, which processes are valid in a year, which duty-profile rows a process carries,
and which ``unit_eligibility`` rows name it.
"""

from __future__ import annotations

import pandas as pd

from carb3.load import PremiseTables, ReferenceTables


def activity_and_set(
    reference: ReferenceTables, premise: PremiseTables
) -> tuple[str, str]:
    """The premise's ``carb3_activity`` and the process set that applies (§3.1, §3.2)."""
    record = premise.premise_record.iloc[0]
    activity = str(record["carb3_activity"])
    register = reference.activity_process_register
    rows = register[register["carb3_activity"] == activity]
    declared = record.get("process_set_id")
    if pd.isna(declared) or not str(declared):
        defaults = rows[rows["is_default"].fillna(False)]
        return activity, str(defaults["process_set_id"].iloc[0])
    return activity, str(declared)


def processes_at(premise: PremiseTables, data_year: int) -> pd.DataFrame:
    """The §3.10 rows valid at the base year.

    §3.10's completeness rule reads the rows valid at a given year as the premise's whole
    process list for that year, so an interval that closed before the base year — plant the
    site no longer has — contributes no duty.
    """
    detail = premise.premise_process_detail
    if detail.empty:
        return detail
    started = detail["valid_from_year"] <= data_year
    not_ended = detail["valid_to_year"].isna() | (detail["valid_to_year"] >= data_year)
    return detail[started & not_ended]


def duty_profile_for(
    reference: ReferenceTables, activity: str, set_id: str, process_id: str
) -> pd.DataFrame:
    """The duty rows of one process, with §3.3's inheritance from the default set.

    A non-default set need not restate every row; where a process is absent from it the
    default set's rows apply.
    """
    profile = reference.activity_process_duty_profile
    rows = profile[
        (profile["carb3_activity"] == activity)
        & (profile["process_set_id"] == set_id)
        & (profile["process_id"] == process_id)
    ]
    if not rows.empty or set_id == "default":
        return rows
    return profile[
        (profile["carb3_activity"] == activity)
        & (profile["process_set_id"] == "default")
        & (profile["process_id"] == process_id)
    ]


def eligibility_rows(
    reference: ReferenceTables, carb3_activity: str, process_id: str
) -> pd.DataFrame:
    """The eligibility rows reaching one process, most specific first.

    **The documented rule for the 142 blank-``process_id`` rows** (plan §10): a blank
    ``process_id`` is *activity-level supply* and reaches every process of that activity. It
    is not a wildcard over the whole table — the ``carb3_activity`` still binds — and what
    stops it reaching a duty it should not is the carrier and grade test in
    :func:`carb3.eligibility.eligible_units`, not the key. Where a unit is named by both an exact-process row
    and an activity-level row, the exact row is the more specific statement and its
    constraint columns win; ``drop_duplicates`` on the sorted frame is what picks it.
    """
    elig = reference.unit_eligibility
    rows = elig[elig["carb3_activity"] == carb3_activity].copy()
    exact = rows["process_id"] == process_id
    activity_level = rows["process_id"].isna() | (rows["process_id"] == "")
    rows = rows[exact | activity_level].copy()
    rows["_specific"] = (rows["process_id"] != process_id).map({False: 0, True: 1})
    return rows.sort_values("_specific", kind="stable").drop_duplicates("unit_id")
