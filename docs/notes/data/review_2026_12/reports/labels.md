# Lane `labels` (LBL) report, 2026-12-07

## Answer first
Labels, enums and keys are in good shape: no enum breach except the documented `EN` duty family, no `NA` or whitespace, no non-ASCII keys, no duplicate primary keys in 16 tables, and every foreign key resolves (activity, process triple, unit, carrier, option). `make data-check` passed 35 blocking checks first, and I report only what it misses. The defects are in `references.csv`, in documentation counts, in provenance format, and a handful of labels. I read no source and fetched nothing, so `references_new.csv` is header-only and there is no `blocked_urls.txt`.

## Coverage
All CSVs in scope (21 tables) plus the five `README*.md` and the CLAUDE.md "Data caveats" counts. Scripts: `scripts/scan.py` (enums, formats, ranges) and `scripts/make_findings.py`. I did every brief item 1 to 6.

Rows scanned: unit 148, carrier 57, unit_input_output 477, unit_eligibility 3,676, activity_default_unit 564, duty_profile 538, energy_share 489, register 375, load_shape 370, scenario_parameters 162, infrastructure 189, options library 134, process options 1,105, option_unit 165, lineage 397, bill of materials 24, abatement host 37, both crosswalks, coverage notes, challenges. `duty_scale_index.csv` is header-only by design.

## Findings: 35 (P0 0, P1 3, P2 32)
By type: other 14, duplicate_reference 11, label_error 6, unsourced_value 2, orphan_reference 1, unit_or_basis_error 1. Action: 9 `fix`, 21 `flag`, 5 `question` (several flags are really owner questions, marked in notes).

## The five that matter most
1. **LBL-001, LBL-002, LBL-003.** Three `references.csv` rows are mis-parsed because of unquoted commas: `CARB3_SPEC_IMPL` (cited by about 3,000 eligibility rows) and `CARB3_WE_FOODDRINK` are field-shifted, and `ONS_YBGB` (the GDP deflator behind every price-year conversion) parses to 10 fields. `CARB3_WE_FOODDRINK` also duplicates `CARB3_WE_FOOD`. A ref lookup by column returns the wrong title and URL for them.
2. **LBL-031.** 597 of 1,105 rows in `process_decarbonisation_options.csv` cite only "engineering judgement"; 36 of them are rated `high`.
3. **LBL-032.** 103 `activity_process_energy_share.csv` rows have no `[REF_ID]`, 74 of them rated `medium`. These size duties.
4. **LBL-021.** `unit_bill_of_materials.csv` leaves `capex_share` blank on 22 of 24 rows and lifetimes blank on 6, though spec 3.5.2 requires all three, so V20 (c) cannot check battery replacement.
5. **LBL-026 to LBL-030.** Documentation counts are stale: `README_activity_process_tables.md` says 79 references (345), tiers 129/301/58 (128/303/58) and Cement Works 7 processes (9); `README_decarbonisation_options.md` says 270 references (345).

## What I checked and found correct
- **CLAUDE.md "Data caveats" counts: all reproduced.** 148 units; 15 blank `capex`, 13 `lifetime`, 15 `fixed_opex`, 13 each for availability and capacity factor; 25 units with no input-output row; 37 distinct plus 3 fuel-without-row = 40; 50 eligibility rows reach them; 3,676 rows over 114 units and 55 activities; 142 blank `process_id`; 15 `may_import` carriers, only 4 fully priced; 1,287 rows over 33 units (1,294 over 41 with `aux_input`). Hit rate 12 of 12.
- `README_spec_tables.md` row counts: 15 of 15 tables match (including 477, 3,676, 564, 538, 162, 189, 37, 24, 165, 397, 370, 57, 148). Its 248 fallback / 4 high / 474 assumed / 72 REF figures also match.
- `README_duty_profile.md`: 538 rows, 375 keys, 301 single-duty and 74 multi-duty processes, 507 default rows all match.
- `README.md`: 397 rows and 22 columns, 57 biomass technologies, 55 crosswalk rows, 9 blank codes, 43 populated sectors, 17 sectors all match.
- `scenario_parameters.csv`: one unit string per `parameter_id` (16 `ef_` series in kt per PJ, prices £m per PJ, `carbon_price` £ per t, tariff £m per Mt); the spec says 16 `ef_` series, and there are 16.
- Names against ids: `unit_name` agrees with `fuel_carrier_id` on all 148 units except the id-suffix cases in LBL-016; `grade_label` agrees with `grade_rank`; drying bands carry the heat bands' labels (V34 (h)).
- Settled designs not re-raised: `grade_out` 4 over a rank-3 output carrier on 15 steam units (note 20 item 25), EN as a unit-only family.

## Findings by table
references.csv 15, unit 4, README_activity_process_tables 4, decarbonisation_options_library 3, activity_process_register 3, README_decarbonisation_options 1, unit_bill_of_materials 1, process_decarbonisation_options 1, activity_process_energy_share 1, activity_default_unit 1, unit_input_output 1. The authoritative list is findings.csv.

## Spot-check hit rate
Provenance against table named, without fetching: scanned all rows for a `[REF_ID]` not in `references.csv`: 0 missing across 14 tables (the one `[TRL]` hit is a quotation inside `battery_electric_nrmm`'s `trl_basis`). No row cites a cost table for a non-cost value that I could see. Contents of sources were not read, per the brief.

## Gaps
- Not checked: that every `duty_share` sums to 1 per process (the `data-check` blocking set covers it; `default_share` and `energy_share` sums I verified).
- 12 orphan ids are cited nowhere; 21 are cited in plain text without brackets (LBL-015 and LBL-016).

## Questions for the owner
1. Rename `kiln_dry_oil` and `ccs_amine_hvc_biomass`, whose suffixes disagree with their fuel (LBL-017)? Cheap to leave.
2. Should `unit.duty_family` stay on generators and hybrids (21 cells)? The spec says blank, spec 787 says otherwise (LBL-020).
3. `heat_pump_spc_air` has `grade_in_max` 0; blank, or is 0 a meaning (LBL-019)?
4. TRL scale: cap at 9 or keep the IEA 11-point values (LBL-025)?
5. Keep the 36 lowercase `ref_id`s or rename to UPPER_SNAKE (LBL-004)?

## For other lanes
- Units lane: `unit_bill_of_materials.csv` costs; `kiln_dry_oil` naming; `heat_pump_spc_air` `grade_in_max`.
- Duty and options lanes: the 597 "engineering judgement" rows and 103 unsourced energy-share rows.
- Coordinator: apply the `material_handling` to `materials_handling` rename (LBL-022) in all eight tables in one commit, then `make data-check`.
