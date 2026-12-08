# Verification lane `vf_prices`: report

61 proposed fixes checked (49 prices, 9 infra, 3 refs). Verdicts are in `verdicts.csv`.

| Verdict | n |
|---|---:|
| confirmed | 57 |
| corrected | 1 |
| rejected | 3 |
| unverifiable | 0 |

## Rejections

- **INF-022, INF-023, INF-024** (battery_2h/4h/8h `component_lifetime` 15 to 20): the column was misread. In DEA storage datasheet v0011, sheet "180 Lithium Ion Battery", row 18, the 2025 cell (D18) is **15**, 2030 is 20, 2035 is 25, and 30 applies only from 2040. The 2020 cell is blank. On the finding's own basis (2025 vintage), the source supports the current value of 15.

## Correction

- **REFS-003**: the fix is right, but its `proposed_value` was an instruction rather than a pasteable value. `corrected_value` now holds the full `references.csv:326` line with the note field quoted. It parses to 7 fields.

## How I checked

- **Prices (PR-001 to PR-052)**
  - I downloaded the October 2026 Green Book data tables, the HM Treasury September 2026 deflators and the Green Book 2026 PDF into `downloads/`. All three are byte-identical to the prices lane's copies.
  - I read them with my own stdlib xlsx reader (`scripts/xlsx_dump.py`) and recomputed all 48 rebased rows (`scripts/recompute.py`). Every quoted raw figure and every proposed value reproduces.
  - The gov.uk content API confirms both publication dates: the Green Book revision on 28 Oct 2026, and the tables page update on 2 Nov 2026.
  - Paragraph 6.54 of the PDF says 3.00% for years 1 to 30.
- **Grid emission factors (PR-039 to PR-052)**
  - I fetched the 2023 workbook from a Wayback snapshot of the old URL. The current values were transcribed correctly from it, so the change is a genuine DESNZ revision of Table 1, not a correction of an earlier misreading.
  - The workbook's change note mentions only formatting and deflators, which undersells this revision.
- **Infra**
  - Every quote checks out against the gov.uk CCUS collection, the Equinor FID page, the CMA/SAU Viking case, the Budget 2026 HTML and the hydrogen policy statement.
  - I read the DEA datasheet by cell reference.
  - I re-did the BoM arithmetic against `unit.csv`.
- **Refs**: I parsed each current and proposed line with `csv.reader`.

## Paired changes the coordinator needs (not in this list)

- **New references.** These ref_ids must be added in the same commit, or the `[REF_ID] citations resolve` check fails:
  - `GB_SUPP_TABLES_2026_PR`, `HMT_GDP_DEFL_SEP26_PR` and `HMT_GREEN_BOOK_OCT26_PR` (prices `references_new.csv`)
  - `NEP_FID_2024_INF`, `VIKING_SAU_2026_INF`, `BUDGET_2026_INF` and `DEA_STORAGE_2026_INF` (infra `references_new.csv`)
- **PR-046 to PR-048** (P2, `ef_electricity_lrmf` at 2021, 2025 and 2030): I checked these against the same column and they are correct. Apply them with PR-049 to PR-052 so the whole series cites one edition.
- **INF-020 and INF-021**: `unit.csv:135` `pv_battery_2h` capex has to move from 0.8 to 1.3084/1.5 = 0.87227. Spec §3.5.1 says `unit.capex` must contain the battery replacement.
- **INF-001 and INF-002**: these fix only the 2030 rows. The 2021 and 2025 rows carry the same wrong provenance, and the 2035 to 2050 rows wait on INF-003 (an owner decision).
- **INF-025**: `replacements_in_life` stays blank on the six thermal-store rows. The packages' `unit.csv` lifetime is blank, so the count cannot be derived yet.

## Knock-on (listed per row in `verdicts.csv`)

- **Generated file**: `carb3/data/reference_mvp/scenario_parameters.csv` and `infrastructure_scenario.csv` are generated and must be regenerated.
- **Pinned objectives**: they sit in `carb3/tests/test_integration.py:1008-1010` and `carb3/README.md:87-89, 217-219`. Any change to import, export or carbon prices, or to the discount rate, moves them.
- **Worked examples**: the cement and food-and-drink examples quote the carbon price series, the 3.5% rate and its annuity factor 0.054371332, and `humber` opening in 2030.

## Patterns of error

- **Column offset when reading a datasheet by eye.** The DEA Li-ion row has a blank 2020 cell, and the reviewer shifted every value one column left. Read by cell reference.
- **Dates for collection pages.** The CCUS collection page's "updated 27 Oct 2026" is not what the content API reports (2025-04-08). The quotes are still present, so this does not change a verdict.
- **Instructions in `proposed_value` instead of the value itself** (REFS-003). Values entered as instructions cannot be applied mechanically.
- **`current_value` transcribed with an en dash where the file has an em dash** (REFS-001 and REFS-002). A string match on `current_value` will miss. Match by `ref_id` instead.
