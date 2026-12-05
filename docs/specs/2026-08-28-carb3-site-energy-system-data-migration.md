# CaRB3 Site Energy System — Data Migration

**Status:** Draft for review. The first slice is built (see the delivery document for task status).
**Date:** 2026-09-02 (first written; the implementation specification dates each section)
**Scope:** Great Britain · CaRB3 **Factory class** only (55 activities)

**Five documents describe the system** (the overview also lists the two worked examples). Read the [overview](2026-08-28-carb3-site-energy-system-overview.md) first.

| Doc | For | |
|---|---|---|
| [Overview and decisions](2026-08-28-carb3-site-energy-system-overview.md) | everyone — start here |  |
| [Architecture](2026-08-28-carb3-site-energy-system-architecture.md) | modellers |  |
| [Implementation specification](2026-08-28-carb3-site-energy-system-implementation.md) | implementers |  |
| [Data migration](2026-08-28-carb3-site-energy-system-data-migration.md) | whoever owns the data tables | **you are here** |
| [Delivery](2026-08-28-carb3-site-energy-system-delivery.md) | whoever schedules the work |  |

> **This is the work list for the reference data.** What the tables must contain is
> specified in [implementation spec §3](2026-08-28-carb3-site-energy-system-implementation.md);
> this document says what has to change to get there.

---

## TODO list — processes and decarbonisation options

**This document is the list, and each item now carries a status line, checked against the data on 2026-12-05.** Groups run in order; items inside a group are parallel.
There is deliberately no root `TODOS.md` — a second copy of these items would drift from
this one.

### Group A — taxonomy split (blocks everything)

- **A1.** Split `technology_category` (11 values, 397 rows) into three orthogonal columns:
  `carrier_id`, `unit_type`, `abatement`. Today it conflates fuel carrier (Electricity,
  Natural gas, Hydrogen, Biomass, Oil, Coal, Steam), device (Heat pump 31, Dry kiln 1),
  and bolt-on (CCS 25).
  *Status (2026-12-05): Done. `comit_technology_lineage.csv` carries `carrier_id`, `unit_type` and `abatement`.*
- **A2.** Resolve `Standard_FF` (39 rows). A catch-all that must become explicit carriers
  or it silently defeats the whole carrier model.
  *Status (2026-12-05): Done. All 39 `Standard_FF` rows have a disposition in the lineage table: 20 preserved, 13 dropped, 4 unmapped, 2 collapsed.*
- **A3.** Resolve `Dry kiln` (n=1). Obvious taxonomy leak; decide unit_type vs mis-tag.
  *Status (2026-12-05): Done. The one `Dry kiln` row is `preserved` as a unit in the lineage table.*
- **A4.** Build the `carrier` table from the 18 fuel commodity codes; add `heat@band`
  grades and the cascade ranking.
  *Status (2026-12-05): Done. `carrier.csv` holds 57 carriers, with heat, cooling and drying grade bands (`grade_family`, `grade_rank`).*
- **A5.** Derive the duty families from the 94 process codes, **excluding the 16
  sector-root codes** (`ICH`, `ICN`, `ICR`, `IEE`, `IFD`, `IME`, `INF`, `IOI`, `IPR`,
  `ITX`, `IVH`, `ICM`, `IGL`, `IIS`, `ILM`, `IPP`) which are sector-level demand
  commodities and not duties. Expect 12 service families and 14 chemistry nodes — eleven of
  the twelve are duty families, since `EN` (hydrogen production) keys units only; classify
  each into the service/chemistry split of the
  [architecture](2026-08-28-carb3-site-energy-system-architecture.md).
  *Status (2026-12-05): Done for the duty families (delivery task T17, `activity_process_duty_profile.csv`). The 12 service and 14 chemistry count was not recounted.*

### Group B — the collapse

- **B1.** Collapse the 293 pure fuel-variant technologies into units plus carrier
  bindings. **Reconcile row counts explicitly** — 397 in, units + bindings out, no orphans.
  The reconciliation is a **lineage table**: one row per source technology with exactly one
  disposition — collapsed into unit X with binding Y, preserved as unit Z, or dropped with a
  reason — summing to 397 with no unassigned row. V1b compares the model with the R run
  through this table ([implementation spec §10.2](2026-08-28-carb3-site-energy-system-implementation.md)),
  so it is a deliverable, not a working file.
  *Status (2026-12-05): Done. `comit_technology_lineage.csv` has 397 rows with four dispositions, not three: collapsed 311, preserved 64, dropped 13 and `unmapped` 9 (a source technology the unit library cannot yet represent, each with a reason).*
- **B2.** Preserve the 57 non-fuel technologies (CCS 25, heat pump 31, dry kiln 1) as
  distinct unit archetypes; do not let them collapse.
  *Status (2026-12-05): Partly, and deliberately not as written. Of the 31 heat-pump rows all 31 collapsed onto 4 units (B4's grade-lift rule); of the 25 CCS rows 18 are preserved, 2 collapsed and 5 unmapped; the dry kiln row is preserved.*
- **B3.** Assign `grade_in`/`grade_out` to every unit and a grade to every heat duty
  (LTH/HTH/STM/DRY/SPC/PHEAT) and every cooling duty (REF), which takes one of the three
  cooling bands of the implementation specification's §3.4. Non-nullable — see [implementation spec §10.5](2026-08-28-carb3-site-energy-system-implementation.md), failure mode #6.
  *Status (2026-12-05): Partly. `grade_out` is set on 61 of 148 units and the field for heat consumers is `grade_in_max`, set on 8 units (see implementation spec §3.5). Heat and cooling duties carry a grade in `activity_process_duty_profile.csv`.*
- **B4.** Re-derive heat pump COP from grade lift, replacing the flat `33.333` (LTH, DRY,
  **and STM**) and `25` (SPC) coefficients.
  *Status (2026-12-05): Done. Heat-pump electricity coefficients now follow the grade lift (for example `heat_pump_ht` 0.4762 electricity per unit of heat); the flat 33.333 and 25 coefficients are gone.*
- **B5.** **Reject-heat coefficients — without these, waste heat recovery does not work at
  all.** For every heat-consuming unit, state the fraction of input rejected and the grade
  it is rejected at, as a *positive* `unit_input_output` coefficient on a low-grade heat
  carrier. Grades alone (B3) say what a unit can *accept*, not what it *throws away*; with
  no reject coefficient every unit rejects zero, the cascade has nothing to cascade, and
  the 28 `efficiency_heat_recovery` options in the library stay unmodellable. Use D10
  evidence tiers — expect most rows to start at the weakest tier, and say so rather than
  hiding it.
  *Status (2026-12-05): Done in a changed form. `unit_input_output.csv` has 62 `reject` rows. Since V36 (reject heat by source class) a reject row sits on one of the `reject_*` source-class carriers (or on `heat_lt60` for high-temperature plant only), as implementation spec §3.4 sets out.*

### Group C — decarbonisation options

- **C1.** Normalise `displaces` in `decarbonisation_options_library.csv`: 51 free-text
  values (`gas`, `natural_gas`, `gas; oil`, `coke; coking coal; natural gas`) → `carrier_id`
  references. This column is the de facto carrier reference and is unnormalised.
  *Status (2026-12-05): Done. `displaces_carrier_ids` is a column of `decarbonisation_options_library.csv`, filled on 124 of 134 options.*
- **C2.** **Build the missing join.** The 1109 option mappings are keyed to CaRB3
  `process_id` strings; the 397 technologies are keyed to COMIT `output_commodity`. There
  is no join. The only bridge is the hand-curated `carb3_comit_crosswalk.csv`. Replace it
  with an option→unit mapping.
  *Status (2026-12-05): Done. `decarbonisation_option_unit.csv` (165 rows) is the option-to-unit join. The option mappings number 1105 in `process_decarbonisation_options.csv`, not 1109.*
- **C3.** Add a `route_change` flag for whole-route options — H2-DRI+EAF, molten oxide
  electrolysis, cupola→induction. `README_decarbonisation_options.md` challenge #7 already
  asks for this and today anchors them to a single dominant process row.
  *Status (2026-12-05): Done. `route_change` is a column of `decarbonisation_options_library.csv`.*
- **C4.** Add exclusivity groups for interacting options (challenge #8: AD heat
  integration vs biogas upgrading are alternatives, not additive; biochar options compete
  for one UK feedstock pool).
  *Status (2026-12-05): Done. `exclusivity_group` is a column of `decarbonisation_options_library.csv` (56 options carry one).*
- **C5.** Add the **supply units** the library has no concept of: PV, battery, thermal
  store, electrolyser, AD, CHP. All 134 current options are demand-side.
  *Status (2026-12-05): Done. `unit.csv` has 15 `generator` and 4 `storage` units.*
- **C6.** Add the **hybrid units** (PD2), each at a fixed sizing ratio: `pv_battery`,
  `chp_thermal_store`, `electrolyser_battery`, `hp_thermal_store`. Roughly 3 ratios × 4
  pairings, so around 12 rows, not a combinatorial explosion. Keep the ratio set small and
  deliberately chosen — every ratio is a separate Tier A dispatch run.
  *Status (2026-12-05): Done. `unit.csv` has 12 `hybrid` units: the four pairings at 2, 4 and 8 hour ratios.*
- **C7.** Populate `unit_bill_of_materials` for every hybrid unit: component capacity
  share, capex share and lifetime. This is what V20 (b) and (c) assert against, and what
  lets outputs answer *how much battery does GB industry need*.
  *Status (2026-12-05): Partly. `unit_bill_of_materials.csv` has 24 rows; 22 have no `capex_share` and 6 have no `component_lifetime`.*
- **C8.** Populate `unit_eligibility` including the minimum-scale screening thresholds
  that replace the MILP binary.
  *Status (2026-12-05): Done. `unit_eligibility.csv` has 3676 rows, 15 of them with a `min_duty` threshold.*

### Group D — new data the model does not have

- **D1.** Roof and land area per premise, or a per-activity usable-area fraction. **The
  single biggest gap** — without it C12 is unbounded and the LP builds infinite PV.
  Alongside it, `area_per_capacity` on every area-bound unit — PV, solar thermal — and
  unset on compact plant such as CHP, so that C12 binds the units that take area and no
  others.
  *Status (2026-12-05): Partly. `area_per_capacity` is set on the 5 PV units; `solar_thermal_flat` has it blank. Per-premise roof and land area was not checked here.*
- **D2.** Export price and per-carrier import/export tariff series in
  `scenario_parameters`.
  *Status (2026-12-05): Partly. `export_price` exists for `electricity` only, 2025 to 2050; `import_price` is complete over all seven periods for four carriers, and `heavy_fuel_oil` has one row, at 2021.*
- **D3.** Biomethane as an `infrastructure_scenario` carrier with regional availability
  and tariff. Its constraint is a shared catchment, which D2 forbids modelling per-premise.
  *Status (2026-12-05): Open, and it conflicts with the live spec. `infrastructure_scenario.csv` carries `hydrogen`, `co2_transport` and `grid_headroom` only, which is the enum in implementation spec §3.7. Either drop this item or widen that enum.*
- **D4.** Archetype definitions and the ψ/β/χ/**ε** coefficient tables from Tier A, one
  constant per coefficient per unit. **ε is non-nullable on flexible-load hybrids** —
  without it `electrolyser_battery` is strictly dominated by a bare electrolyser and never
  gets built, so the whole hybrid-unit mechanism silently does nothing
  ([implementation spec §10.5](2026-08-28-carb3-site-energy-system-implementation.md), failure mode #8).
  *Status (2026-12-05): Open. No `archetype_coefficient` table exists in the repository, and the slice builds no Tier A.*

### Group E — hygiene, unblocked by the above

- **E1.** Validator for all seven hand-researched reference files — **do this first**, on
  today's data, for a green baseline. Until it is green on unmodified data, no later failure
  can be attributed to the migration rather than to a pre-existing condition.
  *Status (2026-12-05): Done. `docs/notes/examples/validate_carb3_data.py` runs 35 blocking checks (`make data-check`).*
