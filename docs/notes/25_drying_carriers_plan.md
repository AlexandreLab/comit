# Drying gets its own carriers: the plan

> **Status (2026-12-05):** Built 2026-12-05, PR #106 (commit b0a6fba). The plan below is as written on 2026-12-04: its `file:line` citations are as at `dc3855e`, before the build edited or deleted that code, and two counts changed in the build (97 eligibility rows deleted, not 88, and 22 candidate-set removals, not 11; see "As built" after section 3).

*Written 2026-12-04. Raised by Alexandre the same day, while asking what `duty_family` is
for. Measured on `fork/main` at `dc3855e`. Reviewed 2026-12-04 by an engineering review against
the spec, the data and the code, and by an independent reviewer; the findings are folded in
(30 more dead eligibility rows, the checks that replace the two rules, the validator's
direction tests, the test inventory, and the alternative that was weighed). The review record
is at the foot of this note.*

## In plain terms

A drying duty needs hot air in contact with the product. A boiler or a hot-water heat pump
delivers its heat in water or steam and cannot serve it. Today the model cannot see that
difference, because a drying duty sits on the same heat carriers as hot water and steam: a
carrier is a temperature band and says nothing about what carries the heat.

Two hand-written rules paper over the gap:

1. **A drying duty takes dryer units only.** Written in spec §3.5.1 and applied in
   `carb3/src/carb3/sets.py:1141`, after `resistance_heater_lt`, a hot-water unit, took the
   `mvp-dairy` spray dryer.
2. **A dryer never releases its heat to the carrier balance.** Written in spec §5.2 and
   applied in `sets.py:1545-1560`, so that a gas dryer's hot air cannot feed a steam coil.

This plan gives drying its own four carriers, in a third grade family beside heat and
cooling. Both rules then follow from the data: only a unit whose output is a drying carrier
can serve a drying duty, and no unit consumes a drying carrier, so nothing can be fed from
one. The two rules are deleted from the spec and the code.

**Expected effect on the three premises: none.** The rules already restrict the model in
exactly this way there, so they should solve to the same objectives. Task 4 checks that.
Elsewhere one thing changes on purpose: 11 eligibility rows let a dryer serve a hot-water or
process-heat duty today, and they stop (section 1).

**What it does not do.** It does not remove `duty_family`. The eligibility join still needs
the family to keep a furnace off a hot-water duty (§3.5.1's table). Section 6 says what is
left.

## 1. What the model does today

| | Today | Where |
|---|---|---|
| Drying duties | 20 rows of `activity_process_duty_profile.csv`, family `DRY`, on four heat bands: `heat_lt60` 1, `heat_60_100` 6, `heat_100_150` 4, `heat_150_400` 9 | 17 processes at 17 activities |
| Dryer units | 8 of `unit.csv`'s 148, family `DRY`: `dryer_direct_biomass`, `dryer_direct_coal`, `dryer_direct_gas`, `dryer_direct_hydrogen`, `dryer_direct_lpg`, `dryer_electric` (all `grade_out` 4), `dryer_steam` (3), `dryer_heat_pump` (2) | |
| Their outputs | 8 `primary_output` rows of `unit_input_output.csv`: six on `heat_150_400`, `dryer_steam` on `heat_100_150`, `dryer_heat_pump` on `heat_60_100` | |
| What a dryer draws from a heat band | One row: `dryer_steam` takes `heat_150_400` as `aux_input` | |
| Rule 1 | A `DRY` duty takes `DRY` units only | spec §3.5.1; `sets.py:1141`, `sets.py:1156-1169`; `validate_carb3_data.py:1084-1087` |
| Rule 2 | A `DRY` unit has no release variable $z^{\circ}$ | spec §5.2; `sets.py:1545-1560` |

**Why the rules exist.** `unit_eligibility` is keyed by process, with no carrier column. A row
offering a unit at a drying process offers it to every duty there, and C10 (the grade
cascade) refuses a unit only on temperature. So a hot-water unit whose grade reaches the duty
is admitted unless something else stops it.

**58 eligibility rows are refused by rule 1 today.** They offer a non-dryer unit at a process
whose only duty is drying. All 58 carry `provenance` `bref`, so they came from the
decarbonisation-options join, not from the family join:

| Unit | Family | Rows |
|---|---|---|
| `resistance_heater_lt` | `LTH` | 11 |
| `furnace_ht_elec` | `HTH` | 9 |
| `boiler_lt_biomethane` | `LTH` | 7 |
| `chp_biomethane_ccgt` | `STM` | 7 |
| `furnace_ht_hydrogen` | `HTH` | 7 |
| `heat_pump_lt_reject` | `LTH` | 5 |
| `heat_pump_ht` | `STM` | 4 |
| `heat_pump_lt_air` | `LTH` | 3 |
| `boiler_lt_biomass` | `LTH` | 2 |
| `boiler_spc_biomass` | `SPC` | 2 |
| `generic_process_elec` | `OTH` | 1 |

Four more rows offer a non-dryer unit at `paint_shop` (Motor Vehicle Works), the one drying
process that also carries a second duty, `MOT` on `motive_power`. Those rows may serve that
duty and are not affected.

**30 rows have the mirror-image fault, and nothing refuses them today.** They offer a dryer at
a process with no drying duty: `dryer_direct_hydrogen` 23 and `dryer_electric` 7, all `bref`.
By the duties at the process: `HTH` only 13, `MOT` and `PHEAT` 5, `MOT` only 4, `LTH` only 3,
`PHEAT` only 2, `MOT` and `STM` 2, `MOT` and `SPC` 1. The 23 hydrogen dryers at kilns and
furnaces read as a hydrogen fuel-switch option joined to the wrong unit. **11 of the 30 reach
a non-drying heat duty by grade, so a dryer can serve hot water or process heat there now**:
two at Paper Mill `paper_machine_drying` (`STM`), three at Oil refinery (`PHEAT`), and one each
at Abattoir `scalding_singeing`, Aircraft works and Works `surface_treatment` (`LTH`), Factory
and Industrial NEC `process_heating` (`PHEAT`) and Shipbuilding `painting_coating` (`SPC`).
One of the 30 is at an MVP activity, `dryer_direct_hydrogen` at Cement Works
`kiln_pyroprocessing`; the kiln presents no duty (D16, an internal product is a carrier and
not a duty), so `mvp-cement` does not move.

## 2. The change

### Four carriers, one new grade family

| `carrier_id` | `grade_family` | `grade_rank` | `grade_label` |
|---|---|---|---|
| `drying_lt60` | `drying` | 1 | `<60C` |
| `drying_60_100` | `drying` | 2 | `60-100C` |
| `drying_100_150` | `drying` | 3 | `100-150C` |
| `drying_150_400` | `drying` | 4 | `150-400C` |

Every other column copies the heat band of the same rank: `carrier_kind` `intermediate`,
`is_gradeable` true, `denominator_kind` `energy`, `may_dispose` true, `may_import` and
`may_export` false. The band edges are the heat bands' edges, so §3.4's rule for splitting a
stream heated once through (the spray dryer's four segments) carries over unchanged. No
drying duty sits above 400 °C, so two heat bands have no drying counterpart.

**The cascade runs as it does for heat.** A dryer whose `grade_out` is 4 serves a drying duty
at rank 4 or below. In C10 (the grade cascade), $\omega_f = +1$ for the drying family, and
the family test $f(c^{\star}_u) = f(\text{carrier}(q))$ now does the work of rule 1.

**Names.** Neither `drying_` as a carrier prefix nor `drying` as a `grade_family` value
appears anywhere in the repository today (`grep -rIlE "dry_heat|drying_lt60|grade_family.*drying"`
returns nothing).

### What moves

- **Duties.** Each `DRY` row of the duty profile moves from `heat_<band>` to
  `drying_<band>`, the same rank. 20 rows.
- **Dryer outputs.** Each dryer's `primary_output` row moves the same way. 8 rows.
  `grade_out` keeps its number and now reads in the drying family, since §3.5 defines it "in
  the `grade_family` of its primary output".
- **`dryer_steam` is the bridge from the heat cascade.** Its `aux_input` stays on
  `heat_150_400`. It becomes a unit that takes steam-band heat and makes drying at
  `drying_100_150`, which is what a steam-coil dryer is. Any unit that can make
  `heat_150_400` can feed it through C8 (carrier balance), as now.

### What enforces it once the rules are gone

Deleting the rules swaps a guarantee in code for a convention in data, so the convention is
checked. Four checks, blocking in `validate_carb3_data.py` and the first two repeated at load
in `carb3/src/carb3/load.py`, since `carb3` can be pointed at another reference root:

1. A duty row is `DRY` if and only if its carrier is in the drying family.
2. A unit is `DRY` if and only if its `primary_output` is a drying carrier.
3. No `unit_input_output` input row names a drying carrier. This is what makes "never
   released" a checked fact.
4. Each drying carrier's `grade_label` equals the heat band's of the same rank, so the two
   ladders cannot drift apart. `rebuild_eligibility_join.py:136` compares `dryer_steam`'s
   drying rank with its heat input's rank and is right only while they are aligned.

`may_dispose` stays true on the drying carriers. §3.4 derives it from `carrier_kind`, and an
`intermediate` carrier has it.

### What is deleted

- Rule 1 from spec §3.5.1, `sets.py` and the validator.
- Rule 2 from spec §5.2 and `sets.py`.
- The `DRY` entry in §3.5.1's "served by their own family only" sentence, since the carrier
  now states it.

## 3. What it touches

Counted on `fork/main` at `dc3855e`.

| Where | Size | Change |
|---|---|---|
| `carrier.csv` | 4 new rows, 53 today | The four carriers |
| `activity_process_duty_profile.csv` | 20 of 538 rows | `carrier_id` |
| `unit_input_output.csv` | 8 of 477 rows | `carrier_id` on the dryers' outputs |
| `unit.csv` | 0 rows | Nothing: `grade_out` keeps its value |
| `unit_eligibility.csv` | 88 of 3773 rows deleted (97 as built, see below) | The 58 and the 30 of section 1 (Decision 2). 117 dryer rows at drying processes are untouched |
| `activity_default_unit.csv` | 0 rows | Keyed by process and family; names no carrier |
| `carb3/data/reference_mvp/` | regenerated | `build_reference_mvp.py` |
| `validate_carb3_data.py` | 24 `grade_family` mentions | `GRADE_FAMILIES` (457) gains `drying`. **Five lines decide the cascade direction with `== "heat"` and treat anything else as cooling** (932, 1070, 1095, 1194, 1246): they move to one helper that reads the direction from the family, or a drying unit is checked the wrong way round. A blocking V19 (no unit eligible beyond its `grade_out`) failure on the dryers' `proxy` rows would catch a miss at 1194; the other four are advisory and would be silently wrong. The family mapping at 781-784 gains a drying branch: dropping `DRY` from `HEAT_DUTY_FAMILIES` alone lets a `DRY` row on any carrier pass. The `DRY` special case at 1084-1087 goes. The four checks of section 2 and the advisory dead-row count are new |
| `docs/notes/data/build/rebuild_eligibility_join.py` | 3 mentions | Line 174 decides direction with `== "cooling"`, which is already correct for a third family. Lines 130-136 compare a unit's `grade_out` with its heat input's rank across families; correct while the ladders are aligned, which check 4 of section 2 asserts. The script has no check mode |
| `carb3/src/carb3/sets.py` | 18 mentions | Rule 1 and its helper `_is_drying_duty` go; rule 2 goes. `sets.py:1151` decides direction with `== "cooling"` and needs no change |
| `carb3/src/carb3/build.py`, `load.py` | 3 and 2 mentions | `load.py` gains checks 1 and 2 of section 2 and refuses an unknown grade family; `load.py:475` picks out cooling for the energy-closure check and needs nothing. `build.py` reads the family as a label only. `carb3/src/carb3/report/` is a package and names no heat band |
| carb3 tests | 145 lines in 8 files name one of the four heat bands that gain a drying twin: `test_build.py` 75, `test_integration.py` 31, `test_sets.py` 15, `test_load.py` 10, `test_start_year_shortfall.py` 6, `test_capture.py` 5, `test_report.py` 2, `test_ledger.py` 1 | Each is classified as a drying duty or not before anything is edited (Task 3). `test_sets.py:24-31` keys the dairy's dryer duties on heat bands. `DAIRY_G4`, the grade-4 fixture at `test_sets.py:277-285`, is a drying duty: after the move a boiler is refused there by family, so the heat-direction test needs a real heat duty at grade 4 or it passes for the wrong reason |
| Live spec | 14 `DRY`, 12 `grade_family` | §3.4's family table and grade families; §3.5.1; §5.2; C10's statement and heading ("heat and cooling"); V34 (duties are services at a grade) if it names the families |
| Food and drink worked example | 25 `DRY`; 90 lines name a dryer or drying | The largest item. The spray dryer's four duties appear in §3.2, the carrier balances and the pathway, and every heat band that mixes drying with other heat splits in two |
| Other spec documents | cement example 1, architecture 1, data migration 2 | Minor |
| `README_duty_profile.md`, `carb3/README.md`, `carb3/data/premises/README.md` | to count in Task 5 | Carrier names in duty lists. `README_duty_profile.md:162` names `_is_drying_duty`, and its lines 57 and 124-127 list the bands |

*As built (2026-12-05).* The build deleted **97** eligibility rows (3,773 to 3,676), not 88: the 58 non-dryers and the 30 dryers of section 1, plus 9 `dryer_steam` rows that the eligibility rebuild now withholds, because no drying activity has an eligible maker of `heat_150_400`. The plan did not foresee those 9. The candidate-set comparison of Task 4 check 6 found **22** removals over all 538 duty rows (the 11 live rows plus `dryer_steam` at 11 drying duties), no additions. The list of deleted rows is held in [note 20](20_reference_data_open_questions.md) item 79 only.

## 4. Decisions

Taken by Alexandre on 2026-12-04, during the review.

| Decision | Taken | What was set aside |
|---|---|---|
| The approach | **Drying carriers.** | A cheaper fix that keeps drying on the heat bands and both rules, deletes the 88 rows and adds the rule that a dryer serves drying duties only: about 5 files against about 20, for the same solved results. It leaves the medium a special case in three places. A `medium` attribute on duties and units was the third shape; it restates today's `duty_family` rule as a column and was not priced further |
| The names | **`drying_lt60` to `drying_150_400`, family `drying`.** | `dry_heat_*`, which reads as a kind of heat |
| The dead eligibility rows | **Delete all 88 (97 as built), list them by unit in a note 20 item, and add an advisory count** of rows whose unit can serve no duty at its process, in `make data-report`. | Keeping them inert, or keeping only the 58. The source options stay in `process_decarbonisation_options.csv` |
| One change or two | **One pull request.** | A second PR for the worked example and READMEs, which would leave them naming carriers the data had moved |
| What the tests must prove | **The full contract of Task 4.** | Outcome checks only |

Indirect drying is not part of this change. A coil that turns band heat into drying, as
`dryer_steam` does at 150 to 400 °C, would let a boiler, a CHP or a heat pump reach a drying
duty at a stated cost and efficiency. It needs sourced capex and efficiency for each band, and
none is in the repository. Until it exists the 58 deleted options have no route to a drying
duty; the note 20 item records that.

## 5. Tasks

### Task 1: Specification

- §3.4: the family-to-carrier table gives `DRY` its own row; `grade_family` becomes
  enum{heat, cooling, drying}; the band table gains the four carriers; the band-segment rule
  names drying carriers.
- §3.5.1: remove rule 1 and the `DRY` entry in the own-family sentence.
- §5.2: remove rule 2.
- §5.5 C10 (the grade cascade): heading and statement cover three families, with
  $\omega_f = +1$ for drying.
- §10.3: V34 (duties are services at a grade) names the three families, and gains the two
  if-and-only-if rules of section 2.
- Bump each edited section's `*Section last updated*` line, run `make docs-build`, then
  `make docs-check`.

### Task 2: Classify before editing

Run `grep -nE "heat_(lt60|60_100|100_150|150_400)"` over `carb3/tests/`, `carb3/README.md`,
`carb3/data/premises/` and the two worked examples. Mark each hit as a drying duty or not.
Only the drying hits move.

### Task 3: Data, validator, code and tests, as one change

1. `carrier.csv`: add the four rows.
2. Duty profile and `unit_input_output.csv`: move the 28 rows.
3. `unit_eligibility.csv`: delete the 88 rows. Save the list first, for the note 20 item.
4. Validator: the direction helper, `GRADE_FAMILIES`, the drying branch of the family
   mapping, the four checks of section 2, the advisory dead-row count; remove the `DRY`
   special case.
5. Code: remove rules 1 and 2 from `sets.py`; add the load checks to `load.py`.
6. Tests: see Task 4.
7. Run `python3 carb3/data/build_reference_mvp.py`, then
   `python3 docs/notes/data/build/rebuild_eligibility_join.py` followed by
   `git diff --exit-code docs/notes/data/unit_eligibility.csv`: the family rows the join
   writes must be the rows already in the file.

### Task 4: Verify (the regression contract)

**Must not change.**

1. The three objectives, to four decimals: `mvp-minimal` £37.7867m, `mvp-dairy` £139.9592m,
   `mvp-cement` £3,640.0994m. Re-measure them on `fork/main` first. A change in any of them
   means the carriers do not reproduce the rules, and the work stops until it is explained.
2. Every `DRY` row of the duty profile has dryers only in its candidate set, and at least
   one. `test_only_a_dryer_serves_a_drying_duty` (`carb3/tests/test_sets.py:245`) reads the
   carrier from the data and must pass with its logic untouched.
3. No dryer is in any released set (`test_a_dryers_hot_air_is_never_released`,
   `test_integration.py:240`). Kept, with its carriers renamed.
4. At `mvp-dairy`, `dryer_heat_pump` is a candidate on the two lower segments only and
   `dryer_direct_gas` on all four.

**Changes on purpose.**

- 20 duty rows and 8 unit outputs sit on drying carriers.
- The 11 rows of section 1 no longer let a dryer serve a non-drying heat duty.

**New checks.**

5. No dryer is in the candidate set of any non-drying duty, over the whole duty profile.
6. A candidate-set comparison over all 538 duty-profile rows, before and after: the only
   differences are the 11 known removals (22 as built: those 11 plus `dryer_steam` at 11 drying duties). This is the one check that covers the 16 drying
   processes no premise runs.
7. The validator's direction helper treats drying as heat: a grade-2 dryer does not reach a
   grade-3 drying duty, and a grade-4 dryer reaches a grade-2 one.
8. An unknown `grade_family` is refused at load, and so is a `DRY` duty on a heat band or a
   `DRY` unit with a heat-band output.
9. The advisory dead-row count is 0 after the deletion.
10. A grade-3 heat unit is still refused a grade-4 heat duty, on a duty that is heat and not
    drying.

`make check` passes.

### Task 5: Worked example, READMEs and note 20

Restate the food and drink example's drying duties and balances on the drying carriers, and
the duty lists in the three READMEs. Figures should not change; only the carrier a figure
sits on. Add the note 20 item: the 88 rows by unit, the 11 that were live, and the open
question of indirect drying.

## 6. What this plan does not settle

- **`duty_family` stays.** After this change it still does two things the carrier cannot:
  it keeps a furnace (`HTH`) off a hot-water duty at the same band, and it keys
  `activity_default_unit`. Whether to retire it is a separate question.
- **Indirect drying** (section 4) is not modelled below 150 °C.
- **Hot air for space heating.** A warm-air heater and a radiator circuit both serve an `SPC`
  duty on a heat band. This plan leaves that alone: either can serve the need.

---

## Review record, 2026-12-04

Engineering review (`/plan-eng-review`) against the live spec, `docs/notes/data/` and
`carb3/src/`, then an independent reviewer with fresh context. Codex, the usual outside
reviewer, could not run: the model the tool requests is not available on this account.

### Scope

About 20 files and no new modules. Scope accepted as it stood; one pull request.

### Two shapes compared

| | Drying carriers (chosen) | A `medium` attribute or key on eligibility |
|---|---|---|
| Rule 1, dryers only | The family test of C10 (the grade cascade), already in `sets.py:1146` | A new predicate on duty and unit |
| Rule 2, never released | Structural: no unit draws a drying carrier | Still a rule, since a band carrier would still mix the media |
| New mechanism | None; four rows and one enum value | One column on two tables and a predicate in three places |

The carriers hide both rules behind machinery that exists. The attribute hides one.

### Findings and what was done

| # | Finding | Evidence | Disposition |
|---|---|---|---|
| 1 | 30 more eligibility rows go dead, and 11 of them let a dryer serve a non-drying heat duty today | Counted from `unit_eligibility.csv` against the duty profile | Folded into section 1; all 88 deleted (decision D2) |
| 2 | Deleting the rules leaves nothing enforcing what replaces them; dropping `DRY` from `HEAT_DUTY_FAMILIES` lets a `DRY` row on any carrier pass | `validate_carb3_data.py:781-784` | Four checks added, section 2 (independent reviewer) |
| 3 | Five validator lines treat any family that is not heat as cooling; the plan said seven and misdescribed two | Lines 932, 1070, 1095, 1194, 1246 | One helper; section 3 corrected |
| 4 | The test inventory counted the wrong thing: tests key drying duties by heat-band name | `test_sets.py:24-31`, `277-285`; 145 lines in 8 files | Task 2 added; check 10 keeps a real grade-4 heat test (independent reviewer) |
| 5 | The objectives cannot see 16 of the 17 drying processes | Only `direct_heating` at Food Processing Centre is run | Check 6, a candidate-set comparison over all 538 rows (independent reviewer) |
| 6 | `rebuild_eligibility_join.py` has no check mode | No argument parser in the script | Task 3 step 7 runs it and diffs the file |
| 7 | Cost against benefit, and a second copy of the band ladder | About 20 files for no change in results | Put to Alexandre (decision D5): go ahead. Check 4 of section 2 pins the ladders together |
| 8 | `may_dispose` false was proposed for the drying carriers | §3.4 derives it from `carrier_kind` | Not taken; check 3 of section 2 does the job |
| 9 | Stale references: a script path, `report` as a package, README lines | As listed by the independent reviewer | Corrected in section 3 |

### What already exists and is reused

- The family test in `_serves` (`sets.py:1145-1153`) and the direction test at `sets.py:1151`.
- `released_supply` (`sets.py:1534`), which releases a carrier only where another unit draws it.
- `test_only_a_dryer_serves_a_drying_duty`, which becomes the main proof unchanged.
- `carb3/data/build_reference_mvp.py`, which picks up new carriers from the rows that use them.

### Test coverage

```
CODE PATHS                                               WHERE
[+] sets._serves: family test, then grade direction
  ├── [TESTED]  non-dryer refused at a drying duty        test_sets.py:245 (all DRY rows)
  ├── [TESTED]  grade-2 dryer refused above 100 C         test_sets.py:231
  ├── [GAP]     dryer refused at a non-drying heat duty   check 5
  └── [GAP]     heat grade test on a real heat duty       check 10 (DAIRY_G4 moves family)
[+] sets.released_supply: makers and drawers by carrier
  └── [TESTED]  no dryer in a released set                test_integration.py:240
[+] load: grade family and DRY consistency
  ├── [GAP]     unknown grade_family refused              check 8
  └── [GAP]     DRY duty or unit on a heat band refused   check 8
[+] validator: direction helper and new checks
  ├── [GAP]     drying uses the heat direction            check 7
  └── [GAP]     dead-row advisory count                   check 9
[+] whole reference build
  ├── [GAP]     candidate sets before and after           check 6
  └── [TESTED]  three objectives (re-run)                 Task 4 item 1
```

Six gaps, each with a check in Task 4.

### Failure modes

| Path | How it fails | Covered by | Seen as |
|---|---|---|---|
| A new dryer is added with its output left on a heat band | Released into the heat balance; serves steam duties | Section 2 check 2, validator and load | A blocking error |
| A new `DRY` duty is added on a heat band | Hot-water units take it | Section 2 check 1 | A blocking error |
| A validator direction line is missed | A dryer row reads as beyond its grade | V19 (no unit eligible beyond its `grade_out`) on `proxy` rows, and check 7 | A blocking failure at one line; silent at four without check 7 |
| The band ladders drift apart | `dryer_steam`'s grade comparison goes wrong | Section 2 check 4 | A blocking error |

No critical gap once the checks are in.

### Not in scope

- Retiring `duty_family`: it still keeps a furnace off a hot-water duty and keys `activity_default_unit`.
- Indirect drying below 150 °C: no sourced cost or efficiency.
- Re-typing the Paper Mill's `paper_machine_drying` duty, which is `STM` and loses two dryer options.

### Implementation tasks

Tasks 1 to 5 of section 5 are the list. Sequential: the data, validator, code and tests share
files and must land together.

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` | Scope & strategy | 0 | not run | none |
| Outside Review | Codex, by `/plan-eng-review` | Independent 2nd opinion | 1 | unavailable | model not available on this account |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 1 | ISSUES OPEN (mapped) | 9 issues, 0 critical gaps |
| Design Review | `/plan-design-review` | UI/UX gaps | 0 | not run | none |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | not run | none |

- **OUTSIDE COVERAGE:** Codex, plan-review phase, unavailable. An in-host reviewer with fresh context completed in its place and raised 7 findings, all folded in or answered; it does not count as outside coverage.
- **VERDICT:** ENG REVIEWED: every finding has a disposition and all five decisions are answered. Ready to implement.

NO UNRESOLVED DECISIONS
