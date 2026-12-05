# CaRB3 Site Energy System — Delivery

**Status:** Draft for review. The first slice is built (see the delivery document for task status).
**Date:** 2026-09-02 (first written; the implementation specification dates each section)
**Scope:** Great Britain · CaRB3 **Factory class** only (55 activities)

**Five documents describe the system** (the overview also lists the two worked examples). Read the [overview](2026-08-28-carb3-site-energy-system-overview.md) first.

| Doc | For | |
|---|---|---|
| [Overview and decisions](2026-08-28-carb3-site-energy-system-overview.md) | everyone — start here |  |
| [Architecture](2026-08-28-carb3-site-energy-system-architecture.md) | modellers |  |
| [Implementation specification](2026-08-28-carb3-site-energy-system-implementation.md) | implementers |  |
| [Data migration](2026-08-28-carb3-site-energy-system-data-migration.md) | whoever owns the data tables |  |
| [Delivery](2026-08-28-carb3-site-energy-system-delivery.md) | whoever schedules the work | **you are here** |

> **Files, tasks, sequencing, scope boundary and verification.** Nothing here changes the
> model running in `R/`; see *NOT in scope* below.

---

## Files

### Create

| Path | What |
|---|---|
| `docs/specs/2026-08-28-carb3-site-energy-system-implementation.md` | The implementation specification |
| `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md` | Worked example, cement works — the parity case (T10) |
| `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md` | Worked example, food & drink — the carrier mechanism (T16) |
| `docs/notes/examples/validate_carb3_data.py` | Stdlib-only validator for the reference data |
| `docs/notes/examples/spec_docs.config.json` | Per-spec section anchors, own-prefix, output dirs, entity roles. **Not label ranges** — those are read from each spec's Notation table, see T2 |
| `docs/notes/examples/spec_docs_config.py` | Shared config loader and the spec-vs-config label cross-check (T2) |
| `docs/notes/16_input_data_readiness.md` | Input-data audit: what has a schema, what has data, what has neither (T17) |
| `docs/superpowers/plans/2026-09-07-temporal-coverage.md` | The temporal-coverage plan: T20 and T21 as executed, and the design preserved for T24 |
| `docs/notes/data/carb3_comit_process_crosswalk.csv` | CaRB3 process → COMIT process code, the join that does not exist (T17) |
| `docs/notes/data/activity_process_duty_profile.csv` | Default duty family + heat grade per process (T17) |
| `docs/notes/data/activity_default_unit.csv` | Default installed units per activity/process/duty, incl. CHP (T18) |
| `Makefile` | `make docs-check` / `make data-check` (the Makefile has since grown `check`, which also runs `carb3` and `ukis`, and `carb3-run`, `carb3-report`, `data-report` and `data-worklist`; see its `help` target) |

The list above is the original plan. Work delivered since is not listed row by row: the
`carb3/` Python package (source, tests, `data/premises/`, `data/reference_mvp/` and
`data/build_reference_mvp.py`), notes 17 to 25 under `docs/notes/`, `docs/specs/diagrams/`, the
validators and builders under `docs/notes/data/build/`, and the plans
`docs/superpowers/plans/2026-09-25-carb3-site-sankey-report.md` and
`docs/superpowers/plans/2026-10-02-process-version-vs-cohort.md`. See
[`carb3/README.md`](../../carb3/README.md) for the package.

### Modify

| Path | Change |
|---|---|
| `docs/notes/examples/build_interface_docs.py` | Read config, not literals; fix the `](interfaces/…)` dead link; add a target for this specification |
| `docs/notes/examples/build_spec_flow_diagram.py` | Add `--check`; move the hardcoded entity-name lists to config. The `3\.[\d.]+` entity regex is **left alone** — this specification numbers its data model `### 3.x` too, so the existing pattern already parses it |
| `docs/notes/README.md` | Register the specification, its worked examples and its interface docs |

### Do not touch

Everything under `docs/specs/archive/`. Those documents are frozen: one of them is the
COMIT-parity baseline, the document that says what the R run's tables mean, and rewriting
it would break that reading rather than improve it. Known defects in them are recorded in
[`archive/README.md`](archive/README.md).

---


## Parallelisation

| Lane | Modules | Depends on |
|---|---|---|
| L1 — Tooling | `docs/notes/examples/`, `Makefile` | — |
| L2 — Spec §1–§5 | `docs/specs/` | the unit spine (settled) |
| L3 — Data taxonomy | `docs/notes/data/` Groups A, B | L1 (validator baseline) |
| L4 — Decarb options | `docs/notes/data/` Group C | L3 A1–A5 |
| L5 — Spec §6–§13 + worked examples | `docs/specs/` | L2 |
| L6 — Index edits | READMEs | L2 |

**L1 and L2 start in parallel immediately.** L3 waits on L1's green baseline. L4 waits on
L3's taxonomy split. L5 waits on L2. L6 last, so it describes what was actually built.

---

## Implementation Tasks

**Status at 2026-10-01** (counts in the evidence column that the validator reports were refreshed on 2026-12-05; later work, such as per-stream capture in note 24, drying carriers in note 25 and the duty scale index, is recorded in notes 20 to 25 and in the implementation specification's slice notes rather than row by row here). The `carb3/` Python package (`carb3/src/carb3/`) is the first slice that
implements part of the specification. The statuses below describe the specification and data
deliverables of each task, not the slice's code, and the evidence column says what was checked.

| Task | What | Status | Evidence |
|---|---|---|---|
| T1 | Data validator and green baseline | Done | `make data-check`: 35 blocking checks (30 at 2026-10-01), all green |
| T2 | Parameterise both spec generators | Done | `make docs-check` green |
| T3 | Fix the dead interface link | Done | Folded into T2 |
| T4 | Write §1–§5 | Done | §1–§5 written, including §5.3.1 (plant vintage and the survival function) and §5.7 (pre-solve and post-solve checks) |
| T5 | Define V1b and the carrier-equivalent configuration | Done | §10.2 |
| T6 | Fallback tier and evidence label for failure mode 5 | Partial | §8 (output schema) is unwritten, so the evidence label has no output column to sit in |
| T7 | Tie-break key, price-wedge rule, §9.1 arithmetic | Partial | §9.1 is a stub, and the tie-break of §9.3 is not in the slice's code |
| T8 | Group A and B taxonomy split | Done | `unit.csv`, `carrier.csv`, eligibility tables |
| T9 | Group C options and the option-to-unit join | Done | `decarbonisation_option_unit.csv`, the hybrid-unit set |
| T10 | Cement worked example | Done | Parity worked example |
| T11–T12 | Register the documents | Done | `docs/notes/README.md` |
| T13 | §4's numbered pseudocode for A1–A9 | Partial | §4 holds the carrier-mix rule (A4) and the relaxation ladder (A7) only |
| T14 | §7 emissions attribution | Done | §7 states ten rules (7.1–7.10) and V22's four legs |
| T15 | G4 Tier A scale gate and V20 (e) | Partial | V20 (e) is stated; G4 has no budget |
| T16 | Food and drink worked example | Done | Carrier-mechanism worked example |
| T17 | Duty family and heat grade per process | Done | `activity_process_duty_profile.csv`, 538 rows (427 at first build; the dairy spray dryer split into band segments on 2026-10-02, note 20 item 71, and the `site_services` electricity split three ways the same day, note 20 item 72) |
| T18 | Default installed-unit table | Done | `activity_default_unit.csv` |
| T19 | Site-composition archetype | Not started | `archetype_id` still has no referent |
| T20 | Several years of history, one base year (D12) | Done | §3.1.1 |
| T21 | Process list as at a year | Done | §3.10 |
| T22 | Register the temporal-coverage work | Done | `docs/notes/README.md` |
| T23 | Complete §5 | Partial | §5.3.1 written and C4 stated as algebra; §5.6 defines the peak factor λ only, so C11 (connection capacity)'s method is open; $Q$ has no period index; C6 (unit stability) has no algebra |
| T24 | Declared forward process switch | Not started | Blocked by T23 |

- [x] **T1 (P1, human: ~1 day / CC: ~30min)** — tooling — Write the stdlib-only data validator and establish a green baseline
  - Surfaced by: no generator and no validator existed for the seven hand-researched reference files
  - Files: `docs/notes/examples/validate_carb3_data.py`, `Makefile`
  - Verify: `make data-check` green on unmodified `docs/notes/data/`
  - **Done.** 35 blocking checks + 7 advisory lines at 2026-12-05 (30 + 6 at 2026-10-01, 12 + 2 when first written), all green on unmodified data. Baseline counts, refreshed 2026-12-05: 375 register keys, 358 profile keys, 1105 option mappings, 134 library options, 345 references defined, 276 cited (at 2026-10-01: 332 and 262; the 137 share-sum groups were not recounted). Advisory: 17 processes with no profile, 12 with no option, 4 unused options — **these numbers are the baseline; a change in them after migration is the signal**
  - Surfaced while building it: only **37 of 489** profile rows carry uncertainty bands (8%), so V4's R3 band-ordering assertion barely runs today. Reported as advisory, not enforced — backfilling bands is research, not a correctness bug
- [x] **T2 (P1, human: ~1 day / CC: ~25min)** — tooling — Parameterise both spec generators, add `--check` to the diagram builder
  - Surfaced by: `build_interface_docs.py:38-39,58-59,168-169` hardcoded headings, own-prefix and label ranges
  - Files: `build_interface_docs.py`, `build_spec_flow_diagram.py`, `spec_docs_config.py`, `spec_docs.config.json`, `Makefile`
  - Verify: `make docs-check` reproduces the published interface docs byte-identically
  - **Done.** All five published outputs regenerate byte-identically — the only diff against the
    pre-T2 files is the two lines T3 fixes. Both generators take `--spec / --all / --check
    / --list`; `make docs-check` now covers the diagrams too, which it never did
  - **Label ranges were deliberately kept out of the config.** Putting `C1`–`C9` in JSON
    only moves the staleness from Python to JSON, and the failure is silent — a document
    citing `C1`–`C9` against a spec defining `C12` still renders. Instead each generator
    parses the target spec's own Notation table and cross-checks it against the families
    the config asks it to cite. Four injected defects all caught: a spec-side `C9`→`C10`
    and a hand-edited diagram both fail `--check` (exit 1); a deleted family and a renamed
    Notation heading both raise `ConfigError` naming the spec's value and the config's side
    by side (exit 2)
  - This specification is registered but both outputs are `enabled: false` with a
    `blocked_by` reason: §4 carries no `### A1 — ` headings yet, so the journey diagram and
    SVG would come out empty, and §8 is unwritten, so there is no output schema to publish.
    Flip the flags when those land; no code change needed
  - Fixed in passing: `make` targets used paths relative to the caller, so every target
    failed from a subdirectory with a `FileNotFoundError` that read like a missing
    generator. Paths are now derived from `MAKEFILE_LIST`; verified from `R/`
- [x] **T3 (P2, human: ~30min / CC: ~5min)** — tooling — Fix the live `](interfaces/…)` dead link in both generated files
  - Surfaced by: verified — spec lines 380 and 2306 sit inside both extracted ranges and `fix_relative_paths` does not depth-adjust them
  - Files: `build_interface_docs.py:136-140`
  - Verify: link resolves from `docs/specs/archive/interfaces/`
  - **Done**, folded into T2 since it is the same function. `fix_relative_paths` no longer
    matches on the `2026-08-19-` date slug — which never fired inside these two ranges
    anyway — but applies one rule to every relative target: prepend `../` per level of
    depth, except a link into the output directory itself, which becomes a bare sibling
    filename. `interfaces/input-data-model.md` read from `docs/specs/interfaces/` resolved
    to `docs/specs/interfaces/interfaces/…`; it now resolves to the file itself
- [x] **T4 (P1, human: ~2 days / CC: ~60min)** — spec — Write §1–§5 (carrier network, graded heat, units, two-tier temporal)
  - Surfaced by: PD1, PD2 and the unit-spine split
  - Files: `docs/specs/2026-08-28-carb3-site-energy-system-implementation.md`
  - Verify: `make docs-check`; diagrams regenerate
  - **Done for §1, §2, §3 and §5**, including §5.3.1 (plant vintage and the survival function) and §5.7 (pre-solve and post-solve checks), added 2026-10-01. 9 entities at the time (22 after T17 and the §3 consolidation), C1–C12, S0–S9
  - Satisfies the diagram parser contract: all 9 entities and their 72 fields parse, 19 foreign-key arrows resolve. **Re-verified after T17 added §3.10 and §3.11:** 11 entities, 94 fields, 29 FK arrows
- [x] **T5 (P1, human: ~4h / CC: ~20min)** — spec — Define V1b and the carrier-equivalent configuration
  - Surfaced by: V1's step 4 compares per-technology capacity by period, which does not exist under a unit/carrier model, so parity needs a second hop
  - Files: spec §10.2, §10.3
  - Verify: the configuration is stated as precisely as §5.4's pre-D11 cost baseline
  - **Done.** §10.2 states five conditions that hold together — one carrier per unit, no storage, no onsite generation, C10/C11/C12 inactive, no export
- [ ] **T6 (P1, human: ~3h / CC: ~15min)** — spec — Close failure mode #5 with a fallback tier and an evidence label
  - Surfaced by: Failure modes table — a premise matching no archetype fails silently, untested and unhandled
  - Files: spec §3.17 (`archetype_coefficient`), §8 (evidence fields)
  - Verify: every output row carries an archetype evidence tier
  - **Partly done.** §3.17's `evidence_tier` declares the `fitted` → `substituted` → `default` ladder and §10.5 records the handling. What remains is §8, where the field has to appear on the output rows
  - Note: this was two gaps. The other, ψ extrapolated outside its fitted design-ratio range, was **removed** by PD2 rather than tested for — a fixed sizing ratio leaves nothing to extrapolate along
- [ ] **T7 (P1, human: ~4h / CC: ~20min)** — spec — New tie-break key, price-wedge rule, recomputed §9.1 arithmetic
  - Surfaced by: the carrier balance manufactures new solver degeneracy, and a tie-break keyed on `technology_code` no longer has a key to read
  - Files: spec §9, §10 (V21)
  - Verify: V21 stated at load scope
  - **Partly done.** The tie-break key and the price-wedge rule are stated in §5.5 and §9.3, and V21 is at load scope in §10.3. What remains is §9.1's per-premise variable and constraint arithmetic, recomputed from the unit, carrier-flow and storage families
- [x] **T8 (P1, human: ~2 days / CC: ~45min)** — data — Group A + B taxonomy split and collapse
  - **First build 2026-09-15.** `carrier.csv` (44 rows, six heat bands) and `comit_technology_lineage.csv` (397 rows: collapsed 311, preserved 64, dropped 13, unmapped 9, zero orphans); `Standard_FF` and `Dry kiln` resolved explicitly. Open points in [notes/20](../notes/20_reference_data_open_questions.md)
  - Surfaced by: `technology_category` conflates carrier, device and abatement across 397 rows
  - Files: `docs/notes/data/emissions_source_classification.csv` and successors
  - Verify: `make data-check`; explicit 397-row reconciliation, zero orphans
- [x] **T9 (P1, human: ~2 days / CC: ~45min)** — data — Group C decarbonisation options: the missing option→unit join, plus the hybrid-unit set and its bill of materials
  - **First build 2026-09-15.** `unit.csv` (137 units, 12 hybrids), `unit_input_output.csv` (446), `unit_bill_of_materials.csv` (24), `unit_eligibility.csv` (2,612), `decarbonisation_option_unit.csv` (163: all 134 options joined, 58 with no unit representation), and the library gains `displaces_carrier_ids`, `route_change`, `exclusivity_group`. `min_duty` has no source beyond the worked examples; capture trains other than `ccs_amine` have no coefficients — see [notes/20](../notes/20_reference_data_open_questions.md)
  - Surfaced by: options are keyed to CaRB3 `process_id` and technologies to `output_commodity`, and no join exists. PD2 adds hybrid units, which have no representation in a library where all 134 options are demand-side
  - Files: `decarbonisation_options_library.csv`, `process_decarbonisation_options.csv`, new `unit_bill_of_materials`
  - Verify: `make data-check`; 130 used options all resolve; the 12 legitimately optionless processes stay exactly 12; every hybrid unit's BOM shares sum to 1 and reconcile to its capex (V20 b)
- [x] **T10 (P1, human: ~1 day / CC: ~30min)** — spec — Rewrite the **cement** worked example, adding the PV/battery/connection section
  - Surfaced by: the cement premise is the parity case and has to be walked end to end
  - Files: `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md`
  - Verify: every asserted number recomputes; A6–A9 actually walked
  - Scope: this example covers the mass denominator (D5), tier-1 vintage and the CCS capture unit; stranding is described, not solved, because the slice does not build it. It **cannot** show graded heat, unit competition or CHP; that is T16
  - **Done 2026-09-15.** Thirteen sections, `A1`–`A9` walked end to end on premise `P-000123`, published as a fixture (`MF-22`). Every asserted figure recomputes; the process split runs on the **published** `Cement Works` shares from `activity_process_energy_share.csv` rather than an invented one
  - **Re-solved 2026-10-12** on the `carb3` slice's synthetic premise `mvp-cement` and the reference tables, so every figure checks against a run: objective £3,640.0994m, the kiln moving from coal to gas and the grinder substituting clinker at 2025, and `ccs_amine` capturing 0.511187 Mt/yr from 2035 under C14 (a capture train treats its hosts' flue gas). C11 (connection capacity), C12 (siting cap), PV, storage and stranding, which the slice does not build, are described with no figures; on mean flow alone the gas connection would bind (§8.5.1)
  - Rests on D13 (the kiln is two per-fuel units at this premise, one primary carrier each) and D15 (three emission carriers, disposal, the biogenic credit). §13.3 records thirteen points, ten closed and three open: the stranding formula, C11's peak method, and §10.2's condition 5 against a tariffed CO₂ export
- [x] **T16 (P1, human: ~1 day / CC: ~30min)** — spec — Write a second worked example on a **food & drink** site, exercising the carrier mechanism
  - Surfaced by: cement has only `ICMCLK` and `ICM`, so no `LTH`/`STM`/`DRY`/`SPC`. A cement example is structurally blind to the carrier mechanism (spec §13)
  - Files: `docs/specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md`
  - Verify: shows `IFDLTH`'s 8 fuel-variant technologies collapsing to 3 units; a 120 °C duty with boiler / CHP / heat pump / electric competing under C10; an `IFDDRY` reject-heat leg feeding a heat pump (B5); CHP producing heat **and** electricity into the carrier balance
  - **Depends on:** T8 (Group A + B taxonomy), since the collapse it displays must be the real one, **and T17** — the example asserts a 120 °C duty and a CHP default, neither of which exists in any table today
  - **Done 2026-09-15.** Thirteen sections on the same skeleton as T10, premise `P-004417`, published as a fixture (`MF-23`). Every asserted figure recomputes; the process split runs on the **published** `Food Processing Centre` shares, and the gas side closes to +0.0003%
  - All four verification items met, with one restated: **the collapse is cross-sector under D13** — 84 low-temperature-heat rows across eleven sectors to eight units, of which this dairy reaches seven, rather than the pre-D13 "eight rows to three units". Milestone M4's gate was updated to match ([notes/18](../notes/18_mvp_feature_prioritisation.md))
  - The 120 °C competition, the heat pump refused at 200 °C, the `IFDDRY` reject-heat leg feeding a heat pump, and the CHP producing heat **and** electricity into the balance are all walked with arithmetic
  - Two results the numbers produced rather than the plan anticipated: the 2050 export limit **sheds CHP rather than curtailing PV**, and §7.7's allocation puts the CHP's electricity at **282 gCO₂e/kWh** against a grid at 65, which is what kills the gas CHP by 2040
  - **At the time, rested on T17 and T18 data that did not yet exist** (both are now Done, and `activity_process_duty_profile.csv` and `activity_default_unit.csv` exist): the duty families, the heat-grade bands and the default installed-unit table are asserted by the example, not read from a table
- [x] **T17 (P1, human: ~3 days / CC: ~90min)** — data + spec — Give every process a duty family and a heat grade
  - **First build 2026-09-15.** `activity_process_duty_profile.csv` (427 rows, all 376 register rows, every heat row graded on a six-band set) and `carb3_comit_process_crosswalk.csv` (376 rows: direct 149, analogue 123, none 104). The §3.3 per-process sum rule disagrees with the food-and-drink example's per-vector reading — [notes/20](../notes/20_reference_data_open_questions.md) item 1
  - Surfaced by: the input-data audit ([notes/16](../notes/16_input_data_readiness.md)). The model decides what a site may build by walking `process → duty → eligible units`, and **only the first link exists**. No temperature or grade column exists in any of the ten CaRB3 reference files; the 376 register rows carry no duty family
  - Files: spec §3.3 (**done** — `activity_process_duty_profile`), `docs/notes/data/carb3_comit_process_crosswalk.csv`, `docs/notes/data/activity_process_duty_profile.csv`, `validate_carb3_data.py`
  - Verify: `make data-check`; `duty_share` sums to 1.00 ±0.015 per (activity, set, process); **`grade_rank` non-nullable wherever the carrier is gradeable**; every row resolves to the register
  - **Seedable, but not scriptable.** COMIT's 94 `process_commodity` codes already encode the family as a suffix — `IFDLTH` is Food & Drink · Low-Temperature Heat — giving `LTH` 11, `OTH` 11, `MOT` 10, `SPC` 8, `HTH` 7, `DRY` 6, `STM` 6, `REF` 2, `HRS`/`NEUOTH` 1 each. But `carb3_comit_crosswalk.csv` is **activity-level** (55 rows → 16 COMIT sectors) and does not join CaRB3's 376 processes to those 94 codes. That process-level crosswalk is the missing artefact
  - **Scope honestly:** by crosswalk coverage, 228 register rows sit in `direct` activities (seedable with review), 57 in `catch-all`/`partial`/`generic` (partly), and **91 in `absent`/`gap`/`weak`/`ambiguous` — those have no COMIT analogue and need first-principles classification**
  - Temperatures do exist in the repo but on the **supply** side: 28 rows of `decarbonisation_options_library.duty` and 45 of `process_decarbonisation_options.notes` carry °C values, against **3 incidental** occurrences in the register. Useful as corroboration, not as a source
  - **Blocks T16.** Feeds T13 — A4's carrier-mix rule chooses between units serving a duty, and without duty families there is nothing for a unit to be eligible for
- [x] **T18 (P1, human: ~2 days / CC: ~45min)** — data — Build the default installed-unit table, so existing CHP stops being invisible
  - **First build 2026-09-15.** `activity_default_unit.csv` (455 rows; CHP on 17 rows across 11 activities from DUKES 7.4 ÷ ECUK U4, `sector_statistic` on 10 rows, `derived` 78, `assumed` 367). The food-and-drink example's 0.60 CHP share is 0.235 by the statistic it cites — [notes/20](../notes/20_reference_data_open_questions.md) item 9
  - Surfaced by: the same audit. A column scan of all ten reference files found **no column** matching generation, capacity, storage, onsite, import, export or self-consumption. Today a Chemical Works with a 20 MW CHP and one without are the same row
  - Files: spec §3.16 (**done** — `activity_default_unit`), `docs/notes/data/activity_default_unit.csv`, `validate_carb3_data.py`
  - Verify: `make data-check`; `default_share` sums to 1.00 ±0.015 per (activity, set, process, duty_family); every `(unit_id, activity, process_id)` has a `unit_eligibility` entry; no row asserts a unit the optimiser could not build
  - **Has a real public source**, unlike Group D1's roof-area problem: **DUKES Table 7** and the **CHPQA register** give existing industrial CHP capacity and output by sector. `evidence_tier = sector_statistic` is reserved for figures traceable to those
  - Today CHP appears only inside process *names* — `Chemical Works / utilities_steam` is "Steam system and utilities (boiler/CHP losses…)". The energy lands on the steam duty; nothing says whether a boiler or a CHP produces it, and **no electricity co-product exists**. `unit_input_output` already supplies that co-product once the unit is named, which is why this entity carries no electricity field
  - **Depends on T17** (a unit cannot be assigned to a duty that does not exist) and **T8/T9** (the unit library it references)
- [ ] **T19 (P2, human: ~4h / CC: ~15min)** — spec — Define the site-composition archetype and give `archetype_id` a referent
  - Surfaced by: the audit — `archetype_coefficient` is keyed `(archetype_id, unit_id)` but **no entity anywhere defines what an `archetype_id` is**. Group D4 lists the definitions as missing data; nothing owns the schema
  - Files: spec §3, §9.2
  - Verify: every `archetype_coefficient` row resolves to a defined archetype; the `activity × load shape × schedule × size` dimensions are enumerated
  - **Name it away from the Tier A sense.** The specification already uses "archetype" for the offline dispatch archetype (~200–400 of them, S0). A site-composition archetype is a different object, and reusing the word is the collision this repository has already hit three times

- [x] **T11–T12 (P3)** — docs — Register the documents in `docs/notes/README.md`
  - Files: `docs/notes/README.md`
  - Verify: the index lists the specification, its companions and the archive
  - **Done.** The defects found in the archived documents are recorded in
    [`archive/README.md`](archive/README.md) rather than fixed, since those documents are
    frozen and one of them is the parity baseline
- [ ] **T13 (P1, human: ~1 day / CC: ~30min)** — spec — Write §4's numbered pseudocode for A1–A9
  - Surfaced by: A4 is under-determined once a unit may burn a carrier mix, and A7's relaxation ladder had no rung for C10, C11 or C12
  - Files: spec §4, §8 (`mix_evidence_tier`), §10 (V23)
  - Verify: V1b has a determinate baseline to compare against
  - **Partly done.** §4 now states each algorithm's responsibility, A4's three-tier carrier-mix rule (§4.1) and A7's ladder order (§4.2), and V23 asserts the tiering. What remains is the numbered pseudocode for A1–A9 and the `mix_evidence_tier` field in §8
- [x] **T14 (P1, human: ~1 day / CC: ~30min)** — spec — Write §7 (emissions attribution under carriers)
  - Surfaced by: the sign convention survives a move to carriers but the *attribution* does not, and attribution is the part that matters
  - Files: spec §7, §10 (V22)
  - **Done.** §7 states ten accounting rules (7.1–7.10), the primary-carrier attribution rule that stops double-counting, and why recovered heat is emissions-free. V22's four legs are in §10.3
  - Verify: V22's four legs pass on a `gas → boiler → heat → dryer` chain including a recovered-heat leg
- [ ] **T15 (P2, human: ~2h / CC: ~10min)** — spec — Add the G4 Tier A scale gate and the V20 (e) concavity leg
  - Surfaced by: Review issues 7 and 8 — the archetype build has no cost gate, and the interpolation-safety argument is unchecked
  - Files: spec §9.2, §10 (V20)
  - Verify: G4 has a stated wall-clock budget; V20 (e) runs at load scope
  - **Partly done.** G4 is in §9.2 and V20 (e) is in §10.3. What remains is the wall-clock budget number itself, which needs a measurement
- [x] **T20 (P1, human: ~1 day / CC: ~35min)** — spec — Hold several years of measured history and read one base year (D12)
  - Surfaced by: `premise_energy` was keyed premise × carrier × connection with `data_year` a non-key column, so a second year collided on the key; `premise_throughput` had no year column; `premise_operating_profile` and `premise_weekly_profile` had none either, while §3.12's consistency rule already blamed "a vintage mismatch between the profile year and `data_year`" — a field that did not exist
  - Files: spec §1.4, §1.6 (D12), §3.1, §3.1.1, §3.1.2, §3.11, §3.12, §3.14, §3.17, §4 (A1, A3, A4), §7.6, §10.3 (V24, V25), §10.4, §10.5
  - Verify: `make check`; entity count unchanged at 22
  - **Done.** `data_year` is a key part on `premise_energy` and `premise_throughput`, `profile_year` on both profile entities. The base-year rule is stated once in §3.1.1 and cited from the other four
  - **The substitution ladder is the load-bearing part.** Promoting `data_year` into the key, on its own, reverses that field's original meaning ("set only where a carrier is metered on a different vintage") and silently reclassifies an off-vintage carrier as history, then as not assessed, so A4 back-solves no plant for it and the site's baseline emissions fall. §3.1.1 now substitutes from the nearest year and records `year_evidence_tier`, on the §3.17 pattern
  - Surfaced while building it: **§5.6 does not exist.** It is cited from §3.12, §3.14, §4.2 and C11 and has no heading. C11's peak must select the base year; recorded as an open dependency under §3.14 and owned by T23
- [x] **T21 (P1, human: ~4h / CC: ~20min)** — spec — State a premise's process list as at a year
  - Surfaced by: `premise_process_detail` was keyed premise × process with no validity dates and asserted a *complete* list, so a site that ran one route until 2023 and another since could not be stated, and A4 would back-solve a blend of both
  - Files: spec §1.4, §3.10, §3.15, §4 (A2, A4), §10.3 (V26), §10.4
  - Verify: `make check`; foreign-key count unchanged
  - **Done.** `valid_from_year` joins the key, `valid_to_year` is open-ended, intervals must be disjoint, and completeness is asserted *as at* a year. The pattern is named in the text as valid-time versioning so it is not reinvented
  - **Two paragraphs had to be rewritten, not just added to.** §3.10's "On vintage (D11)" justified moving vintage out because the table "can hold exactly one year", and §3.15's "Why a separate entity" said §3.10 "is keyed premise × process". Both were falsified by the key change. §3.15's reference to §3.10 is now explicitly to a *process identity*, not to a row
- [x] **T22 (P3, human: ~1h / CC: ~10min)** — docs — Register the temporal-coverage work and refresh the stale index facts
  - Surfaced by: `docs/notes/README.md` is the only index and is maintained by hand; T20 and T21 move the design-decision range, the validation-test range and this document's task count
  - Files: `docs/notes/README.md`, this document
  - Verify: every count in the index is produced by a `grep -c`, not carried over
  - **Done.** `docs/superpowers/plans/` had three plan documents and none of them was registered; the index now has a section for them
- [ ] **T23 (P1, human: ~3 days / CC: ~90min)** — spec — Complete §5: write §5.6 and §5.3.1, period-index $Q$, give C4 and C6 their algebra. **§5.3.1 and C4's algebra are written (2026-10-01); §5.6 defines the peak factor λ only**
  - Surfaced by: the 2026-09-07 review of the temporal-coverage plan, in which three independent reviewers converged
  - Files: spec §5.1, §5.3.1, §5.5 (C4, C6), §5.6, §9.1
  - Verify: every §5 citation resolves to a heading that exists; C4 and C6 are stated as mathematics
  - **Four defects, all verified.** (a) §5.6 (C11's peak-rebuild method) and §5.3.1 (D11's vintage fallback ladder) are cited seven times between them and neither exists, while the document's status line says §5 is written. (b) §5.1 defines $Q$ as "duties at this premise" with no period index while C1 is written $\forall q \in Q$, so a duty appearing mid-horizon is never constrained. (c) $z_{u,t}$ carries no duty index, and §3.5 makes service units family-keyed, so one boiler at one premise can sit in two $U_q$ and its single activity variable is credited in full against both duties. (d) C4 and C6 are prose with no algebra, so nothing depending on their behaviour can be tested
  - **Blocks T24.** Also blocks any honest statement of §9.1's problem size
  - **Partly done (2026-10-01).** §5.3.1 (plant vintage and the survival function, D11) is written with its three tiers and the slice's one divergence from it. §5.6 defines the peak factor λ and states that C11's method (base-year selection, diversity step) is open. C4 is stated as four legs, and C4b (leg (b), forced ageing) is defined. Still open: the C11 peak method, the period index on $Q$, C6's algebra, and the ladder's slack algebra
  - **Partly done (2026-09-08), ahead of the rest.** Three defects the MVP plan's review found were closed on their own. (c) is fixed: activity is $z_{u,q,t}$ per (unit, duty), with $z^{\circ}_{u,t}$ for output released to the balance and $h$ for the one-way cascade, so C1, C2, C8 and C10 now carry the algebra. C12 takes a per-unit area coefficient over area-bound units only, so a CHP is no longer roof-limited. And §1.1, §10.2 and §10.3 name the coupled-off R run as V1's comparison point and the lineage table as V1b's mapping, replacing the two-hop chain through a built baseline. Still open here: (a), (b), (d), assigning each unit's import and export to a connection for C11, and the ladder's slack algebra
- [ ] **T24 (P2, human: ~1.5 days / CC: ~50min)** — spec — Accept a declared forward process switch
  - Surfaced by: the third gap in the temporal-coverage work — `process_duty` is keyed by period but nothing upstream varies with period, so A2 expands one process set flat across the horizon. Separately, C7 has no backing entity in §3
  - Files: spec §3.18 (`premise_process_transition`), §3.19 (`premise_committed_unit`), §3.9, §4 (A2, A6), §5.5 (C6, C7), §10.2, §10.3
  - Verify: a declared switch changes $D_{q,t}$ and the premise's electricity import rises, with duty reconstructed per duty family and per grade
  - **Blocked by T23**, and the blocker is structural rather than a matter of sequencing: without a period-indexed $Q$ the new duties are never in C1, so a declared switch sheds the old route's duty and the LP is never required to serve the new one. Cost and emissions both collapse and the switch reads as total decarbonisation
  - The entity design that survived review is preserved in [`../superpowers/plans/2026-09-07-temporal-coverage.md`](../superpowers/plans/2026-09-07-temporal-coverage.md): calendar `transition_year` rather than a period index, an explicit `to_process_set_id`, `share` against the base-year quantity with the sum rule cumulative in $t$, `duty_ratio` per duty family, grade monotonicity, and the C6 exemption defined on the **duty** rather than the unit so it is resolvable before the solve
  - **This is the first task since T19 to add an entity.** §3 leaves 22, the §3 preamble's two counts both move, and every new entity needs an entry in `diagrams.domains` in `spec_docs.config.json` or the partition check fails the build

---

## NOT in scope

| Deferred | Why |
|---|---|
| Any change to `R/` (18,126 lines, 64 files) | The per-site system in this specification is only partly built (the `carb3/` slice). COMIT is run once, coupled off, to produce V1's comparison point, so touching it now buys nothing and risks that run. |
| Full 8760-hour dispatch in the per-premise LP | Attacks §9's tractability argument directly at stock scale. Tier A exists precisely to avoid it. |
| Seasonal (inter-period) storage state | Matters for hydrogen, barely for industrial heat and batteries. Add only if a decision turns on it. |
| RFNBO / LCHS hourly temporal-correlation compliance | Structurally inexpressible in an annual model. Stated as a boundary in spec §2.3; not modelled. |
| Rewriting anything under `docs/specs/archive/` | Frozen by design; see *Do not touch* above. |
| Retiring the COMIT-parity baseline specification | It says what the R run's tables mean, and §10.2's carrier-equivalent configuration is defined against its §5.4. It lives in `docs/specs/archive/` — archived, not retired: still read and still regenerated, just out of the main path. |
| CI wiring beyond a Makefile | No `.github/` exists. A Makefile target is the honest first step; CI is a separate call. |

---

## Verification

```bash
# 1. Tooling baseline — must be green BEFORE any data edit
make data-check          # validator on unmodified docs/notes/data/; today it also runs
                         # check_eligibility.py and build_reference_mvp.py --check
make docs-check          # both generators reproduce the published outputs byte-identically

# 2. After the spec work
python3 docs/notes/examples/build_interface_docs.py --all --check
python3 docs/notes/examples/build_spec_flow_diagram.py --all --check   # --check new in T2

# 3. After the data migration
make data-check          # share sums, band ordering, reference resolution,
                         # option/register key integrity, enum domains
                         # expect: 130 used options resolve, exactly 12 optionless processes

# 4. Manual, and not automatable
#    - 397-row reconciliation: every technology maps to exactly one (unit, carrier binding)
#    - every worked-example number recomputes by hand from the stated inputs
#    - the archived baseline still generates its interface docs unchanged
```

**The order matters.** Step 1 on today's data is what makes any later red attributable to
the migration rather than to a pre-existing condition.
