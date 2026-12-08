# Lane units_b (UB): high-temperature and sector process units, review report

**The plain answer.** The lane has two sets of P0 defects. **The lime kilns are about 4.9× too small on both fuel and process CO₂**, because COMIT's lime sector is a copy of its cement sector. I could source and write a ready fix for the three dry lime kilns. **Feedstock carbon is charged twice** on ammonia, the four LPG-fed crackers and the blast furnace's export gas. That one needs a decision on the spec or a carrier, not a data edit. I also found that the refinery coefficients are per PJ of product, not per Mt, which answers note 20 item 59's open magnitude question. Electric glass was costed through the gas furnace's efficiency.

## What I covered, and how far I got

- All 58 units: 280 `unit_input_output` rows and their `unit.csv` rows.
- I read every coefficient against the COMIT workbook (`technology_input_output`, using a stdlib xlsx reader in `scripts/xlsx.py`). I then checked these against primary sources I opened and read:
  - CLM BREF 2013 (cement, lime)
  - EuLA/Ecofys 2014 (lime)
  - BEIS Industrial Fuel Switching 2018, §7.2 and its appendix (furnaces, glass)
  - IS BREF 2012 (blast furnace, EAF)
  - JRC aluminium 2023 and World Bank aluminium 2023 (potline)
- Priority 1 (costs, coefficients, process CO₂) is done for cement, lime, glass, ammonia, crackers, iron and steel and refineries.
- Not reached:
  - The paper units and `sinter_plant_coke` against the pulp-and-paper and iron-and-steel BREFs.
  - The capex of COMIT-copied plants (`rolling_mill_*`, crackers, BF, BOF, HIsarna, paper) against newer UK sources.
  - The Glass BREF.
  - Revised BREFs: I did not check whether newer editions exist.
- Blank fields: in this lane, `grade_in_max`, `area_per_capacity`, `min_viable_scale` and `load_shape_override` are blank on all 58 units. `grade_out` is blank on 50, and `duty_family` on 40. Every one of these blanks matches what spec §3.5 says to leave unset (chemistry-spine and non-graded outputs), so there are no findings.
- Known and not re-reported: seven units have no IO rows (`generic_process_{gas,hydrogen,biomass,coal,lpg,steam}`, `non_energy_use_feedstock`). These are part of CLAUDE.md's 25 units, and the defect is already recorded.
- No new references are needed. Every source I used already has a `ref_id` (`references_new.csv` is header only).

## Counts

49 findings: **19 P0, 25 P1, 5 P2**. By action: 20 `fix`, 28 `flag`, 1 `question`.

| Issue type | Count |
|---|---|
| value_disagrees | 26 |
| other | 8 |
| unit_or_basis_error | 7 |
| label_error | 4 |
| citation_mismatch | 2 |
| gap_confirmed | 1 |
| duplicate_reference | 1 |

## The five findings that matter most

1. **Lime kilns emit a fifth of their calcination CO₂ (UB-001 to UB-004).** `co2_process` is 159.5 kt/Mt, where the CLM BREF Table 2.25 and EuLA §5.1.2 both give 785. The fix is ready for the four dry and fluidised-bed kilns; `lime_kiln_sugar_coke` already uses 785.
2. **Lime kilns burn 0.86 GJ/t, a quarter of the 3.2 GJ/t reaction heat (UB-006 to UB-014).** I propose EuLA's 4.25 GJ/t EU average (the figure the sugar kiln already uses), plus 50 kWh/t electricity and the matching reject rows. DONE_units.md raised this as G9 and it was never fixed.
3. **Feedstock carbon is charged twice (UB-027 to UB-033).** A6 (the problem builder) charges every primary carrier a unit consumes.
   - `ammonia_smr_gas` comes to 3736 kt CO₂ per Mt NH₃, about 1489 of it counted twice.
   - The four crackers' COMIT `INDNEULPG` feed sits on `lpg`, which is about 2900 to 3300 kt per Mt of high-value chemicals. Note 20 item 44 does not list these rows.
   - BFG exported by the blast furnace is charged at the furnace and again where it burns: 896 kt per Mt of hot metal.

   These need the feedstock carrier (note 20 items 22 and 44, spec §7.10) and a works-gas carbon rule.
4. **The refinery rows are per PJ of product (UB-034), which resolves the magnitude question in note 20 item 59.** COMIT feeds 1.011 PJ of crude per unit of output. At 4.94 kt/PJ that is about 0.21 t CO₂ per t of crude, which is normal for a refinery. So `carrier.csv` `petroleum_products` should be `energy`, not `mass`. The coefficient is fine.
5. **`glass_furnace_elec` was costed through the gas furnace's 1.4 MWh/t (UB-035 to UB-037).** The BEIS appendix gives 1.4 MWh/t for the gas counterfactual; the electric furnace's own figure is 0.9 MWh/t. The fixes are capex 21.2538, fixed_opex 0.36781 and electricity −3.24 PJ/Mt. The current −1.1765 is below the heat needed to melt a tonne of glass. This answers note 20 item 29's request for a second look.

Also worth reading:
- UB-019: `kiln_dry_oil` keeps COMIT's 602.5 kt/Mt calcination CO₂, while its three siblings on the same COMIT code carry 525.
- UB-022 to UB-025: cement kiln fuel of 4.6 GJ/t is above the BREF's 3.0 to 3.8 annual average. Changing it cascades through the worked example, so it is the owner's call.
- UB-044: `tgr_blast_furnace_coke` removes 183 kt CO₂/Mt with no `co2_captured` output, so the CO₂ simply disappears.

## Spot-check hit rate

17 values checked against their cited or primary source: **13 hits, 4 misses.**

- **Hits:**
  - IFS 2018 rows for `furnace_ht_gas` (193 / 3.86 / 25 yr), `furnace_ht_hydrogen` (232 / 4.64 / 20), `furnace_ht_biomass` (62.50 / 1.25, coefficient 1.25), `furnace_ht_elec` (120 / 2.40 / 15), `kiln_ht_gas` (665 / 13.30 / 1.18) and `glass_furnace_elec` capex rate (193 / 3.34 / 8 yr).
  - `lime_kiln_sugar_coke` fuel 4.25 and CO₂ 785 (EuLA).
  - Potline 15.5 MWh/t (JRC 2023) and capex range $1,000 to $11,000/t (World Bank 2023).
  - `eaf_elec` electricity 464 kWh/t and CO₂ 10 kg/t, both inside IS BREF Table 8.1.
  - `blast_furnace_coke` coke 10.3 GJ/t (about 360 kg/t, against the BREF Table 6.1 average of 359).
- **Misses:**
  - `glass_furnace_elec` 1.4 MWh/t: it is the counterfactual's figure.
  - Lime fuel 0.86 and lime CO₂ 159.5.
  - Cement fuel 4.6: outside the BREF range.

## Gaps I could not close (where I looked)

- **Fuel use of a calcium-looping lime kiln (UB-017), a fluidised-bed lime kiln (UB-016) and a hydrogen glass furnace (UB-039).** I looked in the CLM BREF 2013, EuLA/Ecofys 2014 and BEIS IFS 2018. None of them gives a figure.
- **Whether 525 kt/Mt is the right clinker figure, and the glass carbonate default.** Both are IPCC 2006 Vol 3 figures, and that site returned 403. Both URLs are listed in `blocked_urls.txt`.
- **`lime_lowcarbon_elec` (UB-018).** It is a cement technology cloned into lime and has no lime meaning. I found no source to rebuild it.

## Questions for the owner

1. **Feedstock.** Add a non-energy feedstock carrier (spec §7.10) now, or strip the feedstock from `ammonia_smr_gas` and the crackers as an interim step?
2. **Works gases.** Charge works gases zero at the consumer, or credit the producer for the carbon it exports?
3. **Cement kiln fuel.** Keep the worked example's 4.6 GJ/t, or move to a BREF/UK figure (3.473, the UK plant in the BREF) and regenerate the example?
4. **Furnace efficiency.** COMIT's 60% or IFS's 92% for `furnace_ht_gas` and `furnace_ht_hydrogen`? The unit's costs already come from IFS (UB-040 to UB-042).
5. **Calcium-looping kilns** (lime and cement). Declare the gross calcination CO₂ and model the capture, or declare only the vented share?
6. **Hydrogen reheat furnace.** Drop the BFG, COG and process-CO₂ rows on `rolling_mill_reheat_hydrogen` (UB-043)?

## For other lanes

- **Carriers lane:**
  - `petroleum_products.denominator_kind` should be `energy` (UB-034).
  - The `quicklime` carrier's provenance quotes COMIT `ILMCLK` "Clinker"; the clone label should be noted there.
- **References lane:** `IS_BREF2013` and `IS_BREF2012` are the same document (UB-049).
- **Spec owner:**
  - A6 has no rule for carbon in a fuel coproduct (UB-033).
  - `emission_input` on a converter (UB-044) is outside spec §3.6's definition.
- **Validator:** V2 (energy closure) cannot see a mass-output unit that calcines on less than its reaction enthalpy, which is the lime case. A band on fuel per tonne of quicklime and of clinker, derived from the reaction heat (3.18 GJ/t CaO), would have caught it.
