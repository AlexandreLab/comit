# Lane `units_c` (UC): abatement, hydrogen, power generation and storage units

**Plain answer.** Two P0 basis errors affect solve results. (1) Every capture train is charged a
whole COMIT "host plant plus capture" capex per Mt of *product*, applied as if it were per Mt of
CO₂ captured, and on top of the host's own capex. `ccs_amine` is reachable at Cement Works today.
(2) The four hydrogen reformers and gasifiers declare their feedstock carbon as `co2_process` while
A6 (fuel-CO₂ derivation) also derives it from the fuel, so they emit about double. Their "CCS" also
captures nothing in CaRB3. Batteries carry a price-year error: BEIS 2018 is in 2012 prices, not
2020, so they are about 19% too cheap. Current UK sources were found for ground-mount PV (Arup
2024 for DESNZ), electrolysers and reformers (the DESNZ Hydrogen Production Costs 2021 annex,
still the latest edition), cement MEA capture (AECOM 2022 for BEIS) and the UK PV load factor
(DUKES 2026).

## Coverage, and how far I got

- All 31 units: every row in `unit.csv` (31), `unit_input_output.csv` (40),
  `unit_abatement_host.csv` (34 rows, read for host logic) and `unit_bill_of_materials.csv` (12).
- Priority 1 (costs, coefficients, emission rows): done for the hydrogen, PV, battery and cement
  capture units. For the 12 trains other than `ccs_amine`, I confirmed the basis error from the
  COMIT workbook but found no independent per-sector cost.
- Priority 2 (low confidence or blank): all reviewed. The digester and the electrolyser-battery
  hybrids remain gaps.
- Priority 3 (superseded sources): EGC 2023 is superseded by EGC 2025 and Arup 2024. HPC 2021 is
  still current. BEIS storage 2018 is old, and a newer non-UK source (NREL) was blocked.
- Priority 4 (spot-check): 13 rows, below. Priority 5 (labels): no label or enum defects found.

## Counts (73 findings)

| Severity | n | | Issue type | n |
|---|---|---|---|---|
| P0 | 22 | | value_disagrees | 24 |
| P1 | 30 | | unit_or_basis_error | 19 |
| P2 | 21 | | other | 6 |
| | | | gap_filled | 6 |
| | | | price_year_error | 4 |
| | | | better_source_found, unsourced_value, outdated_source, gap_confirmed | 3 each |
| | | | citation_mismatch | 2 |

By action: 27 `fix`, 43 `flag`, 3 `question`. Twelve of the P0 rows are the same capture-train
capex defect, one row per train.

## The five findings that matter most

1. **UC-029/030 and UC-034 to UC-045: capture-train capex is on the wrong basis.** COMIT
   `ICMKLNMNQ01` (354.598 £m) is a whole dry kiln with gas CHP and MEA capture, per Mt of
   *clinker* per year. CaRB3 charges it per Mt of `co2_captured` per year, plus the host kiln's
   own 114.78. AECOM for BEIS gives £192.5m for 104.2 t/h captured, which is 174.45 £m per Mt/yr
   in 2021 money (low confidence because of the deflator). The cement worked example's cost of
   capture carries the doubled figure.
2. **UC-001 to UC-004: the hydrogen plants double-count CO₂.** The fix is to delete the four
   declared `co2_process` rows. COMIT flags the gas or coal feed `commodity_produces_emissions = 0`
   and books all the carbon as INDCO2P. A6 derives it again from `fuel_input`, giving SMR 135.4
   kt/PJ instead of 69.4. On `gasifier_biomass_ccs` it also turns biogenic carbon into charged
   process CO₂. The units have no eligibility rows yet, so the error does not bite today.
3. **UC-005 to UC-008: the `_ccs` hydrogen units capture nothing.** No train hosts them and they
   have no `co2_captured` output, yet their capex includes capture (COMIT 90%; HPC 2021 90% SMR,
   95% ATR). Representing the capture needs a design decision.
4. **UC-055/056/060/061: battery costs are on the wrong price year.** BEIS storage 2018, p.44:
   "All costs are presented in 2012 prices." The rows treated the Yr 2 (2020) projection column as
   2020 money. Corrected to 2021 prices (×1.18698), `battery_4h` capex is 1.33274 £m/MW and
   `battery_2h` is 0.81973. UC-058/059 and UC-063/064 add the missing storage
   coefficients (charge −1.17647, from 85% round trip), so the batteries can pass the admission
   screen.
5. **UC-032/033: `ccs_amine` energy use is understated.** AECOM's MEA cement case needs 4.01 GJ
   of heat per t CO₂ (116 MW for 104.2 t/h) and 0.449 GJ of electricity. The row carries 1.9 GJ of
   gas and 0.35 GJ of electricity, and the worked example gives no primary source for either.
   Electricity is a `fix`. The reboiler is a `flag`: either keep gas fuel with a boiler
   efficiency, or use steam `aux_input`.

Also worth knowing:

- UC-020: `electrolyser_soec` adds its heat demand into electricity. HPC 2020 gives 0.9906 kWh
  of electricity plus 0.3556 kWh of heat, which sums to COMIT's 1.3448.
- UC-047 to UC-049: ground-mount PV can take Arup values directly: 0.58646 £m/MW, 0.00543 £m/yr
  fixed opex and a 38-year life.

## Spot-check of cited high/medium rows (13 rows)

All 13 transcriptions match the cited source. In 5 of them, the source itself shows a
basis or price-year error:

| Row | Cited source | Hit | Note |
|---|---|---|---|
| electrolyser_alkaline, electricity fuel_input −1.35135 | WB technology_input_output r1218 | yes | |
| electrolyser_pem, electricity −1.38889 | r1220 | yes | |
| electrolyser_soec, electricity −1.34484 | r1222 | yes | basis: heat folded in (UC-020) |
| smr_gas_ccs, natural_gas −1.35831 | r1225; HPC 1.355 | yes | |
| atr_gas_ccs, electricity −0.042 | r1228 | yes | HPC archetypes mixed (UC-025) |
| gasifier_coal_ccs, natural_gas aux −0.09395 | r1216 | yes | |
| gasifier_biomass_ccs, co2_process 153.5423 | r1211 | yes | basis: double count (UC-004) |
| electrolyser_alkaline capex 41.8093 | WB Technologies r35 | yes | origin untraceable to HPC |
| ccs_amine capex 354.5981 | WB Technologies r15 | yes | basis: per Mt clinker (UC-029) |
| ccs_amine_mdea capex 290.9789 | r13 | yes | basis: per Mt clinker |
| ccs_amine emission_input −0.9 | r15 emissions_released 0.1 | yes | |
| battery_4h 1122.8 £/kW, 17.0 £/kW/yr | BEIS 2018 Table 30 | yes | price year 2012 (UC-055) |
| battery_4h RTE 85%, life 15, avail. 0.95 | BEIS 2018 Table 29 | yes | |

`pv_rooftop` availability 0.11 also agrees with DUKES 2026 (10-year mean 10.59%). I did not open
EGC 2023 to check the 6,000 £/MW/yr PV O&M.

## Gaps I could not close, and where I looked

- **`anaerobic_digester`, all fields.** I looked in EGC 2025, HPC 2021 and BEIS storage 2018.
  I did not reach the DEA renewable-fuels biogas datasheet, the Green Gas Support Scheme impact
  assessment or ADBA/WRAP.
- **`pv_rooftop` capex for roofs of 50 kW to 5 MW.** The DESNZ MCS series stops at 50 kW and
  includes VAT; it gives 1,016 £/kW in 2021/22, an upper bound. Arup and EGC 2025 exclude rooftop.
- **`pv_ground_mount` area.** The 6,500 m²/MW is the rooftop density. Arup gives land rent only,
  and I found no UK land-take per MW.
- **The 12 other capture trains** have no independent UK cost or energy figures, and none has
  coefficients (a known gap).
- **`pv_battery_8h`**: no 8-hour lithium-ion case in BEIS 2018. **Electrolyser-battery
  hybrids**: they mix capacity units, so the gap stands.
- **Current battery costs**: NREL 2025 and ATB 2025 were blocked (DNS failure; see
  `blocked_urls.txt`).

## Questions for the owner

1. Which carbon-capture capex to use: the AECOM per-t-CO₂ benchmark (UC-029), or COMIT's bundle
   minus its unabated host (the DONE_units G2 method)? Whichever you choose should also apply to
   the 12 other trains.
2. Should electrolysers move to HPC 2021? It is the latest UK edition, but the DEA's August 2026
   brief says it was optimistic and COMIT is higher. Also: which commissioning year should the
   single `capex` value represent (2025 is used here)?
3. Is hydrogen held on HHV or LHV (the DONE_carriers Q1 question)? HPC is HHV throughout. The
   electrolyser and SOEC efficiency fixes depend on the answer.
4. How should the `_ccs` hydrogen plants represent capture: integrated rows, a train, or drop the
   CCS?
5. Should `gasifier_coal_ccs` stay in the library? COMIT's `start_year` 2100 means it is never
   built.
6. How should the `ccs_amine` reboiler be represented: gas with a sourced boiler efficiency, or a
   steam `aux_input`?

## For other lanes

- **Cement worked example and spec §3.6:** the 1.9 PJ reboiler gas, 96.011 kt reboiler CO₂ and
  354.5981 capex flow into the worked example and note 24. They change if UC-029 or UC-033 are
  applied.
- **`ammonia_smr_gas`** (another lane): check for the same feedstock-carbon double count as
  UC-001. Its gas feedstock is netted into `natural_gas` (note 20 item 44).
- **references lane:** `BEIS_STORAGE2018` says "no price base declared", but the report says
  2012 prices (UC-072). `DESNZ_H2COSTS2021` says no £/kW figure can be read, but the annex has
  them (UC-073). `ONS_YBGB` should record the 2024 = 100 vintage values used here: 2012 72.2,
  2020 84.9, 2021 85.7, 2023 96.3, 2025 103.6 (release of 30-09-2026). EGC 2023 is superseded by
  EGC 2025.
- **Eligibility lane:** `ccs_amine_hvc_elec`'s COMIT bundle has `start_year` 2060, but its
  eligibility row has a blank `earliest_year`.
