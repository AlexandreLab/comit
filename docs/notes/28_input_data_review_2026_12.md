# 28. Input data review, December 2026

*Written 2026-12-07. Status: record of a review, and the decisions it leaves open. It covers the
CaRB3 reference tables in `docs/notes/data/` as they stood on `main` at `6ccccc1`. The premise
tables (`carb3/data/premises/`) were out of scope.*

## 1. The plain answer

The tables are mechanically sound: keys resolve, shares sum, every cited `[REF_ID]` exists, and
most citations say what the row claims (spot checks ran from 14 of 15 to 20 of 22 per lane).
The defects that matter were in **which source row was used, and on what basis**, not in the
arithmetic:

- lime kilns emitted a fifth of their calcination CO₂ and burned a quarter of the reaction heat;
- the four hydrogen plants counted their feedstock carbon twice;
- one chiller's capex was the mean of a correct value and a workbook typo, so the default
  incumbent on 68 rows could never be built;
- battery costs were in 2012 money read as 2020;
- the refinery's motive power shares came from a renormalisation §3.3 forbids;
- three rows of `references.csv` were mis-parsed, one of them the GDP deflator every price
  conversion rests on.

These are fixed in this change. A second group is verified but held, because it moves the
worked examples and the pinned objectives: the Green Book was revised on 28 October 2026 (the
discount rate is now 3.0%, and its data tables now serve 2025 prices), and the Humber has no
CO₂ transport date. Section 5 lists what needs your decision.

## 2. How the review ran

Eleven read-only review lanes, one per subject, each re-read its tables against the sources
and proposed findings under the conventions of `build/00_CONVENTIONS.md` (UK sources first,
current edition, 2021 GBP, never guess). Four fresh verification lanes then tried to prove
every ready-to-apply fix wrong: re-opened the source, redid the arithmetic, checked the
invariants, and listed what quotes the old value. Only what survived was applied.

| Lane | Tables | Findings |
|---|---|---:|
| `refs` | `references.csv`: links, bibliography, superseded editions, citation integrity | 100 |
| `labels` | names, enums, units, README counts, across every table | 35 |
| `units_a` | heat, steam, drying, cooling, motive and heat-recovery units | 34 |
| `units_b` | kilns, furnaces, steel, glass, paper, refinery and chemistry units | 49 |
| `units_c` | CCS, hydrogen, PV, batteries, digester | 73 |
| `prices` | `carrier.csv`, `scenario_parameters.csv` | 74 |
| `infra` | `infrastructure_scenario.csv`, eligibility constraints, bills of materials | 28 |
| `duty_a`, `duty_b` | duty profiles, energy shares, register (half the activities each) | 99, 39 |
| `options` | options library, process options, option-to-unit map | 29 |
| `shapes` | load shapes, default units | 24 |
| **all** | | **584** |

Verification of the 241 ready-to-apply fixes: 201 confirmed, 30 corrected, 10 rejected. The
rejections are worth knowing, because each was a plausible-looking error:

- **INF-022 to INF-024**: a datasheet read one column to the left (battery lifetime 20 years
  is the 2030 value; 2025 is 15, as the table already says).
- **UB-035, UB-036**: the electric glass furnace re-costing; the BEIS table gives the same
  £/kW for both furnaces.
- **UC-011, UC-015, UC-019**: electrolyser availability; the source numbers are right but the
  premise about COMIT's values is not.
- **DB-025**: one space-heating row whose register entry names a wet (boiler) system.
- **DA-042**: a precision "fix" whose premise was false.

## 3. What this change applies

166 findings: 18 P0 (changes a solve), 63 P1 (outdated or weakly sourced, better source found)
and 85 P2 (links, labels, bibliography, provenance), across nine tables and two READMEs, plus
20 new references (`references.csv` 345 → 365 rows). The P0s:

| Finding | Row | Change |
|---|---|---|
| UB-001 to UB-004 | four lime kilns, `co2_process` | 159.5 → 785 kt/Mt (CaCO₃ stoichiometry; CLM BREF Table 2.25) |
| UB-006 to UB-014 | lime kilns, fuel and electricity | 0.86 → 4.25 PJ/Mt fuel (EuLA EU average) and the matching rows |
| UB-015 | `lime_kiln_sugar_coke` electricity | 0.0154 → 0.036 PJ/Mt (mixed-feed shaft kiln, CLM BREF Table 2.23) |
| UC-001 to UC-004 | SMR, ATR and two gasifiers | `co2_process` rows deleted: the carbon is the feed's, which A6 (the problem builder) already charges |
| UA-001, UA-002 | `chiller_electric`, `chiller_electric_lt0` capex | 30.34 → 2.366 £m per PJ/yr |
| UB-037 | `glass_furnace_elec` electricity | 1.18 → 3.24 PJ/Mt (below the heat to melt glass) |
| DB-003 to DB-008 | refinery hydrotreating, hydrocracking, reforming | motive shares from ENERGY STAR Table 3, ranges from the refining BREF |

Other changes worth knowing:

- **Batteries**: capex corrected from 2012 to 2021 prices, and storage rows added
  (discharge 1, charge −1/0.85). Both batteries now pass the admission screen, so
  `carb3/tests/test_load.py`'s pinned counts move: 23 units without coefficients (was 25),
  38 on the unit leg (was 40), 69 admitted (was 67).
- **Space heating**: seven standalone `space_heating` duties move to `heat_lt60`, following
  note 20 item 73's rule for `site_services`. The rebuilt eligibility join offers 13 more
  grade-1 rows (3,676 → 3,689).
- **Default units**: the 0.264 CHP share at Industrial NEC, Works and Large industrial NEC
  counted sewage and waste-site biogas CHP; manufacturing alone gives 0.05291 (SH-002 to
  SH-007). Distillery `distillation` gave its whole boiler residual to biomass; it is now
  split gas, oil and biomass like the rest of the activity (SH-011).
- **Units**: the biomass dryer was priced as a cement-kiln co-firing conversion (UA-008),
  `heat_pump_lt_reject` used an open-loop vapour-compressor cost (UA-003), and
  `boiler_lt_biomethane` kept the cost its gas sibling had replaced (UA-010).
- **Options**: UK status updated for steel (Scunthorpe under government control, Port Talbot
  EAF construction from July 2025), cement CCS (Padeswood FID September 2025), Wilton Olefins 6
  closure, and the rotodynamic heater's pilot site (Geleen, not Finland).
- **References**: 13 dead links repointed (the JRC BREF host moved), three mis-parsed rows
  repaired, `CARB3_WE_FOODDRINK` and `CARB3_SPEC_IMPL` re-quoted.

In `unit.csv`, `unit_input_output.csv` and `unit_bill_of_materials.csv` the new citation leads
`provenance_ref` and the old one follows as `previous basis:`, so every change can be traced.

## 4. Verified, but held

These passed verification and are not applied, because each moves the worked examples, the
pinned objectives in `carb3/tests/test_integration.py` and `carb3/README.md`, or both:

- **Prices and carbon values (PR-002 to PR-038)**: the Green Book data tables of October 2026
  replace the 2023 tables at the cited URL. Real values are unchanged; the deflator revision
  moves each by about 0.6%.
- **Grid emission factors (PR-039 to PR-052)**: DESNZ revised Table 1 by up to 50%
  (`ef_electricity` at 2030: 13.23 → 19.40 kt/PJ).
- **Discount rate (PR-001)**: 3.5% → 3.0% (Green Book 2026, paragraph 6.54). This changes
  every annuity factor.
- **Humber CO₂ transport (INF-001, INF-002)**: the cited page puts the East Coast Cluster in
  Teesside. No Humber final investment decision or operational date is published, so 2030
  should be FALSE. The cement worked example sits at `humber`.
- **`ccs_amine` electricity (UC-032)**: 0.35 → 0.449 GJ/t CO₂ (AECOM for BEIS).

Also held: OPT-022, OPT-024 and OPT-025 (the option-to-unit map is generated by
`build/build_eligibility.py`, so the JOIN entry must change, not the CSV); INF-020 and INF-021
(the PV-battery split was computed on the battery cost this change corrects); LBL-022 (renaming
`material_handling` touches a key in eight tables).

## 5. Decisions for the owner

Grouped; each names the findings it settles. The lane reports in
`data/review_2026_12/reports/` give the evidence.

1. **Scenario values.** Apply section 4 as one change with the worked examples regenerated?
   Within it: discount rate 3.0% or keep 3.5% (PR-001); one price basis for every period,
   Green Book including CCL or QEP large-user excluding it (PR-053); appraisal or traded
   carbon value for a site's own cost (PR-066, note 20 item 19).
2. **Humber 2035 to 2050** (INF-003): strictly FALSE, as Acorn is, or TRUE from 2035 on the
   developer's target at low confidence.
3. **Carbon capture capex basis** (UC-029, UC-034 to UC-045, P0): the 13 trains carry a
   whole-plant COMIT bundle per Mt of product, charged per Mt of CO₂ captured on top of the
   host. Use the AECOM per-tonne benchmark (174.45 £m per Mt/yr for `ccs_amine`), or COMIT's
   bundle minus its unabated host? The cement example's cost of capture moves either way.
4. **Feedstock carbon** (UB-027 to UB-033, P0): ammonia and the four crackers charge their
   feedstock twice, and blast furnace gas is charged at the furnace and again where it burns.
   Add the feedstock carrier (spec §7.10) now, or strip the feed as an interim step?
5. **The `_ccs` hydrogen plants** (UC-005 to UC-008): costed with capture but capturing
   nothing. Integrated capture rows, a train, or drop the CCS?
6. **Unpriced carriers** (PR-055 to PR-065): no UK price series exists for nine of them.
   Hold a value flat, index to another series, use the DESNZ production-cost series for
   hydrogen, or leave the gap for the admission screen?
7. **Unsourced shares**: 103 energy-share rows and 597 option rows cite no `[REF_ID]`
   (LBL-031, LBL-032, DA-044 to DA-097, OPT-019). Retier them to `fallback`/`low`?
8. **Duty temperature**: the product's temperature or the heating medium's (DA-001 to
   DA-004)? It places lime calcination, sugar pans and pulp drying. With it: a drying band
   above 400 °C (DA-003), and splitting generic `process_heating` by ECUK 2026's temperature
   bands (DA-035 to DA-037).
9. **ECUK 2026**: Table U4 was retired on 24 September 2026, so the 228 default-unit fuel
   splits and the CHP denominator need rebasing (SH-001, SH-008).
10. **Cement kiln**: 4.6 GJ/t against the BREF's 3.0 to 3.8, and WDF 0.39 against MPA's 54%
    (UB-022 to UB-025, SH-013). Both move the worked example.
11. **Smaller unit questions**: motor efficiency for motive power (UA-018), boiler calorific
    basis (UA-019, note 20 item 15), hydrogen on HHV or LHV (UC questions), electrolysers to
    the DESNZ 2021 costs, `ccs_amine` earliest year 2029 after Padeswood (INF-009).

## 6. Follow-ups that need no decision

- Open the 96 sources the lanes could not reach (`blocked_urls.tsv`): 70 are link checks
  behind bot walls, the rest would settle a flagged finding.
- Recompute the hybrid packages (`pv_battery_*`, the thermal-store hybrids) from their
  components once the battery cost settles.
- The repository `CLAUDE.md` "Data caveats" counts now differ: 38 uncostable units, not 40,
  and 23 with no coefficient rows, not 25.

## 7. Files

`docs/notes/data/review_2026_12/`:

- `findings.csv`: all 584 findings, with an `outcome` column;
- `verdicts.csv`: the 241 verification verdicts;
- `blocked_urls.tsv`;
- `reports/`: the two briefs and the fifteen lane reports.

The briefs and reports are a dated record: like `build/`, they are not rewritten when the
data moves.
