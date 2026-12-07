# Lane units_a (UA): heat, steam, drying, cooling, motive and heat-recovery units

## The plain answer

The 59 units are mostly sound on the numbers they cite: 19 of 22 rows I checked against their
source match the source exactly, and all 9 currency and deflator conversions I re-derived reproduce.
The problems are in which source row was picked, not in the arithmetic. Two need fixing before any
solve that offers chillers. Several costs were taken from a BEIS 2018 row for a different
technology. A few fuel variants were left on the old COMIT value after their siblings moved to
BEIS. The blank-cost units (solar thermal, thermal stores, the six hybrids) are still blank. I found
sourced inputs for the hot-water store and for solar thermal, but turning them into a unit cost
needs a modelling decision (duration, capacity basis), so I have not proposed a value.

## Coverage, and how far I got

- `unit.csv`: all 59 rows read, with every cost, life, availability and grade field. Every
  `unit_input_output.csv` row (156) for these units was read and checked for energy closure,
  basis and grade.
- Priority 1 (costs, efficiencies, COPs): done for every heat pump, boiler, dryer, chiller, motor
  and CHP. CHP costs were checked against COMIT only, not against an external source.
- Priority 2 (low confidence and blank rows): every blank-cost unit looked at. Of the 59, the 9
  with blank costs (solar thermal, 2 stores, 6 hybrids) are still open.
- Priority 3 (superseded sources): the current DEA industrial process heat datasheet (January
  2026, 2025 EUR) was downloaded and used as the cross-check for heat pumps, boilers and electric
  boilers. The current ONS YBGB deflator (release 30-09-2026) was used to check the price-year
  conversions.
- Priority 4 (spot-check): see below.
- Priority 5 (labels): done for `grade_out` and `grade_in_max`, and for the reject classes.
- Not done: an external check of the CHP costs (COMIT only) and of the CHP coefficients beyond
  energy closure. The EPA CHP catalogue pages cited by the CHP and engine rows were not reopened.

## Findings: 34 in all

| Severity | Count |
|---|---|
| P0 | 2 |
| P1 | 19 |
| P2 | 13 |

By type: value_disagrees 12, label_error 6, citation_mismatch 4, outdated_source 2, gap_filled 2
(sourced inputs found, not yet a value), gap_confirmed 2, unsourced_value 2, other 2,
unit_or_basis_error 1, price_year_error 1. By action: 13 fix, 13 flag, 8 question.

## The five that matter most

1. **UA-001/002, the chiller capex is the mean of a typo (P0).** `chiller_electric` capex 30.3413
   is the "median" of two COMIT copies, 2.37 and 58.32. With only two copies, the median is their
   mean. The 58.32 row breaks the 10% opex-to-capex ratio that every other COMIT refrigeration row
   holds. Because `chiller_electric_hfo` has the same COP at 2.0174, `chiller_electric` can never
   be built, even though it is the default incumbent on 68 rows. Fix: 2.3659, on this unit and on
   `chiller_electric_lt0`, which copies it.
2. **UA-008/009, the biomass dryer is priced as a cement kiln conversion (P1).** The BEIS row
   "Direct Biomass Combustion" (£63/kWth) is the cost of converting an existing cement kiln to
   co-fire biomass (BEIS Table 7, section 7.3). It is not the cost of a new dryer. It makes the
   biomass dryer three times cheaper than the gas one. Fix: return to the COMIT median, 10.1202
   and 0.75901.
3. **UA-003/004, `heat_pump_lt_reject` uses BEIS's open-loop MVR row (P1).** That row is a
   vapour compressor and cannot lift a liquid source below 60 °C. BEIS's own Table 7 assigns
   low-temperature indirect heat to the closed-loop row. Fix: the BEIS CL row, 15.2949 and
   0.3059. `heat_pump_ht` has the same mismatch, disclosed in its own provenance. For that unit I
   propose a flag: the DEA high-temperature heat pump costs 26.9658 (UA-006).
4. **UA-010/011, `boiler_lt_biomethane` still carries 2.277 (P1).** That is the COMIT gas-boiler
   value which `boiler_lt_gas` explicitly replaced. The appliance is the same, so: 5.6421 and
   0.11284. The LPG and oil boilers and the LPG dryer have the same vintage gap against their gas
   siblings, at 2.9 to 4.2 times cheaper. They are flagged rather than fixed, because no source
   prices LPG or oil separately. DEA prices gas and oil boilers on one row.
5. **UA-018, `motor_elec` turns electricity into shaft work at 100% (P1, question).**
   `engine_mot_gas` and both mobile-plant units state motive power as shaft work, so the MOT
   (motive power) duty mixes two bases. COMIT itself uses 1.02249, and the UK IE3 minima run from
   91.4% to 96.0%. Changing it resizes every MOT duty sized from metered electricity (214 default
   rows), so it is the owner's call.

## Heat pump COPs against lift

| Unit | Source → output | Current COP | Source | Verdict |
|---|---|---|---|---|
| heat_pump_lt_air | air → 60-100 °C | 2.80 | worked-example fixture | unsourced; plausible |
| heat_pump_lt_reject | <60 °C → 60-100 °C | 3.20 | fixture | DEA sheet 1.1 gives 3.95 at a 30 → 80 °C lift; `heat_pump_chiller_condenser` already uses 3.95 (UA-005) |
| heat_pump_ht | 60-100 → 100-150 °C | 2.10 | fixture | DEA 2.a gives 2.75 at a 65 K lift (UA-007) |
| heat_pump_spc_air | air → <60 °C | 4.00 | COMIT flat COP | the flat-COP defect that item B4 targets; no lift source (UA-033) |
| heat_pump_chiller_condenser | ~30 °C → 60-100 °C | 3.95 | DEA 1.1 row 31 | matches |
| dryer_heat_pump | exhaust → 60-100 °C air | 3.00 | note 20 item 69 | consistent with its band |
| hp_thermal_store_* | as heat_pump_lt_air | 2.80 | – | consistent with its component |

The ordering is right: a bigger lift gives a lower COP. The fixture COPs are 20 to 25% below DEA.

## Spot-check hit rates

- **Source values:** 22 rows checked against the page or row they cite. These were the 10 BEIS
  rows, `heat_pump_chiller_condenser` against DEA, 9 COMIT rows (the CHP family, the LPG median,
  the chiller, motor_elec capex), and the `heat_pump_spc_air` coefficient. The number matched
  in all 22. The row was the wrong technology or method in 3 (heat_pump_lt_reject,
  dryer_direct_biomass, chiller_electric), so the hit rate is 19/22 (86%).
- **Conversions re-derived:** 9 of the roughly 33 in this lane: boiler_lt_gas, engine_mot_gas
  (capex and opex), mobile_plant_diesel, cooling_tower_wet, economiser_flue_condensing,
  recovery_engine_exhaust, and heat_pump_chiller_condenser (capex and opex). All 9 reproduce.
  Three deflator vintages coexist; the differences are under 1% (UA-034).
- **BEIS IFS2018 price base:** I searched the whole text and found no stated price year, which
  confirms the repo's "taken as 2018 money".
- **DEA corroboration:** the biomass boiler (19.74 against 17.50) and the coal boiler (12.70
  against 10.88) agree within 15%. The gas boiler does not: DEA gives 2.02 against BEIS's 5.64,
  2.8 times apart (UA-016).
- **Energy closure:** every unit in the lane closes short or exactly. None makes energy, except
  through `draws_ambient` where it is flagged.

## Gaps I could not close, and where I looked

- **Chiller capex from a published source.** I looked in BEIS 2021 "Cooling in the UK" (no
  £/kW table) and the DEA industrial process heat, storage and district heating datasheets (no
  chiller sheet). UA-001 therefore stays on COMIT, at low confidence.
- **thermal_store_steam.** No steam accumulator in the DEA storage datasheet (sheets 140 to 183),
  the DEA industrial process heat datasheet or BEIS IFS2018.
- **solar_thermal_flat.** Only a large Danish ground-mounted district-heating field (DEA sheet 46),
  with no price year stated on the sheet. No UK industrial rooftop source was found.
  `area_per_capacity` is also blank, although spec §3.5 requires it on area-bound units.
- **thermal_store_hot_water and the six hybrids.** DEA 141a gives a sourced cost per PJ of
  stored energy (746.67 £m, 40-year life, 98% round trip). Converting that to cost per PJ/yr of
  discharge needs a duration, and the hybrids need a levelisation rule (UA-020, UA-023).
- **CHP costs against an external source.** Not reached.

## Questions for the owner

1. Should reference data keep the worked-example fixture COPs (3.2, 2.1), or move to the DEA
   values that `heat_pump_chiller_condenser` already uses? (UA-005, UA-007)
2. For a technology BEIS lacks (high-temperature heat pump): a UK proxy row, or the
   technology-matched DEA row? (UA-006)
3. BEIS 2018 or DEA 2026 for boilers, where they differ 2.8 times? (UA-016)
4. Is `motive_power` shaft work? If so, which motor size represents the fleet? (UA-018)
5. What calorific basis are the boiler efficiencies on? This must be settled together with note
   20 item 15 before any efficiency moves. (UA-019)
6. Should the LPG and oil boilers and the LPG dryer be aligned with their gas siblings? (UA-012
   to UA-015)
7. Should `heat_exchanger_lt_steam` be deleted? It now has 0 eligibility rows, so the CLAUDE.md
   caveat calling it "the sharpest" uncostable unit describes a latent risk, not a live one.
   `dryer_steam` also has 0 eligibility rows. (UA-025)

## For other lanes

- **refs:** in `references.csv`, the rows `CARB3_SPEC_IMPL` (line 290) and `CARB3_WE_FOODDRINK`
  (line 291) have unquoted commas in their titles, so the CSV parses them into the wrong columns
  (the year column reads " §3.3" and the publisher holds the title). Both titles also contain em
  dashes.
- **refs:** the `ONS_YBGB` note mixes two vintages (2023 = 100 and 2024 = 100). The current
  release is 2024 = 100: 2013 73.7, 2014 74.8, 2018 79.2, 2021 85.7, 2025 103.6.
- **carriers / note 20 item 15:** every efficiency in this lane depends on the calorific basis of
  its fuel carrier, and no provenance states which basis it uses (UA-019).
- **eligibility:** `thermal_store_steam` and `thermal_store_hot_water` have 9 eligibility rows
  each, but no coefficients and no costs, so they are offered and do nothing.
- **CLAUDE.md data caveats (owner):** `heat_exchanger_lt_steam` is unreachable today (0
  eligibility rows).

## Files

- `findings.csv`: 34 rows; it parses with `csv.DictReader`.
- `references_new.csv`: 3 new references (UKSI_2021_745_S16_UA, DEA_STORAGE_2026_UA,
  DEA_ELDH_2026_UA). Every URL was opened on 2026-12-07.
- `scripts/`: `xlsx_dump.py` (a stdlib xlsx reader), `dump.py`, `write_findings.py`.
- `downloads/`: BEIS IFS2018, the DEA industrial process heat, storage and electricity/DH
  datasheets, ONS YBGB, SI 2021/745 Schedule 16, BEIS Cooling in the UK 2021.
- No URL was blocked, so there is no `blocked_urls.txt`.
