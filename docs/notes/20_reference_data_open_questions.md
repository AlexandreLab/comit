# Reference-data build — the open questions

**Date:** 2026-09-15 · **Companion to:** [`data/README_spec_tables.md`](data/README_spec_tables.md)

The thirteen §3 tables were built by eight research lanes under a no-invention rule, and each
lane's report ends with the questions it could not settle. This note gathers them, grouped by
what has to change to answer them, so they can be worked through in one sitting. Each item
names the report holding the full argument.

**Everything here is open unless the item says otherwise.** Items 1 and 36 were settled on
2026-09-15, items 2, 3, 4, 43 and 46 on 2026-09-16, items 5 and 16 on 2026-09-17, items
51, 53 and 56 on 2026-09-20, item 61 on 2026-09-24, item 24 on 2026-09-25, items 25, 65 and 66 and the unit half of item 27 on 2026-09-25, items 37, 62, 63 and 64 on 2026-09-26, when Alexandre decided them on PR #64, item 58 on 2026-10-01, items 69 and 70 on 2026-10-02, item 71 the same day, when Alexandre decided it on PR #81, items 72 and 73 the same day again, and item 74 the same day, when Alexandre decided note 23 and its phase 1 was built, and item 75 the same day again, when he chose the technical recoverable share, item 57 on 2026-10-07, when per-stream capture rates were built (note 24), and item 77 on 2026-10-16. Three more are settled by what the data and the specification now hold, recorded in the 2026-12-05 drift review: item 8 (by item 60's `electric_service` carrier, 2026-09-26), item 50 (spec §5.1 now defines a per-period span) and item 60 (both halves done by 2026-09-26) – **thirty-four of the seventy-nine items (numbered 1 to 79; 1a to 1c are follow-ups to item 1), with item 27 half settled**: its unit question is answered, its band-placement rule is not (`TODOS.md`).
Items 27, 78 and 79 are **partly settled**. Item 27: see above. Item 78, on 2026-12-04: the
definition and one process are done, and three parts are open. Item 79, on
2026-12-05: drying has its own carriers and 97 eligibility rows are gone, and three parts are
open. Each carries the decision inline, with the work
items 1 and 36 leave behind in items 1a and 1b, and the work item 4 leaves behind in items 44
and 45. The other **forty-two** are undecided.

## A. Questions that change the specification

These are the ones with a consequence outside the reference data.

1. **§3.3 keys duties per process; the food-and-drink worked example resolves them per
   (process, vector).** The example lists `site_services` twice at `duty_share` 1.00 each, which
   sums to 2.0 under §3.3's rule. Both duty lanes built to §3.3 and rescaled the example's two
   rows on its own delivered energy. Adding a `vector` key column to §3.3, as §3.3.1 already has,
   would make 22 of lane `duty_b`'s 31 forced splits exact. *Both duty reports, Q1.*

   **Answered 2026-09-15, in §3.2 and §3.3 of the live spec.** Not a key change. A process is
   now defined as *one unit of demand — equipment whose duties share a driver*, drawing more
   than one vector is a **flag rather than a verdict**, and every such process resolves to one
   of three cases: **coupled** (one process, a `duty_share` from a sourced technical ratio),
   **uncoupled** (split the register, one process per driver), or **alternative technologies**
   (one process, one duty at 1.00, the vector split belonging to §3.16). The operational test
   is §3.13: two duties are coupled when they would carry the same `shape_class` and
   `seasonality`. §3.3 now forbids back-deriving a `duty_share` from the process's own §3.3.1
   vector shares, which is what produced all 22 fallback rows.

   **What that leaves to do is in item 1a. Nothing validates the classification** — there is no
   `coupling` field on §3.2 and no check that a multi-vector process was ever examined. Adding
   the field is the obvious enforcement point and is **not yet decided**: it would be required
   only where §3.3.1 gives the process more than one vector, and it would need populating
   across the register's 375 rows (376 when this was written; item 37 removed one).

1a. **The eight processes the §3.2 rule reclassifies, and the counts that were wrong.** The
   earlier text here said `site_services` was "20 of 31" in lane `duty_b` and that 11 cases
   would remain. Both figures were wrong: 20 is lane `duty_a`'s multi-duty count, not
   `duty_b`'s share. Counted from
   [`activity_process_duty_profile.csv`](data/activity_process_duty_profile.csv):

   | Lane | Multi-duty processes | `site_services` | other |
   |---|---|---|---|
   | `duty_a` | 20 | 19 | 1 (the worked example's sourced `process_hot_water_and_steam` split) |
   | `duty_b` | 31 | 14 | 17 |

   Splitting `site_services` into end-use processes — **agreed 2026-09-15**, and the substance
   of item 36 — clears 33 of the 51. The residual is **eight** invented splits, and they are
   three different problems, not one:

   | Process | Written as | §3.2 case | What it needs |
   |---|---|---|---|
   | `Paper Mill / paper_machine_drying` | STM 0.91 / MOT 0.09 | **coupled** | A sourced steam-and-drive ratio per tonne. Cylinders and hood fans both follow tonnes of paper |
   | `Mineral Production - Brine / vacuum_evaporation` | STM 0.71 / MOT 0.29 | **coupled** | A sourced ratio. Steam per tonne is set by the number of effects; pump power largely is not, so it varies by plant design |
   | `Paper Mill / stock_preparation` | MOT 0.74 / LTH 0.26 | **coupled**, weakly | A source, or write `MOT` at 1.00 and name the incidental press-section heat in provenance |
   | `Wafer Fabrication / cleanroom_hvac` | SPC 0.75 / MOT 0.25 | **uncoupled** | Split. Make-up-air reheat is weather-driven (`seasonal`), fan power is `standing`. One §3.13 row cannot describe both, and today it says `standing` for the pair |
   | `Shipbuilding / painting_coating` | SPC 0.68 / MOT 0.32 | **uncoupled** | Split. Hall heating is weather-driven, extraction fans follow the work |
   | `Large industrial NEC / other_process` | LTH 0.64 / OTH 0.36 | **uncoupled** | Split. A residual catch-all bundle — `site_services` under another name |
   | `Motor Vehicle Works / paint_shop` | DRY 0.51 / MOT 0.49 | **uncoupled** | Split. The register already names three things: "booth air handling fans, ovens, e-coat". Booth fans have a real source (LBNL-50939 Table 2: 27–50% of assembly-plant electricity); the 140–180 °C bake is a separate `DRY` duty |
   | `Shipbuilding / steel_prep_cutting` | ~~HTH 0.76 / MOT 0.24~~ → **HTH 0.88 / MOT 0.12** | **coupled**, with a technology mix inside it | **Fixed 2026-09-15**, option (b) below. One residual assumption remains open |

   **`steel_prep_cutting` — fixed 2026-09-15, and the one residual assumption.** The register
   lists three things — "plasma/oxy-fuel cutting tables; **plate rolls**; gas-fired plate/forge
   heating" — which is two duties, not one. Cutting is a >1000 °C thermal duty whichever way it
   is done; plate rolls and presses are motive. But
   [`activity_process_energy_share.csv`](data/activity_process_energy_share.csv) describes
   this process's electricity as *"Plasma cutting and plate machinery"*, so the whole electric
   portion had been written as `MOT`.

   The effect was milder than first reported: the `HTH` duty **did** exist at `heat_gt1000`
   grade 6, and `generic_process_elec` was already eligible through the `plasma_electric_cutting`
   option, so C10 (the grade cascade) could see an electrifiable high-temperature duty. What was
   wrong was the **size** — `HTH` short by the plasma share, `MOT` long by it, so the premise
   electrified too little heat and too much shaft work.

   **What was applied.** [REF_ESAB] — the source this process's own `plasma_electric_cutting`
   option cites — calls CNC plasma *"standard for plate prep, replacing oxy-fuel for most
   thicknesses"*, which is warrant for treating cutting electricity as thermal duty. The energy
   profile names two electric components and weights neither, so they are taken at **equal
   weight**: of the 0.24 electric portion, 0.12 is plasma cutting and joins `HTH` (0.76 → 0.88),
   and 0.12 stays on `MOT` for plate rolls, presses, table drives and extraction — which is
   exactly the scope of the repo's own `controls_vsds` option for this process. Both rows are
   `fallback` / `low` and say all of this in their provenance. §3.16 gained a matching row: the
   `HTH` incumbent is now `generic_process_gas` 0.8636 **and `generic_process_elec` 0.1364**,
   the duty's own composition, so the electric route to a >1000 °C duty is visible to A4 (the
   baseline back-solve) rather than implied.

   > **The equal weighting is the open part.** Nothing published splits plasma cutting from plate
   > machinery at a UK yard. Equal weight is *conservative* against [REF_ESAB], which has plasma
   > as the dominant plate-prep route and would support a larger `HTH` share — so the error, if
   > any, understates electrifiable heat. A single sourced figure replaces it.

   **The two options not taken:** (a) source the split properly — still worth doing, and it is
   what the note above asks for; (c) split the register into `steel_cutting` and
   `plate_forming`, which the §3.2 driver test argues against, since both are `intermittent` and
   follow plate throughput.

   **It is also the clearest argument that §3.2, not the §3.3 key, was the right place to act.**
   A `vector` key column would have made "all electricity is `MOT`" the *rule* rather than an
   accident, entrenching the misfiling instead of exposing it.

1b. **Five duties that no rule can find: a second duty on the *same* fuel.** Lane `duty_a` met
   the same problem as item 1a and answered it differently — it wrote the dominant duty at 1.00
   and named the omitted one in `provenance` only. **Eight processes.** They are not one group:

   **Three are multi-vector, so the §3.2 rule does flag them.** They simply have not been
   reworked yet, and doing so is ordinary item-1a work:

   | Process | Vectors | Duty written | What is missing |
   |---|---|---|---|
   | Beet Sugar `crystallisation_sugar_house` | elec 0.25, gas 0.15 | `STM` 1.00 | centrifugal `MOT` and granulator `DRY` — the entire electric side |
   | Foundry `shakeout_sand_reclamation` | elec 0.04, gas 0.05 | `MOT` 1.00 | thermal sand reclamation — the entire gas side |
   | Aircraft works / Factory / Industrial NEC `other_process` | elec, gas | `OTH` 1.00 | the gas component (three activities) |

   **Five are single-vector, and nothing mechanical will ever find them.** The missing duty draws
   **the same fuel** as the one that was written — a different grade, or a different family, off
   one gas supply. The vector count cannot see it, because there is only one vector:

   | Process | Vector | Duty written | What is missing |
   |---|---|---|---|
   | Abattoir `scalding_singeing` | *(no energy-profile row at all)* | `LTH` band 2 | singeing, a direct flame above 1000 °C |
   | Abattoir `hot_water_sterilisation_cleaning` | gas only | `LTH` band 2 | the 45 °C washdown — band 1, same family, same boiler |
   | Creamery `heat_treatment_pasteurisation` | gas only | `LTH` band 2 | UHT at 120–140 °C — band 3, same family, same fuel |
   | Creamery `evaporation_drying` | gas only | `DRY` band 4 | the falling-film evaporator's own band-3 steam |
   | Artificial Fibre `drawing_texturing` | elec only | `PHEAT` band 4 | the draw-frame machine drive |

   **This is the standing limitation of the §3.2 rule, and §3.2 now says so.** A process showing
   one duty family at 1.00 is *unexamined*, not *confirmed simple*. Finding these needs someone
   reading process descriptions, not a validator. **A missing duty is worse than a wrong share**:
   a bad number is visible to C10 (the grade cascade), an absent one is not.
   *`DONE_duty_a.md`, "Gaps".*

1c. **The `coupling` field — six things to decide before it can be built.** §3.2 defines the
   three cases (coupled, uncoupled, alternative technologies) but carries no field holding the
   answer, so an unexamined process is indistinguishable from a classified one.

   | # | Decision | Note |
   |---|---|---|
   | 1 | **Scope** | Required only where §3.3.1 gives the process more than one vector — about **102 of 353 covered processes** (counted 2026-12-05 from `activity_process_energy_share.csv`: 353 processes carry an energy share, 102 of them on more than one vector), not all 375 register rows |
   | 2 | **Enum** | `coupled` / `uncoupled` / `alternative_technologies`, and whether to add `unexamined` so a backfill can be honest about what nobody has looked at |
   | 3 | **Blocking or advisory** | Does an unclassified multi-vector process fail `make data-check`? Blocking is the point of the field, and it means ~102 rows must be classified before the table ships |
   | 4 | **What the validator asserts** | The checks fall out of the enum: `uncoupled` ⇒ exactly one duty row; `alternative_technologies` ⇒ one duty row **and** more than one §3.16 row; `coupled` ⇒ more than one duty row, none tiered `fallback` once a ratio is sourced |
   | 5 | **Where it lives** | §3.2, not §3.3 — it is a property of the process, not of a duty |
   | 6 | **Who backfills** | ~102 rows is a lane, not an afternoon |

   It cannot catch the five single-vector cases in 1b either way; nothing can.

2. **§3.13 marked `duty_factor` and `peak_to_mean` required, and all 371 rows are blank (370 today).** No
   published load profile met the no-invention rule. *`DONE_loadshape.md`, Q1 and Q3.*

   **Answered 2026-09-16, in §3.13 of the live spec.** Both fields are now optional, and a
   blank means *shape known, magnitude not*. Where blank, §5.6 (the peak method) defaults
   `duty_factor` to 1.00 — the process runs on the plant's schedule, §3.12's shift pattern —
   and `peak_to_mean` to 1.00, no within-shift peakiness. That rebuilds the peak as the mean
   load over operating hours, the floor of the true peak, so C11 (the connection-capacity
   constraint) is lenient under it and never overstates a connection. The spec says in
   terms that the default is a conservative assumption informed by no data: it is not
   written into the table, the class table's indicative ranges are not the fallback, and a
   peak built from defaults is flagged in the output. The worked examples' 14 illustrative
   values stay in the examples and are **not** adopted as seeds, so that fourteen processes
   do not carry a precision the other 357 lack. Q3 of the lane report is closed by that.
3. **§3.13's and §3.14's `process_id` foreign key is one column short.** `process_id` is unique
   only within an activity. The table carries `carb3_activity` as an extra key; the spec should
   say so. *`DONE_loadshape.md`, Q4.*

   **Answered 2026-09-16, in the live spec.** The spec now says what the table and the
   validator already do. §3.13 keys on `(carb3_activity, process_id)`, references the register
   on the pair, and demotes `shape_id` to a surrogate (the column was removed on 2026-12-04, with
   `runs_when_idle`, which repeated the `standing` class); a key rule there records why the pair is
   needed (`dewatering_pumping` is `flat` at one activity and `standing` at another). §3.14,
   §3.9, §3.10 and §3.15, which had the same bare `process_id → activity_process_register`,
   now resolve through the premise's own `carb3_activity`. No data or validator change. The
   two options not taken: making `process_id` globally unique, which renames 141 register rows
   and everything citing them; and one shape row per name, which `dewatering_pumping` and the
   coming `site_services` split both break.
4. **`unit_input_output`'s `(unit_id, carrier_id)` key blocks two real cases**: every storage
   unit (consumes and produces the same carrier) and `ccs_amine`'s reboiler CO₂, which the cement
   example already flags. A `flow_direction` or `role` column in the key fixes both.
   *`DONE_units.md`, Q3 and G8.*

   **Answered 2026-09-16, in §3.6 of the live spec.** The key is now
   `(unit_id, carrier_id, role)`, and `role` replaces the three booleans
   `is_primary_output`, `is_reject` and `is_fuel_input` with one seven-value enum:
   `fuel_input`, `aux_input` and `emission_input` consume, `primary_output`, `coproduct`,
   `reject` and `emission` produce. `ccs_amine` now holds `co2_fuel_fossil` twice — the kiln's
   at −352.57000 as `emission_input` and its reboiler's at +106.59000 as `emission`, both in
   kt per Mt of `co2_captured` (item 56 corrected the basis) — so the cement
   example's ⚠ is closed and its §13 item 10 with it. A store's charge leg is `aux_input` and
   its discharge leg `primary_output`.

   **The role rather than a bare `flow_direction`, because the direction was already in the
   sign.** What was *not* written down anywhere was whether an unflagged positive row was a
   co-product or a declared emission, and whether an unflagged negative one was an auxiliary
   input or captured CO₂; both were being inferred at read time from `(sign, carrier_kind)`,
   which is the same implicit derivation that produced the defect. V31 now checks that the
   role, the sign and the carrier kind agree, and that the triple is unique.

   **The 446 existing rows were migrated mechanically** by
   [`migrate_io_roles.py`](examples/migrate_io_roles.py), committed so the classification is
   auditable rather than asserted: 100 `fuel_input`, 115 `aux_input`, 4 `emission_input`, 111
   `primary_output`, 23 `coproduct`, 59 `reject`, 34 `emission`. The three booleans were
   mutually exclusive on every row and agreed with the sign on every row, so only the two
   unflagged buckets needed a discriminator, and `carrier_kind` supplied it.

   **What this does not do is make storage modellable.** The four standalone storage units
   (`battery_2h`, `battery_4h`, `thermal_store_hot_water`, `thermal_store_steam`) can now be
   written down, and still have no coefficients, because no published round-trip efficiency was
   found for the two thermal ones — that is item G7/G8 of `DONE_units.md` and is unchanged.
   PD2 (storage earns through hybrid units and through β) is also unchanged: β, the firm-capacity
   contribution in C11 (the connection-capacity constraint), is still the only way a standalone
   battery is worth building.
5. **Which host does a capture train name in `abates_unit_id` once D13 (a unit is family-or-node
   × fuel) has split the host into three?** Eleven of thirteen abatement units are blank. Making
   it a `process_id` matches how the cement example reasons. *`DONE_units.md`, Q2 and G3.*

    **Answered 2026-09-17, by removing the column.** Neither option was taken: `abates_unit_id`
    held one host and the question was which one, so the field was the defect. §3.5 drops it and
    the new §3.5.3 `unit_abatement_host` carries one row per (train, host) pair —
    `docs/notes/data/unit_abatement_host.csv`, **37 rows over all 13 abatement units**, none
    blank. The cement trains name the four kilns of `ICMKLND01`'s D13 fan-out; C3 and C4 take the
    **earliest** remaining life among a train's hosts, which at the cement works is one value
    because all three cohorts there are 2004. V33 (b) (every train names its hosts) is blocking
    in `make data-check`. A `process_id` would not have worked: `ccs_amine_ironmaking` hosts
    `hisarna_coal` and `tgr_blast_furnace_coke` but **not** `blast_furnace_coke`, all three of
    which share `blast_furnace_ironmaking`.
6. **Where does a demand-side option live?** Thirteen library options (insulation, controls,
   warm-mix asphalt) reduce a duty and change no unit, so `unit_eligibility` cannot express them.
   *`DONE_eligibility.md`, Q1.*
7. **§3.5.1 requires `process_id` in the key, and supply units have none.** Both worked examples
   leave it blank for PV and batteries; the table follows them. *`DONE_eligibility.md`, Q4.*
8. **`OTH` binds `electricity`, a primary carrier, on 15 rows** (lighting, welding, fab tools,
   electrolytic treatment), because §3.4 offers no service carrier for them. The knock-on is §7
   attribution: the consuming unit looks like a fuel burner. An `other_service` intermediate
   would fix it; lane `units` needs the same carrier for 7 generic units. *`DONE_duty_b.md` Q3,
   `DONE_units.md` Q6.*

   **Settled 2026-09-26, by item 60's `electric_service` carrier (§3.4).** The service carrier
   is `electric_service`, not `other_service`. Counted 2026-12-05: no `OTH` row in
   `activity_process_duty_profile.csv` sits on `electricity`; 64 are on `electric_service` and
   4 on `motive_power`, and V34 (duties are services at a grade) leg (a) is blocking.
9. **§3.16's `evidence_tier = sector_statistic` on the food-and-drink example is wrong by the
   statistic it cites.** DUKES 7.4 and ECUK U4 give food and drink a CHP share of 0.235, not the
   0.60 the example asserts, and the eligible unit there is `chp_gas_ccgt`. §3.2's arithmetic
   downstream of the 0.60 changes. *`DONE_default_unit.md`, Q7.*
10. **The cement worked example says "no unit here draws ambient heat" while listing
    `pv_rooftop`,** whose only coefficient is its output. The build sets `draws_ambient = TRUE`
    on PV and solar thermal, or V2 (the round-trip check) fails them. *`DONE_units.md`, Q10.*
11. **§3.6's "must close on energy" and V2's round-trip are different tests**, and
    `boiler_lt_gas` passes one and fails the other. *`DONE_units.md`, Q9.*
12. **`earliest_year` appears in §3.5's prose but not its field table.** *`DONE_units.md`, Q8.*
    **Partly moved, checked 2026-12-05.** The field now has a row, but in §3.5.1's
    `unit_eligibility` table (a per-process screen), not in §3.5's `unit` table, which has none.
    §3.5's prose on D13 (a unit is family-or-node × fuel) still lists `earliest_year` among the
    attributes that differ by fuel. Still to say: whether the field belongs on the unit or only
    on the eligibility row, and if the latter, to reword that sentence.
13. **`unit.min_viable_scale` and `unit_eligibility.min_duty` look like the same number in two
    places.** Neither has a source beyond the worked examples. *`DONE_units.md` Q4,
    `DONE_eligibility.md` Q3.*
14. **The data-migration document's items C1–C8 collide with constraints C1–C12.** Every lane had
    to disambiguate in prose. Renaming them (M1–M8, say) is cheap while few documents cite them.
    *`DONE_eligibility.md`, Q5.*

## B. Questions about the carrier set and the emission factors

15. **Gross or net calorific basis?** Twelve carrier factors are on DESNZ gross CV and four on UK
    ETS MRR net CV. The MRR values are what both worked examples already use (56.1, 63.1, 94.6).
    The lane recommends moving everything to MRR net CV. *`DONE_carriers.md`, Q1.*
16. **Do the `ef_<carrier>` series carry the gross factor or the net-of-biogenic one?** The files
    say gross, on the D15 (every emission is a carrier) reading; both worked examples say net.
    Getting this wrong zero-rates biomass twice or not at all. *`DONE_carriers.md`, Q5 — the
    lane says settle this first.*

    **Answered 2026-09-17: gross, and the files were right.** Both worked examples were
    brought to it rather than the other way round. Cement's §6.3 carries `waste_derived_fuel`
    at **92.0 gross** with `biogenic_fraction` 0.5109, from which A6 (the problem builder)
    derives fossil 44.9972 and biogenic 47.0028; food and drink's carries `solid_biomass` at
    **97.22 gross** with `biogenic_fraction` 1, from which A6 derives a `co2_fuel_biogenic`
    coefficient and no fossil one. Neither pre-splits, so §7.3's zero-rating applies exactly
    once. The decision underneath it (Alexandre, 2026-09-17) is that **biogenic CO₂ is part of
    a site's accounted emissions**: it is derived, it balances through C8 (carrier balance)
    like any other emission carrier, and it is reported as a vented `zero_rated` quantity —
    free to vent, not absent. Item 15 (gross or net *calorific* basis) is a different question
    and is still open.
17. **`waste_derived_fuel` is mapped to COMIT's inorganic MSW code, yet the cement example gives
    it a biogenic fraction of 0.511.** Both cannot be right; the fraction is blank. *Q7.*
18. **Grid electricity: average or long-run marginal factor?** Both series are in the file; they
    differ by 29% at the base year. *Q2.*
19. **Carbon price: Green Book appraisal value (£244/t at 2021) or UK ETS market price (£44/t)?**
    The worked examples use neither. *Q4.*
20. **Hydrogen `available = FALSE` on all 63 rows** because nothing published names a region for
    the 2031 network; C9 (infrastructure availability) therefore removes every hydrogen unit. The
    minimal defensible relaxation is stated but not applied. *Q6.*
21. **Should `carrier.csv` gain a `steam` carrier?** The 21 COMIT `Steam` technologies carry no
    carrier on either side of the lineage join. *`DONE_lineage.md`, Q5.*
22. **Eight carriers the options library's `displaces` column needed and the set lacks**: ammonia,
    biochar, raw biogas, HVO, petroleum coke, refinery fuel gas, marine gas oil, bio-feedstock.
    *`DONE_eligibility.md` §2.* **Seven today (2026-12-05):** `carrier.csv` now holds `ammonia`;
    the other seven are still absent.

## C. Questions about the heat-grade bands

23. **The six-band set is this build's proposal.** Rank 1 (`<60C`) is used by one duty row;
    lane `duty_b` found no duty below 60 °C at all. *Both duty reports.*
24. **All 48 space-heat duties sit at band 2, and `unit.csv`'s `SPC` units have `grade_out` 1.**
    One side must move or no unit can serve space heat. *`DONE_default_unit.md`, Q1.*
    **Settled 2026-09-25 on the unit side** (note 22 Task 10): the five fuel-fired `SPC`
    boilers supply the conventional UK LPHW circuit at 82/71 °C (`CIBSEJ_RETURN`, the source
    the 48 duty rows already cite for band 2), so they now produce `heat_60_100` at
    `grade_out` 2 with unchanged coefficients. `heat_pump_spc_air`, `resistance_heater_spc`
    and `heat_exchanger_spc_steam` stay at band 1: nothing sourced puts their supply above
    60 °C, so a space-heat heat pump cannot serve an LPHW duty — a real limit, not a data
    gap. The 19 `SPC` rows this item made unservable are servable. **Since 2026-10-02 (item 73),
    34 of the 48 `SPC` rows sit at band 1 (`heat_lt60`) and 14 at band 2 (`heat_60_100`).**
25. **Refinery steam is band 4 and every CHP tops out at band 3.** *`DONE_default_unit.md`, Q2.*
    **Still open, 2026-09-25:** two rows now, `utilities_steam` and `alkylation`'s steam share.
    The eligibility rebuild (note 22 Task 10) no longer lets `refinery_process_heat_gas`, a
    fired process heater, stand in for a steam raiser, so no unit reaches either. Either the
    CHPs and boilers get a sourced rating above 150 °C, or the refinery's steam is placed at
    band 3.

    **Decided 2026-09-25 (PR #64): the units move.** `grade_out` 4 on the ten steam-raising
    CHPs and on four boilers, each on its source: the three gas-turbine CHPs on `EPA_CHP_CT`
    (HRSG steam up to 1,200 psig and 900 °F; the cost basis itself is saturated steam at
    150 psig, 186 °C), the five CCGT and two steam-turbine CHPs on `EPA_CHP_ST` (industrial
    process steam at 150–250 psig, 186–208 °C), and `boiler_lt_gas`, `boiler_lt_hydrogen`,
    `boiler_lt_biomass` and `resistance_heater_lt` (the electrode boiler) on `BEIS_IFS2018`
    (high-pressure steam at 190–240 °C raised on site, and each boiler "suitable for all
    processes where steam, at different pressures, is used"). Primary outputs and coefficients
    are unchanged, so no worked-example figure moves; the worked examples still rate those
    units 3 because their duties need no more. **Not changed:** the LPG, coal, oil and
    biomethane boilers (no source in hand names their steam conditions), the hydrogen fuel-cell
    CHP (it makes hot water, not steam), and the thermal-store packages. Both refinery steam
    rows are servable.
26. **`heat_exchanger_lt_steam` consumes and produces the same band** (LTH and STM both at
    rank 3), so it has no coefficients. *`DONE_units.md`, G10.*
27. **Lime calcination at band 5 or 6? Non-ferrous foundry melting at 6?** *`DONE_duty_a.md`,
    Q2 and Q7.* **Band-boundary convention** (upper bound inclusive) to confirm. *`DONE_duty_b.md`, Q7.*
    **Written into the live spec §3.4 on 2026-09-24, still to confirm.** §3.4 now states the
    placement rule this build used — a heat duty takes the band holding the hottest temperature
    it needs, a cooling duty the band holding the coldest — and reads band edges as the labels
    do (lower edge in, upper edge out). Confirm or reverse; the cooling rule mirrors whichever
    stands. **13 duty rows hang on it (2026-09-25):** every `HTH` row at rank 6 is unservable
    because no unit in the library reaches rank 6 — the furnaces stop at 5. Confirming the rule
    needs a furnace rated above 1000 °C with a source; moving the boundary would re-band the
    rows instead. Note 22 Task 10 records them as a named gap.

    **Decided 2026-09-25 (PR #64): add the unit.** `kiln_ht_gas`, a natural-gas direct-fired
    kiln or furnace at `grade_out` 6, on `BEIS_IFS2018`'s "Natural gas fired kiln" row (capex
    £665/kW, fixed opex £13.30/kW/yr, 25 years, 1.18 kWh of fuel per kWh of heat) and its
    Table 5 ("Direct - High Temperature 240-2,000 °C" for kiln firing, non-ferrous melting and
    steel rolling); availability 0.94 from COMIT's gas furnace, because the report gives none;
    `confidence` low, because the cost is a ceramics kiln's. It serves 11 of the 13 rows. **Two
    stay gaps:** Iron and/or Steel Works `coke_ovens` and Coking and Carbonising Plant
    `oven_battery_carbonisation` are chemistry nodes, where a furnace would stand in for a coke
    oven that makes coke and coke-oven gas (item 30). **Not added:** an electric
    high-temperature unit — the report's electric tunnel kiln is "Ceramics only" and at TRL 5–6,
    and no sourced induction-furnace cost was found — and a coal-fired one, so Foundry
    `melting_holding` keeps a coal furnace default that cannot reach rank 6, though the gas kiln
    now serves the row. **Count on 2026-12-05:** 18 of the 27 `HTH` rows sit at rank 6
    (`heat_gt1000`); the 13 above were the count on 2026-09-25.

## D. Questions about units and costs

28. **Should the worked examples' costs win over COMIT's?** The build takes published UK figures
    first, then COMIT; the examples' fixture costs (`kiln_dry_coal` at £260m per Mt/yr against
    COMIT's £114.78m) are used only where nothing else exists. Re-running either example against
    this data reproduces its energy flows and not its £ figures. *`DONE_units.md`, Q1.*
29. **`glass_furnace_elec` moved from £380m to £33m per Mt/yr** on the BEIS 2018 fuel-switching
    figure — an order of magnitude, worth a second look. *`DONE_units.md`, §7.*
30. **Seventeen units the option join needs and the library lacks**, headed by any diesel
    mobile-plant unit (13 register processes have no unit at all), an aluminium electrolysis
    cell, vapour recompression and an electrode steam boiler. *`DONE_eligibility.md`, §2.*
    **22 duty rows hang on it (2026-09-25):** 20 mobile-plant `MOT` rows and two chemistry
    nodes with no unit (aluminium potlines, the beet-sugar lime kiln). The eligibility rebuild
    offers them nothing rather than a stationary motor or a generic furnace as a stand-in.
    **Progress 2026-09-26: 20 of the 22 rows are served.** Mobile plant: `mobile_plant_diesel`
    (33% efficiency, machine costs, maintenance and a 7-year life from `DESNZ_NRMM2023`) is the
    base-year default at all 22 diesel mobile-plant `MOT` rows, with `mobile_plant_battery`
    (80% efficiency, cost built from the same report's component costs) as the decarbonisation
    option; both are keyed to those rows. A hydrogen machine is not added: its cost needs two
    unsourced sizing assumptions and hydrogen has no price. Chemistry nodes:
    `potline_prebake_elec` (15.5 MWh/t from `JRC_AL2023`, 1.6 t CO₂/t from `IPCC2006_V3C4`,
    capex from `WB_AL2023`) and `lime_kiln_sugar_coke` (4.25 GJ/t on coke and 785 kt CO₂/Mt from
    `EULA_ECOFYS_2014`, COMIT lime-kiln costs), with a new `aluminium` product carrier. **Still
    open: the two coke-oven processes.** The coefficients are sourced (`IS_BREF2012` Table 5.2),
    but A6 would charge the coking coal's carbon and then the coke's, and coke is a fuel carrier
    rather than a product, so §3.9 would not classify the node — both need a decision
    (`TODOS.md`).
31. **Nine COMIT technologies are `unmapped`** (three lime and two chemicals capture variants,
    two gas-fired boilers on works gases, two finishing processes): build the units or record
    them out of scope. *`DONE_lineage.md`, Q6.*
32. **Is 137 units the right size?** The brief expected about 98 before hybrids. *`DONE_units.md`, Q7.*
    **148 today (2026-12-05):** 104 converter, 15 generator, 13 abatement, 12 hybrid, 4 storage.
33. **Multi-fuel kilns are one-to-many in the lineage**; V1b needs an apportioning rule to be
    exact. *`DONE_lineage.md`, Q1.*
34. **Should the CHP share apply to `LTH` as well as `STM`?** Four rows drop if not.
    *`DONE_default_unit.md`, Q6.*
35. **Iron and steel has 840 GWh of CHP heat fuel in DUKES and no duty to put it on**, because the
    register has no steam or utilities process there. *`DONE_default_unit.md`, Q3.*

## E. Questions about the register and the existing tables

36. **`site_services` should be split** into end-use processes — at least an electrical bundle
    and a space-heating bundle. **Agreed 2026-09-15**; it is the single largest source of forced
    duty splits, 33 processes across the two lanes (19 of `duty_a`'s 20 multi-duty processes and
    14 of `duty_b`'s 31 — *not* "20 of 31 in one lane", which mixed the two). It needs no new
    evidence, because §3.3.1's existing vector shares already size both halves; splitting the
    electrical half further, into lighting, small power and compressed air, would need evidence
    nobody publishes. See items 1a and 1b for what this does *not* reach. *Both duty reports.*

    **The crosswalk is the only open part, and it is smaller than it looked.** COMIT's process
    commodities are `sector × duty × fuel`, so a space-heat node exists as `ICHSPC`, `ICRSPC`,
    `IEESPC`, `IMESPC`, `IOISPC`, `IPRSPC`, `ITXSPC`, `IVHSPC` — and **not** in `IFD` (food and
    drink), `INF` (non-ferrous), `IIS` (iron and steel) or `IPP` (paper). A separated space-heating
    process in a creamery therefore has no node to map to.

    **But space heating is not sector-specific, and COMIT's own data says so.** Every `SPC` node
    in every sector holds the same list of ordinary building-heating plant — gas boiler, electric
    boiler, hydrogen boiler, biomass boiler, heat pump, LPG, coal, and heat taken from site CHP.
    Nothing in any of them depends on what the building makes. Which subset a sector happens to
    carry varies arbitrarily (five rows in `ICR`, eight in `IOI`) and the naming is inconsistent
    (`IPR` says "Low-temperature heat space"), which reads as an artefact of how the workbook was
    assembled rather than a claim about the sectors. CaRB3 has already taken the same view:
    `unit.csv` holds `resistance_heater_spc`, `heat_pump_spc_air` and `heat_exchanger_spc_steam`
    with **no sector index at all**. What genuinely varies by sector is *how much* space heat a
    site needs — shed size, shift pattern — and that is demand, which CaRB3 holds in §3.3 and
    §3.3.1, not technology.

    **So the missing `IFD`/`INF`/`IIS`/`IPP` nodes are a gap in COMIT, not a statement that those
    sectors have no space heating.** Three ways to close it, cheapest first: map the separated
    process to the sector's `LTH` node and record a V1b divergence, which is what lane `duty_a`
    already does as a named analogue; leave the heating duty on the combined process for those
    four sectors only, splitting everywhere else; or add `SPC` nodes to the four sectors, which is
    a change to COMIT itself and not to CaRB3.
37. **`Mineral Production - Gas / power_generation` is a conversion unit, not a demand**, and
    should arguably leave the register. *`DONE_duty_b.md`, Q4.* **Still the one `OTH` row
    on a fuel (2026-09-25).** Note 22 Task 5 planned to delete its duty row; that cannot be
    done alone, because `make data-check` requires every register process to carry a duty row,
    and deleting the register row moves the activity's gas energy shares (0.25 of them), the
    load shape, the crosswalk and four option mappings. Decide whether the process leaves the
    register — and how the 0.25 is redistributed — and the row goes with it.
    **Decided 2026-09-26 (PR #64): it leaves the register.** Its register, duty, energy-profile,
    load-shape and crosswalk rows, its four option mappings, its default unit and its
    eligibility rows are gone; its 0.25 gas share joins `gas_compression` (now 0.80), because
    `NSTA_EMR` puts on-site power and compression together as the dominant upstream combustion,
    the power mainly driving compression. On-site generation is a unit the optimiser may choose,
    a CHP or a gas turbine, not a demand. The register has 375 processes; V34 (duties are
    services at a grade) leg (a) has no row left and is now blocking.
38. **SMR feedstock at oil refineries needs a `NEUOTH` row with a published feedstock/fuel
    split**; none was found. *`DONE_duty_b.md`, Q5.*
39. **`Mill`, Laboratory, Post Office Sorting Centre and Vehicle repair cannot be crosswalked** to
    COMIT and may not be modellable through V1b. *`DONE_duty_b.md`, Q9 and Q10.*
40. **`references.csv` has nine sources duplicated under two ids each.** *`DONE_duty_b.md`, Q8.*
    **Ten today (2026-12-05):** ten URLs carry two ids each, and three titles do.
41. **`retrofit_to` is empty on all 397 rows of `emissions_source_classification.csv`**, so the
    retrofit lineage cannot be derived from it. *`DONE_lineage.md`, §10.*
42. **`compressed_air`: §3.13's example list says `standing`, the food-and-drink example says
    `throughput_following`.** The table follows the example. *`DONE_loadshape.md`, Q2.*
43. **§10.2 and V20 (d) cite a `unit.is_storage` field that does not exist.** §3.5 carries
    `unit_class`, an enum whose values include `storage`, and `unit.csv` follows §3.5. Found
    2026-09-16 while doing item 4; nothing checks it.

    **Answered 2026-09-16, in §10.2 and V20 (d).** No new field. `unit_class = storage` is
    enough, because the other half of V20 (d) — "and no hybrid parent" — is a lookup against
    §3.5.2's bill of materials rather than a flag: `battery_2h`, `battery_4h` and
    `thermal_store_hot_water` are each named as a component of a hybrid and are exempt;
    `thermal_store_steam` is named by nothing and is the one unit V20 (d) actually binds
    today. A boolean would have had to be kept in step with the BOM by hand.
44. **Five `unit_input_output` rows net a fuel against a feedstock, or against a
    by-product, because the pair key left nowhere else to put the second term.** Each cites
    two COMIT rows falling on one CaRB3 carrier. **The arithmetic is correct** — every stored
    coefficient is the sum of its two source rows, checked against the workbook's
    `technology_input_output` sheet on 2026-09-16. What is wrong is what the sum *means*:

    | Row | Unit | CaRB3 carrier | COMIT rows summed | Stored |
    |---|---|---|---|---|
    | 248 | `steam_cracker_naphtha` | `petroleum_products_misc` | `INDNEUMSC` −90.72712 **feedstock** + `ICHPRO` **+5.05350** by-product | −85.67362 |
    | 256 | `steam_cracker_byproduct` | `petroleum_products_misc` | `INDNEUMSC` −19.81751 **feedstock** + `ICHPRO` **+3.93479** by-product | −15.88272 |
    | 273 | `steam_cracker_hydrogen` | `petroleum_products_misc` | `INDNEUMSC` −19.81751 **feedstock** + `ICHPRO` **+3.09015** by-product | −16.72736 |
    | 259 | `steam_cracker_byproduct` | `light_fuel_oil` | `INDLFO` −1.34181 fuel + `INDNEULFO` −2.28798 **feedstock** | −3.62979 |
    | 276 | `ammonia_smr_gas` | `natural_gas` | `IND_NGABOM` −9.95842 fuel + `INDNEUNGA` −33.99590 **feedstock** | −43.95432 |

    **Two distinct problems, and item 4 has already fixed one of them.** On rows 248, 256 and
    273 a *positive* by-product (`ICHPRO`, process by-products burned in CHP) is netted
    against a negative input — a carrier the unit both consumes and produces, which is
    exactly the case §3.6's `(unit_id, carrier_id, role)` key now holds as two rows. Writing
    them separately makes `steam_cracker_naphtha`'s 5.05 PJ of by-product visible to C8
    instead of buried in a feedstock number.

    **The other half needs a carrier that does not exist.** All five fold a `NEU`
    (non-energy use) **feedstock** into a fuel coefficient, because §3.4 has no feedstock
    carrier — which is item 22's eighth missing carrier and item 38's `NEUOTH` question. Until
    that exists the netting is unavoidable, and `ammonia_smr_gas` reads as burning 43.95 PJ of
    gas when 34.00 of it is never burnt at all. **That matters for §7**: a feedstock's carbon
    is embodied in the product, not released at the stack, so attributing it as fuel CO₂
    overstates the unit's direct emissions.

    **The provenance wording is also misleading** and should be fixed whenever the rows are:
    the bracket reads `(-43.95432 + -33.9959)`, which is the *result* and the second term, not
    the two terms. It also still cites the pair key as its reason. *`DONE_units.md`; the COMIT
    workbook sheet `technology_input_output`.*
45. **Two `unit_bill_of_materials.component_id` values resolve to nothing.** `pv` and
    `battery_8h` are named as components of the `pv_battery_*` hybrids, and `unit.csv` has
    `pv_rooftop` and no `battery_8h` at all. §3.5.2's component reference is not checked by
    `make data-check`, which is why it passes. It bites V20 (d) directly: that test asks
    whether a storage unit is named by a hybrid, and one of the three that are is named under
    an id that does not exist. Found 2026-09-16 while answering item 43. *This note.*
46. **The fuel-emissions rule was stated three times and two were incompatible; A6 now fires on
    the carrier, not the role.** §3.6 derived emissions "for every unit with a `fuel_input`
    row", while §3.4 and §5.1 both said emissions attach to any consumed `primary` carrier.
    D13 allows only one `fuel_input` per unit, so every *second* fuel a unit burns sits on
    `aux_input` and was silently zero-rated. Found 2026-09-16 by an independent review of the
    open-items triage.

    **Answered 2026-09-16, in §3.4, §3.6, §4 (A6), §5.1, §7.1 and V22.** A6 now derives fuel
    CO₂ over $\mathcal{C}^{\text{burn}}_u$ — every consumed carrier that is `primary` **and
    not** `is_indirect` — summed across carriers and roles. No new field and no new enum
    value: `is_indirect` already existed on §3.4 and already carried exactly this meaning.

    **The counts (2026-09-16).** 84 rows in `unit_input_output.csv` draw a `primary` carrier as
    `aux_input`, across 35 units. 29 are `electricity` and stay zero-rated at the unit, because
    §7.8 charges an indirect carrier on the import — that is the whole reason `is_indirect` is
    the right discriminator rather than a new flag. The other **55 are combustible** and now
    book their carbon.

    **What it changes.** 24 of the 111 units with coefficients change their derived fossil
    CO₂. Four were emitting **exactly zero** while burning fossil fuel: `steam_cracker_hydrogen`
    (0 → 4190.8), `steam_cracker_elec` (0 → 3301.0), `lime_kiln_fluidbed_wdf` (0 → 2637.8) and
    `lime_lowcarbon_elec` (0 → 1310.0). `blast_furnace_coke` rises 36%, `tgr_blast_furnace_coke`
    45%. Three of the four zero cases are named as low-carbon routes, so under a carbon price
    they were strictly dominant and free. That is a modelling defect, not an accounting one.

    **It interacts with item 44 and the figures above are not final.** The steam crackers are
    exactly the units whose rows net a `NEU` feedstock into a fuel coefficient. Part of their
    increase is feedstock carbon that a feedstock carrier will remove again. Neither number is
    settled until both land; do not quote these four in isolation.

    **The sums are load-bearing.** A unit drawing three combustible carriers would, under a
    per-carrier derivation, emit three rows on one `(unit_id, co2_fuel_fossil, emission)`
    triple — a key collision of the kind §3.6's key was widened to prevent. A6 sums first.
    *This note; independent review of the triage, 2026-09-16.*

---

## F. Questions raised by the model build

Added 2026-09-19 by the `/plan-eng-review` of
[note 21](21_mvp_slice_implementation_plan.md). These are architecture and cost-data
questions rather than reference-data ones, but they surfaced here and there is no other
standing home for them.

**Items 51–54 were added on 2026-09-20 by the build itself**, not by a review of the plan.
They are what the running model found on contact with the real tables: one reference-data
gap that stops `mvp-cement` solving (51), and three places where note 21's scope statement
does not match what the data makes the model do (52–54).

**Items 55–58 were added later the same day**, when 51 and 53 were closed and the cement
premise solved for the first time. Three are the gaps the CO₂ export route had to be built
around (55) and two coefficient defects it exposed (56, 57); the fourth is a specification
gap (58). **Items 51 and 53 are now closed** and carry their resolution inline.

47. **The PyPSA / Calliope spike named as a prerequisite has never been run.** Note 08 §2 is
    phrased as a gate, not a suggestion: *"Evaluate before writing anything … a spike might
    show 70% of COMIT is configuration rather than code … The cheapest code is code not
    written."* Note 18's milestones do not schedule it, and note 21's slice is about to write
    that code. The question has moved on since note 08 was written: the spike would now be
    evaluated against the live spec's §3 entities and §5's twelve constraints rather than
    against COMIT's R code, and the specific test is whether PyPSA's component model can
    express C10 (heat grade cascade), duty-family eligibility and the D16 (site boundary on
    the carrier) boundary without fighting it. *Note 21 §9; note 08 §2.*
48. **Eleven of the fifteen `may_import` carriers are not priced across the horizon.** Only
    `coal`, `electricity`, `light_fuel_oil` and `natural_gas` carry an `import_price` for
    every period. `heavy_fuel_oil` has a single row, at 2021 — the more dangerous shape,
    because it looks present until it is indexed. Absent entirely for
    `hydrogen`, `biomethane`, `lpg`, `solid_biomass`, `wood_pellets`, `organic_waste`,
    `waste_derived_fuel`, `coke`, `coking_coal` and `petroleum_products_misc`. A cost
    minimiser reads a missing price as free fuel, so `boiler_lt_hydrogen`,
    `boiler_lt_biomass`, `boiler_lt_biomethane` and `boiler_lt_lpg` would win on it. Note
    21's admission screen drops them and names the gap; the prices are still owed, and the
    hydrogen trajectory in particular is a scenario assumption rather than a lookup.
    *Note 21 §3.2.*
49. **Forty units cannot be fully costed.** (Forty-one when raised on 2026-09-16; recounted
    2026-12-05.) Fifteen have blank `capex`, thirteen blank `lifetime`, fifteen blank
    `fixed_opex`, and twenty-five carry no `unit_input_output` rows at all, 37 distinct units;
    three more (`lime_kiln_fluidbed_wdf`, `refinery_fixed_mix_gas` and
    `refinery_flexible_mix_gas`) declare a `fuel_carrier_id` in `unit.csv` and carry no
    `fuel_input` row, so they burn a declared fuel for free. `unit.csv:12`
    `heat_exchanger_lt_steam` is the sharpest case: `capex` 0, `fixed_opex` 0 and no
    coefficients, so it produces low-temperature heat from nothing. `make data-check` reports
    green on all of it; note 21 adds an advisory count to `make data-report`. Some of these
    may be legitimately costless placeholders and the list needs triaging rather than
    filling wholesale. *Note 21 §3.2; learning `comit-make-check-is-green-but-blind`,
    2026-09-16.* **Reach narrowed 2026-09-25:** the family rows of `unit_eligibility.csv` are
    rebuilt from the join and admit no incomplete unit, so the 40 units now reach 50 of its
    3,676 rows (3,207 when this was narrowed, 3,773 before item 79 removed 97), all of them
    worked-example or options rows (note 22 Task 10). The live counts are kept in
    `CLAUDE.md`, section "Data caveats worth knowing before quoting a number".
50. **§5.1's uniform timestep does not hold against the data.** The spec writes
    $y_t = y_{t_0} + \Delta t$ and $\ell_u = \lceil L_u / \Delta \rceil$, but
    `scenario_parameters.csv` runs 2021, 2025, 2030, 2035, 2040, 2045, 2050 — a four-year
    first gap and five-year gaps thereafter. Every present-value factor and lifetime
    conversion from $t = 1$ onward is affected. Note 21 carries an explicit year vector; the
    specification is owed the correction. *Note 21 §6.4.*

    **Settled, checked 2026-12-05.** Spec §5.1 now defines $\Delta_t = y_{t+1} - y_t$ per period,
    gives the reference scenario's $(4, 5, 5, 5, 5, 5, 5)$, and keeps a single $\Delta$ only as a
    shorthand for the uniform case.
51. **`activity_process_duty_profile.csv` carries no mass carrier, so no D5 mass duty can be
    derived.** Its 427 rows (2026-09-20) name 26 distinct `carrier_id` values and neither `cement` nor
    `clinker` is among them; every row is an energy or service carrier. `Cement Works`'s
    `cement_grinding` row is classified `MOT` on `motive_power` at `duty_share` 1.00000, so
    note 21 §3.3's minimal A2 — which reads `activity_process_register` and this table and
    nothing else — derives a 1.130000 "PJ/yr" motive-power duty from a `known_capacity` (now `known_activity`) that
    is 1.130000 **Mt/yr of cement**, and then finds no unit that can serve it:
    `grinder_mixer_elec` and `grinder_mixer_clinker_sub_elec` both clear the §3.2 admission
    screen and both have `cement` as their primary output. `mvp-cement` therefore does not
    solve; §5.2's pre-solve diagnosis names the duty and no LP is built. The premise's
    `premise_throughput.csv` row says of the same figure "this row is the premise's mass duty
    under D5", so the premise tables and A2 disagree about where a mass duty comes from.
    Closing it is a decision, not a fix: either the duty profile gains a `cement` row for
    `cement_grinding` — and the `MOT` row is reinterpreted as that process's energy mix
    rather than its duty — or A2 learns to read `premise_throughput` for the mass side of
    D5's hybrid denominators. The same question is open for every mass-denominated process
    in the table, not only cement. *Note 21 §3.3; `carb3/data/premises/README.md` finding 6;
    `carb3/tests/test_integration.py`.*

    **Closed 2026-09-20, the second way, and it was never a decision.** §3.1.2 had already
    settled it: "A row is a duty or it is evidence, and `may_export` decides which (D16).
    Where the `carrier_id` is a product with `may_export` true, the row is the premise's
    **duty** on that product under D5 — a cement works' 1.13 Mt/yr of cement is what C1
    makes it produce." The minimal A2 now reads `premise_throughput` for product duties,
    at the base year only (D12), and a process whose units make a `product` yields no duty
    from the duty profile at all — its `MOT` or `HTH` row classifies the process's energy
    need, exactly as §3.9 says, and that need reaches C8 through the unit's own input
    coefficients. `mvp-cement` derives a `cement` duty of 1.130000 Mt/yr and solves. The
    duty profile is **not** changed and gains no `cement` row. *Note 21 §3.3, T12.*
52. **On-site generation is live through the 23 `coproduct` rows, and note 21 says three
    times that it is not.** §2.1 drops $Z^{\text{exp}}$ because "no on-site generation, so
    nothing to export"; §6.3 says `MF-79` "cannot bite here: it exists because on-site
    generation makes consumption exceed import, and there is no on-site generation"; §9
    lists on-site generation, CHP and PV among the exclusions. Nothing enforces any of it.
    `unit_input_output.csv` carries 23 rows with `role = coproduct`, four gas CHPs clear the
    admission screen, and `chp_gas_ccgt` is eligible for `process_hot_water_and_steam` at `Food
    Processing Centre` with `electricity` at `+1.3` per PJ of grade-3 heat. C8 credits that
    coproduct like any other flow. Run `mvp-minimal` with `carbon_price` at zero and the
    model builds a gas CHP, spends its coproduct electricity on heat pumps, and imports **no
    electricity at all** — consumption exceeds import, which is precisely the condition
    `MF-79` exists for. Two consequences: note 21 §4.2's two-unit contest is not the contest
    the model faces at a premise whose $U_q$ holds eleven units, and `MF-79` may not be
    deferrable on the stated grounds. Nothing here is wrong in the data; the plan's scope
    statement is wrong about it. *Note 21 §2.1, §4.2, §6.3, §9.*
53. **Every capture train is unbuildable while export is out, so `earliest_year` is untested
    at the cement works.** `ccs_amine` clears the admission screen and carries `earliest_year`
    2035 and `min_duty` 0.25 on `kiln_pyroprocessing`, which is why
    `carb3/data/premises/README.md` says "the capture-train gate is live and testable". It is
    not. `ccs_amine`'s primary output is `co2_captured`, whose `carrier.csv` row is
    `may_dispose` FALSE and `may_export` **TRUE**; note 21 §2.2 leaves $x_{c,k,t}$ out, so C8
    at that node has no sink and pins the train's activity to zero however cheap it is. The
    gate is real in the data and unreachable in the slice. It becomes reachable when export
    arrives, or sooner if a CO₂ transport-network carrier is modelled as a consumer.
    *Note 21 §2.2; `carb3/data/premises/README.md`.*

    **Closed 2026-09-20.** $x_{c,t}$ is restored, narrowly: declared where
    `carrier.may_export` is true, a `premise_connection` row carries the carrier, and a
    complete price series covers every period. C8 carries its term and the objective its
    tariff; what leaves through the pipe is not vented, so it attracts no carbon charge.
    `ccs_amine` also needed an activity variable, which item 54's mechanism now gives it,
    and its `earliest_year` 2035 had to be taught to reach a unit that sits in no $U_q$.
    Two further gates are live: C9 (infrastructure availability) came partly back into
    scope for this one carrier, and the price screen refuses electricity because its
    `export_price` misses 2021. The train is now buildable — and is still not built on the
    reference data as it stands, for the reasons in items 56 and 57. *Note 21 §2.2, §2.3,
    §4.4, T13.*
54. **A process whose duty D16 suppresses still needs an activity variable, and note 21 §2.2
    removed the one that gives it.** §2.2 puts $z^{\circ}_{u,t}$ (undispatched primary
    output) out of scope on the stated grounds that there are "no internal `product` carriers
    in the synthetic premises". `mvp-cement`'s kilns make `clinker`, a `product` with
    `may_export` FALSE, and §3.9's D16 rule therefore removes its premise-level duty row —
    which the plan itself describes, adding that "C8 (carrier balance) pins the kiln through
    the `clinker` balance instead". A unit that serves no duty has no $z_{u,q,t}$, so there
    was nothing for C8 to pin: the node had no producer, the grinder was forced to zero and
    the cement duty was infeasible on a second, independent count. `carb3.sets.internal_supply`
    now names those units and `build.py` gives each a column on the dispatch dimension that
    C1 does not select — the smallest restoration of $z^{\circ}$ that makes the plan's own
    sentence true. Recorded because the specification should say which of the two it means.
    *Note 21 §2.2; `carb3/src/carb3/sets.py`.* **Widened 2026-09-20**: the rule is no longer
    about *internal* products. `ccs_amine` makes `co2_captured`, a `product` with
    `may_export` **true** and still no duty, because no premise states a throughput of
    captured CO₂. The function is now `carb3.sets.undutied_supply` and its test is "a
    `product` carrier that carries no duty at this premise", which covers both.
    **Widened again 2026-10-01**: $z^{\circ}$ now also covers duty units whose primary
    output another model unit draws (`carb3.sets.released_supply`, spec §5.2), so
    `heat_pump_ht` can lift the 60-100 °C heat the low-grade units make for their own duty.
    The specification now says which of the two it means: both.
55. **The CO₂ export route has no price anywhere in the reference data, in three places at
    once.** Each was worked around rather than filled, and each is still owed:

    | Gap | Extent | Worked around by |
    |---|---|---|
    | `infrastructure_scenario.unit_tariff` is **blank on all 63 `co2_transport` rows** | 9 clusters × 7 periods | A synthetic `co2_transport_tariff` in `scenario_parameters.csv`, £40/t flat, labelled SYNTHETIC with full provenance and a `references.csv` row |
    | `infrastructure_scenario.capacity_limit` is **blank on all 63** | the same 63 rows | Nothing. The export is unbounded above, which is safe only because C8 and the capture train's own coefficients bound it far below any plausible pipeline limit. It would not be safe at a premise that could capture its whole stack |
    | There is **no `export_price` row for `co2_captured`** | the only 6 `export_price` rows in the dataset are electricity | Not needed: CO₂ export is a cost, not a revenue, so the tariff alone prices it. The absence is correct rather than a gap, and it is recorded so that nobody adds one by analogy with electricity |

    §3.7 marks `unit_tariff` **required** and the lane brief that built the table overrode
    it with "tariffs blank unless published", which is the right call for a sourced table
    and leaves the model with nothing to read. The tariff belongs in
    `infrastructure_scenario` when a published figure exists; it sits in
    `scenario_parameters` today because that is where a carrier-and-period series with no
    cluster dimension fits, and because the model has no cluster index. **Note the
    electricity gap while you are here**: `export_price` covers 2025–2050 and **not 2021**,
    so `carb3.sets.export_windows` refuses electricity an export variable at all three
    premises — the partial-series trap of item 48, one table across. *Note 21 §2.2, §4.4.*
56. **Three cement kilns declare `co2_process` a thousandfold too small, and the capture
    train's three `emission_input` rows are on the same wrong basis.** Spec §3.6 states the
    figure outright: "525 kt CO₂ per Mt of clinker is chemistry, not a scenario
    assumption." `unit_input_output.csv` gives `kiln_dry_coal`, `kiln_dry_gas` and
    `kiln_dry_wdf` **0.52500**. Every other kiln in the table is on the kt basis —
    `kiln_dry_oil` and `kiln_calcium_looping_coal` 602.53064, `kiln_fluidbed_wdf`
    616.92145, the six `lime_kiln_*` rows 159.51915, `ammonia_smr_gas` 1489.354 — so the
    three dry-kiln rows are the outliers, not the convention. `ccs_amine`'s
    `emission_input` rows (−0.55755 `co2_process`, −0.35257 `co2_fuel_fossil`, −0.08988
    `co2_fuel_biogenic`) are shares of a Mt-denominated stream against kt-denominated
    nodes, so they need the same ×1000. Six rows in all.

    **The consequence is not cosmetic.** A6 derives fuel CO₂ from an emission factor in
    kt/PJ, so `co2_fuel_fossil` is in kt and `co2_process` is not: at `mvp-cement` the model
    vents **0.44625 kt/yr of process CO₂ where the cement worked example's own §8.1 says
    446.25 kt/yr**, and the carbon bill of a cement works is understated by 58%. Capture
    then has almost nothing worth capturing against £55m/yr of reboiler gas, auxiliary
    power, capex and opex, so it is **never built at any tariff, including zero**, and
    note 21 §4.4's sensitivity is flat. Corrected in a scratch copy of the reference root,
    the breakeven tariff is £286/t and capture is built at 2035. **Not fixed here**: this
    lane was authorised one data edit and spent it on the tariff, and six coefficient rows
    are the data owner's call. *Note 21 §4.4; spec §3.6; cement worked example §8.1, §8.4.*

    **Closed 2026-09-20. The six rows are corrected and a blocking check now guards the
    basis.** The kilns' `co2_process` becomes **525** kt per Mt of clinker, which is spec
    §3.6's derivation-table figure read literally. `ccs_amine`'s three `emission_input`
    rows become **−557.55 `co2_process`, −352.57 `co2_fuel_fossil`, −89.88
    `co2_fuel_biogenic`**, in kt per Mt of `co2_captured`. Those are not a blind ×1000:
    they are the cement worked example's own §8.1 base-year stack — 446.25000, 282.18812
    and 71.93446 of 800.37258 kt — expressed as shares (0.55755, 0.35257, 0.08988, summing
    to 1) and then put on the kt-per-Mt basis the emission nodes use. The three rows still
    sum to 1000 kt = the 1 Mt the train produces, so mass closes.

    **The guard is `check_emission_coefficient_basis` in
    [`validate_carb3_data.py`](examples/validate_carb3_data.py), and it is BLOCKING.** Every
    coefficient on an emission carrier must sit inside a band derived from stoichiometry
    rather than from the data: on a mass-denominated output, **[3.667, 3666.67] kt CO₂ per
    Mt**, the ceiling being 1000 × 44/12 — a Mt of product that is pure carbon, every atom
    released as CO₂ — and the floor being that ceiling divided by a thousand, which is the
    largest coefficient that would *still* look admissible after being multiplied by 1000.
    On an energy-denominated output it is **[1.118, 1117.89] kt CO₂ per PJ**, off pure
    carbon at 32.8 GJ/t (111.79 kt/PJ, against coal's 94.6) at a 10% conversion floor. 38
    coefficients are banded and all pass; before the fix the check named
    `kiln_dry_coal`, `kiln_dry_gas`, `kiln_dry_wdf` and `ccs_amine` and said what ×1000
    would give. This is the first blocking check on a *magnitude* rather than on a key, an
    enum or a sign, and the band must not be widened to admit a row — the row is what is
    wrong.

    **Measured on `mvp-cement` at the central £40/t tariff, before and after:** the
    objective moves from **£2,205.6742m to £4,557.0832m**, vented process CO₂ at 2021 from
    **0.44625 kt/yr to 446.24977 kt/yr** — the cement worked example's §8.1 figure of
    446.25 to within 2.3e-4 kt — and `ccs_amine`, which was **never built at any tariff
    including zero**, is now **built at 2035** at 0.02493 Mt/yr of capacity. The breakeven
    tariff is confirmed at **£286/t**: the train is still built at £285/t (at 2050) and is
    not built at £286/t. Note 21 §4.4's scratch-copy figures reproduce exactly on the
    corrected tables.

    **One test changed, and it was completed rather than weakened.**
    `test_the_carbon_term_equals_the_disposal_table_charge` asserted that the objective's
    carbon term equals the sum of the disposal table's charge. §5.4 has two legs — it
    charges the venting *and* credits back the zero-rated CO₂ an abatement unit captures —
    and a captured stream is a flow into a unit rather than a disposal, so it can appear in
    no disposal row. The equality was only ever true while nothing captured biogenic CO₂
    anywhere, which is to say while item 56 was unfixed. The test now asserts
    `Z^carbon = Σ d_{c,t} charged − credit`, recomputes the credit from the reference CSVs
    rather than from `build.biogenic_capture_weights` so the two sides stay independent,
    and requires the credit to be non-zero at `mvp-cement` so the new leg is actually
    exercised. It is renamed to match. `make check` is green (2026-09-20): 25 blocking data checks, up
    from 24, and 180 tests.

    **What the fix did not touch:** the *blend* is still wrong in the way item 57 describes,
    and the capture volume is still capped at 0.02276 Mt/yr, 2.9% of the stack. Correcting
    the basis does not make a fixed stream composition into per-stream capture rates. The
    neighbour coefficients are item 59.
57. **`ccs_amine` is written as a fixed stream composition, so it can only run at the
    premise it was written for.** Its three `emission_input` coefficients — −557.55,
    −352.57 and −89.88 kt per Mt of `co2_captured` since item 56 — sum to the 1000 kt the
    train produces and state the *blend* it takes: 55.755% `co2_process`, 35.257%
    `co2_fuel_fossil`, 8.988% `co2_fuel_biogenic`. Those are the cement worked example's
    premise, which fires waste derived fuel and so has 71.93 kt/yr of biogenic CO₂ to
    offer. C8 makes the blend a hard requirement, so at any premise with a different fuel
    mix the train is capped by whichever CO₂ carrier is scarcest relative to it.
    `mvp-cement` has no WDF kiln — `waste_derived_fuel` carries no `import_price` and the
    §3.2 screen drops `kiln_dry_wdf` — so its only biogenic CO₂ is natural gas's 1.15%
    `biogenic_fraction`, 2.04602 kt/yr including the train's own reboiler, and the train is
    capped at 2.04602 ÷ 89.88 = **0.02276 Mt/yr against 773.92 kt/yr of charged emissions,
    2.9% of the stack.** Physically a capture train takes a *fraction* of each stream
    independently; three fixed shares cannot express that. Either the coefficients become
    per-stream capture rates, or a train is authored per premise, and the first is the only
    one that scales. *Note 21 §4.4; `docs/notes/data/unit_input_output.csv`.*

    **Decided 2026-10-07:** the fix is per-stream capture rates, the option above that scales:
    each `emission_input` coefficient becomes the fraction of that CO₂ carrier the train
    captures, in place of a fixed share of a blend. The cement worked example is not re-solved
    until that lands, so it is not done twice; it is labelled instead as a hand solve on its
    own premise and inputs, and its §8.5.1 sets out where and why the `carb3` run of
    `mvp-cement` differs, this cap first (0.022764 Mt/yr captured against the example's
    0.72034).

    **Decided 2026-10-07, the detail:** the seven decisions of
    [note 24](24_ccs_per_stream_capture_plan.md) §7 were settled as that note recommends (treated
    host activity, the rate in the `emission_input` coefficient, 0.90 on all three streams, the
    reboiler not captured, `unit.emissions_released` retired, C14 and V37 new, one flue treated
    once); see note 24's decisions section.

    **Closed 2026-10-07.** `ccs_amine`'s three rows are now −0.90 each, a capture rate on its
    hosts' streams, and the slice builds C14 (a capture train treats its hosts' flue gas). At
    `mvp-cement` the train is built at 2035 at 0.559898 Mt/yr and captures 0.511187 Mt/yr from
    then on, 0.90 of the gas kiln's 567.98545 kt/yr; the objective falls from £4,554.9330m to
    £3,640.0994m, as note 24 section 6 estimated. `mvp-dairy` (£142.7571m) and `mvp-minimal`
    (£39.5707m) hold no capture train and are unchanged.
58. **§3.7 says A1 assigns each premise to a cluster and §3 gives that assignment nowhere
    to live.** "A premise is assigned to the nearest in-scope cluster on ingest (A1). Its
    availability is read from that cluster's rows." `premise_record` (§3.1) has no
    `cluster_id` field, and neither does any other §3 entity, so C9 (infrastructure
    availability) has nothing to read unless the implementation invents a place to keep
    it. The slice carries an optional `cluster_id` on `premise_record`, treats a premise
    without one as outside every cluster — §3.7's own beyond-the-radius case — and records
    the gap here rather than adding a field to the specification from a lane.
    *Note 21 §2.3, §3.4; spec §3.1, §3.7.*
    
    **Resolved 2026-10-01:** `cluster_id` now defined on `premise_record` in spec §3.1.
59. **Four more `co2_process` rows are small enough to look like item 56 and are not, and
    one of them is still hard to believe.** Item 56's fix raised the question of whether
    `rolling_mill_reheat_gas` and `rolling_mill_reheat_hydrogen` at **7.24827** and
    `refinery_fixed_mix_gas` and `refinery_flexible_mix_gas` at **4.93580** — the four
    smallest surviving rows, both pairs on a mass denominator — carry the same thousandfold
    error. **They do not, and the test is physical rather than editorial.** A ×1000 would
    put the rolling mills at 7248 kt CO₂ per Mt of hot rolled steel and the refineries at
    4936 kt per Mt of petroleum products; both exceed 3666.67, the CO₂ from a Mt of product
    that is pure carbon fully oxidised, so neither reading is chemically available. The
    rolling mills carry a second, independent confirmation: the gas unit and the hydrogen
    unit declare the *same* 7.24827, which is what a genuine process figure does under D15
    (process CO₂ is declared and cannot be touched by fuel switching) and what a mis-scaled
    fuel number could not. Both pairs are therefore left as they are, and the new blocking
    check passes them.

    **What remains open is the refineries' magnitude, not their basis.** 4.93580 kt per Mt
    of product is 0.0049 t CO₂ per t, which is very small for a site whose hydrogen plant
    reformer and FCC catalyst regeneration are each a non-combustion CO₂ source in their own
    right. **No comparison figure was sourced and none should be invented here** — that is
    the whole reason this is an item and not an edit. The figure is `comit_reuse` from
    `[COMIT_WB_140]` technology codes
    `POILREF01` and `POILREF02` and was carried through unchanged, so the question belongs
    upstream in the workbook rather than in this table. It sits 1.35× above the new check's
    floor, so the check does not flag it. Both refinery units are already unsafe for another
    reason recorded in `CLAUDE.md`: each declares a `fuel_carrier_id` and carries no
    `fuel_input` row, so its declared fuel burns free. **Do not correct the magnitude from
    a lane** — it needs the workbook, not a plausible substitute.
    *Item 56; `docs/notes/data/unit_input_output.csv`; spec §3.6.*

## G. Questions raised reading the specification

60. **§3.4's duty-family-to-carrier table covers eight of the twelve families, and the data
    already disagrees with it.** The table maps `LTH`, `HTH`, `STM`, `DRY`, `SPC`, `MOT`, `REF`
    and `OTH`, and §3.4 then explains away `NEUOTH` and `HRS`. That leaves two families with no
    stated carrier:
    - **`PHEAT` (process heating).** It has 14 rows in `activity_process_duty_profile.csv`, all on
      graded heat at bands 3 to 5 (`heat_100_150`, `heat_150_400`, `heat_400_1000`). The data
      treats it as a heat family, and the table should say so.
    - **`EN`.** It has no rows at all and nothing in the spec says what it means. Either define
      it and give it a carrier, or drop it from §3.3's enum and from the architecture document's
      list of twelve.

    Separately, **11 `OTH` rows sit on `electricity`**. That breaks §3.4's own rule ("a duty's
    carrier is a service, never a fuel"): a unit serving that duty would consume and produce the
    same carrier, and the C8 (carrier balance) node at `electricity` would go in a circle. Each
    of the 11 needs resolving to the service it actually is, which is usually `motive_power`.
    *Raised 2026-09-24 reading §3.3 and §3.4.*

    **Partly settled 2026-09-24 — the specification side.** §3.4's table now lists `PHEAT` with
    the graded-heat families. `EN` turned out not to be empty: it has no duty rows, but ten
    `unit.csv` units carry it — the electrolysers, reformers and gasifiers, and three
    electrolyser-battery hybrids, all producing `hydrogen`. It is COMIT's hydrogen-production
    family, so it keys units and presents no duty: §3.3's enum drops it (eleven duty families),
    §3.4 says what it is, and the architecture and data-migration documents say the same.
    §3.4 now states that a duty row on a `primary` or `emission` carrier is invalid whatever its
    family, and the new V34 (duties are services at a grade) rejects it at load. **Still open —
    the data side:** the 11 `OTH` rows on `electricity` each need a service, and
    `validate_carb3_data.py` still admits `EN` as a duty family. Both are tasks in
    [note 22](22_duty_family_gap_plan.md).

    **Further progress 2026-09-24:** a new service carrier, `electric_service`, now holds
    electricity-only end uses (§3.4). Seven of the 11 rows and Chemical Works
    `electrochemical_processes` are on it, served by `generic_process_elec` at COMIT's
    coefficient of 1.0101. **Three rows remain:** Mill and Works `other_process` to
    `motive_power`, and Mineral Production - Gas `power_generation` to be deleted (item 37).

    **Further progress 2026-09-25 — the validator side is done** (note 22 Task 1).
    `validate_carb3_data.py` holds §3.3's eleven duty families and a separate unit-family set
    that adds `EN`, and a blocking check refuses any `EN`, `NEUOTH` or `HRS` duty row. The
    three rows on `electricity` are counted by an advisory V34 (duties are services at a
    grade) leg (a), which turns blocking when they move. All nine `OTH` rows on
    `electric_service` are servable; the three on `motive_power` are not, because only
    coefficient-less `generic_process_*` units are admitted there (note 22 Task 7).

    **Settled, counted 2026-12-05.** Both open parts are done: no `OTH` row sits on
    `electricity` (64 are on `electric_service`, 4 on `motive_power`), Mineral Production - Gas
    `power_generation` left the register (item 37), and `validate_carb3_data.py` holds
    `UNIT_FAMILIES` as the eleven duty families plus `EN`.
61. **Should `cooling` be graded?** §3.4 makes it one ungraded carrier. The 17 `REF` duties span
    very different temperatures: cold stores and chilling at an abattoir or creamery, glycol
    at a brewery, chilled water for a wafer fab's HVAC, and cooling-tower water at a
    distillery. With one carrier, any cooling unit can serve any cooling duty. So when both
    exist, the LP will meet a freezer duty with whatever gives the cheapest "cooling": the same
    silent failure that `grade_rank` prevents for heat (data-migration mode #6). A chiller's
    COP also depends on how cold it has to go, so an ungraded carrier forces one coefficient
    onto duties that need different ones.
    - **If graded**, the cascade runs the other way from heat: a colder band can serve a warmer
      duty, never the reverse. C10 (the heat grade cascade) would need a direction per carrier,
      or a sister constraint.
    - **The cheapest version** is two or three bands: sub-zero refrigeration, chilled water
      (about 0–15 °C) and ambient heat rejection. A cooling tower then cannot serve a freezer.
    - **The units are not ready for it either way.** Only `chiller_electric` (COP 3.0) and
      `chiller_electric_hfo` (COP 0.9) produce `cooling`. They differ by refrigerant, not by
      temperature. The "advanced" unit's COP being a third of the standard one's looks like a
      coefficient error in its own right.

    *Raised 2026-09-24.*

    **Settled 2026-09-24: cooling is graded, in three bands, with the cascade reversed.** The
    bands are `cooling_lt0` (`<0C`, refrigeration), `cooling_0_15` (`0-15C`, chilled water) and
    `cooling_gt15` (`>15C`, ambient heat rejection), ranked by temperature like the heat bands,
    rank 1 coldest. `carrier` gains `grade_family` (heat or cooling), and C10 (the grade cascade)
    reads the direction from it: heat serves downwards, cooling upwards — a colder band may serve
    a warmer duty, never the reverse — and nothing cascades between the two families. A cooling
    duty takes the band of the coldest temperature it needs, mirroring the heat rule. Spec
    changes: §3.3 (the grade rule covers cooling), §3.4 (the table and both band sets), §3.5
    (`grade_out` per family), §5.1, §5.2 and §5.5 (C8's cascade sums and C10), and §10.3 (V19
    widened, V34 added). **The data work is not done** — the three carriers, a band for each of
    the 17 `REF` rows, per-band chiller units and coefficients, and the `chiller_electric_hfo`
    coefficient — and is planned in [note 22](22_duty_family_gap_plan.md).

    **Data progress 2026-09-25: the three carriers are in** (note 22 Task 2). `carrier.csv`
    has a `grade_family` column and rows `cooling_lt0`, `cooling_0_15` and `cooling_gt15` at
    ranks 1–3, and the validator holds `grade_rank` unique within a family. Still open: the
    17 `REF` rows sit on the ungraded `cooling` carrier, which stays until they and the two
    chillers move (note 22 Tasks 3 and 4), and the HFO coefficient.

    **Data progress 2026-09-25: the 17 `REF` rows are banded** (note 22 Task 3): three on
    `cooling_lt0` (Abattoir, Brewery, Chemical Works), fourteen on `cooling_0_15`, none on
    `cooling_gt15`. Five cite a temperature source (the abattoir's freezer stores under the
    Quick-frozen Foodstuffs Regulations, the brewery's glycol loop, the creamery's milk at
    6 °C under Regulation 853/2004, the refinery's sulphuric-acid alkylation at about 10 °C,
    and the food-and-drink worked example); the other twelve are `fallback`, `confidence` low,
    banded by their equipment. Both chillers produce `cooling_0_15` at `grade_out` 2 and the
    ungraded `cooling` carrier is retired. Still open: a unit that reaches `cooling_lt0`, the
    HFO coefficient, and the distillery split (item 62).

    **Data progress 2026-09-25, Task 10: units per band and the HFO coefficient.**
    `chiller_electric_lt0` reaches `cooling_lt0` at a -8 °C outlet, electricity -0.3876 per
    unit of cooling from the Regulation (EU) 2015/1095 minimum SEPR of 2.58, costs a proxy
    copy of `chiller_electric`'s. The HFO coefficient is **not** an error: `ICHREFEHFC01`, the
    standard unit `chiller_electric` collapses from, carries the same -1.11111 in the
    workbook, so COMIT's refrigeration rows are final energy per unit of its service
    commodity and the HFO unit is rebased on `chiller_electric`'s COP of 3.00. All three
    chillers carry a `reject` row to `heat_lt60`, so `heat_pump_lt_reject` has a source at
    every `REF` process. **Not added**, for want of a sourced cost or coefficient: an
    absorption chiller, a cooling tower and a dry cooler; no duty sits on `cooling_gt15`, so
    no row is unservable for lack of them.

    **Chemical Works `refrigeration` stays on `cooling_lt0`, now on the literature** (decided
    2026-09-25 on PR #64 to follow the evidence). `RTOC_2018` §1.1 characterises industrial
    refrigeration at −10 to −40 °C, and §5.2.5 describes chemical-process refrigeration as
    reactor jackets and coils or a secondary fluid of water, brine or glycol; the row names
    refrigeration sets beside its chilled-water plant, so its coldest need is below 0 °C. The
    row is `published_sec`, `confidence` low: the range is for industrial refrigeration
    generally, not for UK chemical works.
62. **Should Distillery `cooling_systems` be split between two cooling bands?** Its equipment is
    condenser water pumps and cooling-tower fans — ambient heat rejection, `cooling_gt15` — and
    yeast refrigeration, which is chilled (`cooling_0_15`). §3.4's rule puts the whole row in
    the band of its coldest need, so it sits on `cooling_0_15` and a chiller is offered for
    duty a cooling tower could meet. A split is an uncoupled two-row share under §3.2 and needs
    a published share; `BALMENACH_CS` names the end uses without quantifying them, and no
    other source was found. Until one is, the row stays whole. *Note 22 Task 3, 2026-09-25.*
    **Decided 2026-09-26 (PR #64): split 90/10.** 0.90 on `cooling_gt15` (spirit condensers
    and wort cooling on cooling-tower or river water) and 0.10 on `cooling_0_15` (chilled yeast
    storage), both `fallback`, `confidence` low — no source gives the share. A new unit serves
    the warm part: `cooling_tower_wet`, an open wet cooling tower at `grade_out` 3, costed from
    the Industrial Cooling Systems BREF (`ICS_BREF2001`: total investment 89–266 thousand
    EUR/MWth for a recirculating system with an open wet tower, 1993–1995, maintenance 3.5% a
    year, 20 kWe/MWth for pumps and fans), converted at `ONS_THAP`'s 1997 euro rate (the series'
    first year) and the COMIT deflator, with a 20-year life from `ASHRAE_LIFE`; availability is
    a proxy copy of `chiller_electric`'s 0.9. The default unit is 0.90 tower, 0.10 chiller.
63. **Works `other_process`: electric service or motive power?** The register names test rigs
    and fume extraction. Note 22 §2 proposed `motive_power` (fume extraction is fan load), but
    the cited MECS Table 5.2 "other process use" names no motor, fan, pump or compressed air,
    so Task 5's evidence rule refused the move and the row went to `electric_service`, as
    Workshop `other_process` did on the same source. A source for the fan share would split
    it, or move it whole. *Note 22 Task 10, 2026-09-25.* **Decided 2026-09-26 (PR #64): it
    stays on `electric_service`.** No data change.
64. **`dryer_steam` makes hotter heat than it draws, for nothing.** Its coefficients
    (`ICHDRYSTM01`) are heat_150_400 +1 from heat_100_150 −1, with no work input and capex 0: a
    free grade-up, which C10 (the grade cascade) is meant to make impossible. The eligibility
    rebuild withholds it from the join rows; its worked-example and options rows remain. Either
    the input is steam at band 4 — there is no steam carrier (item 21) — or the grade_out is 3.
    *Note 22 Task 10, 2026-09-25.* **Decided 2026-09-26 (PR #64), both at once:** heat_150_400
    in at −1.11111 per unit of output, primary output heat_100_150, `grade_out` 3. The steam
    conditions are cited — paper-machine drying cylinders on steam up to 75 psig, about 160 °C
    (`VOITH_US5379528`), and steam-heated drying on high-pressure steam at 190–240 °C in
    refining (`BEIS_IFS2018` Table 6) — but the 10% loss is not: it is a fallback, `confidence`
    low. The unit is back in the join rebuild.
    **Restated 2026-12-05 (item 79):** the primary output is now `drying_100_150`, the same rank
    as `heat_100_150`; the `heat_150_400` input at −1.11111 and `grade_out` 3 are unchanged, and
    the unit has no other input row.
65. **Three `OTH` rows on `motive_power` sit at gas-only processes.** Aircraft works, Factory and
    Industrial NEC `other_process` carry a bundled overhead as motive power, and their energy
    profile says the process burns only gas (engine test cells). `motor_elec` now serves them as
    a candidate, but the base-year default is `generic_process_gas`, which has no coefficients,
    and the library has no gas-fired motive unit to replace it. Either the duty is not motive
    power, or a gas engine unit is needed. *Note 22 Task 10, 2026-09-25.*
    **Decided 2026-09-25 (PR #64): add the unit.** `engine_mot_gas`, a gas reciprocating
    engine driving a shaft, on `EPA_CHP_RICE`: shaft efficiency taken as System 3's 36.8% HHV
    electrical efficiency (fuel −2.71739 per unit of motive power, on gas's gross CV); capex
    System 3's $2,366/kW less the heat-recovery and interconnect lines, $1,766/kW; fixed opex
    its $0.019/kWh O&M at 8,000 h/yr; availability 98.22%; lifetime 15 years from
    `BEIS_EGC2016`. 2013 dollars to 2021 pounds at `ONS_AUSS`'s 1.5644 and the COMIT GDP
    deflator. `confidence` low. It is keyed to `other_process` and eligible at the three rows
    only, and it is their base-year default in place of `generic_process_gas`.
66. **Confirm the family rule behind the eligibility rebuild.** C10 (the grade cascade) sees
    temperature only, not the medium, so a join on grade alone would offer a direct-fired dryer
    or a furnace to a hot-water duty. `build/rebuild_eligibility_join.py` therefore keeps the
    duty family, lets `LTH`, `SPC` and `STM` (hot water and steam) serve one another by grade,
    and lets `HTH` serve `PHEAT` (fired process heat). The spec states none of these groups;
    either §3.4 or §3.5.1 says so, or the rule changes and the script with it.
    *Note 22 Task 10, 2026-09-25.* **Confirmed 2026-09-25 (PR #64) and written into the live
    spec §3.5.1**, with a table of the two groups and the carrier match for non-gradeable
    services; §3's *Section last updated* line is bumped and the generated documents rebuilt.
    **Since 2026-12-05 (item 79)** drying is a grade family of its own, so a `DRY` duty is served
    through its own drying bands and not through these two groups.

67. **Non-energy use (§7.10) vs A6 fuel CO₂ derivation – which scope?** `petroleum_products_misc`
    appears in `unit_input_output.csv` on ten rows. It is a `fuel_input` of one CHP
    (`chp_byproduct_ccgt`), an `aux_input` of four kilns (`kiln_dry_oil`, `lime_kiln_dry_gas`,
    `lime_kiln_dry_coal`, `lime_kiln_dry_wdf`), and on five `steam_cracker_*` units either a
    feedstock draw (`steam_cracker_naphtha` and `steam_cracker_byproduct` as `fuel_input`,
    `steam_cracker_hydrogen` as `aux_input`) or a by-product `coproduct` (`steam_cracker_gas`
    and `steam_cracker_elec`). A per-carrier exemption would delete the emissions of the
    burned uses along with the non-energy ones. Decide per unit (each instance gets an
    exemption) or per role (all `emission_input` on this carrier is non-energy), then update the reference tables and A6's derivation rule. *Note 21 §9,
    deferred item 1; spec §7.10, A6.*

68. **Capture train life bounded by its host – compatible with the lifecycle?** The CCS train's
    remaining life equals the minimum over its abatement hosts (§3.5.3); in `mvp-cement`, the
    hosts are kilns retiring 2034 and `ccs_amine` is available from 2035, so this bound would
    prevent CCS from ever being built unless new-build kilns are deemed hosts. Also defers
    Z^strand (the stranding charge on a trapped train) because reporting stranded capacity is
    meaningless without a lifecycle model. *Note 21 §9, deferred item 2; spec §3.5.3, §5.2.*

69. **`dryer_heat_pump` makes two-thirds of its output from nothing, at a band no heat pump
    reaches.** COMIT's `ICHDRYELCHP01` row gave it `heat_150_400` at a COP of 3 with no
    `aux_input` and `draws_ambient` FALSE, so 0.667 PJ of every PJ came from no carrier. That
    is item 64's defect in another unit, and nothing caught it, because V2's energy-closure
    leg (§3.6) is not implemented. The join offered it at twelve grade-3 and grade-4 drying
    duties, and in `mvp-dairy` it beat the 2019 gas spray dryer (200 °C inlet) in 2025,
    stranding it twenty years early. *Found verifying the dairy run, 2026-10-02.*
    **Settled 2026-10-02: `grade_out` 2 on `heat_60_100`, `draws_ambient` TRUE, COP 3 kept.**
    A heat-pump dryer recovers the latent heat of its own humid exhaust and returns drying air
    below 100 °C: [DEBOER2020] makes that TRL 9, [annex58_t1_2023] has high-temperature heat
    pumps commercial only to about 120 °C, and [BOORTMALT_HP] is the UK case at 60–90 °C kiln
    air. The exhaust heat is outside the carrier set, hence `draws_ambient` rather than an
    `aux_input` on the site's `heat_lt60` pool. The rebuilt join keeps it at the five grade-2
    drying duties (cement tile works, pottery, tannery and both maltings) and drops the other
    twelve: `unit_eligibility.csv` goes from 3,314 to 3,302 rows. The dairy's dryer now stays
    on gas to the end of its life in 2044 and moves to `resistance_heater_lt` in 2045; the
    objective rises from £134.1m to £154.0m. A heat-pump preheat with an electric top-up, the
    realistic retrofit for a spray dryer, needs a split duty that no unit can express yet.

70. **Twelve reject rows were larger than their unit's losses, so the unit made energy.** The
    reject-heat rule (`build/DONE_units.md` §7.2) sized every row at 0.12027 of fuel in, the
    [DECC_SURPLUSHEAT2014] recoverable fraction. On an efficient unit that is more than it
    loses at all: a 92 %-efficient LPG boiler loses 0.08696 per PJ of output and was given
    0.13073. Ten fuel boilers and dryers (LPG, oil, biomethane, hydrogen, coal and biomass)
    made 1–4 % of their output from nothing, `boiler_lt_gas` 0.03 %, and the worked example's
    `dryer_electric` declared 0.08000 against 0.05260 of losses. A reject-heat pump downstream
    could recover that phantom heat. *Found verifying the dairy run, 2026-10-02.* **Settled
    2026-10-02: each reject row is capped at its unit's losses**, min(0.12027 × fuel, energy in
    − other energy outputs), and V2's energy-closure leg (§3.6) is now the blocking check
    `check_energy_closure` in `validate_carb3_data.py`, which would have caught items 64 and
    69 too. §3.6 now says the leg is an inequality: losses are no carrier, so a unit may close
    short but never over.

71. **A spray dryer's whole air-heating duty sat in one band, so no heat pump could take any of
    it.** §3.4 places a heat duty in the band of the hottest temperature it needs, which put
    the dairy's spray dryer wholly in `heat_150_400` (rank 4). Item 69 then rightly rated
    `dryer_heat_pump` grade 2, and the realistic retrofit, a heat pump on the dryer's exhaust
    preheating the inlet air with a higher-grade top-up, could no longer be expressed:
    `mvp-dairy` kept its gas spray dryer to 2040 and moved the whole duty to
    `resistance_heater_lt` in 2045. [LIANG_ECOS2022] states the physics: the energy is "mostly
    due to heating of air up to ~240 °C from ambient temperature", and heat recovery and heat
    pumping from the exhaust "are not state-of-the-art for heating the air above ~80 °C".
    *Found verifying the dairy run, 2026-10-02.*

    **Decided 2026-10-02 (PR #81) by Alexandre: a stream heated once through is split at the
    band edges** (§3.4's new rule). Each band the rise from the intake temperature to the
    delivery temperature crosses becomes one row, a band segment, lying within that band by
    construction, with `duty_share` the fraction of the rise in it; heat capacity is taken
    as constant as [MOEJES_IDS2016] Table A3 does. No schema change: `grade_rank` is already in
    §3.3's key. The rule needs a once-through stream, a single sourced intake and delivery
    temperature, and a duty that is sensible heating of that stream alone. The intake is
    10.3 °C, the 1991–2020 annual mean of [BEIS_LTM_2022] Table 1, right for an annual duty
    because the heat is linear in it; the dairy's delivery is 200 °C, [CARB3_WE_FOOD] §3.2's
    "DRY - spray dryer, 200 C". The four segments are 0.261993 (10.3–60 °C), 0.210859
    (60–100), 0.263574 (100–150) and 0.263574 (150–200). **Decided the same day: only a `DRY`
    unit serves a drying duty** (§3.5.1), every drying duty and not only a split one, because
    eligibility is keyed by process and options rows had offered hot-water units at drying
    processes: `resistance_heater_lt` (an `LTH` unit) took the dairy's dryer in 2045 before
    this item, and once the split put part of the duty below 150 °C, `heat_pump_ht`,
    `boiler_lt_biomethane` and `solar_thermal_flat` reached it too. Every `DRY` row keeps at
    least six dryers, so none becomes unservable. A `DRY` unit's heat is also never released
    through $z^{\circ}$ (§5.2), the same medium argument the other way round: the segments made
    `dryer_steam` eligible, and a gas dryer's hot air could otherwise have fed its steam coil.
    **Restated 2026-12-05 (item 79):** drying now has carriers of its own, so both rules
    follow from the data, through C10's (the grade cascade's) family test and a drying band
    having no drawer, and the two rules in code are deleted.

    **Row split: one**, `Food Processing Centre`/`direct_heating`; the duty profile goes from
    427 to 430 rows. **Rows not split, the other ten rank-3 and rank-4 `DRY` rows**, each for
    want of a sourced once-through rise of sensible heat alone: `Creamery`/`evaporation_drying`
    (the process bundles the falling-film evaporator, latent heat in steam, and its inlet is a
    180–200 °C range; it needs a source separating the evaporator from the dryer);
    `Artificial Fibre Works`/`chip_drying` (PET chip dryers run on dehumidified recirculated
    air, and the row gives the 160–180 °C delivery only); `Asphalt Plant`/
    `aggregate_drying_heating` (a direct-fired drum whose duty is the mix temperature, not an
    air stream); `Beet Sugar Factory`/`pulp_pressing_drying`, `Chemical Works`/`drying`,
    `Distillery`/`coproduct_evaporation_drying` and `Foundry`/`core_making` (band taken by
    analogue, no temperature read); `Brickworks`/`drying` (40–120 °C from the repo's own
    engineering judgement, and brick dryers commonly take recovered kiln air rather than
    ambient); `Mill`/`process_heating_drying` and `Mineral Production - Brine`/
    `drying_grading` (temperatures from option notes with no published source); `Motor Vehicle
    Works`/`paint_shop` (recirculating cure ovens, with the booth make-up air an unsplit second
    duty already). A sourced intake and delivery temperature for any of them is enough to
    split it.

    **Effect.** The join offers `dryer_heat_pump` and `dryer_steam` at the dairy's process:
    `unit_eligibility.csv` goes from 3,302 to 3,304 rows, and V19's advisory count of evidence
    rows beyond their `grade_out` from 136 to 135. At `mvp-dairy` the heat-pump dryer is built
    in 2025 (0.038111 PJ/yr, about 1.2 MW) and takes the two segments below 100 °C, 0.037379
    PJ/yr, through 2050. The 100–200 °C top-up, 0.041672 PJ/yr, stays on gas: the 2019 dryer
    to 2040 and a new gas dryer from 2045, because at 2045 prices a gas dryer costs about
    £30.3m per PJ of heat (fuel, carbon at £351/t, annualised capex, fixed opex) and
    `dryer_electric` about £31.6m, at η 0.95. `dryer_steam` is screened out there, since
    nothing on site raises 150–400 °C steam. Gas imports from 2030 fall from 0.093002 to
    0.049026 PJ/yr; vented fossil CO₂ is 9.07 kt/yr in 2025 (11.29 before) and 2.48 kt/yr from
    2030 to 2050 (4.70 before to 2040, then 0). The objective falls from £153.99m to £144.63m.
    The other two premises do not move.

    **Still open.** (a) The heat pump's segment is overstated on two counts. Band 2 lets it
    reach 100 °C where [LIANG_ECOS2022] puts exhaust heat pumping at about 80 °C, up to 20 of
    the 189.7 °C rise or 10.5 % of the duty; and no approach temperature is allowed for, so a
    grade-2 unit heats air right to the band's 100 °C edge. A band edge at 80 °C, or an
    approach allowance, would remove both. (b) The heat pump's source is `draws_ambient` (item
    69), so nothing caps it at what the exhaust holds; [MOEJES_IDS2016] puts the exhaust at
    60–90 °C. (c) With the electric top-up only about 4 % dearer than gas at 2045, the dairy's
    last 2.48 kt/yr is sensitive to the carbon and electricity price series.

72. **A site's lighting and office load is carried as shaft work.** Every `site_services` row
    puts its electricity on `motive_power` (`MOT`): 54 rows at 55 activity and set pairs, 44 of
    them `fallback`, all copying [CARB3_WE_FOOD] §3.2's "its electricity is motive power, which
    is the ordinary shape for a process that is really a bundle of site overheads". The
    register's own description of the bundle is lighting, HVAC and offices
    (`Creamery`: "Site services (lighting, HVAC, offices)"), and only the ventilation fans in it
    are shaft work. Lighting and office equipment are what `electric_service` was added for on
    2026-09-24 (item 60, note 22 §2), and office comfort cooling is a cooling duty. The energy
    barely moves (`motor_elec` takes 1 unit of electricity per unit of motive power,
    `generic_process_elec` 1.0101 per unit of electric service), but the options do: under
    `motive_power` no unit can offer a lighting retrofit or a reversible heat pump on the
    office cooling. *Found reading the `mvp-dairy` results, 2026-10-02.*

    **Proposed:** split each `site_services` electricity row into up to three duties, with
    `duty_share` from a source for the split:

    | Load | Duty family, carrier | Unit |
    |---|---|---|
    | Lighting, office equipment, IT | `OTH`, `electric_service` | `generic_process_elec` |
    | Ventilation and air-handling fans | `MOT`, `motive_power` | `motor_elec` |
    | Comfort cooling | `REF`, `cooling_0_15` (chilled water, §3.4) | `chiller_electric` |

    No schema change: rows in `activity_process_duty_profile.csv`, the matching
    `unit_eligibility.csv` rows, and a re-run of the three premises.

    **Sources for the split, found 2026-10-02.** [BEES2016] Appendix B, Table B.3 (p. 122),
    gives the industrial sector's building-services electricity in England and Wales,
    2014–15, in GWh/yr: lighting 7,730, fans 780, cooling and humidification 610, ICT
    equipment 270, small power 530. On those five rows, 9,920 GWh/yr, the split is:

    | Load | GWh/yr | Share |
    |---|---|---|
    | Lighting, ICT, small power → `electric_service` | 8,530 | 0.860 |
    | Fans → `motive_power` | 780 | 0.079 |
    | Cooling and humidification → `cooling_0_15` | 610 | 0.061 |

    The shares are derived here, not stated in the source. BEES puts the dominance of lighting
    down to long hours: "in industrial premises, the high consumption was linked primarily to
    long operational hours (double or 24 hour shift patterns were common)". The same table's
    other industrial electricity rows (heating 570, hot water 140, catering 180, cooled storage
    20, other 480) are left out: heating is item 73's duty, and the rest are not in the
    register's description of the bundle.

    **The US data disagrees on lighting.** [MECS2022_T52] gives net electricity in trillion
    Btu, facility HVAC against facility lighting: all manufacturing 273 and 166, food (NAICS
    311) 23 and 16, dairy (3115) 4 and 3, with other facility support 54, 6 and 1. There
    HVAC is the larger, where in BEES lighting is ten times fans and cooling together. Two
    things weaken the comparison: MECS's HVAC is one line that does not separate fans from
    cooling or from electric heating (its footnote g says only that it "excludes steam and hot
    water"), and the dairy figures are rounded to whole TBtu. The difference may be climate
    (US comfort cooling), and that would argue for BEES as the UK source. [LBNL_DAIRY] §4.2
    (pp. 23–24) gives lighting and HVAC together as about 18% of a dairy's electricity, which
    agrees with MECS 2022's dairy rows (9 of 45 TBtu nonprocess, 20%) and splits neither.

    **Open.** (a) Whether to take the BEES split, as the only UK source and the only one that
    separates fans from cooling. (b) Whether all 54 rows take that one split, or the 10 already
    on `published_sec` or `engineering` keep their reading. (c) Whether the 0.45/0.55
    electricity-to-gas split of the 44 `fallback` rows, itself an analogue of the worked
    example, should be revisited from the same table: BEES's industrial gas for heating is
    13,100 GWh/yr against the 9,920 above.

    **Decided 2026-10-02 by Alexandre: (a) take the BEES split, (b) on all 54 rows, (c) take
    the ratio from BEES where it is the analogue.** Each `site_services` `MOT` row is now three
    rows sharing its electricity 0.859879 `OTH` on `electric_service`, 0.078629 `MOT` on
    `motive_power` and 0.061492 `REF` on `cooling_0_15` at rank 2. Where the row's
    electricity share was the 0.45/0.55 analogue (18 activities) it becomes BEES's own ratio on
    delivered energy, as the analogue was: heating of all fuels, 14,620 GWh/yr (electricity
    570, gas 13,100, oil 490, district heat 60, other 400), against the 9,920, so 0.595762 heat
    and 0.404238 electricity. The 36 other rows keep the electricity share they read, and only
    split it: 21 that are electricity alone, `Food Processing Centre` at 0.451 from its worked
    example, and 14 whose ratio came from their own activity's energy profile. Each split row
    keeps its tier and carries the old provenance after the new.

    **Effect.** The duty profile goes from 430 to 538 rows, after item 73's band move as well.
    `activity_default_unit.csv` gains `generic_process_elec` and `chiller_electric` beside every
    `site_services` `motor_elec`, 456 to 564 rows. The eligibility join offers
    `generic_process_elec` and the four chillers at 52 `site_services` processes, and item 73's
    band offers three grade-1 space-heat units at 32: `unit_eligibility.csv` goes from 3,304 to
    3,608 rows. Duty coverage is unchanged at 2 unservable rows. `mvp-dairy` and `mvp-cement`
    split their `site_services` `motor_elec` cohort in `premise_process_unit.csv` on the same
    shares. At `mvp-dairy` the objective falls from £144.63m to £143.77m and electricity
    imports by 0.00049 PJ/yr in 2021 and 0.00165 PJ/yr from 2025, because the chiller gives
    more cooling per unit of electricity than the motor gave shaft work. Gas and fossil CO₂ do
    not move. `mvp-minimal` and `mvp-cement` do not move: the cement works' `site_services`
    duty is zero.

73. **Site space heating sits at 60–100 °C on the worked example's word alone.** All 34
    `site_services` `SPC` rows are `heat_60_100` at grade 2, taken from [CARB3_WE_FOOD] §3.2.
    The band decides what can serve the duty: at grade 2 a heat pump works against a 60–100 °C
    delivery, at `heat_lt60` (grade 1) it reaches a far better COP. Factory space heating is
    commonly gas warm-air heaters, radiant tubes or low-temperature hot water, and which of
    these a site has sets the delivery temperature. *Found reading the `mvp-dairy` results,
    2026-10-02.*

    **Sources, found 2026-10-02.** [DESNZ_LCHC_NONDOM2022] Table 1 (pp. 12–13) groups BEES
    buildings into heating archetypes. Of factory floor area it puts 44 million m² under
    archetype 12, "Direct gas warm air heating", and 34 million m² under archetype 11,
    "Direct gas radiant heating". Neither heats water: the gas is burnt into the air, or
    radiates from a tube. The table gives no total factory floor area, so these are not
    shares, but they say the typical factory is not heated by a hot-water loop at all. Its
    duty is then neither "hot water at 60–100 °C" nor served by `boiler_lt_gas` in practice,
    and a heat pump replacing it delivers warm air, typically below 60 °C. For the minority on
    wet systems, the only flow temperature found is a trade-press account of CIBSE AM14
    (82/71 °C on older radiator systems), not the manual itself; it is not cited.

    **Open.** (a) Move the 34 `SPC` rows to `heat_lt60`, on the argument that warm-air and
    radiant heating deliver comfort heat to the space, not water at 60–100 °C; the case
    against is the wet-system minority. (b) Whether a direct-fired heater needs its own unit:
    `boiler_lt_gas`'s efficiency and cost stand in for it today. (c) A sourced flow
    temperature for wet systems, from CIBSE Guide B1 or AM14 (both paywalled).

    **Decided 2026-10-02 by Alexandre: (a), all 34 `SPC` rows move to `heat_lt60` at rank 1.**
    (b) and (c) stay open. The grade-2 space-heat boilers still serve the duty, since C10 (the
    grade cascade) lets a hotter unit serve a colder band, and the join now also offers
    `heat_pump_spc_air`, `resistance_heater_spc` and `heat_exchanger_spc_steam` at rank 1. At
    `mvp-dairy` the space heat is the CHP's heat in 2021 and a new `heat_pump_spc_air` from 2025,
    while the incumbent `heat_pump_lt_air` stands idle. That incumbent's provenance in
    `premise_process_unit.csv` says it replaced `boiler_spc_gas` because the boiler was
    `grade_out` 1; the boiler has been grade 2 since item 24, so that reason was already stale
    and the substitution could be undone. **Undone 2026-10-02:** `boiler_spc_gas`, commissioned
    2011, is the incumbent again. It serves the space heat in 2021 and a new `heat_pump_spc_air`
    takes it from 2025; the `mvp-dairy` objective rises from £143.77m to £144.39m, since the
    heat pump had been free base-year capacity. **Which incumbent serves the 2021 space heat is
    not determined.** After items 74 and 75 the same run gives the 0.018480 PJ to
    `chp_gas_turbine` instead, with the objective unchanged to four decimals (£142.7571m), so the
    two allocations cost the same and the solver's choice between them is arbitrary. Read only the 2025 change, a new `heat_pump_spc_air` (0.017073 PJ) with
    `economiser_flue_condensing` (0.001407 PJ) beside it, as a result.

74. **All reject heat is one carrier, so recovering it costs the same whatever made it.** All 65
    `reject` rows (on 2026-10-02; 62 today, 34 on `heat_lt60` and 28 on the five source-class
    carriers) land on `heat_lt60` at 0.12027 × fuel input (capped at the unit's losses, item
    70), and `heat_pump_lt_reject` is the only unit that draws them. A gas boiler's clean flue, a
    CHP's exhaust, a chiller's condenser and a spray dryer's humid, powder-laden exhaust are
    therefore equally easy to recover, at the same temperature and the same cost, which no
    engineer would accept. *Found reading the `mvp-dairy` disposal, 2026-10-02*: 0.1208 PJ of
    `heat_lt60` disposed in 2021, 0.0874 of it from the chiller.

    **Open.** [Note 23](23_reject_heat_recovery_plan.md), revised after an engineering review the
    same day, proposes source-class reject carriers, a recovery unit per class with its own cost
    and output band, a recoverable fraction per class, and a minimum-size screen in A2 (expanding
    the premise to duties and candidate units) through `unit.csv`'s existing `min_viable_scale`,
    which keeps the problem linear. Phase 1 covers the 31 rows on boilers, CHP and engines,
    dryers and chillers, and splits each chiller's reject into a desuperheat and a condenser row;
    the 34 process-exhaust rows wait for phase 2. Five decisions are for Alexandre: source-class
    carriers or grade bands, when to do phase 2, whether the screen counts incumbent sources
    only, whether `heat_pump_lt_reject` keeps its food and drink rows, and whether an economiser
    is a separate unit or a boiler variant.

    **Decided 2026-10-02 by Alexandre: decisions 1 to 4 of note 23, each as recommended.**
    (1) Source-class reject carriers, not grade bands. (2) Phase 2, the 34 process-exhaust rows,
    later. (3) The minimum-size screen counts the premise's incumbent sources only. (4)
    `heat_pump_lt_reject`'s refrigeration option rows are remapped to
    `heat_pump_chiller_condenser`. (5) A separate unit, and a condensing economiser: a standard
    feedwater economiser is taken as already inside the boilers' efficiency ([DOE_WHR2008]),
    so the clean-flue reject row carries the condensing increment only. Units with a cost gap
    are left out (no solid-fuel economiser, desuperheater or dryer exhaust unit), and the chiller
    reject is not split.

    **Settled and built 2026-10-02 (note 23 section 10).** The 31 phase 1 rows moved to five
    source-class carriers at sourced fractions; `economiser_flue_condensing`,
    `recovery_engine_exhaust` and `heat_pump_chiller_condenser` were added, A2 (expanding the premise to duties and candidate units) screens them on
    `min_viable_scale` against the premise's incumbent reject, and V36 (reject heat by source
    class) is blocking in `validate_carb3_data.py`. At `mvp-dairy` the condenser heat pump
    replaces `heat_pump_lt_reject`, the objective falls from £144.39m to £142.76m, and reject
    heat disposed of in 2021 falls from 0.1208 to 0.1133 PJ, 0.0874 of it still the chillers'.
    `mvp-minimal` rises from £39.55m to £39.57m; `mvp-cement` does not move.

75. **The 34 process-exhaust reject rows treat 0.12027 as a recoverable fraction, and it is
    not one.** Every `reject` row on a kiln, furnace, glass or steel plant, cracker, reformer,
    gasifier, the refinery heater or a reheat furnace is 0.12027 × fuel input on `heat_lt60`,
    and so is the cement worked example's kiln reject. [DECC_SURPLUSHEAT2014] section 5 (p.24,
    not section 4.1 as those rows cite) gives (48 - 13)/291 as the heat *rejected* in non-solid
    form, as a share of UK industrial energy; what it calls technically, economically and
    commercially recoverable is 11, 7 and 5 TWh/yr of those 35, about 31%, 20% and 14% of them.
    Read as recoverable, 0.12027 overstates what a heat pump on `heat_lt60` can lift from these
    plants, by a factor of three or more. *Found by note 23's Task 2 research, 2026-10-02.*

    **Open, for phase 2 of note 23.** The rows and the cement worked example are unchanged; the
    phase 1 rows touched on 2026-10-02 carry the corrected citation and per-class fractions.

    **Settled 2026-10-02, decided by Alexandre: the technical share, 11/291.** Every row that
    carried 0.12027 now carries [DECC_SURPLUSHEAT2014]'s technical potential, "a technical
    potential of 11 TWh/yr ... can be technically recovered" (section 5, p.24, Figure 5), as
    11/291 = 0.037801 of fuel energy in, capped at the unit's losses (no row reaches them).
    Technical rather than economic, because the LP prices recovery through each recovery unit's
    capex and an economic screen would count that cost twice. That is 41 rows: the 34
    process-exhaust rows, the five combined-cycle CHPs, the fuel cell and the hydrogen boiler,
    each citing section 5, p.24. The cement worked example follows: 0.17388 per Mt of clinker
    where it was 0.55326, and 0.147798 PJ of kiln reject disposed where it was 0.470271. No
    premise objective moves. The same day the coal and oil flue rows were removed, since the
    economiser already in those boilers' efficiency is all their acid flue gas allows
    ([note 23](23_reject_heat_recovery_plan.md) section 10.6). Per-class fractions for the
    process-exhaust rows remain phase 2's work.

76. **A process names one connection, its electricity one, so a process fed through two
    connections on one carrier cannot be written.** `premise_process_detail.connection_id`
    (§3.10) is the electricity connection serving the process's load; a networked fuel is
    routed through the premise's single connection for that carrier and a delivered fuel
    through none (§3.1.3). The proposal is a `premise_process_connection` table keyed
    `(premise_id, process_id, valid_from_year, carrier_id, connection_id)`, so every
    connection a process draws through is stated. *Raised by Alexandre, 2026-10-16.*

    Two readings, with different costs. **One connection per carrier per process** only
    makes explicit what §3.1.3 already implies: it is clearer (the cement kiln would show its
    gas on `C-02` and its electricity on `C-01`) and changes no result. **Several connections
    per carrier per process**, the case the table is really for, also needs either a stated
    split share per connection, which a data supplier rarely knows, or a routing variable per
    (process, connection, period) for the optimiser to choose, which only means something once
    C11 (connection capacity) is enforced. Measured 2026-10-16: 16
    `premise_process_detail` rows carry a `connection_id`, and the field is named 29 times
    across the live spec, both worked examples, the premises README, `carb3/src/carb3/load.py`
    and `verify_premise_keys.py`, all mechanical to migrate.

    **Open, deferred until C11 (connection capacity) is built or a premise with two
    connections on one carrier arrives.** Neither holds today: C11 is outside the slice
    (`build.py:84-93`) and none of the three MVP premises has such a pair. §3.10's own
    paragraph on why the connection sits on the process already names the gap.

77. **`premise_energy.vector` repeats `carrier.vector` and nothing reads it.** §3.1.1 makes
    every `premise_energy` row state a `vector` and requires it to agree with the carrier
    (live spec line 268), but `carrier.csv` already carries `vector` per carrier, so the
    column is a lookup stored twice and the agreement rule exists only because of the copy.
    Neither `carb3/src` nor `verify_premise_keys.py` reads it. The proposal is to drop the
    column and derive the vector from `carrier.vector` wherever it is needed: §4's join to
    §3.3.1 (`activity_process_energy_share`, live spec line 1429) and the "five main vectors"
    coverage reading. `vector` stays in `carrier.csv` and as §3.3.1's key, where it is what
    keeps that table at 489 rows. *Raised by Alexandre, 2026-10-16.*

    The same field row also misstates its use: it says `vector` joins
    `activity_process_duty_profile` (§3.3), which has no `vector` column, and that it must
    agree with `carrier_kind`, when the column it should agree with is `carrier.vector`.
    Either way that row needs correcting.

    Priced 2026-10-16: the §3.1.1 field row and its line-1429 rule in the live spec; the
    `premise_energy` table and two prose mentions in each worked example (cement lines 85 and
    594, food and drink lines 74 and 926); one row of `carb3/data/premises/README.md`; one
    column of the 16-row `carb3/data/premises/premise_energy.csv`. No validator or code
    changes, since none reads it. All mechanical.

    **Settled 2026-10-16, decided by Alexandre: dropped.** `premise_energy` no longer carries
    `vector`; §3.4 now defines `carrier.vector` (required on a `primary` carrier, absent
    otherwise, which is what `carrier.csv` already held), and §3.1.1, §3.3.1 and the §3.10
    sub-metering rule read the vector from the carrier. The worked examples keep a vector
    column in their `premise_energy` tables, labelled as looked up from `carrier`.
    `README_spec_tables.md` no longer lists `carrier.vector` as an extra column.

78. **`duty_share` was a share of delivered energy on the dairy boiler house, and still is on
    other multi-duty processes.** A2 (expand premise to duties and candidate units) multiplies
    `duty_share` by `known_activity`, which §3.10 puts in the process's output unit, so the
    share has to be one of useful energy. The food and drink worked example's boiler-house
    rows carried its gas split instead, 0.46180 hot water and 0.53820 steam. The two duties are
    made at different efficiencies (boiler 0.88; the 0.60 CHP and 0.40 boiler mix at 1.787864
    PJ of gas per PJ of steam), so `mvp-dairy` ran with 0.060763 PJ/yr of hot water and
    0.070816 at 120 °C where the example has 0.075587 and 0.055992: the right total, split
    20% low and 26% high. *Raised by Alexandre, 2026-12-04.*

    **Settled 2026-12-04 for the definition and for that process, decided by Alexandre.** §3.3
    now defines `duty_share` as a share of useful energy, because that describes the need and
    a fuel share describes the plant serving it. The two rows are 0.57446 and 0.42554, tier
    `fallback`: they are derived from the example's own unsourced gas split through an assumed
    plant, and §3.3 lets no share that rests on a fuel split sit higher. `mvp-dairy` moves
    from £142.7571m to £139.9592m and `mvp-minimal`, which runs the same process, from
    £39.5707m to £37.7867m. The COMIT crosswalk keeps the process on `IFDSTM`, now on the
    ground that steam takes the larger share of its gas; COMIT is fuel-based, so that is the
    comparison V1b (parity with COMIT) makes, and the mapping should not be moved to `IFDLTH`
    because hot water is the larger duty.

    **Open, three parts.**

    a. *The other multi-duty rows.* 72 of the profile's 375 processes carry more than one
       `duty_family`; 71 are not restated, and where their duties are served at different
       efficiencies the share is wrong in the same way. 54 of the 71 are `site_services`
       bundles, each with a cooling row served at a coefficient of performance near 3 beside
       motors and lighting at 1. §3.2 classes those as uncoupled and item 1a already lists
       them for splitting; a split process has one duty at 1.00 and the question disappears
       for it. `mvp-dairy`'s `site_services` `known_activity`, 0.033661, is set so that the
       present 0.549 share reproduces the example's space-heating duty and moves with it.
       The other 17 need each share converted through a stated efficiency, with the
       efficiency in `provenance`: `other_process` at Large industrial (> 20,000 m2) NEC;
       `vacuum_evaporation` at Mineral Production - Brine; `paint_shop` at Motor Vehicle
       Works; `stock_preparation` and `paper_machine_drying` at Paper Mill; `steel_prep_cutting`
       and `painting_coating` at Shipbuilding/ repair, boatyard; `cleanroom_hvac` at Wafer
       Fabrication; and nine at Oil refinery, gas processing etc, namely
       `crude_vacuum_distillation`, `hydrotreating`, `catalytic_reforming`,
       `hydrogen_production`, `hydrocracking`, `fcc`, `alkylation`, `other_units` and
       `utilities_steam`. `alkylation` is the one of these with a cooling row. One process
       with a single family has the same exposure: `cooling_systems` at Distillery carries two
       `REF` rows, on `cooling_gt15` and `cooling_0_15`, served at different coefficients of
       performance.

    b. *Sizing from metered energy.* Where a process's size comes from §3.3.1 or §3.10.1, the
       energy is known and the useful energy is not. For a process on one vector, the useful
       energy is the metered energy divided by the sum over its duties of share × the
       incumbent's input per unit of output; the worked example's §3.2 does this for the
       boiler house (0.186000 ÷ 1.413601). Two things are unsettled. The conversion needs the
       incumbent units and their mix, which A4 (back-solve capacity, carrier mix and vintage)
       resolves at S4 (the back-solve stage), after A2 (expand premise to duties and
       candidate units) has run at S2 (process and unit expansion): either A2 reads the
       activity default directly, or the conversion moves into A4, or the stages are
       reordered. And for a coupled process on two vectors the meter pins each vector
       separately, so one set of shares cannot in general meet both. The slice builds neither:
       it reads `known_activity`.

    c. *A4's tier-2 split.* §4.1 says that where several units share a carrier at tier 2 the
       carrier is split "by duty share". That divides a fuel by what is now a share of useful
       energy, which misallocates whenever the units differ in efficiency, as the dairy's CHP
       (2.22220) and boiler (1.13636) do. It should split in proportion to the useful energy
       each unit delivers, converted to fuel through its coefficients.

79. **A drying duty sat on the heat bands, so what carries the heat was a rule in code, and 97
    eligibility rows offered a unit across that line.** A carrier is a temperature band and
    says nothing about the medium. A spray dryer needs hot air on the product, and a boiler or
    a hot-water heat pump cannot give it, so two rules in `carb3` papered over the gap: a
    drying duty took dryers only (§3.5.1), and a dryer's heat was never released into C8
    (carrier balance) (§5.2). `unit_eligibility` is keyed by process, so options rows still
    offered a hot-water unit at a drying process, and a dryer at a process with no drying
    duty, where 11 of them reached hot water, process heat or steam by grade. *Raised by
    Alexandre, 2026-12-04, asking what `duty_family` is for; the plan is
    note 25, in PR #105.*

    **Settled 2026-12-05, decided by Alexandre on 2026-12-04 (note 25 section 4) and, for the
    `dryer_steam` rows, on 2026-12-05.** Drying is a grade family of its own: four carriers,
    `drying_lt60`, `drying_60_100`, `drying_100_150` and `drying_150_400`, with the first four
    heat bands' edges. The 20 `DRY` duty rows and the 8 dryers' `primary_output` rows moved to
    the drying band of the same rank, and `grade_out` kept its value. C10's (the grade
    cascade's) family test now does the first rule's work and a drying band having no drawer
    does the second's, so both rules are deleted from the spec and the code. V34 (duties are
    services at a grade) gained legs (e) to (h), blocking in `make data-check`: a duty is
    `DRY` if and only if its carrier is a drying band, a unit is `DRY` if and only if its
    primary output is one, no input row names one, and each drying band's label is the heat
    band's of the same rank. `carb3` refuses legs (e) to (g) at load. The three objectives did
    not move: `mvp-minimal` £37.7867m, `mvp-dairy` £139.9592m, `mvp-cement` £3,640.0994m.

    **97 eligibility rows deleted** (3,773 to 3,676), all `bref` or `proxy`, none
    activity-level. The source options stay in `process_decarbonisation_options.csv`.

    - *58 rows offered a unit that is not a dryer at a process whose only duty is drying*, which
      the first rule refused: `resistance_heater_lt` 11, `furnace_ht_elec` 9,
      `boiler_lt_biomethane` 7, `chp_biomethane_ccgt` 7, `furnace_ht_hydrogen` 7,
      `heat_pump_lt_reject` 5, `heat_pump_ht` 4, `heat_pump_lt_air` 3, `boiler_lt_biomass` 2,
      `boiler_spc_biomass` 2, `generic_process_elec` 1.
    - *30 rows offered a dryer at a process with no drying duty*: `dryer_direct_hydrogen` 23 and
      `dryer_electric` 7. The 23 hydrogen dryers at kilns and furnaces read as a hydrogen
      fuel-switch option joined to the wrong unit. **11 of the 30 were live**, letting a dryer
      serve a duty that is not drying: `dryer_direct_hydrogen` at Abattoir `scalding_singeing`
      (`LTH`), `process_heating` (`PHEAT`) at Factory and at Industrial NEC, and Oil refinery
      `crude_vacuum_distillation`, `hydrotreating` and `hydrocracking` (`PHEAT`);
      `dryer_electric` at Aircraft works and Works `surface_treatment` (`LTH`) and Shipbuilding
      `painting_coating` (`SPC`); and both at Paper Mill `paper_machine_drying` (`STM`).
    - *9 rows offered `dryer_steam`*, at Food Processing Centre `direct_heating`, Brickworks
      `drying`, Cement Tile Works `coating_finishing`, both Maltings `kilning_heat`, Mill
      `process_heating_drying`, Mineral Production - Brine `drying_grading`, Pottery `drying` and
      Tannery `leather_drying`. They are `proxy` rows, and `rebuild_eligibility_join.py` now
      withholds them: `dryer_steam` draws `heat_150_400`, and no drying activity has an eligible
      unit that makes it. Before the change the direct dryers' hot air, then on
      `heat_150_400`, was counted as that source, which is the confusion the change removes.
      `dryer_steam` stays in the unit library and is offered nowhere until a steam source is
      eligible at a drying activity. At `mvp-dairy` it was already dropped by the premise
      screen for the same reason, which is why the dairy's objective did not move.

    **What the comparison showed.** U_q was computed for all 538 duty-profile rows before and
    after, with every unit admitted and no premise screen (a one-off script, not a test). The
    only differences are removals: the 11 above, and `dryer_steam` from 11 drying duties at
    the 9 processes (Food Processing Centre's three segments below 150 °C and one at each of
    the other eight). Nothing was added.

    **A known gap, not fixed here.** `rebuild_eligibility_join.py` writes CRLF line endings
    and its own row order, so even on unchanged inputs its output is not byte-identical to the
    committed file, which is LF; on `fork/main` three Food Processing Centre
    `process_hot_water_and_steam` rows come out in a different order. Compare the rebuilt row
    *set* with the file's, as this change did, until the script writes the file's own form.

    **Open, three parts.**

    a. *Indirect drying.* A coil that turns hot water or steam into drying air would let a
       boiler, a CHP or a heat pump reach a drying duty at a stated cost and efficiency.
       `dryer_steam` is the only one, at 150–400 °C; none exists below 150 °C, for want of a
       sourced capex and efficiency per band. Until one does, the 58 options above have no
       route to a drying duty.
    b. *The source test.* The join, and `carb3`'s premise screen, offer a unit that draws an
       intermediate carrier only where an eligible unit makes that exact carrier. A boiler
       whose `grade_out` reaches band 4 but whose output row is `heat_100_150` does not count
       as a source of `heat_150_400`. Whether either test should accept any heat unit whose
       grade reaches the band is a design question; answering yes would bring `dryer_steam`
       back wherever such a unit is offered.
    c. *A default unit that cannot serve its duty.* `activity_default_unit.csv` gives
       Shipbuilding/ repair, boatyard `painting_coating`'s `SPC` (space heat) duty
       `dryer_direct_gas` as its base-year plant, by the builder's family fallback, which
       accepted a dryer while its output sat on a heat band. `make data-report` now lists it
       among the defaults that cannot serve their duty (5, was 4). `boiler_spc_gas` is the
       obvious replacement; `carb3` does not read the table, so nothing moves meanwhile. The
       new advisory count of eligibility rows whose unit serves no duty at its process reports
       0 across the drying line and 75 others, mostly heat pumps offered at refrigeration or
       motor-only processes, which may still release recovered heat to another process; those
       are outside this item.

80. **`unit.process_id` said a second time where a unit sits, and the two statements could
    disagree.** `unit_eligibility` already places every unit at `(carb3_activity,
    process_id)`, and it is the table `carb3` reads. The column on `unit` was set on 52 of the
    148 units and did three smaller jobs: it seeded the build scripts, it was compared between
    a capture train and its host, and on six service units it was only a flag, since its value
    was a label that matched few of their rows (`mobile_plant_diesel` named `mobile_plant` and
    is offered at 22 pairs under 13 process ids). It disagreed with eligibility once:
    `refinery_process_heat_gas` named `other_units` and is eligible only at `hydrocracking`
    and `hydrotreating`. Seven chemistry units left it blank against the rule that required
    it. *Raised by Alexandre, 2026-12-05, asking why some units carry a `process_id` and
    whether the output carrier does not already limit them.*

    **Settled 2026-12-05, decided by Alexandre.** The column is dropped. Where a unit sits is
    stated once, by its eligibility rows. V33 (plant is named one unit at a time) leg (b) now
    reads "the same process" from them: a host is eligible at one or more of the pairs its
    train is eligible at. `build_eligibility.py` and `rebuild_eligibility_join.py` read a
    chemistry unit's node back from the committed file, and the six tied service units are a
    named list, `NODE_KEYED_SERVICE_UNITS`. No eligibility row, no solver input and no
    objective moved.

    **Open, three parts.**

    a. *Seven chemistry units have no eligibility row and so can never be built.*
       `ammonia_smr_gas`, `ccs_amine_ammonia`, `dri_midrex_gas`, `ccs_amine_dri` and the three
       `glass_furnace_*` units. The blank column used to mark them; now `make data-report`'s
       list of units with no eligibility row does (34 units, these seven among them).
    b. *`build_default_unit.py` keeps the six old column values as a map,*
       `DESIGNATED_SERVICE`, so its choices do not move, including `other_units` for
       `refinery_process_heat_gas`, where that unit is not eligible. The script's output
       already differs from the committed `activity_default_unit.csv` in several hundred of its
       564 rows, before this change, so the table can no longer be regenerated from it.
    c. *The six tied service units are a list in a script, not data.* Nothing in the tables
       tells them from a generic unit. If more appear, the flag wants a home in `unit`.
