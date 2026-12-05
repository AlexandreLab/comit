# Duty families and processes — the plan to fill the gaps

> **Status (2026-12-05):** Built 2026-09-25 to 2026-09-26, all ten tasks done (section 8); two unservable duties remain (the two coke-oven processes, `docs/notes/data/build/unservable_duties.csv`). Section 1 below is the audit as it stood on 2026-09-24; the tables it quotes have grown since.

*Written 2026-09-24 as a plan, not the work (the data changes it describes were then made, 2026-09-25 and 2026-09-26; see the status block below).
Answers the data side of [note 20](20_reference_data_open_questions.md) items 60 and 61, whose
specification side landed the same day in the live
[implementation spec](../specs/2026-08-28-carb3-site-energy-system-implementation.md).*

## In plain terms

The specification now says three things the reference data does not yet do:

1. **Cooling comes in three temperatures** — below 0 °C, 0–15 °C and above 15 °C — and a
   colder supply can serve a warmer need, never the reverse. The data still has one
   ungraded `cooling` carrier, 17 cooling duties with no temperature, and two chillers that
   differ only by refrigerant.
2. **A duty is always a service, never a fuel.** Eleven `OTH` duty rows sit on
   `electricity`, which the new check V34 (duties are services at a grade) will reject.
3. **`PHEAT` is a heat family and `EN` is not a duty family at all.** `PHEAT`'s 14 rows are
   already graded correctly; two of them have no unit that can reach their temperature.
   `EN` has no duty rows, and the validator still lists it as a duty family.

The audit below also found that **89 of the 427 duty rows have no eligible unit able to
serve them**, most of them for reasons note 20 already records. This plan fixes the
cooling, `OTH`, `PHEAT` and `EN` gaps, adds the validator checks that would have caught
them, and routes the other coverage gaps to the note 20 items that own them.

**Status 2026-09-25:** Tasks 1, 2, 3, 7, 9 and 10 are done (§8), Task 10 absorbing 4, 5 and
6, and Task 8 is done as labels. The unservable count went **89 → 92 → 38**: up by three when
Task 3 put three rows on `cooling_lt0`, then down to 38 after Task 10's units, `OTH` rows and
eligibility rebuild, then to **25** after Alexandre's decisions on PR #64 (a >1000 °C gas kiln,
steam CHPs and boilers rated to band 4, a gas engine for shaft work), then to **24** after
the second round (the gas terminal's `power_generation` process left the register, the
distillery's cooling split onto a new cooling tower, `dryer_steam` rebased), then to
**2** on 2026-09-26 with diesel and battery mobile plant, an aluminium potline and a
beet-sugar lime kiln. The two left are the coke-oven processes, which wait on a decision
(`TODOS.md`). Every survivor is a named gap with its cause and owner (Task 10), and 18
more rows are no longer counted because they classify a chemistry node that makes a product
(§3.9, note 20 item 51).

**Ten tasks in six lanes.** The first one — teaching the validator that ranks are unique
per grade family — has to land before any cooling carrier is added, or `make data-check`
goes red on the first row. The new service carrier for non-motive electric end uses
(lighting, instruments, welding, fab tools), `electric_service`, was accepted on 2026-09-24
and is applied; Task 5 was done within Task 10 (see Task 5's status).

---

## 1. What was measured

A stdlib Python audit over `activity_process_duty_profile.csv`,
`activity_process_register.csv`, `carrier.csv`, `unit.csv`, `unit_input_output.csv`,
`unit_eligibility.csv` and `activity_default_unit.csv`, run 2026-09-24 on the head of
`docs/duty-family-carrier-gaps`. "Serves" below means: the unit is admitted by
`unit_eligibility` for the duty's `(carb3_activity, process_id)` or by an activity-level row
with a blank `process_id`, **and** its `primary_output` row in `unit_input_output.csv` is the
duty's carrier — for a graded duty, a carrier of the same grade family at a `grade_out` that
reaches the duty's rank. A unit with no coefficients serves nothing.

| Table | Rows | What matters here |
|---|---|---|
| `activity_process_duty_profile.csv` | 427 (as at 2026-09-24; now 538: `MOT` 243, `REF` 72, `OTH` 68, `SPC` 48, `HTH` 27, `LTH` 24, `STM` 22, `DRY` 20, `PHEAT` 14, after the spray-dryer split and the `site_services` split, note 20 items 71 and 72) | 9 families in use: `MOT` 243, `SPC` 48, `HTH` 27, `LTH` 24, `STM` 22, `REF` 17, `DRY` 17, `OTH` 15, `PHEAT` 14. No `EN`, `NEUOTH` or `HRS` row |
| `activity_process_register.csv` | 376 | Every register key has at least one duty row |
| `carrier.csv` | 44 | 6 gradeable carriers, all heat; `cooling` is one ungraded `intermediate` row |
| `unit.csv` | 137 | 52 units have a `grade_out`, none above 5; 41 cannot be fully costed (note 20 item 49) |
| `unit_input_output.csv` | 446 | Two rows produce `cooling`, one per chiller |
| `unit_eligibility.csv` | 2612 | 30 rows admit the two chillers, over 15 `(activity, process)` pairs |
| `activity_default_unit.csv` | 456 | 15 rows name `chiller_electric` as the default |

| Check | Result |
|---|---|
| `duty_share` sums per `(carb3_activity, process_set_id, process_id)`, ±0.015 | **0 violations** over 376 keys |
| Register processes with no duty row | **0** |
| Duty rows on a gradeable carrier with a blank `grade_rank` | **0** |
| Duty rows carrying a `grade_rank` that disagrees with the carrier's | **0** |
| Duty rows on a `primary` carrier | **11**, all `OTH` on `electricity` |
| Duty rows with no unit able to serve them | **89** — `MOT` 37, `HTH` 21, `SPC` 19, `OTH` 6, `REF` 2, `PHEAT` 2, `LTH` 1, `STM` 1 |
| Heat duty rows at rank 6 (`heat_gt1000`) | 18, and no unit in the library has `grade_out` 6 |
| Units with a gradeable primary output and a blank `grade_out` | 1, `solar_thermal_flat` |
| Units whose `grade_out` differs from their primary output's rank | 3, `hp_thermal_store_2h`, `_4h`, `_8h` (3 against 2) |
| Multi-duty process keys | 51, carrying 80 of the 151 `fallback` rows |

**The 22 back-derived rows are not recounted here.** Note 20 item 1 (and 1a for the
corrected counts) holds them: the `duty_share` values lane `duty_b` computed by renormalising
a process's own vector shares, which §3.3 now forbids. Two rows this plan touches may be
among them and must be checked against that list, not re-derived: `Large industrial
(> 20,000 m2) NEC / other_process` (`OTH` 0.36 on electricity, `LTH` 0.64) and
`Oil refinery, gas processing etc / alkylation` (`REF` 0.03, whose provenance says the split
was "computed from published vector weights").

---

## 2. The eleven `OTH` rows on `electricity`

§3.4 now says an `OTH` row on a fuel is invalid, and V34 (duties are services at a grade)
rejects it. Each needs a service. **Seven are not motive power**, so two routes are
proposed and one needs a decision.

| # | Activity / process | Equipment the register names | Proposed service | Evidence needed |
|---|---|---|---|---|
| 1 | Laboratory / `lab_equipment` | ULT freezers, incubators, autoclaves, instruments, IT | `electric_service` | SLAB2011 Table 7 split of instruments vs ULT freezers; the freezers are `cooling_lt0` if the source separates them |
| 2 | Laboratory / `lighting` | lab and circulation lighting | `electric_service` | none beyond the existing row |
| 3 | Large industrial NEC / `other_process` (0.36) | site-specific plant | `electric_service` | MECS 2022 Table 5.2 definition of "other process use"; check against note 20 item 1a first |
| 4 | Mill / `other_process` | screening, packing lines | **`motive_power`** | CTV059 already cites motors and compressed air |
| 5 | Mineral Production - Gas / `power_generation` | gas turbines, gas engines | **no duty** — delete the row | note 20 item 37: a generator is a unit, and the process presents no duty |
| 6 | Motor Vehicle Works / `welding` | spot-welding robots, weld guns | `electric_service` | LBNL50939 Table 2; resistance welding is electric heat with no fuel alternative |
| 7 | Newspaper print works / `prepress_platemaking` | CTP platesetters, plate processors | `electric_service` | none beyond the existing row |
| 8 | Shipbuilding / `welding_fabrication` | arc welding sets, panel lines | `electric_service` | EPA_SHIP chapter |
| 9 | Wafer Fabrication / `process_tools` | lithography, etch, CVD, implant, CMP | `electric_service` | HUCHUAH2003 |
| 10 | Works / `other_process` | test rigs, fume extraction | **`motive_power`** | MECS 2022 Table 5.2; fume extraction is fan load |
| 11 | Workshop / `other_process` | test rigs, battery charging | `electric_service` | MECS 2022 Table 5.2; battery charging is not shaft work |

**Why not `motive_power` for all eleven.** It is the cheapest fix and it is wrong for seven
rows: a motor-efficiency unit would be offered to lithography scanners and lighting, and
the motive duty would be overstated by exactly the error §3.3 warns about for oxy-fuel and
plasma cutting. **Why not leave them on `electricity`.** C8 (carrier balance) goes circular
at the `electricity` node, which is the reason §3.4's rule exists.

**Decided 2026-09-24: a new service carrier, `electric_service`**: `intermediate`,
internal, not gradeable. It adds one row to §3.4's table and one carrier row, and it is where
lighting and ICT efficiency options can later attach. **The producer is the existing
`generic_process_elec`, not a new `electric_end_use` unit** as first proposed: it is already
the incumbent in `activity_default_unit.csv` for these processes and already eligible for
all but one, and COMIT gives it a sourced coefficient — 1.0101 PJ of electricity per PJ of
service (`IFDOTHELC01` and eight other sector copies; `INFOTHELC01` is 1.1765). Giving it
that coefficient pair also takes it off the uncostable list. **Applied 2026-09-24:** the
seven rows marked `electric_service` above and Chemical Works `electrochemical_processes`
are on the new carrier; `generic_process_elec` gained its two `unit_input_output` rows and
an eligibility row at Wafer Fabrication `process_tools`; the default unit at Wafer
Fabrication `process_tools` (was `motor_elec`) and at Large industrial NEC `other_process`
(was `generic_process_gas`) is now `generic_process_elec`. Rows 4, 5 and 10 are not yet
done.

**The four `OTH` rows on `motive_power` get the same scrutiny.** Aircraft works, Factory and
Industrial NEC `other_process` are plausibly shaft work. Chemical Works
`electrochemical_processes` (chlor-alkali cells, electrolysers) is not: electrolysis is
`electric_service` under the recommendation.

**No `OTH` row is served by an `OTH` unit today.** The seven `generic_process_*` units that
`unit_eligibility` offers for `OTH` carry no `unit_input_output` rows at all. Six of the
fifteen rows — the four on `motive_power` and the two Laboratory rows — have no serving unit
of any kind. The other nine look served only because a generator admitted at the activity
(a CHP, PV) produces `electricity`: that is the circular node §3.4 forbids, not coverage.

---

## 3. The seventeen `REF` rows and their bands

The rule is §3.4's: **a cooling duty takes the band of the coldest temperature it needs.**
Four rows go to `cooling_lt0`, thirteen to `cooling_0_15`, none to `cooling_gt15` under that
rule — though one (the distillery) should be split so its cooling-tower share can land there.

| # | Activity / process | Equipment | Proposed band | Evidence needed | Source in hand? |
|---|---|---|---|---|---|
| 1 | Abattoir / `refrigeration_chilling` | ammonia plant, blast chillers, cold stores | `cooling_lt0` | freezer-store temperature; share of chill (0–4 °C) vs freeze (−18 °C and below) if a split is wanted | BREF_SLAUGHTER, for the share only |
| 2 | Aircraft works / `process_cooling` | chillers, environmental test chambers | `cooling_0_15` | chilled-water supply temperature; whether test chambers dominate | **no** |
| 3 | Artificial Fibre Works / `spinning_hvac` | air washers, AHUs, chillers | `cooling_0_15` | quench-air and chilled-water temperature | POLBREF2007, document level only |
| 4 | Brewery / `refrigeration` | glycol chillers, ammonia plant, FV jackets | `cooling_lt0` | glycol supply temperature (typically −4 to −6 °C) | BA_ENERGY, document level only |
| 5 | Chemical Works / `refrigeration` | ammonia/HFC sets, chilled water plant | `cooling_lt0` | whether sub-zero sets or chilled water dominate; low confidence either way | **no** |
| 6 | Creamery / `refrigeration` | ammonia/glycol chillers, cold stores | `cooling_0_15` | ice-water and cold-store temperatures (dairy stores are chill, not freeze) | LBNL_DAIRY |
| 7 | Distillery / `cooling_systems` | condenser pumps, cooling towers, yeast refrigerators | `cooling_0_15` now; **split** recommended | a share between condenser cooling (`cooling_gt15`) and yeast chilling (`cooling_0_15`) — an uncoupled split under §3.2 | BALMENACH_CS, document level only |
| 8 | Factory / `process_cooling` | chillers, refrigerated dryers | `cooling_0_15` | none beyond MECS | MECS2022_T52 |
| 9 | Food Processing Centre / `refrigeration` | ammonia plant, chill/freezer stores | **`cooling_0_15`** — decided 2026-09-25 | none further: the food-and-drink worked example now states chilled water with no freezer store, and this row cites it | the worked example, **done** (§6) |
| 10 | Industrial NEC / `process_cooling` | chillers | `cooling_0_15` | none beyond MECS | MECS2022_T52 |
| 11 | Large industrial NEC / `process_cooling` | chillers | `cooling_0_15` | none beyond MECS | MECS2022_T52 |
| 12 | Maltings - Non Trad / `refrigeration_attemperation` | chillers for steep/germination air | `cooling_0_15` | germination air temperature (about 14–16 °C, which needs chilled coils) | **no** — the row already says so |
| 13 | Mill / `process_cooling` | chillers | `cooling_0_15` | a source that is about cooling: the cited CTV059 is about motors and compressed air | **no** |
| 14 | Oil refinery / `alkylation` (0.03) | refrigeration compressors | `cooling_0_15` | reactor temperature (sulphuric-acid alkylation runs about 5–10 °C); check the 0.03 against note 20 item 1 first | oil_roadmap_2015, for the share only |
| 15 | Wafer Fabrication / `chilled_water_plant` | centrifugal chillers, cooling towers, PCW | `cooling_0_15` | chilled-water supply temperature; SST2004 gives cleanroom conditions, not the plant's | partial |
| 16 | Works / `process_cooling` | quench systems, chillers | `cooling_0_15` | whether quench water (cooling-tower band) or chillers dominate | **no** |
| 17 | Workshop / `process_cooling` | coolant chillers, refrigerated dryers | `cooling_0_15` | none beyond MECS | MECS2022_T52 |

**No row's current source names a temperature**, and five (2, 5, 12, 13, 16) have no source
that bears on the band at all. The evidence rule in Task 3 says what they get meanwhile.

**Two `REF` rows have no unit at all today.** `Artificial Fibre Works / spinning_hvac` is
offered space-heating boilers, heat pumps and a motor, but no chiller; `Oil refinery /
alkylation` is offered only `refinery_process_heat_gas`. Both are eligibility gaps, fixed in
Task 4.

**`heat_pump_lt_reject` is eligible at 16 of the 17 `REF` processes and draws `heat_lt60`
that nothing there produces.** It is meant to recover a chiller's condenser heat, but neither
chiller carries a `reject` row, so the draw has no source. Task 4 adds the reject rows.

---

## 4. Cooling carriers and units

**Carriers.** `carrier.csv` gains `grade_family` (heat on the six heat rows, cooling on the
new three) and three rows — `cooling_lt0` (rank 1, `<0C`), `cooling_0_15` (rank 2, `0-15C`),
`cooling_gt15` (rank 3, `>15C`) — each `intermediate`, `may_dispose` true, `may_import` and
`may_export` false. The ungraded `cooling` row is retired once nothing references it: two
`unit_input_output` rows, 17 duty rows, and the worked examples of §6.

**Units per band.** D13 (one primary carrier per unit) is about fuel, not refrigerant, so a
refrigerant variant stays a separate unit only where its costs differ.

| Band | Units needed | Coefficient per unit of cooling | Today |
|---|---|---|---|
| `cooling_lt0` | electric vapour-compression refrigeration at a sub-zero evaporator (ammonia or HFO) | electricity about −0.5 to −0.7 (COP about 1.5–2), `reject` to `heat_lt60` about +1.5 to +1.7 | **none** |
| `cooling_0_15` | electric chiller (existing `chiller_electric`, COP 3, air-cooled); absorption chiller on `heat_100_150` or `heat_60_100` (COP about 0.7) — the unit that turns CHP or kiln reject heat into cooling | electric: −0.20 to −0.33; absorption: heat −1.4, `reject` about +2.4 | `chiller_electric` only |
| `cooling_gt15` | cooling tower (`draws_ambient` true); dry cooler | electricity about −0.01 to −0.05 per unit of heat rejected | **none** |

The ranges are orders of magnitude to size the work, **not values to enter**: every
coefficient needs a source under D6 (tiered cost provenance). `grade_out` on a cooling unit is
its coldest band (§3.5): 1, 2 and 3 respectively.

**The `chiller_electric_hfo` anomaly.** It is COMIT's `ICHREFEHFO01`, "advanced
refrigeration with HFO refrigerant", and its coefficient is electricity −1.11111 per unit of
cooling: a COP of 0.9 for the unit labelled advanced, against `chiller_electric`'s 3.0. The
3.0 came from the food-and-drink worked example; the HFO row came from COMIT verbatim. The
likeliest reading is that COMIT's refrigeration coefficients are not COPs at all but final
energy per unit of COMIT's energy-service commodity, in which case `ICHREFEHFC01` — the
standard unit `chiller_electric` collapsed from — carries a comparable figure and the two
rows are on different conventions. **Evidence rule:** read `ICHREFEHFC01`'s coefficient from
the workbook's `technology_input_output` sheet before changing anything. If it is near 1.1
too, rebase the HFO unit on the same published COP as `chiller_electric` with a small
refrigerant penalty or none; if it is near 0.33, the HFO row is a genuine error to report
upstream.

---

## 5. `PHEAT`, `EN` and the coverage gaps in other families

**`PHEAT`.** All 14 rows are graded — 8 at rank 4, 4 at rank 5, 2 at rank 3 — and all 14
agree with their carrier's rank. **Two have no unit that can reach them**: `Oil refinery /
fcc` and `Oil refinery / hydrogen_production`, both rank 5, where the only eligible heat
source is `refinery_process_heat_gas` at `grade_out` 4. `furnace_ht_hydrogen` (rank 5)
serves the refinery's `catalytic_reforming` and `other_units` but is not admitted at these
two. **Four more rest on a single unit** — `furnace_ht_elec` alone at Artificial Fibre
Works `drawing_texturing`, Asphalt Plant `bitumen_storage_heating` and Chemical Works
`reaction_heating`, `furnace_ht_hydrogen` alone at refinery `catalytic_reforming` and
`other_units` — and the refinery rows' hydrogen units burn a carrier with no import price
(note 20 item 48), so they are servable on paper only.

**`EN`.** No duty row carries it. Ten units do — `electrolyser_alkaline`, `_pem`, `_soec`,
`smr_gas_ccs`, `atr_gas_ccs`, `gasifier_biomass_ccs`, `gasifier_coal_ccs` and the three
`electrolyser_battery_*` hybrids — reached through 14 eligibility rows and one
`activity_default_unit` row; every one produces `hydrogen`. That is legitimate: §3.4 now
says `EN` keys units and presents no duty. **What is wrong** is that
`validate_carb3_data.py` (line 444) and `data/build/check_units.py` (line 56) hold one
`DUTY_FAMILIES` set for both the duty profile and `unit.duty_family`, so the validator
cannot reject an `EN` duty row without also rejecting the ten units. Task 1 splits the set.

**The other coverage gaps are already owned, and this plan does not duplicate them.**

| Gap | Rows | Owner |
|---|---|---|
| `SPC` duties at rank 2, `boiler_spc_*` and the other `SPC` units at `grade_out` 1 | 19 unservable | note 20 item 24 |
| `HTH` at rank 6 with no unit reaching rank 6 | all 18 rank-6 rows, plus 3 at rank 5 — the 21 unservable `HTH` | note 20 item 27 (the band boundary) and the chemistry-node units, whose primary output is a product, not heat |
| Refinery `utilities_steam` at rank 4, CHPs at 3 | 1 `STM` | note 20 item 25 |
| Mobile plant, haulage, drilling and loading — diesel vehicles with no unit | 20 of the 37 unservable `MOT` | note 20 item 30 |
| `MOT` at processes where `motor_elec` is not admitted (it is admitted for 206 of the 243 `MOT` rows) | the other 17 | Task 7 below reports them; the fix is per process |
| `solar_thermal_flat` with a gradeable output and no `grade_out`; `hp_thermal_store_*` `grade_out` 3 against a rank-2 output | 4 units | Task 6 |

---

## 6. Worked examples and code that quote `cooling`

**Done 2026-09-25, as labels only.** Alexandre put the food-and-drink example's refrigeration
in `cooling_0_15` (chilled water, no freezer store), so the chiller keeps its COP of 3.00 and
no figure moved. The example, the cement example's prose and note 19 now name the graded
carrier, C10 (the grade cascade) by its new name, and five gradeable carriers where they said
four. The table below is kept as the record of what was touched (its line numbers are as at 2026-09-24, before the examples were rewritten, so they no longer point at the same text). Changing the carrier id is a
label change; choosing a band for a freezer store is not, because it questions the COP the
example computes from. **Originally none of these was edited in this plan's first pass.** Each is listed so that Task 8 can apply them in one sweep, by one
agent owning each file, as CLAUDE.md requires for anything that feeds derived figures.

| File | Lines | What quotes `cooling` or `REF` | Numeric cascade? |
|---|---|---|---|
| `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md` | 305 | carrier table row `cooling`, not gradeable | no |
| same | 359–362 | prose: `REF` resolves to `cooling` | no |
| same | 384 | `chiller_electric`, `grade_out` — | no |
| same | 451 | `chiller_electric` `cooling` +1.00000 | no |
| same | 525 | default-unit row `refrigeration` → `chiller_electric` | no |
| same | 640, 646 | duty row `REF` · `cooling` · no grade; 0.064598 PJ = 0.021533 × COP 3.00 | **yes, if the band is `cooling_lt0`** — a sub-zero COP moves the electricity, the C8 row at line 1148, and note 19 |
| same | 1148 | C8 balance row for `cooling` | follows 640 |
| same | 1810 | closed point 5 names `cooling` | no |
| `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md` | 355–357, 1734 | prose: `REF` maps to `cooling` | no |
| `docs/notes/19_worked_example_data_flow.md` | 244, 279, 286 | carrier node list; chiller at COP 3.00; the `REF` duty | follows the food-and-drink example |
| `carb3/src/carb3/sets.py` | 97–104 (as at 2026-09-24; the docstring has since moved and been rewritten for three families) | `eligible_units` docstring: admits a unit "whose `grade_out` is at or above the duty's `grade_rank`" | no numbers; the rule is heat-only and must read $\hat g$ (§5.1) once cooling carriers exist |

The `carb3` package's sources and tests mention `cooling` nowhere else, so the running slice
is untouched until the data changes.

---

## 7. Validator additions to `make data-check`

CLAUDE.md's rule for blocking against advisory stands: **a check that would turn many rows
red today is advisory until the data work lands, then it becomes blocking**; a check that
is green today is blocking from the start.

| Check | Red today | Blocking or advisory | Becomes blocking after |
|---|---|---|---|
| `grade_rank` unique **within `grade_family`**, replacing the global uniqueness in `check_carrier` (line 540) | 0 | blocking | now — and it must land first, or three cooling carriers at ranks 1–3 collide with `heat_lt60`, `heat_60_100` and `heat_100_150` |
| Every gradeable carrier has a `grade_family`; no ungradeable one does | 6 (the column is absent) | blocking | Task 2, in the same commit as the column |
| No duty-profile row on a `primary` or `emission` carrier — V34 (a) | 11 | advisory | Task 5 |
| Every `REF` row on a cooling band with its rank — V34 (c) | 17 | advisory | Task 3 — **blocking since 2026-09-25, 0 red** |
| Duty families split from unit families; no duty row on `EN`, `NEUOTH` or `HRS` — V34 (c) | 0 | blocking | now |
| A unit's `grade_out` is a rank of its primary output's family; required where that output is gradeable | 1 (`solar_thermal_flat`) | advisory | Task 6 |
| Every duty has at least one eligible unit whose primary output serves it at its rank, per C10 (the grade cascade) | 89 | **advisory, permanently for now** | not scheduled — it depends on note 20 items 24, 25, 27 and 30 |
| A unit eligible at a process draws an intermediate carrier nothing eligible there produces (`heat_pump_lt_reject` at `REF` processes) | 16 pairs | advisory | Task 4 |

The last two are counts, not failures, and belong in `make data-report` beside the
admission screen's cost-completeness count.

**All eight landed on 2026-09-25 (Tasks 1, 2 and 7), in the modes the table gives.** Red
today, as measured then: 0, 0, **3**, 17, 0, 1, 89 and **11** — the third fell from 11 when
`electric_service` took eight rows, and the last is 11 `REF` processes of 119 unsourced draws
across the library (Task 1's status says why it is not 16). The draw check matches the carrier
exactly rather than through C8's heat cascade: a boiler cascading into `heat_lt60` would feed
`heat_pump_lt_reject` in LP terms, but that is not the condenser heat the unit exists to lift.

---

## 8. Tasks

Six lanes: **validator** (`validate_carb3_data.py` and `check_units.py`), **carriers**
(`carrier.csv`), **duties** (`activity_process_duty_profile.csv`, the register),
**units** (`unit.csv`, `unit_input_output.csv`, `unit_eligibility.csv`,
`activity_default_unit.csv`), **examples** (the two worked examples, note 19), and
**carb3** (the package).

```
  Task 1 validator ──▶ Task 2 carriers ──┬──▶ Task 3 REF bands ──┐
                                         └──▶ Task 4 cooling units┴──▶ Task 8 examples
  Task 5 OTH rows (done within Task 10)
  Task 6 grade_out repairs      (independent)
  Task 7 coverage report        (after Task 1)
  Task 9 carb3 direction        (after Task 2)
  Tasks 1, 2, 7 ──▶ Task 10 consolidated units-and-duties pass (absorbs 3–6's row fixes)
```

### Task 1 — Split the family sets and make ranks unique per grade family

- **Status:** **done 2026-09-25.** `DUTY_FAMILIES` holds §3.3's eleven and `UNIT_FAMILIES`
  adds `EN`, in `validate_carb3_data.py` and `check_units.py`. `check_carrier` keys uniqueness
  on `(grade_family, grade_rank)` and checks `grade_family` presence (V34 (duties are services
  at a grade) leg (d)). New blocking check: V34 (c), no `EN`, `NEUOTH` or `HRS` duty row, green.
  New advisory checks, measured: V34 (a) **3** rows on a primary carrier (§1 said 11, before
  `electric_service`); V34 (c) **17** `REF` rows off a cooling band; `grade_out` **1** blank
  (`solar_thermal_flat`) and 3 disagreeing with their output; the unsourced-draw check **119**
  (unit, activity, process) draws with no exact producer, 71 with none even through C8's heat
  cascade, `heat_pump_lt_reject` at **11** `REF` processes rather than 16 — at the other five
  `solar_thermal_flat` or the `SPC` units make `heat_lt60`. The 89 is Task 7's.
- **Lane:** validator.
- **Goal:** the validator accepts cooling bands and rejects an `EN`, `NEUOTH` or `HRS` duty row.
- **Inputs:** `validate_carb3_data.py` lines 444–458 and 522–556; `check_units.py` line 56.
- **Change:** one `DUTY_FAMILIES` set of the eleven duty families and a separate
  `UNIT_FAMILIES` set that adds `EN`; `check_carrier` keys rank uniqueness on
  `(grade_family, grade_rank)`, reading a missing `grade_family` as heat until Task 2 adds the
  column; the advisory checks of §7 that are green or counted today.
- **Evidence rule:** none — a mechanical change against §3.3 and §3.4.
- **Verification:** `make data-check` green; `make data-report` prints the new advisory
  counts at 11, 17, 1, 89 and 16 as measured in §1.
- **Depends on:** nothing.

### Task 2 — Add the cooling carriers and `grade_family`

- **Status:** **done 2026-09-25.** `carrier.csv` has `grade_family` after `is_gradeable`
  (heat on six rows, cooling on three, blank on the rest) and rows `cooling_lt0`,
  `cooling_0_15`, `cooling_gt15` at ranks 1–3, provenance citing §3.4; 48 carriers. The
  ungraded `cooling` row stayed at the time, its provenance saying it retires after Tasks 3 and 4; it
  has since been removed from `carrier.csv`. The
  `grade_family` check is blocking and passes; `carb3`'s carrier schema and the validator's
  column list carry the column; `README_spec_tables.md` covers both band sets. `make check`
  green, 180 `carb3` tests.
- **Lane:** carriers.
- **Goal:** `carrier.csv` carries the three cooling bands of §3.4.
- **Inputs:** §3.4's band table; `README_spec_tables.md` "The heat-grade band set".
- **Change:** the `grade_family` column (heat on six rows, cooling on three); rows
  `cooling_lt0`, `cooling_0_15`, `cooling_gt15`; the README section renamed to cover both
  families. The ungraded `cooling` row stays until Tasks 3 and 4 have moved every reference.
- **Evidence rule:** the bands are the specification's; provenance cites §3.4.
- **Verification:** the `grade_family` check turns blocking and passes; `make data-check`
  green; the `carb3` tests pass, since `carrier.csv` is one of its inputs.
- **Depends on:** Task 1.

### Task 3 — Band the seventeen `REF` rows

- **Status:** **done 2026-09-25.** 3 rows on `cooling_lt0` (Abattoir, Brewery, Chemical Works)
  and 14 on `cooling_0_15`, none on `cooling_gt15`. Five cite a temperature: `UKSI_2007_191`
  (frozen food no warmer than −18 °C, the abattoir's freezer stores), `GD_CHILLERS_BREWERY`
  (glycol at 26–28 °F, vendor material, so `confidence` low), `REG853_2004` (milk held at
  ≤ 6 °C, the creamery), `OGJ_ALKY_1996` (sulphuric-acid alkylation at about 10 °C,
  `confidence` low because each UK unit's acid is not sourced) and `CARB3_WE_FOOD` (Food
  Processing Centre). The other twelve are `fallback`, `confidence` low, and name the
  equipment that decided the band; Chemical Works reads its "ammonia/HFC refrigeration sets"
  as sub-zero, the note's own low-confidence call. The distillery is **not** split: no source
  gives the share (note 20 item 62). No `duty_share` changed, so the 376 key sums hold. Both
  chillers now produce `cooling_0_15` at `grade_out` 2 — the label move of Task 4's change
  list, without which every `REF` row would have lost its unit — and the ungraded `cooling`
  carrier is retired (47 carriers). V34 (duties are services at a grade) leg (c) is a
  blocking check, `check_duty_family_carriers`, and passes; leg (a) stays advisory for
  Task 5. Unservable: 89 → 92, the three `cooling_lt0` rows at a grade ceiling until a
  sub-zero unit exists (Task 10).
- **Lane:** duties.
- **Goal:** every `REF` row sits on a cooling band with its rank.
- **Inputs:** §3 of this note; the sources named there; note 20 item 1 for the alkylation
  row's share.
- **Change:** `carrier_id` and `grade_rank` on the 17 rows, provenance citing the
  temperature source; the distillery split into two processes if a share is found.
- **Evidence rule:** a band needs a source naming the coolant, store or process temperature
  for that activity. Where none exists, the row takes the band its equipment list implies,
  `evidence_tier` `fallback` and `confidence` low, and the provenance says which equipment
  decided it. A split needs a source for its share; without one, no split.
- **Verification:** the `REF` check of §7 turns blocking and passes; `duty_share` sums still
  hold on all 376 keys.
- **Depends on:** Task 2.

### Task 4 — Cooling units, coefficients and eligibility

- **Status:** **done 2026-09-25 within Task 10, except three units with no source.**
  `chiller_electric_lt0` is new: `grade_out` 1, electricity −0.3876 per unit of cooling
  (`CIAT_ECODESIGN`: Regulation (EU) 2015/1095's minimum SEPR of 2.58 for an air-cooled
  medium-temperature process chiller at a −8 °C outlet), costs a proxy copy of
  `chiller_electric`'s, eligible at all 17 `REF` processes, and the default unit at the three
  `cooling_lt0` duties. **HFO:** `ICHREFEHFC01` carries −1.11111 too, so the evidence rule's
  first branch applies — the HFO unit is rebased on `chiller_electric`'s COP of 3.00 with no
  refrigerant penalty. All three chillers carry `reject` rows to `heat_lt60` (1 + 1/COP, a
  first-law balance), and the reject-draw advisory at `REF` processes fell from 11 to 0.
  `grade_out` 2 on both chillers and their move to `cooling_0_15` landed with Task 3; the
  `spinning_hvac` and `alkylation` eligibility gaps close in Task 10's rebuild. **Not added in this pass,
  and recorded as gaps:** an absorption chiller, a cooling tower and a dry cooler — no source
  for their cost or coefficient was found in this pass. (A cooling tower, `cooling_tower_wet`, was added in the second round, 2026-09-26; the absorption chiller and the dry cooler remain gaps.) No duty sits on `cooling_gt15`, so
  their absence leaves no row unservable.
- **Lane:** units.
- **Goal:** each cooling band has at least one costed unit, and every `REF` duty has one
  that reaches it.
- **Inputs:** §4 of this note; the COMIT workbook's `technology_input_output` sheet for
  `ICHREFEHFC01` and `ICHREFEHFO01`.
- **Change:** `grade_out` on both chillers (2 for `chiller_electric`); a sub-zero refrigeration
  unit, an absorption chiller, a cooling tower and a dry cooler, each with costs and
  coefficients; `reject` rows to `heat_lt60` on every chiller; the HFO coefficient resolved;
  eligibility rows for `spinning_hvac` and `alkylation`; `activity_default_unit` rows per band;
  the two chillers' `cooling` rows moved to their band.
- **Evidence rule:** D6 (tiered cost provenance) — COMIT reuse, then BREF or a published COP,
  then proxy, and a proxy says so. No coefficient is entered from §4's ranges.
- **Verification:** the reject-draw advisory falls from 16 to 0; the unservable count for
  `REF` falls from 2 to 0; `make data-report` shows no new uncostable unit.
- **Depends on:** Task 2; the eligibility part on Task 3.

### Task 5 — Resolve the eleven `OTH` rows on `electricity`

- **Status:** **done 2026-09-25 within Task 10, except row 5.** Mill `other_process` moved to
  `motive_power` — its cited `CTV059` names motors and compressed air, which the evidence rule
  requires — with `motor_elec` as its default. Works `other_process` did **not** go to
  `motive_power`: its cited MECS Table 5.2 names no motor, fan, pump or compressed air, so the
  rule refuses the move; it went to `electric_service`, as Workshop `other_process` did on the
  same source (the fan share is note 20 item 63). The three `OTH` rows on `motive_power` are
  served by `motor_elec` since the rebuild. **Row 5, Mineral Production - Gas
  `power_generation`, was not deleted in this round (it left the register in the second round, 2026-09-26, note 20 item 37, which supersedes the rest of this entry)**: a duty row cannot go while its register row stays
  (`make data-check` requires every register process to carry one), and deleting the register
  row cascades into the energy profile's gas shares, the load shape, the crosswalk and the
  options — a decision for note 20 item 37, not a data fix. V34 (a) (no duty on a fuel) then stayed advisory, at 1 row; it is blocking at 0 after the second round.
- **Lane:** duties, with a specification edit to §3.4 if the decision is yes.
- **Goal:** no duty row sits on a fuel.
- **Inputs:** §2 of this note; note 20 items 8, 37 and 1a.
- **Change:** `electric_service` was accepted and its part is **done** (§2): the §3.4 row, the
  carrier, `generic_process_elec` as its producer, and seven rows plus Chemical Works
  `electrochemical_processes` moved. **Still to do:** rows 4 and 10 to `motive_power`; row 5
  deleted, with the generator admitted as a unit at that activity.
- **Evidence rule:** a row moves to `motive_power` only where its source names motors, fans,
  pumps or compressed air.
- **Verification:** V34 (a) turns blocking and passes; the `OTH` unservable count falls to 0
  once `motor_elec` and `generic_process_elec` are admitted where their rows now point.
- **Depends on:** nothing now; the `electric_service` decision was taken on 2026-09-24.

### Task 6 — Repair the four inconsistent `grade_out` values

- **Status:** **done 2026-09-25 within Task 10.** `solar_thermal_flat` takes `grade_out` 1,
  the rank of the `heat_lt60` output its row already declares — no collector temperature is
  sourced, so nothing higher is claimed. The three `hp_thermal_store_*` packages take 2, the
  `grade_out` of their `heat_pump_lt_air` component, whose conversion they copy. The check
  is blocking and passes (0 blank, 0 outside the family, 0 disagreeing).
- **Lane:** units.
- **Goal:** every unit with a gradeable output has a `grade_out` in that output's family that
  its coefficients support.
- **Inputs:** `unit.csv` rows for `solar_thermal_flat` and `hp_thermal_store_2h`, `_4h`, `_8h`.
- **Change:** a `grade_out` for `solar_thermal_flat` (flat-plate collectors deliver band 1 or
  2); for the three heat-pump stores, either `grade_out` 2 or a primary output at rank 3.
- **Evidence rule:** the collector's or heat pump's rated supply temperature, cited.
- **Verification:** the `grade_out` check of §7 turns blocking and passes.
- **Depends on:** nothing.

### Task 7 — Report the unservable duties by cause

- **Status:** **done 2026-09-25.** `make data-report` carries the advisory "duty coverage"
  check, one line per unservable row with its cause and owner; `make data-worklist` (or
  `validate_carb3_data.py --unservable-csv PATH`) writes the same list to
  `docs/notes/data/build/unservable_duties.csv` for Task 10. A fifth cause joined the four:
  `duty_on_fuel`, a row on a primary carrier, which no unit can serve without making C8
  (carrier balance) circular. Re-measured on today's data: **89 of 427**, the same total and
  per-family split as §1, but the `OTH` six are different rows (see below).

  | Family | Rows | Cause | Owner |
  |---|---:|---|---|
  | `MOT` | 37 | 34 no unit of the family admitted, 3 no unit at all | note 20 item 30 (20 mobile-plant rows); Task 10, `motor_elec` not admitted (17) |
  | `HTH` | 21 | 11 grade ceiling, 10 no unit of the family admitted | note 20 item 27 |
  | `SPC` | 19 | 19 grade ceiling | note 20 item 24 |
  | `OTH` | 6 | 3 duty on a fuel, 3 unit without coefficients | Task 5 (note 20 items 8 and 37); Task 10 (note 20 item 49) |
  | `PHEAT` | 2 | 2 grade ceiling | §5, Task 10 |
  | `REF` | 2 | 2 no unit of the family admitted | Task 4 |
  | `LTH` | 1 | 1 no unit of the family admitted | Task 10 |
  | `STM` | 1 | 1 grade ceiling | note 20 item 25 |
  | **All** | **89** | 47 no unit of the family, 33 grade ceiling, 3 duty on a fuel, 3 without coefficients, 3 no unit | |

  **`electric_service` made its rows servable.** All nine `OTH` rows on it are served by
  `generic_process_elec`, including the two Laboratory rows §1 counted. The six `OTH` rows
  left are the three still on `electricity` (Task 5) and the three on `motive_power` —
  Aircraft works, Factory and Industrial NEC `other_process` — where only the coefficient-less
  `generic_process_*` units are admitted and `motor_elec` is not.
- **Lane:** validator.
- **Goal:** the 89 unservable rows are a standing, attributed count rather than a surprise
  at solve time.
- **Inputs:** §5 of this note's gap table.
- **Change:** the advisory coverage check prints each unservable row with its cause —
  grade ceiling, no unit of the family admitted, unit without coefficients, or no unit at
  all — and the note 20 item that owns it.
- **Evidence rule:** none — a report.
- **Verification:** the per-family counts match §1 on today's data, and each later task's
  count falls as stated.
- **Depends on:** Task 1.

### Task 8 — Bring the worked examples and note 19 into step

**Done 2026-09-25, labels only** (§6): the band chosen was `cooling_0_15`, so the COP branch
below never applied. What remains is Task 3 putting the reference-data row for Food
Processing Centre `refrigeration` on the same band, so that the row and the example it cites
agree again.

- **Status:** **done 2026-09-25, labels only** (above); the data row waits on Task 3.
- **Lane:** examples — one agent per file, as CLAUDE.md requires.
- **Goal:** no document quotes the ungraded `cooling` carrier.
- **Inputs:** §6 of this note; Task 3's band for Food Processing Centre; Task 4's COP for it.
- **Change:** the label rows of §6; then, if the band is `cooling_lt0` and the COP differs
  from 3.00, the food-and-drink example's `REF` electricity, its C8 row and note 19's figures,
  after a `grep -rn` of every value derived from 0.021533 and 0.064598.
- **Evidence rule:** the example's figures follow the reference data; nothing is rounded
  differently from the source.
- **Verification:** `grep -rn "\`cooling\`" docs/specs docs/notes` finds only the three band
  ids; the example's C8 table closes to 1e-6 as before.
- **Depends on:** Tasks 3 and 4.

### Task 9 — Read the cascade direction in `carb3`

- **Status:** **done 2026-09-25**, with Task 3, because the banded data needed it: without
  the family test `heat_pump_lt_reject` (heat, `grade_out` 2) sat in `mvp-dairy`'s U_q for the
  rank-2 chilled-water duty. `carb3.sets._serves` matches the duty carrier's `grade_family`
  against the unit's primary output first, then compares `grade_out` in that family's
  direction; `test_c10_cooling_runs_the_other_way` and `test_c10_never_crosses_grade_families`
  pin both.
- **Lane:** carb3.
- **Goal:** `eligible_units` admits cooling units by the cooling direction and never across
  families.
- **Inputs:** `carb3/src/carb3/sets.py` lines 94–104; §5.1's $\hat g$ and §5.5's C10 (the
  grade cascade).
- **Change:** the docstring and, when the function is written, the comparison on
  $\omega_f \cdot \text{grade\_out}$ against $\hat g$, with a family match first.
- **Evidence rule:** none — follows the specification.
- **Verification:** a unit test with a sub-zero chiller serving a chilled-water duty (admitted)
  and a cooling tower offered to a sub-zero duty (refused); `make carb3` green.
- **Depends on:** Task 2.

### Task 10 — One consolidated pass over the unit library and the duty rows

- **Status:** **done 2026-09-25.** In three commits on one branch, one owner for all six files:
  Task 3; the units (Tasks 4 and 6, note 20 item 24); then the `OTH` rows (Task 5), the
  default units and the eligibility rebuild.
  - **Eligibility is rebuilt from the join** by `build/rebuild_eligibility_join.py`
    (idempotent; its docstring is the rule). The 1,852 no-grade-filter proxy rows — plus the
    17 `chiller_electric_lt0` rows chunk 1 added — are replaced by **2,442** rows, each
    offering a costed unit with coefficients that serves a duty at that process: its family
    (the wet-heat families `LTH`, `SPC`, `STM` serve one another, `HTH` serves `PHEAT`, and a
    non-gradeable service is matched on the carrier, which is how `motor_elec` reaches an
    `OTH` row on `motive_power`), its grade family, `grade_out` in C10's direction (the grade
    cascade), and every intermediate input produced somewhere at the activity. Chemistry
    nodes and diesel mobile plant are skipped rather than given a stand-in. `dryer_steam` is
    withheld: it makes heat_150_400 from heat_100_150 with no work input (note 20 item 64).
    The 765 evidence rows (worked examples, options join, chemistry nodes, activity-level
    supply) and the rolling mills' 4 node rows are kept. `unit_eligibility.csv` has 3,207
    rows; the rows reaching an uncostable unit fell from 363 to 50.
  - **The validator** gained a blocking V19 (no unit eligible beyond its `grade_out`) check on
    the rebuilt rows (the 158 evidence rows that offer a unit beyond its grade are listed,
    not failed — `carb3` drops them from U_q); an advisory check that each default unit serves
    its duty; the coverage check now skips rows at a process whose units make a product
    (§3.9) and names a `beyond_library` cause where no unit in the library reaches the band;
    the draws check reads the activity, as C8 does, not the process.
  - **Default units:** 18 rows named a unit that could not serve their duty and now name one
    on the same fuel vector that can (motors for refinery and brine `MOT` rows, chillers for
    two `REF` rows, `furnace_ht_gas` for the refinery's rank-5 `PHEAT` rows and the fab's
    exhaust abatement, `boiler_lt_gas` or `resistance_heater_lt` for three `LTH` rows).
  - **Unservable: 92 → 38**, every one named:

    | Rows | Cause | Owner |
    |---:|---|---|
    | 20 | `MOT` diesel mobile plant, haulage, drilling and loading: no mobile-plant unit | note 20 item 30 |
    | 13 | `HTH` at rank 6 (>1000 °C): no unit in the library reaches it (kilns, pottery, foundry melting, steel reheat and secondary metallurgy, anode baking, coke ovens, cutting) | note 20 item 27 |
    | 2 | `HTH` at a chemistry node with no node unit: aluminium potlines, the beet-sugar lime kiln | note 20 item 30 |
    | 2 | `STM` refinery steam at rank 4 (`alkylation`, `utilities_steam`): no steam unit reaches rank 4 | note 20 item 25 |
    | 1 | `OTH` on `electricity`, Mineral Production - Gas `power_generation` | note 20 item 37 |

  - **Default units still unable to serve their duty: 20**, all inside the gaps above — 12
    rank-6 furnaces, the refinery's two `STM` boilers, the Mineral Production - Gas motor,
    coke ovens, the two cutting processes — plus the three `OTH` rows on `motive_power` at
    gas-only processes, whose default `generic_process_gas` has no coefficients and no
    gas-fired motive unit exists to replace it (note 20 item 65).
  - Counts in `CLAUDE.md` and `carb3/tests/test_load.py` re-measured (a dated snapshot; the totals quoted later in this log are later snapshots, and the current ones are 148 units and 3,676 eligibility rows): 138 units, 3,207
    eligibility rows, 50 reaching an uncostable unit, 1,378 including the unpriced-fuel leg,
    58 units admitted.
  - **After the PR #64 decisions (2026-09-25): 25 unservable.** `kiln_ht_gas` serves 11 of
    the 13 rank-6 rows (note 20 item 27), the steam CHPs and boilers at `grade_out` 4 serve
    both refinery steam rows (item 25), `engine_mot_gas` is the default at the three gas-only
    motive rows (item 65), and the family groups are in the live spec §3.5.1 (item 66). What
    is left:

    | Rows | Cause | Owner |
    |---:|---|---|
    | 20 | `MOT` diesel mobile plant: no mobile-plant unit | note 20 item 30 |
    | 4 | `HTH` at chemistry nodes with no node unit: aluminium potlines, the beet-sugar lime kiln, two coke-oven processes | note 20 item 30 |
    | 1 | `OTH` on `electricity`, Mineral Production - Gas `power_generation` | note 20 item 37 |

    Five default units still cannot serve their duty: the two coke-oven processes, Foundry
    `melting_holding` (a coal furnace; no coal unit reaches rank 6), Mineral Production - Gas
    `power_generation`, and the electric plasma-cutting share at Shipbuilding
    `steel_prep_cutting`. Counts: 140 units, 60 admitted, 3,263 eligibility rows, 1,391
    reaching an incomplete or unpriced-fuel unit.
  - **Second round, 2026-09-26: 24 unservable.** Note 20 item 37: Mineral Production - Gas
    `power_generation` left the register with every row that named it, its gas share folded
    into `gas_compression`, and V34 (duties are services at a grade) leg (a) is blocking at 0.
    Item 62: Distillery `cooling_systems` split 0.90 `cooling_gt15` / 0.10 `cooling_0_15`,
    served by the new `cooling_tower_wet` and the chiller. Item 63: Works stays on
    `electric_service`. Item 64: `dryer_steam` takes band-4 steam and delivers band 3, and is
    back in the join. The food and drink worked example rates the steam boilers and CHPs at
    band 4 and gives §3.5.1's family rule, not the grade, as the reason they are not offered
    for the spray dryer; its candidate sets, and so every figure, are unchanged. What is left:
    20 diesel mobile-plant rows and 4 chemistry nodes with no unit (note 20 item 30). Four
    defaults still cannot serve their duty: the two coke-oven processes, the Foundry coal
    furnace, and Shipbuilding's electric plasma-cutting share. Counts: 141 units, 61 admitted,
    3,268 eligibility rows, 375 register processes.
- **Lane:** units and duties together, one owner for all six files.
- **Goal:** every duty row has an eligible unit that can serve it at its grade and in its
  grade family, and every unit offered for a duty can actually be costed and run. The 89
  unservable rows of §1 fall to zero, or each survivor is a named, deliberate gap.
- **Inputs:** Task 7's per-row report, as the work list; §3 to §5 of this note; note 20 items
  24, 25, 27, 30 and 49; `activity_process_duty_profile.csv`, `unit.csv`,
  `unit_input_output.csv`, `unit_eligibility.csv`, `activity_default_unit.csv` and
  `carrier.csv`.
- **Change:** the per-row fixes of Tasks 3 to 6 and the remaining `OTH` rows, applied in one
  sweep rather than lane by lane, because each fix on one side of the join moves the other:
  a band change on a duty changes which units reach it, and a `grade_out` change on a unit
  changes which duties it serves. **Eligibility is rebuilt from the join** — family, grade
  family, `grade_out` against the duty's band in C10's direction, and a coefficient check —
  replacing today's proxy rows, which offer every unit of a family to every process of that
  family with no grade filter. Each base-year row in `activity_default_unit.csv` is checked
  to name a unit that produces its duty's carrier.
- **Evidence rule:** as for the tasks it absorbs: no new coefficient, grade or unit without a
  source; a duty that still has no unit after the pass is recorded as a gap with its cause,
  not served by a stand-in.
- **Verification:** the coverage check, run once at the end, reports zero unservable rows
  or only the named gaps; V19 (no unit eligible beyond its `grade_out`) and V34 (duties are
  services at a grade) pass; `make check` green; the counts quoted in `CLAUDE.md`'s data
  caveats and pinned in `carb3/tests/test_load.py` re-measured and updated in the same
  commit.
- **Depends on:** Tasks 1, 2 and 7.

---

## 9. What this plan does not settle

- **The heat band set and its placement rule** remain note 20 items 23 and 27. §3.4 now
  states the rule the reference build used; confirming or reversing it moves the cooling rule
  with it.
- **`electric_service`** was accepted on 2026-09-24 and is applied (§2); rows 4 and 10 were done within Task 10 and row 5 left the register in the second round (Task 5's status).
- **Compressed air** stays under `motive_power`, as §3.4 defers it.
- **Refrigerant emissions** — HFC leakage, which is what separates the two chillers in COMIT —
  are outside the carrier set and outside this plan.
