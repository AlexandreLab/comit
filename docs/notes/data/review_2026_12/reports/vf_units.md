# Verification lane vf_units: report

Date: 2026-12-07. Input: `.review/vf_units/to_verify.csv`, 41 findings from units_a (10), units_b (21) and units_c (10).
Output: `.review/vf_units/verdicts.csv` (41 rows, one per finding, parses with `csv.DictReader`).

## Counts

| Verdict | Count |
|---|---|
| confirmed | 38 |
| corrected | 1 |
| rejected | 2 |
| unverifiable | 0 |

## How it was checked

- Every source with a URL was downloaded again into `.review/vf_units/downloads/` (BEIS IFS 2018, CLM BREF 2013, EuLA/Ecofys 2014, AECOM next-gen CCS TEA, Arup 2024 for DESNZ, BEIS/Mott MacDonald storage 2018), converted with `pdftotext`, and the cited table or sheet was read again. All six returned HTTP 200 and their editions and dates match what the findings claim. The ONS YBGB deflator was fetched again (release 30-09-2026).
- The COMIT workbook rows were read again with a stdlib reader (`scripts/wb.py`).
- Every conversion was worked through again. All proposed arithmetic is correct.
- Consistency: `scripts/apply.py` applies every confirmed or corrected value to a copy of `docs/notes/data/` under `.review/vf_units/sim/`, and the copied `validate_carb3_data.py` passes all 35 blocking checks. V2 (energy closure) now covers 112 units, against 110 before. The emission band covers 33 coefficients, against 37 before. The number of units with no `unit_input_output` rows falls from 25 to 23.
- Knock-on: `scripts/knock.py` greps each current value, then each hit was filtered by hand. The `knock_on` column lists what quotes or depends on each value.

## Rejections

- **UB-035** (`glass_furnace_elec` capex 33.0615 to 21.2538): BEIS's 193 GBP/kW is the gas counterfactual's cost per kWth fired. The cost table gives the electric and gas furnaces the same 193 and the same 35,000 kW reference size, and the datasheet says the capex is "equivalent to counterfactual smelters firing natural gas". The per-tonne basis that matches it is therefore the gas furnace's 1.4 MWh/t, which is the basis the current row uses. Rebasing through the electric furnace's 0.9 MWh/t mixes two bases.
- **UB-036** (`glass_furnace_elec` fixed_opex 0.57215 to 0.36781): rejected for the same reason.

## Correction

- **UB-015** (`lime_kiln_sugar_coke` electricity): the current value is too low, but 50 kWh/t is the wrong figure for this kiln. CLM BREF section 2.2.10.3 says sugar-industry lime kilns are mostly coke-fired mixed feed shaft kilns. Table 2.23 gives that kiln type 5 to 15 kWh/t, so I corrected the value to **-0.036 PJ/Mt** (the 10 kWh/t midpoint, low confidence).

## Caveats on confirmed rows (the coordinator should read these)

- **UA-001/002, chillers:** dropping COMIT's 58.32 is a judgement based on the fixed-opex ratio. No source states it. At 2.3659 the cost is about 75 GBP/kW of cooling, which is low. Keep the row PROXY/low.
- **UA-004:** the BEIS cost table says 9.00 GBP/kW/yr, but its own CL HTHP datasheet (p.93) says 4.5. Throughout, the table sets fixed opex at 2% of capex.
- **UA-003:** `heat_pump_lt_reject` supplies `heat_60_100` to the lift pump at the dairy. A 50% capex rise may flip `carb3/tests/test_integration.py:266-295`, so run `make carb3` after applying. I did not run it, because it needs the uv environment.
- **UB-001 to UB-004:** both sources give 0.785 for pure CaO on complete conversion. EuLA's footnote 47 says real emissions are somewhat lower, so 785 is an upper bound.
- **UB-012 to UB-014:** 50 kWh/t is a life-cycle inventory figure for the whole quicklime step. It sits at the top of the BREF ranges for kiln electricity alone, and EuLA's footnote 44 says not to use its electricity figures for policy decisions.
- **UB-006/008/010:** each unit keeps its COMIT `petroleum_products_misc` -0.0167 row, so total fuel becomes 4.2667 PJ/Mt.
- **UB-037:** the 0.9 MWh/t comes from a vendor (Fives Glass). BEIS's own section 7.2 input ratios (1.05 for the electric furnace, 1.09 for gas) do not support a gap this large.
- **UC-032:** the new electricity value comes from AECOM, while the gas row (1.9) stays on the worked-example fixture, so the capture train's inputs come from mixed sources. The cement worked example quotes 0.35 through to its objective (lines 330, 993, 999, 1025 and 1050).
- **UC-047:** the capex is per MWp (DC), and the same source's load factor is 12.2%. The unit's availability is 0.11.
- **UC-055 to UC-064:** the 2012 price base is confirmed on p.44. `carb3/data/reference_mvp/` must be regenerated for these rows and for every other row that changes in it.

## Patterns of error

1. **Basis mixing when rebasing costs per kW onto output.** In UB-035/036, a cost stated for one machine's duty was divided by a different machine's energy intensity.
2. **One kiln-type-average figure applied to a unit of a specific kiln type** (UB-015). Check the kiln type before reusing a sector average.
3. **Deflator conventions differ between lanes.** units_a and units_b use COMIT's `gdp_deflators` (1.07187 from 2018 to 2021). units_c uses ONS YBGB (85.7/79.2 = 1.08207 for the same years). Each finding is consistent with its own siblings, but the dataset as a whole is not.
4. **The double count that UC-001 to UC-004 found also applies to `ammonia_smr_gas`.** That unit declares co2_process 1489.354 kt/Mt on top of 43.95 PJ/Mt of feed gas, from which A6 derives fuel CO2. It is in another lane, and the reviewer flagged it there.
5. **Similar unchanged rows that no finding covers:** `kiln_calcium_looping_coal` co2_process 602.53064, `lime_kiln_calcium_looping_coal` 159.51915, and `heat_pump_ht` still on the OL MVR cost, which is correct for steam.
