# CaRB3 Site Energy System — Implementation Specification

**Status:** Draft — §1, §2, §3, §4, §5, §7, §9, §10 and §13 written (§4's pseudocode and §9.1 are still outstanding). §6, §8, §11 and §12 are not yet written; §8 points to `carb3/README.md` for the slice's output tables
**Date:** 2026-12-05
**Scope:** Great Britain (England, Wales, Scotland) · CaRB3 **Factory class** only (55 activities)
**Companion documents:** [overview and decisions](2026-08-28-carb3-site-energy-system-overview.md) ·
[architecture](2026-08-28-carb3-site-energy-system-architecture.md) ·
[data migration](2026-08-28-carb3-site-energy-system-data-migration.md) ·
[delivery](2026-08-28-carb3-site-energy-system-delivery.md)

> **This document is self-contained.** Every entity, decision label and symbol it uses is
> defined here. Nothing in it requires reading another document first.

> **Incomplete by design.** It is being written section by section against the delivery
> plan, which names the owner of each outstanding section. Do not treat a missing section as
> a decision that it is unnecessary.

---

## 1. Scope, inputs, conventions, and how to read this

*Section last updated: 2026-12-05*

### 1.1 What this document is

A build specification: one record per premise in, a least-cost decarbonisation pathway out,
solved independently per premise. It states **what to build**, not how to build it in a
particular language.

**Validation chain.** The model's results are anchored to COMIT, the R optimisation model
that runs today, by one comparison. **V1** asserts that a single run of COMIT with its
coupling constraints switched off exists and is frozen: its tables, and a manifest naming
the workbook hash, the R package commit, the solver version and the switches used. **V1b**
asserts that this model reproduces that run in the *carrier-equivalent configuration*
defined in §10, with COMIT's technology rows related to this model's units through the
data migration's lineage table. The R run is a comparison point, not ground truth. The
[COMIT-parity baseline specification](archive/2026-08-19-carb3-site-decarbonisation-implementation.md)
is not built; it stays as the document that says what the R run's tables mean.

### 1.2 What this architecture must express

Three capabilities are required of the model, and each is impossible under a design that
maps technologies to processes by table and prices every fuel exogenously. They are the
reason for the duty / unit / carrier spine described in §2 and specified in §3 and §5.

| Requirement | Why a table-mapped design cannot express it | How this design expresses it |
|---|---|---|
| **Onsite generation** — PV, CHP, electrolysers, anaerobic digestion | These produce a carrier rather than serving a process demand, so a duty-satisfaction constraint of the form `Σ output = demand` has no place to put them. Pricing onsite electricity at the grid tariff to compensate nullifies PV, whose entire value is that its energy costs LCOE and not the tariff | A generator is an ordinary **unit**. Its output enters the **carrier balance** (C8) alongside imports, and needs no special class |
| **Storage** | A battery or thermal store charges and discharges inside one annual period and nets to a round-trip loss, so a cost-minimising model never builds one | **Hybrid units** at a fixed sizing ratio (PD2), whose value is measured offline by the Tier A archetype layer and enters as the coefficients ψ, β, χ, ε |
| **Heat quality and waste heat** | Temperature lives in the *process code* (`LTH`/`HTH`/`STM`/`DRY`), so what stops a heat pump firing a kiln is a mapping table rather than physics. A kiln's reject heat has nowhere to go, and 28 of the 134 options in `decarbonisation_options_library.csv` are heat recovery | Heat is a **graded carrier** with a one-way cascade (C10). Reject heat is a low-grade supply, which is exactly the source a heat pump needs |

The single structural move behind all three is to **separate the duty from the unit that
meets it, and put a carrier network between them**. Everything else follows.

### 1.3 Language-agnostic conventions

1. **Entities, not tables.** §3 describes entities with fields and keys. A dataframe, a
   database table and a set of typed records are all valid.
2. **Numbered pseudocode** for algorithms, never source in any language.
3. **§5 is authoritative.** Where prose and the mathematics disagree, the mathematics wins.
4. **`R/file.R:line` citations describe the current model**, meaning *"COMIT does X here;
   verify against it"*. They are never an instruction to port that function.
5. **Every `##` section carries a `*Section last updated:*` line.** It is load-bearing for
   the interface-doc generator and must round-trip: edit the section, bump the date,
   regenerate.

### 1.4 Notation

Field tables have six columns: field · type · unit · required · key · validation. A foreign
key is written `→ \`entity\``. Abstract types (`string`, `real`, `integer`, `boolean`,
`enum{...}`) carry no language commitment.

Label families in this document, and where each is defined:

| Family | Meaning | Defined in |
|---|---|---|
| `C1`–`C14` | Constraints | §5.5 |
| `A1`–`A9` | Algorithms | §4 |
| `S0`–`S9` | Pipeline stages | §2.1 |
| `V1`–`V38` | Validation tests | §10 |
| `G1`–`G4` | Scale gates | §9 |
| `D1`–`D16` | Design decisions | §1.6 |
| `PD1`–`PD2` | Programme decisions | the [overview](2026-08-28-carb3-site-energy-system-overview.md) |

The validation-test range has gaps: the numbers 3, 7, 8, 9, 13, 14 and 15 are not used in this
specification (the COMIT-parity baseline specification defines tests under them), so §10.3's
table is the list of what exists.

### 1.5 Glossary

| Term | Meaning |
|---|---|
| **Carrier** | Anything that flows and balances: gas, electricity, hydrogen, biomethane, CO₂, and heat at a grade |
| **Grade** | A temperature band on a heat, a drying or a cooling carrier. Ordered within its family, and the cascade runs one way only: down the heat and drying bands, up the cooling bands (C10, the grade cascade) |
| **Duty** | What a process requires: a quantity of a carrier at a grade. The demand side |
| **Unit** | What converts between carriers. The supply side. Boiler, heat pump, kiln, CHP, PV, battery |
| **Hybrid unit** | A co-located package at a **fixed sizing ratio**, e.g. `pv_battery_2h`. One unit, one capex, one coefficient set (PD2) |
| **Primary carrier** | One that enters the site or is extracted: gas, coal, biomass, grid electricity. Emissions attach here |
| **Intermediate carrier** | One produced and consumed on site: heat, steam, recovered heat. Emissions never attach here |
| **Tier A / Tier B** | The offline archetype dispatch layer, and the per-premise annual investment LP |

**Not a virtual power plant.** A VPP aggregates assets across multiple sites, which is the
inter-premise coupling D2 forbids. "Hybrid unit" means co-located, one premise.

### 1.6 Design decisions

Sixteen decisions fix the shape of the model. Everything in §2–§13 is written inside them,
and each is cited by label wherever it constrains a choice.

| # | Decision | What it buys | What it costs |
|---|---|---|---|
| **D1** | Full CaRB3 **Factory-class** stock — all 55 activities, every premise | Coverage of the whole industrial stock, not just the ~1,026 point sources | Rules out a single coupled optimisation; non-Factory premises (offices, retail, schools, warehouses) are excluded |
| **D2** | Per-site independent solves | Linear scaling; embarrassingly parallel; genuinely per-site answers | Removes national and cluster coupling entirely |
| **D3** | Full CaRB3 unit operations as processes | Process switching becomes a real lever, not just fuel switching | A large data build |
| **D4** | Baseline energy supplied upstream by the stock model | Removes the emissions-proxy problem; real heterogeneity per site | A hard dependency on the stock model's quality |
| **D5** | Hybrid denominators — energy (PJ) by default, mass (Mt) for chemistry | Most coefficients derivable from supplied energy; keeps process emissions physically grounded (kt CO₂ per Mt) | Two denominator conventions to keep straight |
| **D6** | Tiered cost provenance — reuse COMIT, then BREF/BAT, then proxy | Shrinks the data build far below the naive count; weak estimates visible, not hidden | A mixed-confidence dataset needs careful reporting |
| **D7** | Infrastructure exogenous — H₂, CO₂ and biomethane availability as scenario input | Simple and explicable; the assumption is owned and stated | **No infrastructure co-optimisation** |
| **D8** | Great Britain scope | Keeps Grangemouth and Peterhead; matches expected stock coverage | Excludes Northern Ireland — 56 sites and the Londonderry cluster |
| **D9** | One direction for site heterogeneity — this specification, not a parallel roadmap | No conflicting roadmaps | — |
| **D10** | Tiered site intelligence — known site detail replaces activity defaults outright | Real sites modelled as themselves wherever evidence exists; the model improves as intelligence accumulates, without redesign | Mixed-evidence results; every output row must carry its evidence tier or the quality is invisible |
| **D11** | Existing plant has an age — it retires when its life ends, and early replacement pays the residual value | Replacement timing becomes an economic result instead of an artefact; near-new plant stops being scrapped for free | A vintage assumption for every premise with no age data, and one more parameter (ξ, §5.3) to defend |
| **D12** | Measured inputs are a time series; exactly one year is the **base year**, and only that year is read | History becomes available for reconciliation, trend evidence and audit without touching the annual LP or A4's back-solve | A base year must be named per premise, a substitution ladder is needed for carriers metered off it, and every history row is data nobody reads today |
| **D13** | **One primary carrier per unit.** A unit's fuel is part of its identity: `boiler_lt_gas` and `boiler_lt_hydrogen` are two units, not one unit with two bindings | Capex, lifetime, efficiency, availability year and minimum scale become per-fuel attributes, which they physically are; `unit_eligibility` can cap one fuel without capping another; §10.2's carrier-equivalent configuration stops being a special setup and becomes how the library always works | The library roughly doubles, from ~40 units to ~98 before hybrids. The collapse across *sectors* — one boiler for a dairy and a paper mill — is untouched, and it is the larger saving |
| **D15** | **Every emission is a carrier.** Combustion CO₂ joins process CO₂ on the balance, so emissions are produced by units, consumed by capture, and vented through disposal | Capture needs no special case — a train simply consumes a carrier; the carbon price attaches to what is actually vented; biomass zero-rating and net-negative capture fall out of the carrier set instead of an accounting rule; §7 becomes a readout of the balance rather than a parallel calculation | Three more balance nodes per period, and fuel CO₂ coefficients must be **derived** at build time from the scenario's factors rather than declared, because a factor may vary by period |
| **D16** | **An internal product is a carrier, not a duty, and the site boundary is a property of the carrier.** `carrier` gains required `may_import` and `may_export` flags (§3.4); a `product` a site makes and consumes itself carries both false, presents no `process_duty` row (§3.9), and reaches its consumer through C8 by way of $z^{\circ}$ | The double-count between C1 (duty satisfaction) and C8 (carrier balance) on a product a downstream unit draws disappears — the two constraints stop competing for the same tonne. The boundary becomes data rather than convention, so a site's Sankey is derivable from §8's solved rows: imports on the left, carrier nodes in the middle, and on the right the four ways a stream ends — a duty delivered, an export, a disposal $d_{c,t}$, or a loss inside a unit | Two more required fields on every `carrier` row, and a process may now exist with units, vintage and a `premise_process_detail` row but no duty, so anything that counted duties as a proxy for processes has to stop |
| **D14** | **Emissions attach once, at the fuel. Any per-carrier figure is a reporting allocation that sums back to it** | A CHP's electricity can carry a defensible intensity without the same molecules being charged twice; the grid factor applies to imports only, so self-generation stops being counted as if it came off the grid | An allocation convention must be chosen and defended (§7.7), and two numbers now exist for one emission — accounted and allocated — which must never be added together |

Five have the widest reach in this document:

- **D2 — per-site independent solves.** No constraint may couple two premises. Anything
  needing cross-site information becomes a scenario input or a post-hoc comparison. This is
  structural; nothing in this document can undo it.
- **D5 — hybrid denominators.** Energy (PJ) by default, mass (Mt) for chemistry. This is
  also the line the unit spine splits on (§3.2).
- **D10 — tiered site intelligence.** Known site detail replaces activity defaults outright,
  and every output row carries its evidence tier.
- **D11 — plant has an age.** Ageing, early retirement and the stranding charge attach
  to units (C4).
- **D13 — one primary carrier per unit.** A unit's fuel is unambiguous by construction, and
  §3.5, §3.6, §4.1 and §10.2 all rest on it.

---

## 2. System overview

*Section last updated: 2026-09-01*

### 2.1 Components

| # | Component | Responsibility |
|---|---|---|
| S0 | **Archetype dispatch (Tier A)** | Offline, hourly, once per archetype per hybrid sizing ratio. Emits ψ, β, χ, ε |
| S1 | Ingestion and validation | Accept premise records, validate, reject with reasons |
| S2 | Process and unit expansion | Premise → its duties, and the candidate unit set via `unit_eligibility` |
| S3 | Carrier allocation | Split metered energy onto carriers |
| S4 | Baseline capacity, mix and vintage | Back-solve implied unit capacity, the carrier mix (A4), and plant age |
| S5 | Scenario application | Attach prices, carbon price, infrastructure availability, archetype coefficients |
| S6 | Problem builder | Construct the per-premise optimisation (§5) |
| S7 | Solver driver | Solve, extract, handle infeasibility |
| S8 | Output assembly | Produce the per-premise pathway tables |
| S9 | Aggregation and comparison | Roll up to GB; compare against ECUK/GHGI |

**S0 runs once for the whole stock**, not per premise. S1–S8 run per premise and are
independent across premises. S9 runs once over all results.

### 2.2 Data flow

```
  S0  ARCHETYPE DISPATCH (offline, hourly, once per archetype × sizing ratio)
      process_load_shape + premise_operating_profile + premise_weekly_profile
                        │
                        └──►  archetype_coefficient  (ψ, β, χ, ε)
                                        │
  ────────────────────────────────────  │  ──────────────────────────────────
                                        │
  premise_record ──S1──► validated      │
   + premise_energy                     │
   + premise_throughput                 │
   + premise_connection                 │
          │                             │
          ├─S2─► duties (carrier@grade) + candidate units   [unit_eligibility]
          ├─S3─► energy onto carriers
          ├─S4─► implied capacity + carrier mix + vintage
          └─S5─► prices, availability, coefficients ◄───────┘
                        │
                        ▼
                  S6 build ──► S7 solve ──► S8 site_pathway ──► S9 GB aggregate
```

### 2.3 Boundaries

**In scope:** a validated premise record to a per-premise pathway, plus GB aggregation, plus
the offline archetype layer that makes storage representable.

**Out of scope:** deriving the premise's baseline energy (upstream, D4); deciding
infrastructure build-out (exogenous, D7); enforcing a national emissions budget (reported
only); Northern Ireland (D8); and **any temporal-correlation compliance claim** — RFNBO and
LCHS rules require hourly matching, which an annual model structurally cannot express. State
it, do not model it.

---

## 3. Data model

*Section last updated: 2026-12-05*

**Twenty-six entities.** Every one of them is defined here in full: fields, types, units,
keys and validation rules. Four are supplied by the CaRB3 stock model, nine by the
modelling team, three by scenario definition, one is derived at run time, seven are optional
per-premise intelligence, and two carry defaults and the offline archetype layer.

| | Supplied by | Entities |
|---|---|---|
| §3.1–§3.1.3 | the CaRB3 stock model | `premise_record`, `premise_energy`, `premise_throughput`, `premise_connection` |
| §3.2–§3.6 | the modelling team | `activity_process_register`, `activity_process_duty_profile`, `activity_process_energy_share`, `carrier`, `unit`, `unit_eligibility`, `unit_bill_of_materials`, `unit_abatement_host`, `unit_input_output` |
| §3.7–§3.8.1 | scenario definition | `infrastructure_scenario`, `scenario_parameters`, `duty_scale_index` |
| §3.9 | derived at run time (A2) | `process_duty` |
| §3.10–§3.15 | optional per-premise intelligence (D10) | `premise_process_detail`, `premise_process_energy`, `premise_process_unit`, `premise_measured_emissions`, `premise_operating_profile`, `process_load_shape`, `premise_weekly_profile` |
| §3.16–§3.17 | defaults and the offline layer | `activity_default_unit`, `archetype_coefficient` |

**What the slice reads.** The `carb3` slice (`carb3/src/carb3/load.py`) reads `premise_record`,
`premise_throughput`, `premise_connection`, `premise_process_detail`, `premise_process_unit`,
`activity_process_register`, `activity_process_duty_profile`, `carrier`, `unit`,
`unit_eligibility`, `unit_abatement_host`, `unit_input_output`, `infrastructure_scenario`,
`scenario_parameters`, `duty_scale_index` and `process_load_shape`. It does not read
`premise_energy` (a `premise_energy.csv` exists under `carb3/data/premises/` and is unread),
`activity_process_energy_share`, `unit_bill_of_materials` or `activity_default_unit`, and
`premise_process_energy`, `premise_measured_emissions`, `premise_operating_profile`,
`premise_weekly_profile` and `archetype_coefficient` have neither a loader nor a data file;
`process_duty` is derived, as above. **The published CSVs also carry columns no field table
below defines**, and the loader requires them on the tables it reads: `comit_commodity` and `provenance` on `carrier`;
`provenance_ref` on `unit`; `provenance`, `confidence` and `provenance_ref` on
`unit_input_output`; `notes` and `provenance_ref` on `unit_eligibility`; `provenance` and
`provenance_ref` on `unit_bill_of_materials`; `confidence` on `unit_abatement_host`; `unit`,
`provenance` and `confidence` on `scenario_parameters`; `equipment_examples` on
`activity_process_register`; and `provenance` on `infrastructure_scenario`.

### 3.1 `premise_record` — the premise itself

The interface between the CaRB3 stock model and this model is three **required**
entities — this one, plus `premise_energy` (§3.1.1) and `premise_throughput` (§3.1.2) —
and one optional fourth, `premise_connection` (§3.1.3) — C11 bounds import against it, and
C12 bounds onsite generation against its `available_area`.
That is the same set §3's preamble calls the first four. One row per premise
here; the other two are long tables keyed on `premise_id`. Stated in requirement terms,
with rationale, in **§1.6**; these tables are normative for validation.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK | Unique, stable across runs |
| `carb3_activity` | string | — | yes | → `activity_process_register` | Must match one of the **55 CaRB3 Factory-class activities** (D1). Any other class is rejected with reason `out_of_scope_activity`; an unrecognised string with `unknown_activity` (A1) |
| `latitude` | real | degrees | yes | — | Within GB bounding box |
| `longitude` | real | degrees | yes | — | Within GB bounding box |
| `nation` | enum{England, Wales, Scotland} | — | yes | — | NI rejected with reason `out_of_scope_nation` |
| `cluster_id` | string | — | no | → §3.7 `cluster_id` | One of the 9 clusters of `infrastructure_scenario` (§3.7), or `none`. The cluster A1 (premise ingest) assigns the premise to; C9 (infrastructure availability) reads it. **Blank or `none` ⇒ outside every cluster**, so hydrogen and CO₂ transport are unavailable (§3.7's beyond-the-radius case). A value that is neither blank, `none` nor a cluster of §3.7 is rejected at load |
| `floorspace` | real | m² | no | — | > 0 if present |
| `process_set_id` | string | — | no | → `activity_process_register` | Selects a named non-default process set (§3.2). Absent ⇒ the activity's default set |
| `construction_year` | integer | year | no | — | **D11.** ≤ `data_year` if present. When the premise was built. Bounds plant age from above (§3.10.2, §5.3.1) |
| `construction_year_band` | string | — | no | — | **D11.** Where only a band is held, e.g. `1945-1964`. Used only if `construction_year` is absent, and read as its **earliest** year |
| `last_refurbishment_year` | integer | year | no | — | **Future use.** ≥ `construction_year`, ≤ `data_year` if present. Collected, not read |
| `data_year` | integer | year | yes | — | **The base year.** The one year the model reads, on §3.1.1's base-year rule. Where it differs from the scenario's start year the offset is recorded and reported, never silently absorbed |
| `source` | string | — | yes | — | Provenance |

**On the age band (D11).** CaRB3-style stock data usually holds building age as a band
rather than a year, so both forms are accepted and the year wins where both are present.
A band is read as its **earliest** year, which is the conservative reading: it admits the
widest range of plant ages and therefore stays closest to the default tier. Reading it as
the midpoint or the latest year would make plant look younger than the evidence supports,
and erring in that direction is the more dangerous mistake.

Energy and throughput are **not** columns here. Both are one-to-many — a premise consumes
several carriers and may make several products — so both are long tables keyed on
`premise_id`, matching the shape already used by `premise_measured_emissions` (§3.11) and
`premise_weekly_profile` (§3.14).

#### 3.1.1 `premise_energy` — consumption by carrier

One row per premise per carrier **per year**. Replaces the fixed `energy_electricity` …
`energy_other` columns: a new carrier is a new row, not a schema change, and the
`energy_other` / `energy_other_carrier` pair disappears because every carrier now names
itself. Only the base year is read (D12); the rest is history.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `carrier_id` | string | — | yes | PK part | → `carrier`. The carrier as metered |
| `connection_id` | string | — | no | PK part → `premise_connection` | **Optional.** The metered connection this quantity came through (§3.1.3). Absent ⇒ the premise's default connection |
| `quantity` | real | PJ/yr | yes | — | ≥ 0 |
| `data_status` | enum{measured, estimated, modelled, not_consumed} | — | yes | — | See the absence rule below |
| `data_year` | integer | year | yes | PK part | The year this quantity was measured. One row per carrier per connection **per year**. See the base-year rule below |
| `source` | string | — | yes | — | Provenance for this carrier specifically |

**Rule (at least one positive).** A premise must have at least one row with
`quantity > 0`, or it is rejected with reason `no_energy`.

**Rule (absence is not zero — the one trap in this format).** A wide table with required
columns forces every carrier to be stated, so a zero is unambiguous. A long table loses
that: a missing row could mean *"this site burns no oil"* or *"nobody checked whether it
burns oil"*, and those two lead to very different conclusions about a site's
decarbonisation options. So:

- A carrier **known not to be consumed** is stated explicitly: `quantity = 0` with
  `data_status = not_consumed`.
- A carrier that was **not assessed** is simply absent, and any result for that premise
  is reported as having incomplete carrier coverage (§8).

A row's vector is its carrier's `vector` (§3.4), looked up rather than restated, so a row
cannot disagree with its carrier. The stock model should aim to state all five main vectors
for every premise, whether by a positive quantity or an explicit zero. Absence is a last
resort, not the default.

**Rule (one row per carrier per connection per year).** `(premise_id, carrier_id,
connection_id, data_year)` is unique. Two meters on the *same* connection are one row —
meter-level detail below the connection belongs upstream. Two meters on *different*
connections are two rows, because the connection is a modelled object (§3.1.3) and the
difference is load-bearing.

Sites with a single connection may omit `connection_id` entirely and are unaffected.

**Rule (the base year, and history) — D12.** `premise_record.data_year` is the premise's
**base year**. Exactly one row per key carries it, and that row is the only one any
algorithm reads. Rows at other years are **history**: held for reconciliation, trend
evidence and reporting, and never consumed by the model (V25).

The rule binds differently on required and optional entities, because zero rows is the
normal case on the optional ones:

| Entity | Behaviour where no row carries the base year |
|---|---|
| `premise_energy` (this entity) | Substitute from the nearest year, see below |
| `premise_throughput` (§3.1.2) | Substitute from the nearest year, see below |
| `premise_measured_emissions` (§3.11) | §7.6's reconciliation is **skipped and reported** as `emissions_year_unmatched`. Never a rejection: the entity is optional intelligence, and rejecting the premise would discard the evidence |
| `premise_operating_profile` (§3.12), `premise_weekly_profile` (§3.14) | No profile is read, and the premise is **reported** as `profile_base_year_missing`. Never a rejection |

A duplicate `(key, year)` is rejected with reason `duplicate_year_row` on every entity above.

**Rule (a carrier metered off the base year substitutes; it does not vanish).** Where a
carrier has no row at the base year but has rows at other years, the **nearest** year is
used, ties resolving to the later one, and the substitution is recorded as
`year_evidence_tier = substituted` on the premise's output rows. Only a carrier with no row
at any year is "not assessed", and only then is the premise reported as having incomplete
carrier coverage (§8).

This is the §3.17 pattern applied to a new kind of evidence: `base_year` where the row sits
at `data_year`, `substituted` where it came from another year, `absent` where there is none.
A premise running on a substituted vintage must never be mistaken on paper for one running
on a base-year reading. Without this ladder the key change above would silently delete a
carrier that *was* assessed, merely on a different vintage, and A4 would back-solve no plant
for it.

**Rule (the base year is per premise; periods are not).** Stock data is mixed vintage, so
two premises may hold different `data_year` values while the model's periods are global. A
premise's base-year quantities are read as representing the scenario's start period, and the
offset in years is recorded on its output rows. Stating the offset is what stops a carbon
price at one period being applied to two different calendar years without trace.

#### 3.1.2 `premise_throughput` — physical output by carrier

One row per premise per product **per year**. Long for the same reason, and it lifts a real
limitation: the previous single `throughput_quantity` column could not represent a site
making more than one product, which paper, chemicals and food sites routinely do. Only the
base year is read (D12); the rest is history.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `carrier_id` | string | — | yes | PK part | → `carrier`. Must have `denominator_kind = mass` (D5) |
| `quantity` | real | Mt/yr | yes | — | > 0 |
| `data_year` | integer | year | yes | PK part | The year this throughput was measured. The base-year row, or its substitute, is what D5's mass denominators are computed from. See §3.1.1's base-year rule |
| `data_status` | enum{measured, estimated, modelled} | — | yes | — | — |
| `source` | string | — | yes | — | Provenance |

**On throughput (agreed 2026-08-21).** Physical throughput is **not** a best-effort
optional input: without it, the mass denominators that D5 requires cannot be populated,
and process emissions — calcination CO₂ and equivalents — lose their physical basis for
precisely the activities where they dominate. The upstream stock model will be extended
to supply it. A premise whose activity carries a mass-denominated process must therefore
have at least one `premise_throughput` row, and A1 rejects it otherwise
(`missing_throughput`). Activities with no mass-denominated process need no rows at all.

**A row is a duty or it is evidence, and `may_export` decides which (D16).** Where the
`carrier_id` is a `product` with `may_export` true, the row is the premise's **duty** on that
product under D5 — a cement works' 1.13 Mt/yr of cement is what C1 makes it produce. Where the
carrier is an **internal** product (`may_export` false), there is no duty to state (§3.9) and
the row is **evidence** instead: A4 cross-checks its back-solved capacity and implied output
against it (§5.1), and §7.6-style reconciliation reports it, but nothing in the LP is pinned by
it. The row is still worth carrying, and a premise should still state it.

**`missing_throughput` therefore applies to exported products only.** A premise whose only
mass-denominated process makes an internal product has its activity fixed by C8 through
$z^{\circ}$, not by a duty, so a missing row costs a cross-check rather than the problem. A1
reports it, and does not reject.

#### 3.1.3 `premise_connection`

One row per MPAN or MPRN.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part → `premise_record` | — |
| `connection_id` | string | — | yes | PK part | — |
| `carrier_id` | string | — | yes | → `carrier` | Which network this connects to |
| `import_capacity` | real | MW | no | — | ≥ 0 |
| `export_capacity` | real | MW | no | — | ≥ 0 |
| `connection_voltage` | real | kV | no | — | > 0 |
| `available_area` | real | m² | no | — | ≥ 0. Roof plus land available for onsite generation |

**Capacities are never summed across connections.** A site with two supplies has two limits,
and adding them grants headroom the load cannot physically reach. C11 (connection capacity) is
written per connection for exactly this reason.

**A delivered fuel has no connection row, and needs none.** This entity covers *networked*
carriers — electricity, natural gas, hydrogen, CO₂ transport — where a physical connection
bounds the flow. Coal, waste-derived fuel, fuel oil and biomass arrive by road or rail, so they
carry no row here and are imported at **site level**, $m_{c,t}$ (§5.2), outside C11 altogether.
`carrier.may_import` (§3.4) is what says the premise may buy them at all; the absence of a
connection row says only that no capacity limit applies.

**`available_area` is the single biggest missing input.** Without it C12 is unbounded and
the LP builds infinite PV. Where the stock model cannot supply it, a per-activity usable-area
fraction applied to the GIS footprint is the fallback, and it carries its evidence tier.

### 3.2 `activity_process_register` — activity → processes

Which processes run at a premise of a given activity. Populated by
[`../notes/data/activity_process_register.csv`](../notes/data/activity_process_register.csv) —
375 rows covering all 55 activities, with provenance per row. That table supersedes
[`carb3_factory_processes.json`](../notes/data/carb3_factory_processes.json), which
remains as the narrower source it was expanded from.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | yes | PK part | — |
| `process_set_id` | string | — | yes | PK part | Names the variant. Every activity has exactly one set with `is_default = true` |
| `set_name` | string | — | yes | — | Human-readable, e.g. `kraft_pulping`, `recycled_fibre` |
| `is_default` | boolean | — | yes | — | Exactly one true per `carb3_activity` |
| `process_id` | string | — | yes | PK part | → `activity_process_register` |
| `process_name` | string | — | yes | — | Human-readable |
| `is_optional` | boolean | — | yes | — | If true, may be absent at a given premise |
| `provenance` | string | — | yes | — | For non-default sets: what intelligence justifies it |

**On process sets.** An activity rarely has one universal process route. Two paper mills
in the same CaRB3 activity may run kraft pulping and recycled-fibre lines that share
almost no unit operations, and where that is known for a specific site it should be used
rather than averaged away. Each activity therefore carries **one default set plus any
number of named alternatives**, and a premise selects one via
`premise_record.process_set_id` (§3.1). Absent that, the default applies. Finer-grained
still, a premise may declare its processes explicitly in `premise_process_detail`
(§3.10), which overrides both.

**Rule.** Every `(carb3_activity, process_set_id, process_id)` triple must resolve to
rows in `activity_process_duty_profile`, directly or by inheritance (§3.3), or the set
cannot be modelled.

**Rule.** `process_set_id` must be valid *for the premise's activity*. A set belonging to
a different activity is rejected on ingest with reason `invalid_process_set`.

**What a process is.** A process is **one unit of demand**: equipment whose duties rise and
fall together because the same thing drives them. It is not a room, not a cost centre and not
a fuel. A paper machine's dryer section is one process because its steam and its drive power
both follow tonnes of paper; a site-overheads bundle is not, because its space heating follows
the weather and its small power does not.

**Drawing more than one vector is a flag, not a verdict.** §3.3.1 keys energy share on
`(process, vector)`, so a process taking both gas and electricity is visible in the data. That
alone says nothing about whether it is one process. Each such process resolves to exactly one
of three cases:

| Case | What is true | What the register does | Where the vector split is expressed |
|---|---|---|---|
| **Coupled** | Two duties, one driver. Steam and drive power on a paper machine; evaporator steam and vacuum pumps on a salt works | **One process.** One §3.3 row per duty | §3.3 `duty_share`, from a **sourced technical ratio** |
| **Uncoupled** | Two duties, different drivers. Space heating against small power; cleanroom reheat against fan power | **Split into separate processes**, one per driver | Not expressed anywhere — each part has one duty at 1.00 |
| **Alternative technologies** | **One** duty, served two ways. Oxy-fuel and plasma both cutting steel | **One process, one §3.3 row at 1.00** | §3.16 `activity_default_unit.default_share`, across the eligible units |

**The test is the driver, and §3.13 already names the drivers.** Two candidate duties are
coupled when they would carry the same `shape_class` and the same `seasonality`. Different
classes mean different drivers, so the duties cannot share a single annual share and the
process must be split — a `seasonal` reheat duty and a `standing` fan duty in one process
force one §3.13 row to describe both, and it can only be wrong about one of them.

**Splitting must fall on the coupling boundary, or it moves the invention rather than removing
it.** Splitting a site-overheads bundle into a heating process and an electrical process needs
no new evidence, because §3.3.1's existing vector shares already size both halves. Splitting
the electrical half further into lighting, small power and compressed air does need evidence,
because nothing in the input data distinguishes them. Split to the point where each part has
one driver and stop.

**Rule (a split process needs a crosswalk target).** Splitting changes `process_id`, which is
the key of §3.3, §3.3.1, §3.9, §3.10, §3.13, §3.16, `unit_eligibility` and the COMIT
crosswalk. The last is the binding one: V1b compares against COMIT's process commodities, and
several sectors have no node for a separated duty — `IFD`, `INF` and `IIS` carry no space-heat
commodity at all. A split whose parts cannot both be crosswalked must either map both parts to
the original node or be recorded as a known V1b divergence.

**The vector count is a flag, and it is blind in one direction.** It finds a process whose
duties sit on *different* fuels. It cannot find a process whose second duty sits on **the same
fuel** — one gas supply feeding both an 85 °C steriliser and a 45 °C washdown, or both a
pasteuriser at band 2 and a UHT plant at band 3. Nothing in the input data distinguishes those,
so no mechanical test will ever raise them; only someone reading the process description will.
**Five such processes are known and listed** in
[notes/20](../notes/20_reference_data_open_questions.md) item 1b. A process whose §3.3 rows
carry a single duty family at 1.00 is therefore *unexamined*, not *confirmed simple*.

> **Nothing validates this classification today.** There is no `coupling` field on the
> register and no check that a multi-vector process has been examined. Adding one is the
> obvious enforcement point and is open — see
> [notes/20](../notes/20_reference_data_open_questions.md). Until then the classification
> lives in each row's `provenance`, and a process that was never examined looks exactly like
> one that was.

### 3.3 `activity_process_duty_profile`

**The default duty of each process, per activity.** The activity-level default that A2
expands into a premise's `process_duty` (§3.9) wherever no site intelligence overrides it.
This is the demand side of the carrier model. Populated by
[`../notes/data/activity_process_duty_profile.csv`](../notes/data/activity_process_duty_profile.csv) –
538 rows covering all 375 of the register's keys, with provenance per row. Readiness is tracked in
[notes/16](../notes/16_input_data_readiness.md).

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | yes | PK part | → `activity_process_register` |
| `process_set_id` | string | — | yes | PK part | → `activity_process_register`. `default` unless a named route |
| `process_id` | string | — | yes | PK part | → `activity_process_register` |
| `duty_family` | enum{DRY, HRS, HTH, LTH, MOT, NEUOTH, OTH, PHEAT, REF, SPC, STM} | — | yes | PK part | The 11 duty families. Each resolves to a service carrier by §3.4's table; `NEUOTH` and `HRS` take none |
| `carrier_id` | string | — | yes | → `carrier` | What the duty is *for*. A service carrier (§3.4) or a `product` with `may_export` true (§3.9); never a `primary` or `emission` carrier |
| `grade_rank` | integer | — | no | PK part → `carrier` | **Required where `carrier.is_gradeable`.** Non-nullable for heat and for cooling |
| `duty_share` | real | fraction | yes | — | ∈ [0, 1]. Share of this process's **useful energy** that is this duty: the service delivered, never the fuel or electricity used to deliver it |
| `share_low` | real | fraction | no | — | ≤ `duty_share` if present |
| `share_high` | real | fraction | no | — | ≥ `duty_share` if present |
| `evidence_tier` | enum{measured, engineering, published_sec, fallback} | — | yes | — | The D10 ladder |
| `provenance` | string | — | yes | — | Citation |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried to output |

**Rule (shares sum to one).** For each `(carb3_activity, process_set_id, process_id)`,
`duty_share` must sum to 1.00 ± 0.015. The tolerance is the one
[`../notes/data/activity_process_energy_share.csv`](../notes/data/activity_process_energy_share.csv)
is already validated against, so a single check covers both tables.

**Rule (a share is of useful energy).** `duty_share` divides the process's useful energy, the
service delivered at the duty's carrier and grade. It never divides the fuel or electricity
used to deliver it. The dairy boiler house of the
[food and drink worked example](2026-08-28-carb3-site-energy-system-worked-example-food-drink.md)
(§3.2) delivers 0.075587 PJ/yr of hot water and 0.055992 PJ/yr of steam, so it carries 0.57446
and 0.42554, whatever plant makes them. A share of
fuel would describe the plant and not the need: the same site burns 0.46180 of its
boiler-house gas for hot water only because most of its steam comes from a CHP, and that
figure changes the day a heat pump takes the hot water while the need does not. A2 (expand
premise to duties and candidate units) therefore multiplies the share by the process's size
in its output unit, `known_activity` (§3.10), with no conversion. Where a process's size is
known only as metered energy (§3.3.1, §3.10.1), the useful energy is that energy divided by the
sum over the process's duties of share × the incumbent's input per unit of output. Which stage
supplies the incumbent for that conversion, and the rule for a process that draws more than
one vector, are open; the reference rows that state a share of delivered energy are named with
them ([notes/20](../notes/20_reference_data_open_questions.md) item 78). A process whose duty
is a mass of product has one row at 1.00, and the rule asks nothing of it. No such row exists
in the reference data today: all 538 rows of `activity_process_duty_profile.csv` sit on
`intermediate` carriers, and the slice takes every product duty from the premise's §3.1.2
throughput row instead (`carb3/src/carb3/sets.py`).

**Rule (a heat or cooling duty must have a grade).** Where the carrier is gradeable,
`grade_rank` is non-nullable, and it equals the carrier's own `grade_rank`. A heat duty with
no grade is invisible to C10's cascade (the grade cascade): it can be served by any grade at
all, including one far below what the process needs, and the LP will take the cheapest. A
cooling duty with no band fails the same way in the other direction — a cooling tower's
ambient-temperature water would meet a freezer store. This is the failure the data-migration
plan flags as mode #6, and it fails silently. V34 (duties are services at a grade) asserts it
at load.

**Rule (inheritance).** A non-default process set need not restate every row; where a
`(process_id, duty_family, grade_rank)` is absent it inherits the default set's value.

**Rule (a multi-duty share is a technical ratio, never the process's fuel mix).** §3.2 admits
more than one duty on a process only where the duties are *coupled* — one driver, two
services. Their `duty_share` is then a technical coefficient of that operation, and it must
come from a source that measures the operation: steam and drive power per tonne of paper, say.
It must **not** be back-derived by renormalising the process's own vector shares from §3.3.1.
That restates the energy split as though it were a duty fact, makes the duty structure follow
the activity-average fuel mix at every premise, and can never be tiered above `fallback`. It
is also the failure this table is most exposed to, because the arithmetic is available and
looks plausible: **twenty-two rows of the current reference build do exactly this** — see
[notes/20](../notes/20_reference_data_open_questions.md).

**Where two technologies serve one duty, they do not become two duties.** Oxy-fuel and plasma
both cut steel; the choice between them is a unit choice, and its share belongs in §3.16. The
failure mode is filing the electric variant under `MOT` because its vector is electricity,
which leaves the thermal duty correctly *typed* but **undersized**, and the motive duty
overstated by the same amount. It is quieter than a missing duty — C10's cascade still sees a
duty at the right grade, so nothing fails — and the error surfaces only as a site that
electrifies too little heat. A process of this shape is where the temptation to key §3.3 on
`vector` does the most damage: it would make the misfiling systematic rather than accidental.

**A duty is not a fuel choice, and the two must not both be supplied.** This entity states
which *duty* a process presents — a carrier at a grade. Which *unit*, on which fuel, serves
that duty in a given period is decided by the carrier balance, so supplying a forward fuel
split as well would over-determine the problem.

**But how much energy each process takes is a different question, and it is an input.**
§3.3.1 holds it. The distinction is between a marginal and a conditional, and conflating them
is what left A2 with no way to size a premise's duties:

| | Claim | Status |
|---|---|---|
| **Marginal** — §3.3.1 | Of this premise's gas, what share goes to the dryer | A demand-side fact about the site's layout. **An input** |
| **Conditional over time** | In 2040, is that duty served by gas, hydrogen or a heat pump | What C8 decides. **V1b's parity target**, never an input |

Reading the marginal over-determines nothing: at the base year each carrier's site total is
pinned by `premise_energy` on both sides of the comparison anyway, because C8 forces import to
equal consumption. What it fixes is the duty structure, which is what drives every later
period.

### 3.3.1 `activity_process_energy_share` — how much energy each process takes

**The activity-level default share of a premise's metered energy, per process per vector.**
Populated by
[`../notes/data/activity_process_energy_share.csv`](../notes/data/activity_process_energy_share.csv) —
489 rows covering 358 of the register's 375 processes, with provenance per row.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | yes | PK part | → `activity_process_register` |
| `process_set_id` | string | — | yes | PK part | → `activity_process_register` |
| `process_id` | string | — | yes | PK part | → `activity_process_register` |
| `vector` | enum{electricity, gas, oil, coal, biomass, other} | — | yes | PK part | The grouping `carrier` (§3.4) carries on every `primary` carrier |
| `energy_share` | real | fraction | yes | — | ∈ [0, 1]. Share of the premise's quantity **of this vector** taken by this process |
| `share_low` | real | fraction | no | — | ≤ `energy_share` if present |
| `share_high` | real | fraction | no | — | ≥ `energy_share` if present |
| `evidence_tier` | enum{measured, engineering, published_sec, fallback} | — | yes | — | The D10 ladder |
| `provenance` | string | — | yes | — | Citation |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried to output |

**Rule (shares sum down the process column, per vector).** For each
`(carb3_activity, process_set_id, vector)`, `energy_share` must sum to 1.00 ± 0.015. This is
the opposite axis from §3.3's rule, which sums *across duties within* a process, and the two
are independent checks.

**Rule (keyed on vector, not carrier).** Which share of a site's gas the dryer takes does not
depend on whether that gas is natural gas or biomethane. Keying on `vector` also keeps the
table at hundreds of rows rather than thousands, and it is the same grouping §3.4 gives every
`primary` carrier, so each `premise_energy` row has one through its `carrier_id`.

**Rule (a process consuming several sources gets several rows).** One row per
`(process, vector)`. A cement kiln takes all of the coal, gas, biomass and waste fuel, a fifth
of the oil and a fifth of the electricity — six rows. **104 of the 358 covered processes carry
more than one vector**, so multi-source processes are the ordinary case and not an exception.

**Rule (absence is zero, and that is safe here — unlike §3.1.1).** Because the shares close to
1.00 per vector, a process with no row for a vector unambiguously takes none of it. There is
no "not assessed" reading to confuse it with. **The corollary is that a coverage gap is
silent**: seventeen register processes carry no row at all, and the model gives them zero
energy. At `Cement Works` those are `clinker_cooling` and `site_services`, so a clinker cooler
is assigned no electricity while §3.13 classes it `flat` with `duty_factor` 1.00. Closing the
seventeen is reference-data work, and until it is done the `MOT` duties are understated and
the covered processes correspondingly overstated.

**Rule (renormalisation for absent processes).** Where a premise does not run one of the
activity's processes — because `premise_process_detail` (§3.10) omits it, or
`activity_process_register.is_optional` marks it absent — that process's share is removed and
the remaining shares for that vector are renormalised to 1.00. A vector whose every consumer
is absent renormalises to nothing and its quantity must be zero, or the premise is reported
`energy_share_unallocated`.

**This entity is also §4.1 tier 3's source.** The `activity_default` carrier mix that A4 falls
back to when neither site knowledge nor division determines it is read here, and until now
§4.1 named no table at all.

### 3.4 `carrier`

Anything that flows and balances: a fuel, electricity, hydrogen, CO₂, or heat at a grade.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carrier_id` | string | — | yes | PK | — |
| `carrier_name` | string | — | yes | — | — |
| `carrier_kind` | enum{primary, intermediate, product, emission} | — | yes | — | Decides emissions attribution (§7) |
| `is_gradeable` | boolean | — | yes | — | True only for heat, drying and cooling |
| `grade_family` | enum{heat, drying, cooling} | — | no | — | Required if `is_gradeable`, absent otherwise. Decides which way the family's cascade runs (C10) |
| `grade_rank` | integer | — | no | — | Required if `is_gradeable`. Ordered by temperature within `grade_family`, rank 1 coldest, unique within the family. Heat: higher serves lower. Cooling: lower serves higher |
| `grade_label` | string | °C | no | — | Required if `is_gradeable`, e.g. `150-400C`, `0-15C` |
| `is_indirect` | boolean | — | yes | — | Emissions counted as indirect. **Config, not a hardcoded list** |
| `biogenic_fraction` | real | fraction | no | — | ∈ [0, 1]. Share of the carrier's carbon that is biogenic. Required where > 0; absent reads as 0. Splits a fuel's derived CO₂ between the fossil and biogenic carriers (D15, §7.3) |
| `carbon_charge` | enum{charged, zero_rated} | — | no | — | Set on `emission` carriers only. `zero_rated` is what makes biogenic CO₂ free to vent and a **credit** to capture (§7.3) |
| `denominator_kind` | enum{energy, mass} | — | yes | — | D5 |
| `may_dispose` | boolean | — | yes | — | Whether $d_{c,t}$ exists for this carrier (§5.2). **Derived from `carrier_kind`, not free**: true for `intermediate` and `emission`, false for `primary` and `product`. Stated as a column so the LP builder reads it rather than re-deriving it |
| `may_import` | boolean | — | yes | — | Whether the carrier may cross the site boundary inwards (D16), and the only thing that decides whether an import exists. A **networked** carrier a `premise_connection` row carries takes the connection-indexed $m_{c,k,t}$; a **delivered** fuel with no connection row takes the site-level $m_{c,t}$ (§5.2). True on every purchasable `primary` fuel and on `electricity`, and false on the works by-product gases `coke_oven_gas` and `blast_furnace_gas`, which are `primary` but made on site; false on `intermediate`, `emission` and `product` carriers |
| `may_export` | boolean | — | yes | — | Whether the carrier may cross the site boundary outwards (D16). $x_{c,k,t}$ is declared only where this is true **and** a `premise_connection` row carries $c$ (§5.2) — an export always goes onto a network. True on `electricity`, on a `product` with an outside market, and on `co2_captured`, which leaves through the CO₂ transport network under C9 (infrastructure availability); false on `intermediate`, `emission` and internal `product` carriers |
| `vector` | enum{electricity, gas, oil, coal, biomass, other} | — | no | — | Required on a `primary` carrier, absent otherwise. The broad grouping §3.3.1's energy shares are keyed on, and the only place a premise's metered energy gets one: `premise_energy` (§3.1.1) reads it from here |

**A carrier's emission factor is found by name.** The `scenario_parameters` series
`ef_<carrier_id>` holds it (§3.8), so the carrier row carries no pointer to it.

**Grades are carriers, not an attribute of one.** `heat@60-150C` and `heat@150-400C` are two
`carrier` rows with different `grade_rank`, and so are `cooling@<0C` and `cooling@0-15C`. This
is what lets C8 (carrier balance) balance them independently and C10 (the grade cascade) order
them, without a special case in either. The order never crosses a family: a heat band and a
cooling band are unrelated carriers, whatever their ranks.

**`carrier_kind` is load-bearing for emissions.** Fuel emissions attach only to units
consuming a `primary` carrier that is **not** `is_indirect`. A unit consuming an
`intermediate` adds nothing, because the fuel was already charged upstream. Getting this wrong
double-counts every boiler in the stock.

**The pair `(carrier_kind, is_indirect)` is the whole test, and the role is not part of it.**
`primary` and not indirect means the carbon is released here, so §3.6's A6 derives an emission
row for it — whether the unit declares it as its `fuel_input` or as a second fuel on
`aux_input`. `primary` and indirect, which today is `electricity` and `hydrogen`, means the
emission belongs at the import instead (§7.8). `intermediate` means it was charged upstream.
Reading the role rather than the carrier is the error §3.6 records: it would silently
zero-rate every secondary fuel in the library.

**Rule (boundary). The site boundary is a property of the carrier, and it has four exits.**
`may_import` and `may_export` say which carriers may cross it, and every stream in a solved
premise ends in exactly one of four ways: **delivered to a duty** ($z_{u,q,t}$ against C1, duty satisfaction),
**exported** ($x_{c,k,t}$, only where `may_export`), **disposed of** ($d_{c,t}$, only where
`may_dispose`) or **lost inside a unit**, as the shortfall between a unit's input coefficients
and its outputs in §3.6. Nothing else terminates a stream, which is why a Sankey of a site is
derivable from §8's solved rows plus these two flags alone — imports on the left, units and
carrier nodes in the middle, the four endings on the right — rather than needing a separate
diagram model.

**A carrier with both flags false is internal to the site**, and that is the case D16 exists
for. An `intermediate` carrier has always been internal, and so has an `emission` carrier. What
D16 adds is that a **`product`** may be internal too: a cement works makes clinker and grinds it
itself, so `clinker` is `may_import` false and `may_export` false, while `cement` is false and
true. An internal product presents no duty (§3.9) and reaches its consumer through C8 (carrier
balance) by way of
$z^{\circ}$ — see §5.5. Buying clinker in is out of scope, and the flag is where that is
recorded.

**Three emission carriers, and the split is load-bearing (D15).** Emissions are produced,
balanced, captured and vented like anything else that flows:

| `carrier_id` | Origin | `carbon_charge` | Why separate |
|---|---|---|---|
| `co2_process` | Chemistry, against a mass denominator (D5) | `charged` | Cannot be touched by fuel switching, and §7.6 reconciles it against measured data separately |
| `co2_fuel_fossil` | Combustion of fossil carbon | `charged` | The ordinary case |
| `co2_fuel_biogenic` | Combustion of biogenic carbon | **`zero_rated`** | Vented it is free (§7.3); captured it is a **credit**, which is what makes bioenergy with capture net-negative rather than merely zero |

A capture unit consumes these and produces `co2_captured`, which leaves the site through the
CO₂ transport network under C9. Anything not captured leaves through $d_{c,t}$ (§5.2), and
**that disposal is the emission event** — it is what the carbon price is charged on and what
§7 reports.

**A duty's carrier is a service, never a fuel.** If a motor duty's carrier were `electricity`,
the motor would consume and produce the same carrier and C8's node at that carrier would be
circular. Every duty family therefore resolves to a carrier that represents the *service*:

| Duty family | Carrier | Kind | Boundary |
|---|---|---|---|
| `LTH`, `HTH`, `STM`, `SPC`, `PHEAT` | graded heat, `heat@band` (`grade_family` heat) | intermediate, gradeable | **internal** — `may_import` and `may_export` both false |
| `DRY` | graded drying air, **`drying@band`** (`grade_family` drying) | intermediate, gradeable | **internal** |
| `MOT` | **`motive_power`** | intermediate, not gradeable | **internal** |
| `REF` | graded cooling, **`cooling@band`** (`grade_family` cooling) | intermediate, gradeable | **internal** |
| `OTH` | whichever of the above the underlying service is, or **`electric_service`** where it is none of them | intermediate, not gradeable | **internal** |

**An `OTH` row on a fuel is invalid, not a shortcut.** `OTH` is a bucket for a service the
other families do not name; it never licenses the carrier rule above to be skipped. A duty row
of any family whose `carrier_id` is a `primary` carrier — `electricity` included — or an
`emission` carrier is rejected at load by V34 (duties are services at a grade). Where the
underlying service is genuinely not one of heat, cooling or motive power, the fix is a new
service carrier declared in this table, not a fuel standing in for one.

**`electric_service` is that carrier for electricity-only end uses.** Lighting, laboratory
instruments, semiconductor process tools, resistance and arc welding, platemaking,
electrochemistry and battery charging are neither shaft work, heat nor cooling, and nothing
but electricity supplies them. Filing them under `motive_power` would offer motor-efficiency
options to lighting and overstate the motive duty by the same amount. `electric_service` is
produced by `generic_process_elec` at COMIT's coefficient (1.0101 PJ of electricity per PJ
of service), so the duty is visible as a duty, C8 (carrier balance) at `electricity` stays
non-circular, and end-use efficiency options have a carrier to attach to later.

Every service carrier is internal by construction: a service is produced and consumed on the
premise, so neither $m$ nor $x$ is ever declared on one. A duty may also sit on a `product`
carrier, but only where `may_export` is true (§3.9).

Compressed air is a candidate for a carrier of its own rather than `motive_power`: it has real
distribution losses and is storable, and motive power is neither. Deferred until the duty
families are populated.

**Two of the eleven families are not energy services and take no carrier.** `NEUOTH` is
non-energy use — fuel consumed as feedstock, which presents no duty and must not be charged
combustion emissions (§7.1). `HRS` is `IISHRS`, hot rolling, which is one of the fourteen
**chemistry** nodes and is keyed per process, not per family. Both are listed among the
architecture document's service families and neither presents a service duty.

**`EN` is not a duty family.** It is the COMIT family code for hydrogen production, and in the
reference data it labels only units — the electrolysers, reformers and gasifiers, and the
electrolyser-battery hybrids — whose primary output is the `hydrogen` carrier. That output is
released into C8 (carrier balance) through $z^{\circ}$ and drawn by whatever burns hydrogen; no
process presents an `EN` duty, and §3.3's enum does not admit one. It survives as a
`unit.duty_family` value (§3.5), which groups units and implies no duty.

**The grade band sets decide eligibility.** Where the lines are drawn decides which units are
eligible for which duty — two bands let one heat pump serve an 80 °C duty and a 120 °C one,
four bands separate them. There are three families, and each is a set of `carrier` rows:

| `grade_family` | `carrier_id` | `grade_rank` | `grade_label` | What sits there |
|---|---|---|---|---|
| heat | `heat_lt60` | 1 | `<60C` | Washing water, space heat, the reject heat of high-temperature process plant |
| heat | `heat_60_100` | 2 | `60-100C` | Space heat, hot water, pasteurising |
| heat | `heat_100_150` | 3 | `100-150C` | Low-pressure steam, process heating |
| heat | `heat_150_400` | 4 | `150-400C` | Medium- and high-pressure steam, dryers, fired heaters |
| heat | `heat_400_1000` | 5 | `400-1000C` | Furnaces, reformers, calcination below 1000 °C |
| heat | `heat_gt1000` | 6 | `>1000C` | Kilns, melting, ironmaking |
| drying | `drying_lt60` | 1 | `<60C` | The first segment of a spray dryer's air heating |
| drying | `drying_60_100` | 2 | `60-100C` | Malt kilning; leather, pottery and tile drying |
| drying | `drying_100_150` | 3 | `100-150C` | Brick, mill and salt drying |
| drying | `drying_150_400` | 4 | `150-400C` | Spray, chip and aggregate dryers, paint ovens |
| cooling | `cooling_lt0` | 1 | `<0C` | Refrigeration: freezer and cold stores, brine and glycol below 0 °C, ammonia plant |
| cooling | `cooling_0_15` | 2 | `0-15C` | Chilled water: process chilling, fermentation jackets, cleanroom and process HVAC |
| cooling | `cooling_gt15` | 3 | `>15C` | Ambient heat rejection: cooling-tower and dry-cooler water, condenser water |

**Rule (drying is a family of its own, because a carrier carries no medium).** A drying duty
needs hot air in contact with the product. A boiler, a hot-water heat pump or a furnace
delivers its heat in water, steam or a flue and cannot serve it, and a band says nothing about
what carries the heat. A drying duty therefore sits on a **drying** band, and a dryer's primary
output is one, so C10 (the grade cascade) keeps every other unit off a drying duty by its
family test, and keeps every dryer off a heat duty the same way. The drying bands are the heat
bands' first four, with the same edges and labels, so a dryer's `grade_out` reads as a heat
unit's does and the cascade runs the same way; no drying duty sits above 400 °C. **No unit
draws a drying carrier**: hot air on the product is used where it is made, so a dryer's output
reaches its duty through $z_{u,q,t}$ and is never released into C8 (carrier balance), which
needs no rule of its own. V34 (duties are services at a grade) legs (e) to (h) check all of
this, since nothing else would.

`dryer_steam` is the bridge from the heat family: it draws `heat_150_400` as an `aux_input` and
makes `drying_100_150`, which is what a steam-coil dryer does. It is offered only where a unit
that makes `heat_150_400` is eligible at the same activity, and today no drying activity has
one, so it stays in the unit library and is offered nowhere
([notes/20](../notes/20_reference_data_open_questions.md) item 79). Indirect drying at lower
temperatures, a coil that turns a hot-water or low-pressure steam band into drying air, has no
unit yet.

**Band edges read as the labels read.** A band includes its lower edge and excludes its upper
one, so `60-100C` is 60 ≤ T < 100 and `0-15C` is 0 ≤ T < 15; `<60C` and `<0C` are open
below, `>1000C` and `>15C` open above.

**A duty sits in the band of its most demanding temperature, and the two families mirror each
other.** A heat duty takes the band containing the **hottest** temperature it requires; a
cooling duty takes the band containing the **coldest**. A unit's `grade_out` follows the same
rule from the supply side: the band of the hottest heat, or the coldest cooling, it can
deliver. Placing a duty by its mean temperature instead would let a unit that cannot reach the
process's hardest point serve it.

**Rule (a stream heated once through is split at the band edges).** The placement rule is right
for heat a process needs *at* a temperature. It overstates a duty that heats a stream once
through, from an intake temperature to a delivery temperature, because such a duty needs heat
across the whole rise and only its top end at the delivery temperature. The air of a convective
dryer is the case: a milk powder spray dryer draws outside air and heats it to about 200 °C, and
heat recovered from its own exhaust, directly or through a heat pump, can cover the low part of
that rise. [Liang et al. (2022)](https://orbit.dtu.dk/en/publications/full-electrification-opportunities-of-spray-dryers-in-milk-powder/)
report that those methods "are not state-of-the-art for heating the air above ~80 °C". Placing
the whole duty in `drying_150_400` hides that retrofit, which is the realistic one: heat pump
preheat, then a higher-grade top-up. Such a duty is therefore written as one row per band the
rise crosses, a **band segment**. Segment $b$ is the part of the rise lying in band $b$, whose
edges are $[\text{low}_b, \text{high}_b)$ (an open band edge counts as unbounded), and it takes

$$\texttt{duty\_share}_b \;=\; \frac{\min(\text{delivery}, \text{high}_b) - \max(\text{intake}, \text{low}_b)}{\text{delivery} - \text{intake}}$$

of the duty, where intake and delivery are the stream's two temperatures. The stream's heat
capacity is taken as constant over the rise, as the published spray-drying model of
[Moejes et al. (2016)](https://edepot.wur.nl/404406) takes dry air's (Table A3, 1 kJ/kg °C).
The rows share a `duty_family`, differ in `carrier_id` and `grade_rank`, and need no schema
change, since `grade_rank` is part of §3.3's key. The temperatures are named in words rather than
as symbols because §5.1's $T$ is the set of periods.

**A segment takes the band it lies within, by construction, not by the placement rule.** Bands
are half-open, so a segment ending at exactly 100 °C would sit in band 3 if it were placed by its
hottest temperature. The segment from 60 °C up to 100 °C lies within band 2, and that is where it
goes. **No approach temperature is allowed for**: a real air heater delivers air some kelvin
below its own supply temperature, while a grade-2 heat pump is here credited with heating air all
the way to the 100 °C edge. With the ~80 °C limit above, the heat pump's segment is overstated
on both counts ([notes/20](../notes/20_reference_data_open_questions.md) item 71).

Three conditions, all of which must hold:

1. **The stream is heated once through.** It enters at the intake temperature and is not
   recirculated: a closed-loop dryer's heater lifts return air, whose temperature is not the
   intake.
2. **Both temperatures are sourced, and each is a single figure.** The delivery temperature is
   the one the placement rule would have read. For outside air the intake is 10.3 °C, the
   1991–2020 annual mean over 17 stations selected as representative of fuel consumption in Great Britain
   ([BEIS 2022, Table 1](https://assets.publishing.service.gov.uk/media/624462cf8fa8f5277b365af6/Long-term_mean_temperatures_1991-2020.pdf)).
   The annual mean is the right intake for an annual duty because the heat is linear in it.
3. **The duty is sensible heating of that stream alone.** Latent heat, a reaction, or a second
   operation bundled into the same process keeps the row whole.

**A band segment is one stream's physics, not a second technology.** §3.3 forbids splitting a duty
because two technologies serve it; here the shares are fixed by temperatures alone and say
nothing about who serves each segment. Only a dryer serves a segment, since only a dryer's
output is a drying band (the rule above), and among the dryers C10 (the grade cascade) decides: an incumbent dryer whose `grade_out` reaches the
delivery temperature still serves every segment, so the base year is unchanged, and a heat-pump
dryer at grade 2 reaches the segments below 100 °C only. **Any allocation the LP picks can be
built as heaters in series.** A unit is eligible only for segments at or below its grade, so the
energy that units at or below grade $g$ deliver never exceeds the segments at or below $g$, and
ordering the heaters by grade along the air path realises the allocation.

One row meets all three conditions today, `Food Processing Centre`/`direct_heating`, and is
written this way. `Creamery`/`evaporation_drying` does not: its process bundles the falling-film
evaporator, whose heat is latent heat in steam, so condition 3 fails, and its delivery
temperature is a 180–200 °C range, so condition 2 does too. It needs a source that separates the
evaporator from the dryer. The other rank-3 and rank-4 `DRY` rows fail as well: their provenance
reads no temperature, gives a delivery temperature only, or describes recirculated air
([notes/20](../notes/20_reference_data_open_questions.md) item 71).

**The cascade runs one way in each family, and never between families.** Heat at a
higher rank may serve a heat duty at a lower rank — a 150–400 °C steam boiler serves a 120 °C
duty. Drying runs as heat does: a 200 °C gas dryer serves every segment of a spray dryer. Cooling at a **lower** rank may serve a cooling duty at a higher rank — a −25 °C brine
chiller can meet a 7 °C chilled-water duty, while a cooling tower's 25 °C water cannot meet a
freezer store. C10 (the grade cascade) states all three through `grade_family`.

**The six heat bands are the reference build's set, open for review**, and the placement rule
above is the one that build used; both are in
[notes/20](../notes/20_reference_data_open_questions.md) §C. The three cooling bands are the
minimum that keeps an ambient-temperature supply off a sub-zero duty and gives a chiller a
coefficient per band rather than one for all. The four drying bands copy the heat bands they
sit beside, and V34 (duties are services at a grade) leg (h) keeps the two ladders the same.

**Rule (reject heat is carried by its source class, not by its band).** A `reject` row (§3.6)
says what made the heat, because that decides how hard it is to recover: a gas boiler's clean
flue is hot and an off-the-shelf economiser takes it, while a spray dryer's exhaust is humid,
carries powder and is barely warm. Each **reject source class** is a carrier of its own:
`intermediate`, not gradeable, `energy`, `may_dispose` true, `may_import` and `may_export` false,
with `vector` and `comit_commodity` blank as on the service carriers. A class is drawn, as an
`aux_input`, only by the recovery unit built for it (§3.5), so no unit can treat one source's
heat as another's; what no recovery unit takes is disposed of through $d_{c,t}$ (§5.2).

| `carrier_id` | Rejected by | The stream | What the row carries, per unit of fuel | Recovered by; the hottest band a passive recovery unit may deliver |
|---|---|---|---|---|
| `reject_flue_clean` | the gas, LPG, biomethane and hydrogen boilers | Clean flue gas, about 180 °C | The condensing increment over a standard economiser, which the boiler's efficiency already includes: 0.05; for the hydrogen boiler, open, and held at the process-exhaust share below | `economiser_flue_condensing`; band 1 (`heat_lt60`), since the increment is released only below the flue gas water dew point, about 57 °C |
| `reject_flue_solid_liquid` | the biomass boiler and the biomass steam-turbine CHP. The coal and oil boilers and the coal steam-turbine CHP carry no `reject` row: beyond the economiser their efficiency already includes, the acid dew point (130 to 177 °C) bars condensing, so nothing more is recoverable | Flue gas carrying ash, cooled no further than its acid dew point, 110 to 160 °C | 0.04, the sensible economiser share; an open gap, since the increment beyond a standard economiser is unsourced for biomass | none, for want of a cost for a fouling-resistant economiser; band 3 |
| `reject_engine_exhaust` | the gas-turbine, combined-cycle and fuel-cell CHPs; the mechanical-drive gas engine | Exhaust at 149 to 169 °C left after the CHP's own heat recovery; an engine's whole exhaust and jacket water | 0.07 for a gas turbine, 0.30 for the engine; for the combined cycles and the fuel cell, open, and held at the process-exhaust share below | `recovery_engine_exhaust`; band 2 |
| `reject_dryer_exhaust` | the six dryers with a `reject` row | Humid exhaust air at 65 to 75 °C carrying product dust | 0.20, capped at the unit's losses | none, for want of a directly stated capex; band 1 |
| `reject_chiller_condenser` | the three electric chillers | Condenser heat at roughly 30 to 45 °C, an estimate no source yet confirms | The whole condenser heat, per unit of cooling | `heat_pump_chiller_condenser`, which lifts it with a work input; band 1 for a passive unit |

**The practical limit of recovery sits in one place only.** For a class a heat exchanger draws,
it is in the `reject` row, and the exchanger draws the class at 1.0; for the condenser class,
which is unusable without a lift, it is in the heat pump's coefficients. Putting a recoverable
fraction in both would cut the same heat twice.

**The reject rows of high-temperature process plant land on `heat_lt60`**: kilns, furnaces,
glass and steel plant, crackers, reformers, gasifiers, the refinery heater and reheat furnaces,
whose exhaust is too varied for one recovery unit. `heat_pump_lt_reject` draws that band. Their
coefficient is 0.037801 of fuel, 11/291: [DECC_SURPLUSHEAT2014]'s technical potential for
recovering UK industrial waste heat as a share of industrial energy (section 5, p.24). The
technical share, not the economic one, because the LP prices recovery through each recovery
unit's capex ([notes/20](../notes/20_reference_data_open_questions.md) item 75).
V36 (reject heat by source class) checks every `reject` row lands on a class or on `heat_lt60`.

### 3.5 `unit`

What converts between carriers. A unit's fuel is part of its identity (D13): it is named on the
unit by `fuel_carrier_id` and enters the balance through the unit's `fuel_input` row in §3.6.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `unit_id` | string | — | yes | PK | — |
| `unit_name` | string | — | yes | — | — |
| `unit_class` | enum{converter, generator, storage, hybrid, abatement} | — | yes | — | — |
| `spine` | enum{service, chemistry} | — | yes | — | Service units are family-keyed, chemistry node-keyed. The node is not a field here: where a unit sits is stated once, by its `unit_eligibility` rows (§3.7) |
| `duty_family` | string | — | no | — | Required on a fuelled `converter` whose `spine` = service. Generators, storage and hybrids leave it blank, since they produce or shift a carrier and serve no duty; so does `anaerobic_digester`, which turns feedstock into biogas |
| `fuel_carrier_id` | string | — | no | → `carrier` | **D13.** The one carrier the unit burns or draws as its fuel, which is what makes `boiler_lt_gas` and `boiler_lt_hydrogen` two units. Set on 132 of the 148 units in `unit.csv` and blank where a unit has no single fuel. Where the unit holds a `fuel_input` row (§3.6) the two name the same carrier. **A unit that names a fuel and holds no `fuel_input` row burns it free, and the admission screen drops it** (§5.7) |
| `grade_out` | integer | — | no | → `carrier` | The furthest band it can deliver, in the `grade_family` of its primary output: the **highest** heat or drying rank, or the **lowest** (coldest) cooling rank (§3.4). Required where the primary output is gradeable |
| `grade_in_max` | integer | — | no | → `carrier` | Max heat grade rank it can consume as a source. Heat only |
| `capex` | real | £m per capacity unit | yes | — | ≥ 0. **Levelised over components if hybrid** |
| `fixed_opex` | real | £m/yr per capacity unit | yes | — | ≥ 0 |
| `lifetime` | integer | years | yes | — | > 0. One value even for a hybrid |
| `availability_factor` | real | fraction | yes | — | ∈ (0, 1] |
| `capacity_to_activity_factor` | real | — | yes | — | > 0 |
| `area_per_capacity` | real | m² per capacity unit | no | — | ≥ 0. **Set only on area-bound units** — PV, solar thermal, anything sited against roof or land. Unset means the unit takes no area and is outside C12: a CHP is compact plant and leaves it unset |
| `min_viable_scale` | real | capacity units; on a recovery unit, PJ/yr of the reject class it draws | no | — | Screening threshold, applied in A2, **never a binary**. Required on a recovery unit (V36, reject heat by source class), where A2 applies it as below; not yet applied to any other unit |
| `load_shape_override` | string | — | no | → `process_load_shape` | **By exception only.** The shape belongs to the process (§3.13); a unit overrides it only where the device genuinely changes the draw |
| `draws_ambient` | boolean | — | yes | — | True where the unit takes energy from ambient air, ground or water — outside the carrier set by §3.4. Exempts the unit from V2's energy-closure leg (§3.6) |
| `provenance` | enum{comit_reuse, bref, proxy} | — | yes | — | D6 |
| `confidence` | enum{high, medium, low} | — | yes | — | D6 |

**The spine is split, and the split follows D5.** Energy services (`LTH`, `HTH`, `STM`,
`DRY`, `MOT`, `SPC`, `OTH`, `REF`, and four more) are family-keyed: one `boiler` serves a
dairy and a paper mill alike. Chemistry (`ICMCLK`, `IHVC`, `IISPIR` and eleven more) is
node-keyed, because a cement kiln is not a generic device. Sector specificity lives in
`unit_eligibility`, not in the unit's identity: `unit` carries no process column, and a
chemistry unit's node is the process its eligibility rows name.

**Fuel is part of the identity, though — D13.** A unit is keyed
`(family or node) × primary carrier`: `boiler_lt_gas` and `boiler_lt_hydrogen` are two units. Fuel
was briefly an attribute reached through the carrier bindings of §3.6, and that leaked, because
capex, `lifetime`, `availability_factor`, `earliest_year` and `min_viable_scale` all differ by
fuel and a single row cannot carry two values for any of them. `unit_eligibility` is keyed on
`unit_id`, so a shared unit could not be capped on one fuel without capping every fuel — a
site with no solid-fuel handling could not be told it may build a gas boiler but not a biomass
one.

**What this costs, and what it does not.** Keying on family or node alone gives ~40 units;
keying per fuel as well gives **~98** before hybrids. The collapse from 397 that matters is
the one across *sectors* — 331 service rows become 55, because `IFDLTHNGA01` and its
equivalents in fifteen other sectors are one `boiler_lt_gas` — and D13 does not touch it. The
`~95` floor this document's architecture already quoted is the same number. What changes is
the maintainability claim: adding hydrogen firing is now one unit row per family that can burn
it, roughly ten rows against the 52 hydrogen technology rows today, rather than one.

**Abatement is a unit, not a cost differential against another unit.** A CCS train is a unit
that captures a fraction of each CO₂ carrier its hosts produce. The fraction is the train's
`emission_input` row on that carrier (§3.6), so a capture rate is stated per stream and in one
place; `unit` carries no rate of its own. **A train may have several hosts**, and under
D13 (one primary carrier per unit) it usually does: a co-firing kiln is several units (four for
the cement works' dry kiln, §3.5.3), and one capture train serves them all. The hosts are therefore named in a table of their own,
`unit_abatement_host` (§3.5.3), not in a field on the unit. Under D11 (existing plant has an
age) the train inherits the **earliest** remaining life among its hosts and strands nothing
while any host still stands.

**Recovering reject heat is a unit too.** A **recovery unit** draws one reject source class
(§3.4) as an `aux_input` and is dispatched to a duty like any other unit. A heat exchanger has a
blank `fuel_carrier_id` and a `grade_out` no hotter than its class allows; a heat pump on a class
takes electricity as its fuel and may deliver hotter. Its capex is per PJ/yr of primary output,
which for a heat exchanger is the heat it recovers. Three exist: `economiser_flue_condensing`
(clean flue gas to `heat_lt60`), `recovery_engine_exhaust` (residual exhaust to `heat_60_100`)
and `heat_pump_chiller_condenser` (condenser heat lifted to `heat_60_100`).

**`min_viable_scale` is a recovery unit's minimum size, and A2 screens on it.** It is stated in
PJ/yr of the class the unit draws. A2 (expanding the premise to duties and candidate units) offers the unit at a premise only if the premise's
**incumbent** plant rejects at least that much of the class at the base year: each incumbent's
base-year activity is its process's `known_activity` (§3.10) times its cohort's `capacity_share`
(§3.10.2), and its reject is that activity times its `reject` coefficient. The incumbents are the
cohorts the LP holds (§5.3.1): a cohort with a blank `commissioned_year`, or one past its
`lifetime` at the base year, rejects nothing. Sources the optimiser might build later are not
counted, so the screen can refuse recovery that they would have fed. It checks the incumbents'
base-year reject only, so it can also offer a unit on a source that later retires or is replaced;
the optimiser then weighs that with full foresight. A refused unit leaves every $U_q$ it reached
and is reported as an eligibility refusal beside `min_duty`'s, not through the admission screen
(§5.7). Like `min_duty`, it is decided outside the LP, so the problem stays linear, and for the
same reason an offered unit may be built smaller than its `min_viable_scale`: that is reported
after the solve (§5.7, check 5), not constrained.

#### 3.5.1 `unit_eligibility`

Which units may serve which duty, for which activity, and above what scale. **This is where
sector specificity lives.**

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `unit_id` | string | — | yes | PK part → `unit` | — |
| `carb3_activity` | string | — | yes | PK part | → `activity_process_register` |
| `process_id` | string | — | no | PK part | → `activity_process_register`. **Blank ⇒ activity-level supply**: the row reaches every process of `carb3_activity`, and the carrier and grade test of C10 (the grade cascade), not the key, decides which duties the unit may serve. 142 of the 3,676 rows in `unit_eligibility.csv` are blank. Where a unit has both an exact-process row and an activity-level row, the exact row wins |
| `min_duty` | real | PJ/yr or Mt/yr | no | — | Below this the unit is not offered at all |
| `max_share` | real | fraction | no | — | ∈ [0, 1]. Cap on this unit's share of the duty, $z_{u,q,t} \le \texttt{max\_share} \times D_{q,t}$. **0 is a hard prohibition**: the unit is removed from $U_q$, not bounded. Four rows carry one, one of them 0 |
| `earliest_year` | integer | year | no | — | Availability |
| `provenance` | enum{comit_reuse, bref, proxy} | — | yes | — | D6 |

**A unit is offered for a duty of its own family, or of a family that takes the same
medium.** Within the heat family C10 (the grade cascade) sees temperature only, not what
carries the heat, so a grade test alone would offer a furnace to a hot-water duty, and a furnace
fires a flue and cannot fill an LPHW circuit. A dryer needs no such guard, since its carrier
is not a heat band (§3.4). `unit_eligibility` therefore joins on the family first, with two
groups whose units serve one another by grade:

| Duty family | Also served by units of | Why |
|---|---|---|
| `LTH`, `SPC`, `STM` | the other two | All three are hot water or steam, raised by a boiler, heat pump or CHP. `STM` has no plain boiler of its own, and a steam duty is what the `LTH` boiler makes |
| `PHEAT` | `HTH` | Both are fired process heat; a refinery's reformer or cracker furnace is a high-temperature furnace |

`HTH` and `REF` are served by their own family only, and `DRY` by its carrier. A duty on a non-gradeable service
carrier — `motive_power`, `electric_service` — is matched on the carrier, whatever the unit's
family: `motor_elec` serves an `OTH` row whose service is shaft work. Within those families
C10 still decides which unit serves which duty, and V19 (no unit eligible beyond its
`grade_out`) asserts it.

**A row is keyed by process, so it reaches every duty there.** An evidence row the options
join wrote offers its unit to every duty at that process, and only C10 (the grade cascade)
stands between the unit and a duty its grade reaches. For a drying duty the family test is
enough: a hot-water unit offered at a drying process makes a heat band and is refused, and a
dryer offered at a process with no drying duty makes a drying band and serves nothing there.
Rows that serve no duty at their process are counted, as an advisory, by `make data-report`.
`HTH` and `REF` need no further check today: no `HTH` duty sits below rank 5, where only
furnaces and kilns reach, and C10 never crosses families.

**`min_duty` replaces the MILP binary.** COMIT introduces a binary per hydrogen technology
per site when a minimum plant size is set (`R/fct_constraints_hydrogen.R:650`,
`R/fct_decision_variables.R:597`), which at 300k premises is exactly the tractability
problem D7 removed. Here the decision is made **outside the LP**, in A2: a premise below the
threshold never gets the unit in its candidate set. Sites whose optimal size lands below a
credible minimum are **reported**, following the "reported comparison, not constraint"
pattern.

#### 3.5.2 `unit_bill_of_materials`

One row per hybrid unit per component. Required whenever `unit.unit_class` is `hybrid`.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `unit_id` | string | — | yes | PK part → `unit` | Must have `unit_class` `hybrid` |
| `component_id` | string | — | yes | PK part | e.g. `pv`, `battery`, `inverter` |
| `capacity_share` | real | fraction | yes | — | Shares sum to 1 per unit |
| `capex_share` | real | fraction | yes | — | Shares sum to 1 per unit |
| `component_lifetime` | integer | years | yes | — | > 0 |
| `replacements_in_life` | integer | — | yes | — | ≥ 0. How often it is replaced within the unit's life |

**Two jobs.** First, outputs can answer *how much battery does GB industry need* rather than
reporting bundle capacity — §8's `Costs` and `Network` rows decompose through this table.
Second, it makes the levelised capex auditable: PV lasts 30–40 years and a battery 10–15, so
`unit.capex` must already contain the battery replacement. `replacements_in_life` is what
V20 (c) checks that against.

#### 3.5.3 `unit_abatement_host`

**Which units an abatement unit captures from.** One row per abatement unit per host.
Required for every unit with `unit_class = abatement`; meaningless for any other class. The hosts
are what C14 (a capture train treats its hosts' flue gas, §5.5) bounds a train by: a train
captures only from the hosts named here, and only from those the premise's model holds.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `unit_id` | string | — | yes | PK part → `unit` | Must have `unit_class = abatement` |
| `host_unit_id` | string | — | yes | PK part → `unit` | Must have `unit_class = converter` and **run the same process** as `unit_id`: it is eligible (§3.7) at one or more of the `(carb3_activity, process_id)` pairs `unit_id` is eligible at. A train with no eligibility row can be built nowhere and is not held to this. May not equal `unit_id` |
| `provenance` | enum{comit_reuse, bref, proxy} | — | yes | — | D6 |

**Rule (a train has at least one host).** Every `abatement` unit has one or more rows here.
Zero rows is not "unknown host" but an undefined unit: without a host there is no CO₂ stream
for the train to consume, no process to site it on, and no life to inherit. V33 (plant is
named one unit at a time) rejects it.

**Rule (one row per host, and D13 is why there are several).** D13 (one primary carrier per
unit) splits a co-firing machine into one unit per fuel, so a cement works' dry kiln is
`kiln_dry_coal`, `kiln_dry_gas`, `kiln_dry_wdf` and `kiln_dry_oil`. The single physical capture train bolted
onto that line therefore has four hosts and writes four rows (each cement capture train in
`unit_abatement_host.csv` does). The single optional field on
`unit` that this table replaces could name only one, which either lost three hosts or forced the
train to be split per host as well, quadrupling a capex that is paid once.

**Rule (earliest remaining life).** The train inherits the **minimum** remaining life over its
hosts, and attracts no stranding charge while **any** host still stands (C3, capacity transfer;
C4, incumbent ageing). Where the hosts share a vintage — the cement kiln's three cohorts are
all one commissioning year — the minimum is that single value, so the common case reads
exactly as the old single-host rule did. Where they differ, the train dies with the first host
to go, which is the conservative reading: a train sized for a line cannot outlive the part of
the line that still feeds it.

**Rule (the hosts are the flue the train treats).** A train captures from its hosts' gross
production of each CO₂ carrier it holds a rate on, and from nothing else on the site: not from
another unit's flue, and not from its own reboiler, since it may not host itself. The trains
named on one host share that host's activity, so one flue is treated once (C14). A host making
none of a train's carriers contributes nothing, and a train with no such host at a premise is
dropped there before the solve (§5.7). Every dry cement kiln hosts five alternative trains, which
are choices for one flue, not absorbers in series.

### 3.6 `unit_input_output`

Coefficients per unit per carrier per role, per unit of the unit's output. This entity is
what makes the carrier balance (C8) computable, and its **sign convention is load-bearing**:
consumed negative, produced positive.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `unit_id` | string | — | yes | PK part → `unit` | — |
| `carrier_id` | string | — | yes | PK part → `carrier` | — |
| `role` | enum{fuel_input, aux_input, emission_input, primary_output, coproduct, reject, emission} | — | yes | PK part | What the row *is*. Fixes the sign, and is what every rule below is phrased on (V31) |
| `coefficient` | real | per output unit | yes | — | **Consumed negative, produced positive**, agreeing with `role` (V31) |

**The seven roles.** Three consume and four produce, and nothing else is a row:

| Role | Sign | Means |
|---|---|---|
| `fuel_input` | − | **D13.** The one input row that is the unit's fuel. At most one per unit |
| `aux_input` | − | Any other consumed carrier: a capture train's electricity, a heat pump's source heat, a store's charge leg |
| `emission_input` | − | An emission carrier the unit consumes. **On an `abatement` unit it is a capture rate**, $-\nu_{u,c}$, the fraction of that carrier the train captures from its hosts (rule below). On any other unit, a top-gas-recycling furnace taking back its own CO₂, it is kt per unit of output like every other row |
| `primary_output` | + | The carrier the unit exists to make. **Exactly one per unit** |
| `coproduct` | + | Another produced carrier that is not reject heat: `chp_gas_turbine`'s electricity |
| `reject` | + | Recoverable heat leaving the unit, on the carrier of its source class (§3.4) |
| `emission` | + | An emission carrier the unit produces. Process CO₂ declared, fuel CO₂ derived (D15) |

**Sign convention, restated because §7 depends on it.** Consumed carriers are negative,
produced carriers positive. Process-emission carriers are produced, hence positive. The role
and the sign must agree on every row, which is V31; a role is not a second opinion about the
sign, it says *which* input or output the row is.

**Rule (a carrier appears once per role, not once per unit).** The key is the triple
`(unit_id, carrier_id, role)`, so one unit may consume and produce the same carrier. Two real
families need this and neither could be written down when the key was the pair:

| Case | The two rows |
|---|---|
| **Storage** | A battery charges and discharges on `electricity`; a hot-water store on the same heat band. `aux_input` for the charge leg, `primary_output` for the discharge leg, and the round-trip loss is the difference between them |
| **A capture train with a fired reboiler** | `ccs_amine` captures its hosts' `co2_fuel_fossil` at a rate of −0.90 as `emission_input`, and makes its own from the reboiler as a derived `emission` row (D15): 1.9 PJ of gas per Mt of `co2_captured` at the scenario's 51.12 kt/PJ, so 96.011 kt fossil and 1.117 kt biogenic per Mt, the figures the cement worked example quotes |

Netting the two legs into one coefficient is **not** an alternative. It makes the unit load and
destroys the number: a train that recirculates its flue gas and one that does not become the
same row, and §7's arithmetic reads the reboiler's contribution separately. A store's
round-trip efficiency disappears entirely.

A store's charge leg is `aux_input` and not `fuel_input`, so D15 derives no emission rows
against it. That is correct rather than convenient: `electricity` is an indirect carrier and
§7.8 charges an indirect carrier on the import, not on consumption, so the round-trip loss is
already paid for where it is imported.

**Rule (an `emission_input` row on an `abatement` unit is a capture rate).** On a capture train
the row is $-\nu_{u,c}$ with $\nu_{u,c} \in (0, 1]$: the fraction of carrier $c$ the train
captures from the gross production of its hosts (§3.5.3), not a coefficient per unit of the
train's output. `ccs_amine` holds −0.90 on each of `co2_process`, `co2_fuel_fossil` and
`co2_fuel_biogenic`, because a post-combustion train sees one mixed flue gas and takes the same
fraction of every stream in it; a partial oxyfuel train capturing only a calciner's process CO₂
would hold one row. What the train captures is $\Gamma_{u,c,t}$ of C14 (a capture train treats
its hosts' flue gas, §5.5), and its activity, Mt of `co2_captured`, is $10^{-3}\sum_c
\Gamma_{u,c,t}$. **One role then has two bases**, kt per output on a converter and a fraction on
a train, and a coefficient read on the wrong basis is exactly the error the emission-coefficient
band exists to catch, so the band skips these rows and only these, and V37 (a capture rate is a
fraction of its hosts' streams) bands them in $[-1, 0)$ instead. Read as kt per Mt, three fixed
shares would state one premise's blend, and the scarcest stream would cap the train wherever the
fuel mix differs.

**Rule (exactly one fuel input) — D13.** At most one row carries `role = fuel_input`, and
that carrier is the unit's fuel. `boiler_lt_gas` names gas; `boiler_lt_hydrogen` is a different
unit. This is what makes a unit's fuel unambiguous, and what §4.1's back-solve, §7.1's
attribution and §10.2's first condition all assume. Two `fuel_input` rows is rejected at load
with reason `unit_multi_fuel`.

**The rule is about the *fuel*, not about primary carriers, and not about input rows.** A unit
may draw any number of auxiliary inputs, primary ones included:

| Unit | Inputs | Fuel input | Auxiliary inputs |
|---|---|---|---|
| `boiler_lt_gas` | gas | gas | — |
| `heat_pump_lt_reject` | electricity, source heat below its `grade_in_max` | electricity | source heat (`intermediate`) |
| `heat_pump_lt_air` | electricity, ambient | electricity | ambient, which is no carrier at all (`draws_ambient`) |
| `ccs_amine` | reboiler gas, auxiliary electricity, the host's CO₂ | gas | **electricity, which is `primary`** (`aux_input`), and the CO₂ carriers (`emission_input`) |
| `chp_gas_turbine` | gas → heat **and** electricity | gas | — |

A capture train is the case that settles it: its reboiler burns gas and its pumps and fans
draw grid electricity, and both are `primary` carriers. What must be unique is the carrier
that gives the unit its identity, not the count of primary inputs — an earlier statement of
this rule said one primary carrier and was wrong about every capture train in the library.

A unit producing several carriers is unconstrained: one row is `primary_output`, the rest are
`coproduct` (`chp_gas_turbine`'s electricity), `reject` heat or `emission` (D15).

**Rule (fuel CO₂ rows are derived, process CO₂ rows are declared) — D15.** A unit's emission
coefficients are not all authored the same way, because the two have different natures:

| Emission | Authored | Why |
|---|---|---|
| `co2_process` | **Declared** in this table | Stoichiometry. 525 kt CO₂ per Mt of clinker is chemistry, not a scenario assumption |
| `co2_fuel_fossil`, `co2_fuel_biogenic` | **Derived by A6 at build time** | The emission factor is a `scenario_parameters` series and may vary by period, so a declared coefficient could not follow it |

**A6 (the problem builder) fires on the carrier, not on the role.** Let $\mathcal{C}^{\text{burn}}_u$ be the
carriers $u$ consumes that are `primary` and **not** `is_indirect` (§3.4), and
$\Theta^{-}_{u,c}$ the consuming roles $u$ holds on $c$. For every unit, A6 generates exactly
two rows, both at `role = emission`,

$$\iota_{u,\text{co2\_fuel\_fossil},\,\text{emission}} = \sum_{c \,\in\, \mathcal{C}^{\text{burn}}_u} \;\sum_{\theta \,\in\, \Theta^{-}_{u,c}} \big|\iota_{u,c,\theta}\big|\, f_{c,t}\,(1 - b_c), \qquad \iota_{u,\text{co2\_fuel\_biogenic},\,\text{emission}} = \sum_{c \,\in\, \mathcal{C}^{\text{burn}}_u} \;\sum_{\theta \,\in\, \Theta^{-}_{u,c}} \big|\iota_{u,c,\theta}\big|\, f_{c,t}\, b_c$$

both positive, because emissions are produced. **A derived `emission` row never collides with
a declared `emission_input` row on the same carrier**, which is what the role in the key buys:
a fired capture train's own reboiler CO₂ and the host CO₂ it takes in are two rows, and before
the role was in the key the second overwrote the first. **The biogenic split happens here,
before anything is captured**, which is what §7.3 requires and what makes capture of a co-fired
stream net-negative rather than merely zero. Authoring these rows by hand instead would freeze
one scenario's factors into the unit library.

**Why the trigger is the carrier and not `fuel_input`.** D13 (one primary carrier per unit)
permits at most one `fuel_input`
row per unit, but a unit may burn more than one fuel, and the second and later ones have
nowhere to sit except `aux_input`. **85 rows in `unit_input_output.csv` draw a `primary`
carrier as `aux_input` today** (as of 2026-12-05), across 36 units: `rolling_mill_reheat_gas` takes blast-furnace
gas *and* coke-oven gas, `kiln_fluidbed_wdf` takes gas, coal and both fuel oils. Keying A6 on
the role alone would have every one of those burn carbon and emit nothing, while §3.4 and §5.1
say the opposite. Keying it on the carrier reconciles all three statements without a new field:
a secondary fuel is still a fuel.

**30 of those 85 rows are `electricity`, and they must keep emitting nothing.** That is what
`is_indirect` excludes, and it is not a special case — §7.8 charges an indirect carrier on
$m_{c,k,t}$, the import, precisely so that a premise generating its own supply is not billed
the grid factor on power that never came off the grid. Hydrogen carries `is_indirect` for the
same reason: its combustion releases water, and its emissions belong to whoever made it. The
two exclusions and the 55 inclusions all fall out of one existing column.

**The sums are load-bearing, not tidiness.** A unit drawing three combustible carriers would,
under a per-carrier form, produce three rows on the same
$(\texttt{unit\_id}, \texttt{co2\_fuel\_fossil}, \texttt{emission})$ triple — a key collision
of exactly the kind §3.6's key was widened to prevent. Summing first yields one row per unit
per emission carrier, which is what the key admits.

A unit consuming an `intermediate` carrier still generates nothing: its heat was already
charged to whatever made it.

**Rule (ambient heat is not a carrier, and V2 exempts it).** An air-source heat pump draws
roughly two-thirds of its output from ambient air, which does not flow between units and never
balances, so it is outside §3.4 by construction. Such a unit's coefficients therefore do
**not** sum to zero, and V2's round-trip must skip the energy-closure leg for any unit flagged
`draws_ambient`. Without the exemption every air-source heat pump fails at load.
For every other unit the leg is an inequality, not an equality: the energy a unit puts out
is at most the energy it takes in, counting only `energy`-denominated carriers, with a
cooling output counted as heat drawn *in* from the cooled stream. Flue and casing losses
are no carrier, so an 88 %-efficient boiler closes short, and that is not a defect; a
`reject` row is therefore at most the unit's own losses.

**`role = reject` is what makes waste heat work.** A reject row is a *positive* coefficient
on the carrier of its source class (§3.4), or on `heat_lt60` for high-temperature process plant: a
gas boiler's on `reject_flue_clean`, a kiln's on `heat_lt60`. The class, not the temperature
alone, decides how hard the heat is to recover, and V36 (reject heat by source class) asserts it. Without these rows every unit rejects zero, the
cascade has nothing to cascade, and the 28 `efficiency_heat_recovery` options in the library
stay unmodellable. A reject carrier is `intermediate`, so it carries no emissions — its fuel
was charged to the rejecting unit.

### 3.7 `infrastructure_scenario` — exogenous availability (D7)

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `scenario_id` | string | — | yes | PK part | — |
| `carrier` | enum{hydrogen, co2_transport, grid_headroom} | — | yes | PK part | — |
| `cluster_id` | string | — | yes | PK part | One of the 9 GB clusters, or `none` |
| `period` | integer | year | yes | PK part | A model period |
| `available` | boolean | — | yes | — | Whether the carrier can be used |
| `capacity_limit` | real | PJ/yr or kt/yr | no | — | Optional per-premise cap; unbounded if absent |
| `unit_tariff` | real | £m per PJ or kt | no | — | **Replaces COMIT's four infrastructure PV terms** (§5.4). Blank on all 189 rows of `infrastructure_scenario.csv`, and **not read by the slice**: the CO₂ transport and storage tariff lives in `scenario_parameters` as the series `co2_transport_tariff` (§3.8), which has no cluster dimension |

**Rule.** A premise is assigned to the nearest in-scope cluster on ingest (A1). Its
availability is read from that cluster's rows. Premises beyond a configured cluster
radius get `available = false` for hydrogen and CO₂ transport.

### 3.8 `scenario_parameters`

Scalar and per-carrier series driving the objective and the constraints.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `parameter_id` | string | — | yes | PK part | — |
| `carrier_id` | string | — | no | PK part → `carrier` | Set for per-carrier series |
| `period` | integer | — | no | PK part | Period index |
| `value` | real | varies | yes | — | — |

**The key is `(parameter_id, carrier_id, period)`**, with a blank part where a series has none: `carbon_price` has no carrier and `discount_rate` has neither a carrier nor a period.

New parameters: `import_price` and `export_price` per carrier per period; `export_price`
must be **strictly below** `import_price` (V21, and it is physically true anyway);
`reinforcement_cost` per voltage band, which `scenario_parameters.csv` does not yet carry (the
slice does not build C11, connection capacity, so nothing reads it). There is no site-wide area density: how much area a
unit takes is the unit's own attribute, `area_per_capacity` in §3.5, so that C12 binds
area-bound units and no others.

**The series the slice reads.** `import_price` and `export_price` per carrier and period;
`carbon_price` ($\pi_t$); `discount_rate` ($r$); `co2_transport_tariff` for the carrier
`co2_captured`, the tariff $\tau_{c,t}$ that a site pays to export captured CO₂ (§5.4); and one
**emission-factor series per carrier, `ef_<carrier_id>`**, in kt CO₂ per PJ, from which A6 (the
problem builder) derives fuel CO₂ (§3.6). `scenario_parameters.csv` holds 16 `ef_` series.
`ef_electricity_lrmf` is a second electricity series (long-run marginal) that the slice does not read.
Nor does it read `ef_electricity`: A6 (the problem builder) derives fuel CO₂ only for carriers that are not `is_indirect`,
and the slice does not build §7.8's charge on an indirect import (§7).

### 3.8.1 `duty_scale_index` — how a duty moves over the horizon

A multiplier on the base-year duty, per period. A2 (duties and candidate units) sizes each
duty once, from the base year (D12, one base year is read). This table says how that size
changes in later periods, as a scenario assumption about the site's output. A row is stated
for an activity, or for one premise, which overrides its activity. **An empty table is
valid, and leaves every duty at its base-year size in every period.**

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | no | PK part → `activity_process_register` | Set on an activity-wide row |
| `premise_id` | string | — | no | PK part → `premise_record` | Set on a premise override |
| `process_id` | string | — | no | PK part → `activity_process_register` | Blank means every process in scope that is not `standing` (§3.13) |
| `period` | integer | — | yes | PK part | A period of the horizon (§5.1) |
| `scale_index` | real | — | yes | — | ≥ 0. Multiplies the base-year duty: 1 leaves it unchanged, 0 removes it |
| `provenance` | string | — | yes | — | Where the figure comes from |
| `confidence` | enum{high, medium, low} | — | yes | — | — |

**The key is `(carb3_activity, premise_id, process_id, period)`**, with blank parts as in
§3.8. **Exactly one of `carb3_activity` and `premise_id` is set**, so a row's scope is an
activity or a premise, either one narrowed to a single process where `process_id` is stated.

**Rule (resolution).** For one premise and one of its processes, the first scope below that
has rows supplies the series, and the rung used is reported on the duty as `scale_tier`:

| Rung | Scope | `scale_tier` |
|---|---|---|
| 1 | the premise and the process | `premise_process` |
| 2 | the premise, `process_id` blank | `premise` |
| 3 | the premise's activity and the process | `activity_process` |
| 4 | the activity, `process_id` blank | `activity` |
| 5 | no row | `none`, and the index is 1 in every period |

This is D10 (tiered site intelligence) applied to output: what is known about the site wins
over what is assumed for its activity.

**Rule (a scope is a whole series).** A scope carries one row for every period and no other
row. The winning scope therefore supplies every period, and no series is assembled from two
rungs. A premise override that stated 2035 alone would otherwise take the activity's values
for the other periods without saying so.

**Rule (the first period is 1).** The base-year duty is what A4 (back-solve capacity,
carrier mix and vintage) sizes the existing plant on, and C5 (no building in the start
year) allows nothing to be built in the first period, so a first-period index above 1 is a
duty no plant can meet and one below 1 contradicts the measurement. Error code
`duty_scale_base`.

**Rule (standing processes).** A row with a blank `process_id` does not reach a process
whose `process_load_shape.shape_class` is `standing` (§3.13). A cold store or a site's
lighting runs whatever the plant makes, so rungs 2 and 4 skip it and its duty stays flat.
Only a row that names the process scales it. A process with no `process_load_shape` row is
not standing.

**Rule (what is scaled).** The quantity of a `process_duty` row in period $t$ is its
base-year quantity times the index its process resolves to:

$$D_{q,t} = D_q^{0}\, \varsigma_{\text{proc}(q),t}$$

with $D_q^{0}$ the duty A2 derives from the base year, $\text{proc}(q)$ the process the
duty belongs to and $\varsigma$ the resolved `scale_index` ($\varsigma$ and not $s$, which is
the share cap $s_{u,q}$ of C13, a cap is not routed through a consumer). Three consequences:

- **A mass duty scales with the process that makes the product.** A cement works' duty on
  `cement` takes `cement_grinding`'s series.
- **A process with no duty is not scaled, and follows through C8 (carrier balance).** A
  clinker kiln presents no duty (D16, an internal product is a carrier and not a duty). When
  the cement duty falls, the grinder draws less clinker and the balance lowers the kiln's
  output with it. A premise row naming such a process would scale nothing and is rejected,
  error code `duty_scale_no_duty`.
- **Nothing read from the base year is scaled.** Existing capacity, the carrier mix and
  vintage of A4, and the recovery unit size screen of §3.5 keep their base-year values. A
  duty that grows past the existing plant is met by building from the second period on.

**The index is the only route by which a later year's output enters the model.** Rows of
`premise_energy` and `premise_throughput` at years other than the base year are history
and are never read (V25, history is never read). An announced change to named plant, a
line closing or a unit being replaced, is C7 (known changes); the index states the demand
and says nothing about which plant meets it.

Rows that fail at load carry `duty_scale_scope` (both or neither of the two scope fields),
`duty_scale_value`, `duty_scale_period`, `duty_scale_duplicate`, `duty_scale_activity` or
`duty_scale_process`. Rows that fail against a premise carry `duty_scale_incomplete`,
`duty_scale_base`, `duty_scale_unknown_process` (a premise row naming a process the premise
does not run at the base year) or `duty_scale_no_duty`. V38 (the duty scale index resolves
to one whole series) asserts all of it.

### 3.9 `process_duty`

What a premise must produce, per period. Derived at run time by A2 from
`activity_process_register` and `activity_process_duty_profile`, refined by any
per-premise intelligence that exists (D10). **The base year fixes each duty's size and
§3.8.1's `duty_scale_index` moves it from period to period**; with no index row the
quantity is the same in every period.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part → `premise_record` | — |
| `process_id` | string | — | yes | PK part | → `activity_process_register`, on the pair `(premise_record.carb3_activity, process_id)` |
| `period` | integer | — | yes | PK part | Period index, not a calendar year |
| `carrier_id` | string | — | yes | → `carrier` | What the duty is *for* |
| `quantity` | real | PJ/yr or Mt/yr | yes | — | ≥ 0. Unit follows `carrier.denominator_kind`. The base-year quantity times the period's `scale_index` (§3.8.1) |
| `scale_tier` | enum{premise_process, premise, activity_process, activity, none} | — | yes | — | The rung of §3.8.1 that supplied the period's index |
| `grade_rank` | integer | — | no | → `carrier` | Required where the carrier is gradeable |
| `evidence_tier` | enum{site_known, named_set, activity_default} | — | yes | — | D10 |

**Not every process presents a duty (D16).** A row exists where the `carrier_id` is a **service**
carrier — an `intermediate` reached through a duty family (§3.4) — or a **`product`** carrier
with `may_export` true. A process whose unit's primary output is a `product` with `may_export`
false has **no `process_duty` row at all**. The *activity-level* row stays, though: a chemistry
process keeps its `activity_process_duty_profile` (§3.3) and `activity_default_unit` (§3.16)
entries — `HTH` at `heat_gt1000` on a clinker kiln, say — because those classify the process's
heat need for eligibility and grouping rather than stating a demand the LP must serve; D16
removes the premise-level row only. The process still exists in every other sense: it is in the register,
it has candidate units, it may carry a `premise_process_detail` row and a vintage, and it is
reported. What it does not have is a demand the LP must meet.

**Its activity is fixed by C8 (carrier balance) instead.** The unit releases its whole primary output into the
carrier balance through $z^{\circ}_{u,t}$ (§5.2), and the downstream units drawing that carrier
determine how much it makes. This is what closes the double-count a downstream product consumer
would otherwise raise — C1 (duty satisfaction) demanding the output be dispatched to a duty while C8 demands it be
released to the balance, with doing both counting the same tonne twice. The throughput row on
that product remains as evidence and as A4's cross-check (§3.1.2, §5.1).

### 3.10 `premise_process_detail` — known site processes and capacity

**Optional per-premise intelligence.** Where the actual processes at a site are known —
from a permit, an audit, a site visit, or an operator disclosure — they are stated here
and override both the default set and any named variant. Zero rows for a premise is the
normal case and means "use the register".

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `process_id` | string | — | yes | PK part | → `activity_process_register`, on the pair `(premise_record.carb3_activity, process_id)` |
| `valid_from_year` | integer | year | yes | PK part | The year this version of the process started at the premise (what opens a version is set out in the rule below). ≤ `premise_record.data_year`. A future year is rejected with reason `process_change_in_future`: a *planned* change is not an observation |
| `valid_to_year` | integer | year | no | — | The year this version stopped. Absent ⇒ still running. ≥ `valid_from_year` if present |
| `connection_id` | string | — | no | → `premise_connection` | **Optional.** The **electricity** connection (§3.1.3) that serves this process's electric load: the load it draws today, and the load any unit that electrifies it would add. Names a `premise_connection` row whose `carrier_id` is `electricity`, never a fuel connection. Absent ⇒ the default |
| `known_capacity` | real | capacity units | no | — | > 0 if present. The **installed nameplate capacity** of the process's plant, for example a permit's rated clinker line. Units follow the process's denominator (D5): PJ/yr-equivalent for energy, Mt/yr for mass |
| `known_activity` | real | activity units | no | — | > 0 if present, and ≤ `known_capacity` where both are given. The **annual activity** of the process in its output unit, for example the clinker a kiln made in the base year. Same units as `known_capacity` (D5). Blank means unknown; a known zero is also left blank, with the reason in `provenance` |
| `provenance` | string | — | yes | — | Citation: permit number, audit reference, disclosure |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**Why the connection sits on the process, not on the unit.** A connection says where on the
site a process runs, and that outlasts the plant. A unit the optimisation builds (a heat pump
in place of a gas boiler) has no input row to carry a connection, yet its electricity must
arrive through one meter for C11 (connection capacity, written per connection) to bound it. It
takes the connection of the process it serves. Fuels need no per-process field: a networked
fuel is imported through the premise's connection for that carrier, and a delivered fuel
through none (§3.1.3). A site with two connections on one fuel network would need the fuel
side named as well; no premise here has one, and nothing is designed for it.

**Rule (completeness, as at a year).** The rows valid at a given year are treated as the
premise's **complete** process list for that year. A partial list would silently delete
processes the site runs and misstate its energy balance. A premise with any rows must have
at least one row valid at the base year, or it is rejected with reason
`no_process_valid_in_base_year`. If only fragmentary knowledge exists, use a named
`process_set_id` instead.

**Rule (intervals do not overlap).** For each `(premise_id, process_id)` the validity
intervals must be disjoint. Overlap is two contradictory statements about the same process
in the same year, and the premise is rejected with reason `process_intervals_overlap`.

This is valid-time versioning, the pattern usually called a slowly-changing dimension of
type 2. The two rules above are its standard obligations, stated here so an implementer
recognises them rather than reinventing them.

**Rule (what opens a new version).** A new interval opens when a fact on this row changes:
the process's `connection_id`, or its `known_capacity` (a rebuild to a new rated capacity,
as the cement works' kiln went from 0.70 to 0.95 Mt/yr in 2004). A change of plant alone
does not open one, whether it replaces part of the plant or all of it. It is recorded in
§3.10.2, whose rows under an interval list the plant **as at the end of that interval**:
the base year for an open interval, `valid_to_year` for a closed one. A site that has made
steam since 1960 and replaced its boiler in 2015 has one interval from 1960 and one cohort
dated 2015. `known_activity` changes every year and opens nothing.

**Rule (an unknown start year is stated, not left blank).** A permit or an audit commonly
names the processes a site runs without saying when each began, and `valid_from_year` is
required. Where the year is unknown, state `premise_record.data_year` and say so in
`provenance`. That is the reading which asserts least: the process is known to run in the
base year, which is the only year the model reads, and nothing is claimed about years the
evidence does not cover. This mirrors §3.10.2's residual cohort, and the alternative — every
data supplier inventing a convention — is what makes the field unusable.

**Rule (precedence).** Where a row has **child rows in `premise_process_unit` (§3.10.2)**,
those units are the premise's existing plant for that process **for an interval valid at the
base year**, and A4 does not choose between candidates. A parent row with no child rows means
the plant is unknown, and A4 resolves it from the candidate set as usual — exactly what a blank
`unit_id` meant before the child table existed. A closed interval's children describe plant the
site no longer has. Two fields state the process's size, and they are different quantities:
`known_activity` sizes the **duty** (§3.3, the annual magnitude A2 splits by `duty_share`),
and `known_capacity`, where given, sizes the **incumbent capacity** directly. Where both are
given, utilisation is `known_activity / known_capacity` and A4 uses it as its back-solve and
runs its checks against it (§A4). Where only `known_activity` is given, the incumbent's
capacity is `known_activity / (γα)`, the capacity that just delivers that activity at the
unit's capacity-to-activity factor γ and availability α. Where only `known_capacity` is given,
the incumbent is sized from it and the process yields no duty from this row. Where neither is
given, the process yields no duty and no incumbent capacity, and the run reports it by name.

**`known_capacity` is the line total, not a per-unit figure.** A permit states a kiln line's
capacity once, and D13 (one primary carrier per unit) then splits that line into several units.
The number therefore stays on this parent row and A4 divides it across the child units by the
§4.1 carrier mix, unless §3.10.2 gives an explicit `capacity_share`.

**On history.** A closed interval is evidence, not an input to the optimisation. It does
two jobs. It tells A2 and A4 which rows to read, only those valid at the base year, so a
site that changed route mid-history is not back-solved into a blended plant that never
existed. And it explains a step change in `premise_energy`'s history (§3.1.1) that would
otherwise look like a data error. The optimisation starts from the base year and never
looks back.

**On vintage (D11).** When the plant was commissioned lives on the child rows in
`premise_process_unit` (§3.10.2), not here. The two answer different questions. This table
says **which processes the site ran, and when it ran them**; §3.10.2 says **which plant serves
a process and when each part of it was installed**, one row per cohort. A works running two
lines of the same process installed decades apart — a 1998 kiln line and a 2016 one — has one
row here and two there. No
interval on this table can express those two commissioning years, and averaging them is the
thing D11 exists to stop.

#### 3.10.1 `premise_process_energy` — sub-metered energy per process

**Optional per-premise intelligence.** Where a site sub-meters a process — a dryer, a boiler
house, a cold store — the reading is stated here and overrides §3.3.1's activity share for
that process. Zero rows is the normal case and means "use the activity default". This is the
D10 ladder applied to process size, and it is the reason §3.3.1 is a *default* rather than
the answer.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `process_id` | string | — | yes | PK part | → `activity_process_register`. Must be valid at the base year (§3.10) |
| `carrier_id` | string | — | yes | PK part | → `carrier`. The carrier as sub-metered |
| `quantity` | real | PJ/yr | yes | — | ≥ 0 |
| `data_year` | integer | year | yes | PK part | The year this reading was taken. §3.1.1's base-year rule applies |
| `data_status` | enum{measured, estimated, modelled} | — | yes | — | — |
| `provenance` | string | — | yes | — | Citation: sub-meter reference, audit, operator disclosure |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried to output |

**Rule (quantities, not shares).** Sub-metering arrives as a reading, and a share would have
to be computed against the main meter by whoever supplies it. Stating the quantity keeps the
discrepancy visible: if a site's sub-meters account for 80% of its metered gas, that 20% is
evidence about the meters, not a rounding error to be normalised away.

**Rule (keyed on carrier, while the default is keyed on vector).** A sub-meter reads a
specific supply, and a site metering LPG separately from natural gas should be able to say so.
The join to §3.3.1 is through the metered carrier's `vector` (§3.4), so a carrier-level
reading always has a vector to fall back on. Evidence therefore degrades cleanly: carrier-level where the site
knows, vector-level where it does not.

**Rule (partial coverage is the normal case).** A premise sub-metering one process is the
expected shape, not an edge case. Sub-metered processes take their stated quantity; the
**residual** of each vector — the premise's total for that vector, less everything sub-metered
against it — is distributed over the remaining processes by §3.3.1's shares, renormalised over
just those processes. This is §3.3.1's renormalisation rule extended from absent processes to
unmetered ones.

**Rule (the residual may not be negative).** If a vector's sub-metered quantities exceed the
premise's total for that vector, the premise is **reported** `submeter_exceeds_meter` and the
whole vector falls back to the activity default. Never a rejection: the sub-meters are
evidence, and discarding the premise would discard them.

**The evidence tier resolves per `(process, carrier)`, not per premise.** `sub_metered` where
a row exists, `activity_default` for the residual, in the same solve — the pattern §3.10.2 uses
for vintage, where a works may know its kiln's age and not its mills'. §8 carries it as
`energy_evidence_tier`.

#### 3.10.2 `premise_process_unit` — which units a known process runs, and when each was installed

**Optional per-premise intelligence.** One row per **cohort** per §3.10 interval: a tranche of
one unit's capacity installed in the same year. A works with one kiln has one row; a works
whose second line of the same unit was added eighteen years after the first has two. Zero
rows under a parent is the normal case and means the plant is unknown; A4 resolves it from
the candidate set.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_process_detail`, on the triple `(premise_id, process_id, valid_from_year)` |
| `process_id` | string | — | yes | PK part | Part of the same triple |
| `valid_from_year` | integer | year | yes | PK part | Part of the same triple. The parent interval this row belongs to, not a date of its own |
| `cohort_id` | string | — | yes | PK part | Stable within the parent interval. `1`, `2`, … is sufficient |
| `unit_id` | string | — | yes | — | → `unit`. Must be eligible for this process at the premise's activity (§3.5.1) |
| `commissioned_year` | integer | year | no | — | **D11.** When this cohort was installed. ≤ `premise_record.data_year`, rejected with reason `vintage_in_future` otherwise. Under a closed interval, also ≤ that interval's `valid_to_year`, rejected with reason `vintage_after_interval` otherwise. Absent ⇒ the cohort falls through to `premise_record.construction_year`, and then to the default (§5.3.1) |
| `capacity_share` | real | fraction | no | — | ∈ (0, 1]. The cohort's share of the parent's `known_capacity`. Where any row of one parent gives it, every row must, and they sum to 1 within 1e-6 |
| `provenance` | string | — | yes | — | Citation: permit number, audit reference, asset register, disclosure |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**Why a child table rather than a field.** A single optional `unit_id` on §3.10 could say
"this process runs this unit" but not "this process runs these three". D13 (one primary
carrier per unit) makes that the common case, not an edge case: a co-firing kiln line is
three units. A single field forced a choice between naming the dominant unit and losing the
rest, or leaving the field blank — which made a site that genuinely runs one fuel
indistinguishable from one that runs three. A single-fuel works writes one row, and the
distinction is in the data.

**Why plant age is a field here rather than an entity of its own.** Which units a process runs
and how old each is are two facts about the same row of plant. Held in two tables they have
to agree on how many units there are and on every unit's share, and nothing makes them.
`commissioned_year` is optional so the evidence can still arrive separately: a permit that
names the plant and does not date it writes the row with the year blank, and an asset
register dates it later by filling the field in. A premise may date its kiln and not its
mills, and the mills simply fall to the next tier. **That evidence tier resolves per cohort**,
`process_known` where `commissioned_year` is given and the next tier where it is not (§5.3.1).

**Rule (a parent's children are its plant list as at the end of the interval).** The rows under
one §3.10 interval are treated as the whole of what that process runs **as at the end of that
interval**: the base year for an open interval, `valid_to_year` for a closed one. This is the
same completeness reading §3.10 takes over the process list itself, taken at one date rather
than over the whole interval. Plant that was replaced during the interval is not listed, and
replacing plant does not open a new interval (§3.10, "what opens a new version"). The same
`unit_id` may appear in more than one cohort of a parent only with a different
`commissioned_year`; otherwise it is one cohort.

**Rule (a cohort's year is not bounded below by its interval).** A cohort's `commissioned_year`
may be **later** than its interval's `valid_from_year` (plant replaced or added during the
interval) or **earlier** (plant carried over into a new interval, such as a cooler kept through
a kiln rebuild). It may **not** be later than a closed interval's `valid_to_year`: plant
installed after an interval ended cannot be that interval's plant, and the premise is rejected
with reason `vintage_after_interval`. V26 (validity intervals are disjoint) carries this check.

**Rule (only the base-year interval is aged).** D11 ages the cohorts under the interval valid
at the base year and no others. A closed interval's cohorts describe plant the site no longer
runs: it is not incumbent capacity, and ageing it would strand an asset that is already gone.

**Rule (refurbishment is not recommissioning).** A cohort's year is when the plant was
*installed*, not when it was last overhauled. A 1998 kiln relined in 2019 is a 1998 cohort.
Life extension through major refurbishment is real and is a known gap, noted in §5.3.1;
recording an overhaul as a new commissioning date is the wrong way to represent it, because
it also resets the residual value the asset is carrying and makes early replacement look more
expensive than it is. `premise_process_detail.valid_from_year` is a different date again: when
this *version* of the process started at the site, which may be decades before its present plant
was installed, because replacing plant opens no new version (§3.10, "what opens a new version").

**`capacity_share` is optional because the split is usually derivable.** Where it is absent,
A4 divides the parent's `known_capacity` by the §4.1 carrier mix: for a co-firing kiln, the
base-year fuel split. Where a permit states the split, giving it here pins the back-solve
instead. **A unit with two cohorts in one parent needs the shares stated**, because the carrier
mix splits capacity between units and cannot split one unit between its install years.
Partial vintage knowledge is a cohort with the year that is known plus a residual cohort with
the best estimate, never shares that do not close, which would silently shrink the site's
capacity. V33 (plant is named one unit at a time) checks the sum.

**Rule (shares, not capacities).** The absolute capacity of the process is the parent's
`known_capacity`, or `known_activity / (γα)` where that is blank (§3.10). Stating each cohort as a share keeps
the two independent, so a site can supply its plant list and ages without supplying
capacities, and vice versa.

### 3.11 `premise_measured_emissions` — reported emissions, where they exist

**Optional per-premise intelligence.** For sites in UK ETS, or covered by permit
reporting or NAEI point-source data, measured emissions exist and are better evidence
than anything this model computes. They are used to **reconcile and calibrate** the
baseline, not to replace the computed value — see §7.6 for why that distinction is
forced rather than chosen.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `emission_year` | integer | year | yes | PK part | Multi-year. §7.6 reconciles against the base-year row; other years are a reported trend. A premise with rows but none at the base year is reported `emissions_year_unmatched`, never rejected. See §3.1.1 |
| `source_category` | enum{combustion, process, total} | — | yes | PK part | `total` only where the split is unavailable |
| `ghg` | enum{CO2, CH4, N2O, total_co2e} | — | yes | PK part | — |
| `quantity` | real | kt CO₂e/yr | yes | — | ≥ 0 |
| `scope` | enum{direct, indirect} | — | yes | — | Indirect excluded from the §7.4 direct comparison |
| `provenance` | string | — | yes | — | Citation: UK ETS account, permit, NAEI reference |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**Rule.** If both `total` and a `combustion`/`process` breakdown are supplied for the
same premise-year, the parts must sum to the total within 1%, or the record is rejected
with reason `emissions_inconsistent`.

### 3.12 `premise_operating_profile` — schedule and load shape

**Optional per-premise intelligence.** Two distinct things live here, and they answer
different questions. The **operating schedule** says when the site runs, which validates
the utilisation A4 derives. The **load statistics** say how peaky it is, which is what a
connection capacity is actually about (§5.6).

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `connection_id` | string | — | no | PK part → `premise_connection` | Peak and load-factor fields are **per connection** where a site has more than one. Absent ⇒ the default connection. Schedule fields are premise-wide and repeat |
| `profile_year` | integer | year | yes | PK part | The year the statistics were derived from. Closes the vintage-mismatch rule below, which until now named a field this entity did not have. The model reads the base year, per §3.1.1 |
| `operating_pattern` | enum{continuous, three_shift, double_day, single_shift, seasonal_campaign} | — | no | — | Coarse classification; `continuous` ⇒ ~8,760 h/yr |
| `operating_hours_per_year` | real | h/yr | no | — | ∈ (0, 8784]. Preferred over `operating_pattern` where known |
| `operating_days_per_week` | real | d/wk | no | — | ∈ (0, 7] |
| `shutdown_weeks` | real | wk/yr | no | — | ≥ 0. Planned maintenance or campaign downtime |
| `peak_electricity` | real | MW | no | — | > 0 if present. Measured maximum demand |
| `peak_gas` | real | MW | no | — | > 0 if present. Peak gas offtake expressed as power |
| `load_factor_electricity` | real | fraction | no | — | ∈ (0, 1]. Annual energy ÷ (peak × 8,760) |
| `load_factor_gas` | real | fraction | no | — | ∈ (0, 1] |
| `within_shift_peak_factor` | real | ratio | no | — | ≥ 1. Peak ÷ mean demand *during operating hours* (§5.6) |
| `profile_basis` | enum{half_hourly, daily, monthly, schedule_only, estimated} | — | yes | — | What the statistics were derived from |
| `provenance` | string | — | yes | — | Citation: meter operator, DNO connection record, site audit |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**Rule (derived statistics, not raw profiles).** Half-hourly data is ~17,520 points per
premise per year and does not belong in this contract — at stock scale it is larger than
every other input combined, and this model is annual (§5.1) so it cannot consume the
series directly. The stock model retains the raw profile; what crosses the interface is
the **derived statistics above**. If richer shape information is later needed, extend
this entity with a small number of representative day shapes or load-duration-curve
percentiles, never the full series.

**Rule (consistency, at like years).** Where both a peak and a load factor are supplied for
a vector, they must reconcile against that vector's annual energy in `premise_energy`
(§3.1.1) **at the same year** within 5%. The check runs at every year for which both sides
exist, not only the base year, because a divergence in a history year is still evidence
about the meter. Where no `premise_energy` row exists at a given `profile_year`, that year's
check is skipped and reported as `profile_year_unmatched` rather than failed. A premise with
no profile at the base year at all is a different condition and carries a different code,
`profile_base_year_missing` (§3.1.1):

$$\text{load factor} = \frac{E\,[\text{PJ/yr}] \times 277{,}778}{P^{\text{peak}}\,[\text{MW}] \times 8{,}760}$$

Divergence beyond that is reported as `profile_energy_inconsistent` — most often a
vintage mismatch between `profile_year` and `data_year`, which this entity can now state
rather than merely blame.

### 3.13 `process_load_shape` — how a process presents its demand

**The shape belongs to the process, not to the unit.** A kiln runs continuously
whether it is fired by gas or by hydrogen; a batch dryer is batchy whether it is gas or
electric. What a unit operation *does* determines when it draws power, so the shape is
declared once per process and inherited by every unit serving it. Units
override it only by exception (`unit.load_shape_override`, §3.5).

**Key rule.** A `process_id` is unique only within an activity: §3.2 keys the register on
`(carb3_activity, process_id)`, and generic names such as `site_services` or
`compressed_air` recur across activities. A reference to a process is therefore always the
pair. The same process name may legitimately carry different shapes at different
activities — `dewatering_pumping` is `flat` where it follows the line and `standing` where
it drains a site — so the shape is declared per pair, one row for every distinct register pair (370 rows against the
register's 375, which is keyed on the triple with `process_set_id`).

This is the decomposition that makes the peak question tractable. Declaring shapes per
unit would multiply the data build by the fuel variants — 82 of 94 COMIT processes
differ only by fuel — for information that does not vary along that axis.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | yes | PK part | → `activity_process_register` |
| `process_id` | string | — | yes | PK part | → `activity_process_register`, on the pair with `carb3_activity` — see the key rule below |
| `shape_class` | enum{flat, throughput_following, batch_cyclic, intermittent, standing, seasonal} | — | yes | — | See below |
| `duty_factor` | real | fraction | no | — | ∈ (0, 1]. Share of operating hours in which the process draws power. Blank ⇒ **1.00, the process runs whenever the site runs** — see the default rule below |
| `peak_to_mean` | real | ratio | no | — | ≥ 1. Peak ÷ mean demand across the hours it is running. Blank ⇒ **1.00, no within-shift peakiness** — see the default rule below |
| `seasonality` | enum{none, winter_weighted, summer_weighted, campaign} | — | yes | — | Drives whether the annual peak falls outside a representative week |
| `provenance` | string | — | yes | — | Citation |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**The shape classes.**

| Class | Meaning | Typical `duty_factor` | Typical `peak_to_mean` | Examples |
|---|---|---|---|---|
| `flat` | Constant while the site operates | ~1.0 | ~1.0–1.1 | Rotary kiln, continuous furnace, continuous digester |
| `throughput_following` | Proportional to production rate | 0.7–1.0 | 1.1–1.4 | Mills, crushers, conveyors, pumps |
| `batch_cyclic` | Repeating on/off cycles | 0.3–0.7 | 2–4 | Batch ovens, autoclaves, curing, electric melting |
| `intermittent` | Driven by operator activity | 0.1–0.4 | 3–6 | Welding, hand tools, workshop equipment |
| `standing` | Runs regardless of production | ~1.0 | ~1.0 | Refrigeration, lighting, compressed air, site services |
| `seasonal` | Weather- or campaign-driven | varies | varies | Space heating, seasonal processing campaigns |

Values are indicative of the shape's character, not defaults to be adopted unexamined.

**Rule (the two magnitudes default, and the default is not data).** `shape_class` and
`seasonality` are what the reference build can source; `duty_factor`
and `peak_to_mean` are what it mostly cannot, because no published load profile survives
the no-invention rule for most process types. A blank on either is therefore legitimate
and means *shape known, magnitude not*. Where blank, the peak method (§5.6 defines its peak factor $\lambda$, and the rest of it is open under T23, complete §5) uses:

| Field | Default | What it assumes |
|---|---|---|
| `duty_factor` | 1.00 | The process draws power for the whole of the site's operating hours — its schedule is the plant's schedule (§3.12's `operating_hours_per_year`, `operating_days_per_week` and `shutdown_weeks`), and a `standing` class says it also draws outside them |
| `peak_to_mean` | 1.00 | The draw is flat across those hours |

Together the defaults rebuild the peak as the **mean load over operating hours**, which
is the **floor** of the true peak: every real process is at least this peaky, and most are
peakier. The default therefore never overstates a connection requirement and may understate
one, so C11 (the connection-capacity constraint) is lenient under it. Three consequences
are binding:

- The default is a **modelling assumption chosen for conservatism, informed by no data**.
  It is not to be written into `process_load_shape` as a value; a `1.00` in the table means
  a source said so. The table's blank and the method's 1.00 are different facts.
- The class table's indicative ranges are **not** the fallback. Reading `batch_cyclic` as
  "2–4" would invent a number the rule above forbids; the defaults are the same for every
  class.
- Any peak built from a defaulted row is reported as such (§8's output carries the flag),
  so a connection sizing from defaults is never mistaken for one from measured shape.
  Where §3.14 supplies a measured week, it wins and the defaults are not consulted.

**Rule.** A `standing` process draws power outside the site's operating hours; every other
class does not. This distinction is what makes a
single-shift site's peak differ from its energy — refrigeration runs through the night
and the presses do not.

### 3.14 `premise_weekly_profile` — measured shape, where it exists

**Optional, and deliberately small.** A representative **half-hourly week** — 336
points — captures the daily cycle and the weekday/weekend difference, which is most of
what shape means for a connection question, at ~2% of a full year's data. Supplied per
premise per vector **per year**, and per process only where sub-metering makes that real.
Only the base year is read (D12).

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `premise_id` | string | — | yes | PK part | → `premise_record` |
| `connection_id` | string | — | no | PK part → `premise_connection` | Half-hourly data arrives per MPAN, so a multi-connection site has one series per connection. Absent ⇒ the default |
| `profile_year` | integer | year | yes | PK part | The year the series was drawn from. One representative week per season **per year**; the model reads the base year, per §3.1.1 |
| `vector` | enum{electricity, gas} | — | yes | PK part | The metered vectors only |
| `process_id` | string | — | no | PK part | → `activity_process_register`, on the pair `(premise_record.carb3_activity, process_id)`. Present only where sub-metered; absent ⇒ whole site |
| `season` | enum{annual, winter, summer, shoulder} | — | yes | PK part | `annual` ⇒ a single representative week |
| `interval_index` | integer | — | yes | PK part | 1–336, Monday 00:00 to Sunday 23:30 |
| `fraction_of_peak` | real | fraction | yes | — | ∈ [0, 1]. Normalised so the maximum across the week is 1 |
| `annual_peak` | real | MW | yes | — | The **annual** maximum, recorded separately — see the rule below |
| `provenance` | string | — | yes | — | Citation: meter operator, DNO record |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried through to output |

**Rule (the representative week does not contain the annual peak).** A typical week is
typical by construction, so its maximum is not the year's maximum — and the year's
maximum is exactly what a connection capacity is sized against. The week gives the
*shape*; `annual_peak` carries the *level*, taken from the full series upstream. Using
the week's own maximum as the site peak understates it, and for `seasonal` processes
substantially.

**Rule (seasons are optional but recommended where seasonality is not `none`).** One
`annual` week suffices for a continuous process. Where §3.13 declares
`winter_weighted`, `summer_weighted` or `campaign` seasonality, supply `winter`, `summer`
and `shoulder` weeks — 1,008 points, still small — or the annual peak cannot be
attributed to the right process when the mix changes.

**Open dependency (§5.6).** C11 (connection capacity)'s peak is rebuilt from this entity, and
§5.6 defines only the peak factor $\lambda$. The method itself, with its base-year selection and its
diversity step, is open under T23 (complete §5). Whoever writes it must select the base year on
§3.1.1's rule. Recorded here so the choice is
made deliberately rather than discovered through a wrong connection size.

---

### 3.15 Plant age (D11)

**Not an entity.** When each unit was installed is `premise_process_unit.commissioned_year`
(§3.10.2), one row per cohort, with its rules there. The number is kept so that a `§3.x`
reference means the same thing here as in the COMIT-parity baseline specification, where
§3.15 is a separate vintage entity.

### 3.16 `activity_default_unit`

**What plant an activity typically already has.** The base-year supply side: which units
serve each duty today, before any investment decision. Also **absent from both specs** until
now, and the reason a site with a 20 MW CHP and one without are currently the same row.

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `carb3_activity` | string | — | yes | PK part | → `activity_process_register` |
| `process_set_id` | string | — | yes | PK part | → `activity_process_register` |
| `process_id` | string | — | yes | PK part | → `activity_process_register` |
| `duty_family` | string | — | yes | PK part | → `activity_process_duty_profile` |
| `unit_id` | string | — | yes | PK part | → `unit`. Must be eligible for this activity and process (§3.5.1) |
| `default_share` | real | fraction | yes | — | ∈ [0, 1]. Share of this duty the unit serves in the base year |
| `sizing_basis` | enum{duty_annual, duty_peak, throughput} | — | yes | — | How installed capacity is derived from the duty |
| `evidence_tier` | enum{sector_statistic, derived, assumed} | — | yes | — | **Non-nullable.** `sector_statistic` means a published figure (DUKES, CHPQA) |
| `provenance` | string | — | yes | — | Citation |
| `confidence` | enum{high, medium, low} | — | yes | — | Carried to output |

**Rule (every duty is served).** For each `(carb3_activity, process_set_id, process_id,
duty_family)`, `default_share` must sum to 1.00 ± 0.015. A duty is met by *something* today;
a shortfall means the unit set is incomplete, not that the duty goes unmet.

**Rule (a chemistry process keeps its row even with no duty).** Where D16 removes a process's
premise-level `process_duty` row because its primary output is an internal product (§3.9), this
entity's row and its `duty_family` — `HTH` on a clinker kiln, for instance — are kept: they
classify the process's heat need so that `unit_eligibility` and the duty-family grouping still
work, and they name the incumbent plant A4 back-solves. They are a classification, not a demand
the LP serves.

**Rule (eligibility is a precondition).** A row whose `(unit_id, carb3_activity,
process_id)` has no `unit_eligibility` entry is rejected. The default cannot assert plant the
model would refuse to build, or A4 back-solves a baseline the optimiser cannot reproduce.
Nothing enforces it yet: `activity_default_unit.csv` holds 4 such rows (as of 2026-12-05), the data
validator reports them as advisory rather than rejecting them, and the slice does not read this
entity.

**No electricity co-product field, deliberately.** A CHP's electrical output is already
described by `unit_input_output` (§3.6), which gives every unit its full carrier vector.
Restating it here would be a second place for the same number to live, and they would
disagree. This entity says only *which* unit and *how much of the duty*; what the unit does
with that duty is the unit's own definition.

**Why an activity default rather than back-solving.** Inferring existing plant from metered
energy works only while every unit is a fuel variant of a demand device, because then the
fuel identifies the plant. It stops working once generation, storage and CHP exist: a CHP is
not inferable from a heat duty, since the same heat is equally consistent with a boiler.
Some of the supply side therefore has to be asserted, and this entity is where it is
asserted for premises with no site intelligence. Where `premise_process_detail` (§3.10)
gives real plant for a real site, that wins — the D10 ladder applies unchanged.

### 3.17 `archetype_coefficient`

What Tier A emits. **One constant per coefficient per unit** — not a function of a design
ratio, because a hybrid unit fixes the ratio (PD2).

| Field | Type | Unit | Req | Key | Validation |
|---|---|---|---|---|---|
| `archetype_id` | string | — | yes | PK part | — |
| `unit_id` | string | — | yes | PK part → `unit` | — |
| `psi` | real | fraction | no | — | ∈ [0, 1]. Onsite-generation self-consumption |
| `beta` | real | fraction | no | — | ∈ [0, 1]. Firm capacity contribution, feeds C11 |
| `chi` | real | fraction | no | — | ∈ [0, 1]. Paired-output utilisation |
| `epsilon` | real | fraction | no | — | > 0. Effective purchase price multiplier for flexible loads |
| `evidence_tier` | enum{fitted, substituted, default} | — | yes | — | **Non-nullable.** See below |
| `sizing_ratio` | real | — | no | — | Required if the unit is hybrid. Concavity is checked across these |

**`epsilon` is not optional on a flexible-load hybrid.** For `pv_battery` the value is
self-consumption and for `chp_thermal_store` it is heat utilisation, but for
`electrolyser_battery` the battery buys cheap hours — arbitrage against a time-varying
tariff. An annual model carries one price per period, so without ε that value is invisible,
`electrolyser_battery` is strictly dominated by a bare electrolyser, and the hybrid-unit
mechanism silently does nothing.

**`evidence_tier` exists because a premise can match no archetype.** `fitted` means Tier A
ran for this archetype; `substituted` means the nearest archetype's coefficients were used
and the substitution is recorded; `default` means an activity-level fallback. A premise
running on a substituted coefficient must never be mistaken on paper for one running on a
fitted match. This is the D10 pattern, applied to a new kind of evidence.

**Rule (the archetype match reads the base year).** A premise is matched to an archetype on
its `premise_operating_profile` and `premise_weekly_profile` at the **base year**, on
§3.1.1's rule, and a substituted profile vintage is carried into `evidence_tier`. The match
decides ψ, β, χ and ε, which move C11 and the objective, so reading an arbitrary year here
would change a premise's answer without changing any input the reader can see.

---

## 4. Algorithms

*Section last updated: 2026-12-05*

> **Partially written.** The numbered pseudocode for A1–A9 is outstanding; the delivery plan
> names its owner. What each algorithm is responsible for, and the two rules that were open
> questions in the design, are settled and stated below.

Nine algorithms run the pipeline of §2.1. A1–A9 map onto the stages S1–S9 one for one.

| # | Algorithm | Responsibility |
|---|---|---|
| A1 | Ingest and validate premise records | Accept a premise record and its companions, apply the load-scope validation of §10, reject with reasons. **Resolve the base year (D12), apply §3.1.1's substitution ladder, and report `duplicate_year_row`, `profile_year_unmatched` and `emissions_year_unmatched`. `missing_throughput` is raised only for a `product` carrier with `may_export` true (D16); an internal product's throughput row is evidence, so its absence is reported, not rejected** |
| A2 | Expand premise to duties and candidate units | Resolve the process set, **size each process from `known_activity` where §3.10 states it, and otherwise from §3.3.1's shares or §3.10.1's sub-meters, converted to useful energy as §3.3 requires**, produce `process_duty` rows, **one per period, the base-year quantity times the `duty_scale_index` series the process resolves to (§3.8.1)**, and resolve the **candidate unit set** from `unit_eligibility` — including the `min_duty` screening that keeps minimum viable scale out of the LP. **Reads only the `premise_process_detail` rows valid at the base year (§3.10). A process whose unit's primary output is a `product` with `may_export` false produces no duty row (D16, §3.9); its candidate units are resolved as usual and its activity is left to C8 (carrier balance)** |
| A3 | Allocate premise energy onto carriers | Split metered energy across carriers. It does **not** allocate energy across processes: the carrier balance decides that. **Reads the base year only; history rows are carried to reporting untouched** |
| A4 | Back-solve implied capacity, carrier mix and vintage | Turn metered energy into installed unit capacity, the mix of carriers each unit burns (§4.1), and plant age under D11. **Back-solves from the base year only, reads only base-year-valid process rows, and carries a substituted carrier vintage into the mix evidence. Where a process has no duty (D16), the `premise_throughput` evidence row is what the utilisation and implied-output checks of §5.1 are run against** |
| A5 | Apply the scenario | Attach prices, carbon price, infrastructure availability and the archetype coefficients ψ, β, χ, ε |
| A6 | Build the per-premise problem | Declare variables over units and carrier flows, assemble C1–C14 and the objective of §5.4. **Derive the fuel-emission coefficients of §3.6 over $\mathcal{C}^{\text{burn}}_u$** — every consumed carrier that is `primary` and not `is_indirect`, summed across carriers and roles, so a unit's secondary fuels are charged and its electricity is not |
| A7 | Solve and extract | Solve, extract the pathway, and handle infeasibility by the relaxation ladder of §4.2 |
| A8 | Assemble output tables | Produce the per-premise pathway rows, each carrying its evidence tier, **the disposal quantities of §5.2 and the §7.7 allocated intensities beside the accounted figures they derive from** |
| A9 | Aggregate to GB and compare | Roll up across premises; compare against ECUK and the GHGI |

**What the slice builds.** The table states what each algorithm is responsible for; the `carb3`
slice (`carb3/src/carb3/`) builds part of it:

- **A1 (ingest and validate): partly.** `load.py` checks schemas and keys. The base year is
  `premise_record.data_year`; §3.1.1's substitution ladder is not built, and none of
  `duplicate_year_row`, `profile_year_unmatched`, `emissions_year_unmatched` or
  `missing_throughput` is reported.
- **A2 (expand premise to duties and candidate units): partly.** A process is sized from
  `known_activity` times `duty_share` only, with no conversion; §3.3.1's shares and §3.10.1's
  sub-meters are not read, and a process with a blank `known_activity` yields no duty and is
  reported. Product duties come from §3.1.2's throughput rows (`sets.py`).
- **A3 (allocate premise energy onto carriers): not built.**
- **A4 (back-solve capacity, carrier mix and vintage): partly, in `survival.py`.** Capacity is
  back-solved from `known_activity` or `known_capacity`, for tier-1 vintage only (§5.3.1); §4.1's
  carrier-mix rule is not built and no `mix_evidence_tier` is written.
- **A5 (apply the scenario): partly.** Prices, the carbon price and `co2_transport` availability
  are read; the archetype coefficients ψ, β, χ, ε are not.
- **A6 (build the per-premise problem): built**, with the constraints §5.5's slice note lists.
- **A7 (solve and extract): the solve is built; §4.2's relaxation ladder is not.** A premise with
  an unservable duty or a start-year shortfall is reported blocked before the LP is built (§5.7,
  checks 2 and 3), and nothing is relaxed.
- **A8 (assemble output tables): partly** (`ledger.py`). No evidence tiers and no §7.7 allocated
  intensities are written.
- **A9 (aggregate to GB and compare): not built.**

### 4.1 A4 — the carrier-mix rule

**The problem.** Where a unit's identity pins its fuel, `energy → capacity` has exactly one
answer. Here a unit may burn a mix, so the same metered energy is consistent with many
`(capacity, mix)` pairs and the back-solve is under-determined. The mix must therefore be
pinned from evidence rather than solved for, in the D10 pattern used everywhere else:

| Tier | Evidence | Mix |
|---|---|---|
| 1 — `site_known` | `premise_process_detail` names the unit and its carriers | Observed. Fully determined |
| 2 — `carrier_bounded` | `premise_energy` gives site totals per carrier, and the premise runs one unit on that carrier | Determined by division |
| 3 — `activity_default` | Neither | The activity-default mix of **§3.3.1**, carried as an assumption |

Tiers are tried in order and exactly one resolves. Where several units share a carrier at
tier 2, split by duty share and **record the split as an assumption** rather than presenting
it as measured. Every output row carries a `mix_evidence_tier` (§8), so a premise running on
an assumed mix is never mistaken on paper for one running on an observed one. V23 asserts
all three properties.

### 4.2 A7 — the relaxation ladder

An infeasible premise is relaxed in a fixed order, and every relaxation is reported. The
order is **C6 → C7 → C13 → C4b → C12 → C10 → C11 → C9 → C1**, where C4b is leg (b) of C4 (incumbent
ageing), forced ageing (§5.5): capacity that has reached the end of its life is gone whether the
model wants it or not.

- **C13 (a cap is not routed through a consumer) relaxes with the data rules**, after C7
  (known changes) and before any physics: a `max_share` is a judgement in
  `unit_eligibility`, so a premise it makes infeasible is told which unit and duty to revisit.
- **C12 (siting cap) relaxes first** of the three connection-and-physics constraints. It is
  the softest: an over-large PV array is an input-data problem about roof area, not a
  statement about the site's physics.
- **C10 (grade cascade) next**, and relaxing it must be loud — it means the model served a
  duty with heat that cannot physically reach that temperature. Report it; never silently
  absorb it.
- **C11 (connection capacity) last of the three**, because relaxing it asserts a network
  reinforcement that nobody has costed, which is exactly the error §5.6 warns about for
  peak.

---

## 5. The optimisation model

*Section last updated: 2026-12-05*

**This section is authoritative.** Everything else serves it.

### 5.1 Sets and indices

| Symbol | Meaning |
|---|---|
| $T$ | Model periods, $t \in \{0, \ldots, N\}$. **$t$ is a period index, not a calendar year** |
| $y_t$ | The calendar year of period $t$, read from the **year vector** $\mathbf{y} = (y_0, \ldots, y_N)$. Strictly increasing; $y_0$ is the start year $y_{t_0}$ |
| $\Delta_t$ | Span of period $t$ in years: $\Delta_t = y_{t+1} - y_t$ for $t < N$, and $\Delta_N = \Delta_{N-1}$ |
| $\Delta$ | A single timestep in years. Defined **only** where every gap is equal, which is not the general case |
| $Q$ | Duties at this premise |
| $U$ | Units available, $U = \bigcup_{q} U_q$ |
| $U_q$ | Units eligible for duty $q$, after `unit_eligibility` screening |
| $Q_u$ | Duties $u$ is eligible for, $Q_u = \{q : u \in U_q\}$. The transpose of $U_q$ |
| $U^{\text{gen}}$ | Generator units, those with `unit_class` = generator |
| $U^{\text{abate}}$ | Capture trains, those with `unit_class` = abatement. One holding no `emission_input` rate captures nothing and C14 holds it at zero |
| $H_u$ | The hosts of train $u \in U^{\text{abate}}$: its `unit_abatement_host` rows (§3.5.3), intersected with the units in the model at the premise. Never contains $u$ |
| $U^{\text{area}}$ | Area-bound units, those with `area_per_capacity` set (§3.5). Not $U^{\text{gen}}$: PV is in both; a CHP, an engine or a boiler house takes no area and is outside $U^{\text{area}}$ whatever its class |
| $c^{\star}_u$ | Primary output carrier of $u$ — the one `role = primary_output` row of §3.6 |
| $U^0$ | **Incumbent** units, those with existing capacity |
| $\mathcal{C}$ | Carriers |
| $\mathcal{C}^{\text{prim}}$ | Primary carriers |
| $\mathcal{C}^{\text{burn}}_u$ | Carriers $u$ consumes that are `primary` and not `is_indirect`. **Fuel emissions attach here and nowhere else**, whatever role the row carries (§3.6) |
| $\mathcal{K}$ | The premise's connections |
| $g(c)$ | Grade rank of carrier $c$, where gradeable. Ordered by temperature, rank 1 coldest (§3.4) |
| $f(c)$ | Grade family of carrier $c$ (`carrier.grade_family`: heat, drying or cooling), where gradeable |
| $\omega_f$ | Serving direction of grade family $f$: $\omega_{\text{heat}} = \omega_{\text{drying}} = +1$, $\omega_{\text{cooling}} = -1$ |
| $\hat g(c)$ | **Service rank**, $\hat g(c) = \omega_{f(c)}\,g(c)$. Within one family, a higher service rank may serve a lower one: hotter heat, colder cooling |

**The periods are data, not a formula.** $\mathbf{y}$ is an input to the model — the
scenario's own list of calendar years — and nothing may reconstruct it from a step. The
reference scenario runs 2021, 2025, 2030, 2035, 2040, 2045, 2050: the first gap is four
years and every later one is five, so $\Delta_t = (4, 5, 5, 5, 5, 5, 5)$. **A uniform step
is not an approximation of that, it is wrong**, and it is wrong from the first period
onward: $y_{t_0} + 5t$ puts period 1 at 2026 rather than 2025 and period 6 at 2051 rather
than 2050, so every period after the start lands a year late.

**$\Delta$ survives as a shorthand for the uniform case and nothing more.** Where all gaps
are equal, $\Delta_t = \Delta$ for every $t$ and the expressions below collapse to the
familiar uniform forms. That is a special case to recognise, never the definition: an
implementation that carries a scalar step cannot read the reference scenario at all.

**Any lifetime used as an index offset is converted against actual years, not against a
nominal step.** A unit built in period $s$ with lifetime $L_u$ years stands in every period
whose year falls inside that life:

$$\ell_{u,s} = \big|\{\, t \in T \;:\; y_s \le y_t < y_s + L_u \,\}\big|$$

which is why C3 (capacity transfer) keys its window on the build period $s$ and not on the
unit alone: on the reference vector a 25-year life built in 2021 covers six periods and the
same life built in 2025 covers five. Dividing by a nominal step gets both wrong, and
reading $L_u$ itself as a period count is a 125-year asset.

**The present-value factor aggregates over the period's own span.** With the discount rate
$r$ of §5.3, and $d_t = (1+r)^{-(y_t - y_{t_0})}$ the single-year factor §5.4 uses for the
stranding write-off:

$$\delta_t \;=\; \sum_{j=0}^{\Delta_t - 1} (1+r)^{-(y_t + j - y_{t_0})} \;=\; d_t\,\frac{1 - (1+r)^{-\Delta_t}}{1 - (1+r)^{-1}}$$

Every cost term in §5.4 is an annual **rate**, so a period carries that rate once for each
year it stands for. Giving the start period five years instead of the four it spans
overstates its whole cost by a quarter.

**The terminal period's span is a stated convention.** $y_N$ has no successor, so
$\Delta_N$ cannot be derived from the vector; the last observed gap is carried forward,
$\Delta_N = \Delta_{N-1}$, which weights 2050 as 2045 is weighted. It is a choice rather
than a fact, and it is written down here so that two implementations make the same one.

**What reads the vector.** Everything that crosses between a period index and a calendar
year: $\delta_t$ and $d_t$ above; C3's (capacity transfer) build window, through
$\ell_{u,s}$; C4's (incumbent ageing and early retirement) survival function $\eta_{u,t}$,
which ages a `commissioned_year` (§3.10.2) by elapsed years; C5 (no building in the start
year), which pins $t_0$ and so the year $y_0$ that bears no investment; and the
`earliest_year` screen of §3.5.1, which compares a calendar year against $y_t$ rather than
against $t$.

### 5.2 Decision variables

All continuous and non-negative. **The problem is a pure LP and must stay one.**

| Variable | Meaning | Unit |
|---|---|---|
| $n_{u,t}$ | New capacity of unit $u$ built in $t$ | capacity units |
| $a_{u,t}$ | Capacity of $u$ available in $t$ | capacity units |
| $z_{u,q,t}$ | Activity of $u$ dispatched to duty $q$, declared over $u \in U_q$ only | output units of $u$ |
| $z^{\circ}_{u,t}$ | Activity of $u$ whose primary output is released into the carrier balance rather than dispatched to a duty. **For a unit whose primary output is an internal `product` (D16), this carries the unit's whole activity, because no duty exists to dispatch to** | output units of $u$ |
| $h_{c \to c',t}$ | Graded energy cascaded from carrier $c$ to carrier $c'$ — heat down a band, cooling up one. Declared only where both are gradeable, $f(c') = f(c)$ and $\hat g(c') < \hat g(c)$ | PJ/yr |
| $e_{u,t}$ | Surviving incumbent capacity of $u$ (D11), declared over $U^0$ only | capacity units |
| $r_{u,t}$ | Incumbent capacity retired early in $t$ (D11), over $U^0$ only | capacity units |
| $m_{c,k,t}$ | **Connection-indexed** import of carrier $c$ at connection $k$. Declared where `carrier.may_import` (§3.4) is true **and** a `premise_connection` row carries $c$ | PJ/yr |
| $m_{c,t}$ | **Site-level** import of carrier $c$, with no connection index. Declared where `carrier.may_import` is true and **no** connection carries $c$ — a delivered fuel (coal, waste-derived fuel, fuel oil, biomass) arriving by road or rail | PJ/yr |
| $x_{c,k,t}$ | Export of carrier $c$ at connection $k$. Declared where `carrier.may_export` (§3.4) is true **and** a `premise_connection` row carries $c$ | PJ/yr |
| $w_{k,t}$ | Reinforcement purchased at connection $k$ | MW |
| $d_{c,t}$ | **Disposal of carrier $c$** — heat rejected to atmosphere, CO₂ vented. Declared only where `carrier.may_dispose` (§3.4) | PJ/yr or Mt/yr |
| $z^{\text{host}}_{u,u',t}$ | Activity of host $u'$ whose flue gas train $u$ treats (C14). Declared for $u \in U^{\text{abate}}$ and $u' \in H_u$ where $u'$ makes a carrier $u$ captures | output units of $u'$ |
| $\zeta^{\text{in}}_{k,w,c,t}$ | Energy of capped unit $k$ (its **tracer**) entering unit $w$ through carrier $c$ (C13). Declared only for a capped unit $k$, and a unit $w$ and energy carrier $c$ that $k$'s energy can reach through the balance | PJ/yr |
| $\zeta^{\text{duty}}_{k,w,q,t}$ | $k$'s energy leaving $w$ in its dispatch to duty $q$ (C13) | PJ/yr |
| $\zeta^{\text{rel}}_{k,w,t}$ | $k$'s energy leaving $w$ in its $z^{\circ}$ release (C13) | PJ/yr |
| $\upsilon_{k,c,t}$ | $k$'s energy leaving the site from carrier $c$, disposed of or exported (C13). Declared only where $c$ has $d_{c,t}$ or $x_{c,t}$ | PJ/yr |

**An import exists wherever `may_import` does; only some imports are connection-indexed.** A
*networked* carrier — electricity, natural gas, hydrogen, CO₂ transport — arrives through a
`premise_connection` row (§3.1.3) and takes $m_{c,k,t}$, so C11 (connection capacity) can bound
it. A **delivered** fuel has no connection row and takes $m_{c,t}$ instead: coal, waste-derived
fuel, fuel oil and biomass arrive by road or rail, and a lorry is not a connection. The flag
decides whether an import exists at all; the presence of a connection decides only how it is
indexed. Exports are always connection-indexed, because leaving the site means going onto a
network.

**What the slice builds.** The slice (`carb3/src/carb3/`) declares **site-level** import $m_{c,t}$
for every importable carrier, whether or not a connection carries it. It declares **site-level**
export $x_{c,t}$ where `may_export` is true, a `premise_connection` row carries the carrier, and an
`export_price` or `co2_transport_tariff` series covers every period (`sets.export_windows`). Import
ignores connections; export reads them to decide which carriers exist, and the connection index is
collapsed, not ignored. C11 and $Z^{\text{net}}$ are not built, and `import_price` and
`export_price` have no connection dimension, so the index would carry no information and the two
forms are numerically identical there. $z^{\circ}_{u,t}$ exists, per carrier, for **supply units**
(units that serve no duty and make a carrier no duty asks for: a kiln's `clinker`, a capture
train's `co2_captured`) and for **duty units whose primary output another model unit draws**
(`heat_pump_lt_air` releases `heat_60_100` that `heat_pump_ht` lifts). A dryer is never
released, and needs no rule for it: its primary output is a drying band, which no unit draws
(§3.4). A unit with neither has
no $z^{\circ}$ column, which is the same as $z^{\circ}_{u,t}=0$. Because a released unit can then
run past its duty and export the rest, $x_{c,t}$ is bounded by `export_capacity` summed over
every connection that carries the carrier (`sets.export_capacity`), run flat out ($\text{MW}\times 0.031536$ PJ/yr) for an energy carrier, a blank
capacity counting as 0 (no export), and left unbounded only for a mass carrier, which a MW figure
cannot bound: a loose stand-in for C11
(connection capacity) that keeps the LP bounded when an export price beats a unit's cost, and
unlike C11 it is summed across connections. The connection-indexed forms $m_{c,k,t}$ and $x_{c,k,t}$ above are the target.
**The cascade variable $h_{c \to c',t}$ is not declared** (C10, the grade cascade, is applied as
an eligibility filter instead, §5.5), so C8 (carrier balance) carries no cascade term: a carrier
at one band cannot be drawn by a unit whose input sits at a lower band of the same family.

**Total activity is a defined expression, not a variable.**
$z_{u,t} \equiv \sum_{q \in Q_u} z_{u,q,t} + z^{\circ}_{u,t}$, and it is what C2, C6, C7 and §7
read. **The duty index is what stops one unit being credited twice.** §3.5 makes service
units family-keyed, so one boiler at one premise sits in several $U_q$; with a single
activity variable it would be credited in full against every duty it is eligible for.
Dispatch is per duty, capacity is shared through C2, and a high-grade unit serving a
low-grade duty — or a cold chiller serving a warmer cooling duty — is simply a dispatch to a
$q$ of lower service rank than its `grade_out` (C10, the grade cascade).

**Activity is $z$, not $u$.** $u$ indexes units throughout this document, so the activity
variable takes a different letter. The separation is deliberate and is the kind of clash the
label rules in §1.4 exist to prevent.

**No binaries.** Minimum scale is handled by eligibility screening in A2 and by reporting,
never by a fixed-charge binary. Any proposal to add one must be weighed against §9.

**Disposal is a variable so that waste is a number.** Without it C8 has no sink: a carrier a
unit produces and nothing consumes — a kiln's process CO₂ before capture exists, a dryer's
reject heat before a heat pump is built — cannot balance, and V18 fails on a premise that is
physically fine. Making it explicit rather than implicit means the quantity is reported: how
much heat this site throws away, and how much CO₂ it vents, are output rows rather than
residuals someone has to infer.

**It is gated on `carrier_kind`, and the gate is the whole safety argument.** `intermediate`
and `emission` carriers may be disposed of; `primary` and `product` may not. Disposal of a
primary carrier would let the model import gas and dump it, and of a product would let it
build a kiln and throw the clinker away. Neither is ever optimal, but neither should be
expressible.

### 5.3 Parameters

| Symbol | From | Meaning |
|---|---|---|
| $D_{q,t}$ | `process_duty` | Duty quantity: the base-year duty times the period's duty scale index (§3.8.1) |
| $\iota_{u,c,\theta}$ | `unit_input_output.coefficient` | Signed coefficient of $u$ for $c$ in role $\theta$. A unit may hold one row per role on a carrier, which is how a store and a fired capture train are written (§3.6) |
| $\theta \in \Theta_{u,c}$ | `unit_input_output.role` | A §3.6 role, and the set of roles $u$ holds on $c$ |
| $\Theta^{-}_{u,c}$ | `unit_input_output.role` | The **consuming** roles in $\Theta_{u,c}$ — `fuel_input`, `aux_input`, `emission_input`. Used by §3.6's A6 derivation, which must not read a unit's *output* rows on a carrier it also burns. The superscript is a restriction of $\Theta_{u,c}$, not a second symbol |
| $\kappa_u, \phi_u, L_u$ | `unit` | Capex, fixed opex, lifetime |
| $\alpha_u, \gamma_u$ | `unit` | Availability, capacity→activity |
| $\nu_{u,c}$ | `unit_input_output.coefficient` | Capture rate of train $u \in U^{\text{abate}}$ on emission carrier $c$, in (0, 1]: minus its `emission_input` coefficient (§3.6) |
| $\iota^{\text{gross}}_{u',c,t}$ | `unit_input_output`, A6 | Host $u'$'s **gross** production of $c$ per unit of its activity: its declared `emission` row plus A6's derived row, never net of its own `emission_input`. Netting would give `tgr_blast_furnace_coke`, which draws back 183 kt of `co2_process` per Mt, a negative production |
| $\psi_u, \beta_u, \chi_u, \varepsilon_u$ | `archetype_coefficient` | Tier A coefficients |
| $\eta_{u,t}, \bar R_{u,t}$ | D11 survival function | Fraction surviving, mean remaining life |
| $\xi$ | `scenario_parameters` | Stranding factor |
| $p^{\text{imp}}_{c,t}, p^{\text{exp}}_{c,t}$ | `scenario_parameters` | Import and export prices |
| $\overline{P}^{\text{imp}}_k, \overline{P}^{\text{exp}}_k$ | `premise_connection` | Connection capacities |
| $A_k$ | `premise_connection` | Available area at connection $k$, m² |
| $\mu_u$ | `unit.area_per_capacity` | Area taken per capacity unit, m². Defined over $U^{\text{area}}$ only |
| $\pi_t, \tau_{c,t}, \sigma, r, i$ | `scenario_parameters` | Carbon price, tariff, stability factor, discount and interest rates |

**D11's survival function $\eta$ and mean remaining life $\bar R$ are parameters, computed
per unit before the problem is built.** That is what keeps D11 free of binaries. §5.3.1 defines them.

**The interest rate $i$ falls back to the discount rate $r$** where `scenario_parameters` holds no
`interest_rate` row. It holds none today, so the slice annuitises capex at `discount_rate`.

#### 5.3.1 Plant vintage and the survival function (D11)

$\eta$ and $\bar R$ are **parameters, not variables**: A4 (back-solving capacity, carrier mix and
vintage) computes them before the problem is built. That is what keeps D11 (existing plant has an
age) free. The model gains an age without gaining a single binary, and §9's tractability argument
is untouched.

**The age window.** Every incumbent unit arrives at the start year $y_{t_0}$ with its capacity spread
over a window of installation ages $[a^-_u, a^+_u]$, in years. Three tiers of evidence set the
window, and they are tried in order:

| Tier | Evidence | Window at $y_{t_0}$ |
|---|---|---|
| 1, `process_known` | A `premise_process_unit` row (§3.10.2) with `commissioned_year` $v$ | $a^- = a^+ = y_{t_0} - v$, a point mass |
| 2, `premise_bounded` | `premise_record.construction_year`, or the earliest year of `construction_year_band` where only a band is held (§3.1), giving premise age $A = y_{t_0} - y^{\text{built}}$ | $a^- = 0,\ a^+ = \mathrm{clamp}(A,\ 0,\ L_u)$ |
| 3, `uniform_default` | None, and `vintage_default = uniform_life` | $a^- = 0,\ a^+ = L_u$ |
| 3n, `no_ageing` | None, and `vintage_default = no_ageing` | Not a window. $\eta_{u,t} = 1$ for all $t$ and $\bar R_{u,t} = L_u$ |

**The clamp on tier 2 is load-bearing, not defensive.** §3.1 requires only `construction_year`
$\le$ `data_year`, and nothing ties `data_year` to the start year, so $A$ can be zero (a works built
in the base year) or negative (a `data_year` later than the start year). Without the clamp the
window width below is zero or negative, and $\eta$ is undefined or negative.

**Row 3n is a diagnostic, not an evidence tier.** `no_ageing` says "do not age anything", a
scenario choice about absent evidence rather than a claim about the plant. It gets its own
`vintage_evidence_tier` value so that a run with ageing switched off is never mistaken for one
that aged its stock uniformly.

A unit with several cohorts at one process is several point masses, weighted by `capacity_share`;
$\eta$ and $\bar R$ below are then the share-weighted sum and the share-weighted mean.

**Survival, tiers 2 and 3.** A unit installed at age $a$ is still standing after $(y_t - y_{t_0})$
elapsed years if and only if $a + (y_t - y_{t_0}) < L_u$. With window width $W_u = a^+_u - a^-_u$,
and writing $b_{u,t} = \mathrm{clamp}\big(L_u - (y_t - y_{t_0}),\ a^-_u,\ a^+_u\big)$:

$$\eta_{u,t} = \begin{cases} \dfrac{b_{u,t} - a^-_u}{W_u} & W_u > 0 \\[6pt] \mathbb{1}\big[\,a^-_u + (y_t - y_{t_0}) < L_u\,\big] & W_u = 0 \end{cases} \qquad \bar R_{u,t} = \max\!\left(0,\ (L_u - (y_t - y_{t_0})) - \tfrac{1}{2}\big(a^-_u + b_{u,t}\big)\right)$$

**The $W_u = 0$ branch is not an edge case to be tidied away.** It is reachable from tier 2 whenever
the clamp returns zero, and it is exactly the tier-1 point-mass formula below. Writing the division
unguarded would divide by zero on a premise built in the start year, which is an ordinary input.

**Survival, tier 1.** A cohort is a point mass, stated directly on its final operating year
$\Omega_u$:

$$\Omega_u = \max\big(v_u + L_u - 1,\ y_{t_0}\big) \qquad \eta_{u,t} = \mathbb{1}\big[\,y_t \le \Omega_u\,\big] \qquad \bar R_{u,t} = \max\big(0,\ v_u + L_u - y_t\big)$$

**$\Omega$ is clamped and $\bar R$ is not, and the asymmetry is deliberate.** Survival is a
statement about plant somebody has observed running, so it cannot be zero in the base period
whatever the arithmetic says. Residual value is a statement about a loan, and on plant already
past its nominal life that loan finished years ago. An asset commissioned in 1990 with a 25-year
life, still turning in 2025, survives the base period and then goes, and can be scrapped at no
charge because there is nothing left to write off.

Across the ageing tiers $\eta$ is non-increasing in $t$, equals 1 at the start year, and reaches 0
once the whole window has aged out. $\bar R$ is the mean remaining life *of what is still
standing*, which is what the stranding charge of §5.4 needs.

**What the slice implements.** Only tier 1, in `carb3/src/carb3/survival.py`. Tiers 2 and 3 are the
target and are not built: the survival function there takes a single install year, so it cannot
carry a window, and it is never handed `premise_record`, so the tier-2 bound is out of reach. A
unit with no `premise_process_unit` row therefore carries **no** incumbent capacity rather than
falling back to a uniform-life pool. **The slice also diverges from the tier-1 formula above on
one point:** plant already past its life at the base year counts as zero, with no clamp on
$\Omega_u$ (`survival.py`, `survival_fraction`). That is safe there only because C2 (activity
limited by available capacity) is an inequality and no stranding charge reads $e_{u,t}$ yet.
**Tier 3n needs a `vintage_default` setting that no file defines yet**: no column of
`scenario_parameters.csv` or any other reference table carries it. No `vintage_evidence_tier` is
written either, and an abatement unit is aged on its own `commissioned_year`, not on its hosts'
(see the notes under C3, capacity transfer, and C4, incumbent ageing, in §5.5).

**The known approximation.** Under tiers 2 and 3 the incumbent pool is a *distribution* of ages,
but $e_{u,t}$ is one aggregate variable, so the model charges the pool's **mean** remaining life
to whatever it retires. A real operator scraps the oldest plant first, which would be cheaper.
Charging the mean overstates the cost of scrapping old capacity and understates it for young,
and the two errors partly cancel in aggregate. Cohort-indexed variables would fix it at a
multiple of the problem size for a second-order correction, so the approximation is accepted.
It disappears only where tier-1 evidence resolves to a single cohort.

**The other known gap: life extension.** Major refurbishment genuinely extends plant life and
nothing here models it. $L_u$ is fixed, and §3.10.2 forbids recording an overhaul as a new
commissioning year, so heavily refurbished plant retires earlier in the model than it will in
reality. Representing it needs a life-extension option with its own capex competing against
replacement, which is a unit-library change and is not attempted here.

**Plant already past its life.** Tier 1 can hand back an asset older than $L_u$. The $\Omega$
clamp is what keeps such a premise feasible on arrival, and the case should be reported as
`plant_overage` (an advisory) rather than repaired in the input, because an over-age asset is
usually a lifetime that is too short for the equipment class and not a wrong date. The slice does
not yet report it.

### 5.4 Objective

Minimise total present-value cost:

$$\min \; Z = \sum_{t} \Big[\; \delta_t \big( Z^{\text{capex}}_t + Z^{\text{opex}}_t + Z^{\text{fuel}}_t + Z^{\text{carbon}}_t + Z^{\text{infra}}_t + Z^{\text{net}}_t - Z^{\text{exp}}_t \big) \;+\; d_t \, Z^{\text{strand}}_t \;\Big]$$

with $\delta_t$ the present-value factor aggregated over the years period $t$ stands for
and $d_t$ the **single-year** factor used for the stranding write-off, both as §5.1 defines
them against the year vector. Capex is annuitised over $L_u$ at interest rate $i$; the
annuity for a hybrid already contains its component replacements (§3.5).

$$Z^{\text{fuel}}_t = \sum_{c}\Big(\sum_{k} m_{c,k,t} + m_{c,t}\Big)\big(p^{\text{imp}}_{c,t} + \tau_{c,t}\big) \qquad Z^{\text{exp}}_t = \sum_{c,k} x_{c,k,t}\,\big(p^{\text{exp}}_{c,t} - \tau_{c,t}\big)$$

**The flexible-load multiplier is $\varepsilon_u$, a coefficient of a unit, not of a carrier and a
period.** §3.17 defines it as the purchase-price multiplier of a flexible-load hybrid: such a unit
buys the carrier it draws at $\varepsilon_u\,(p^{\text{imp}}_{c,t} + \tau_{c,t})$, so the
$Z^{\text{fuel}}$ above is exact where every $\varepsilon_u = 1$. An import flow carries no unit
index, so how $\varepsilon_u$ weights the part of an import that unit $u$ draws is not settled
here and is open under T23 (complete §5). **Tier A archetypes are deferred, so $\varepsilon_u = 1$
for every unit in the slice.**

**What else the slice builds of the objective** (`build.py`, the objective function). It
carries $Z^{\text{capex}}$, $Z^{\text{opex}}$, $Z^{\text{fuel}}$, $Z^{\text{carbon}}$ and
$Z^{\text{exp}}$; **$Z^{\text{infra}}$, $Z^{\text{net}}$ and $Z^{\text{strand}}$ are not built.**
Capex is annuitised and charged on the new capacity still standing in the period, so an
incumbent's capex is sunk; fixed opex is charged on all available capacity $a_{u,t}$, incumbents
included. Imports are charged `import_price` alone, with no $\tau_{c,t}$ term: the only tariff
series, `co2_transport_tariff`, is on `co2_captured`, which is not importable, so no figure moves
today. The command-line switch `--co2-tariff` replaces the `co2_transport_tariff` series with one
flat value for a sensitivity run.

**Both import terms are priced, and at the same price.** A delivered fuel arriving at
$m_{c,t}$ (§5.2) costs what a networked one arriving at $m_{c,k,t}$ costs: the connection index
decides whether C11 (connection capacity) can bound the flow, never whether it is paid for.
Omitting the site-level term would make coal free.

$$Z^{\text{net}}_t = \sum_{k} \gamma_k\big(w_{k,t}\big)$$

**$Z^{\text{exp}}$ enters with a negative sign, so the objective now has a genuinely
negative term.** No implementation may assume cost components are non-negative. V6 already
records this trap for emissions; it now applies to costs.

**$Z^{\text{exp}}$ is a revenue where an export price exists and a cost where only a tariff does.**
Captured CO₂ has no buyer: the site pays the transport and storage tariff $\tau_{c,t}$ to be rid
of it (the `co2_transport_tariff` series of §3.8). The per-unit term is $p^{\text{exp}}_{c,t} -
\tau_{c,t}$ with either side absent read as zero, so $-Z^{\text{exp}}$ enters the objective
**positive** where the tariff dominates. A carrier with an export variable and neither series
complete in every period is refused at load, because an unpriced export is free disposal. **No
carbon charge attaches**: exported CO₂ went into a pipe and not up a stack, and §5.4 charges
carbon on what is vented.

**Carbon is charged on what is vented, not on what is burnt (D15).** Every emission is a
carrier, so produced CO₂ must either be captured or disposed of, and the disposal variable is
the emission event:

$$Z^{\text{carbon}}_t = 10^{-3}\,\pi_t \Big( \underbrace{\sum_{c\,:\,\text{charged}} d_{c,t}}_{\text{vented}} \;-\; \underbrace{\sum_{c\,:\,\text{zero\_rated}}\;\sum_{u \in U^{\text{abate}}} \Gamma_{u,c,t}}_{\text{biogenic captured}} \Big)$$

with `charged` and `zero_rated` read from `carrier.carbon_charge` (§3.4) and $\Gamma_{u,c,t}$ the
capture C14 (a capture train treats its hosts' flue gas) defines. The first term is what leaves
the stack; the second is the credit for biogenic carbon that did not, and it is the only negative
emission the model can produce. Since $\Gamma$ is $\nu$ times the biogenic CO₂ the treated share
of each host makes, the credit can never exceed what the hosts produced.

**This is equivalent to charging fuel consumption less capture, and better behaved.** C8
forces produced CO₂ to go somewhere, so venting cannot be avoided by not modelling it. What
changes is that capture needs no term of its own (a train takes $\Gamma$ out of the carrier's
balance and the charge falls), and that biomass zero-rating sits in the carrier set rather than in an
accounting rule applied afterwards.

**Carbon cost carries a $10^{-3}$ unit conversion.** Emission
factors are kt/PJ and the carbon price is £/t.

### 5.5 Constraints

**C1 — Duty satisfaction.** Each duty is met in each period, by units eligible for it:

$$\sum_{u \in U_q} z_{u,q,t} = D_{q,t} \qquad \forall q \in Q,\; t \in T$$

Dispatch is per (unit, duty) pair, so a unit sitting in several $U_q$ contributes to each
duty only what it sends there.

**An internal product never appears in C1 (duty satisfaction).** Under D16 a `product` carrier
with `may_export` false presents no duty at all (§3.9), so $Q$ holds no $q$ for it and no unit
is asked to dispatch to one. Its maker's output reaches its consumer through C8 below.

**C2 — Activity limited by available capacity.**

$$z_{u,t} \le a_{u,t}\,\gamma_u\,\alpha_u \qquad \forall u,\, t$$

with $z_{u,t}$ the total of §5.2, so a unit's dispatches to every duty it serves, plus what
it releases to the balance, share one capacity.

**C3 — Capacity transfer between periods.**

$$a_{u,t} = e_{u,t} + \sum_{s \le t} n_{u,s}\,\mathbb{1}[\,s \le t \le s + \ell_{u,s} - 1\,]$$

with $e_{u,t} \equiv 0$ for $u \notin U^0$. An abatement unit expires with its **earliest**
host, not on its own life: its hosts are the rows of `unit_abatement_host` (§3.5.3) and the
window it inherits is the minimum remaining life over them.

**In the slice C3 is two rows**, `C3_incumbent` for units in $U^0$ (capacity available equals
what was built and still stands, plus $e_{u,t}$) and `C3_new` for every other unit (capacity
available equals what was built and still stands). **Every unit's window, an abatement unit's
included, runs on its own `lifetime`**: the earliest-host rule above is not built.

**C4 — Incumbent ageing and early retirement (D11).** Incumbent capacity decays by the
survival function $\eta$, may be retired early against a stranding charge in $\xi$, and the
abatement rule reads `unit_abatement_host` (§3.5.3): an abatement unit **any** of whose hosts is
still standing has not been scrapped, so it attracts no stranding charge, and the remaining life
it inherits is the **minimum** over its hosts. Where the hosts share a vintage the minimum is
that one value, which is the single-host rule this replaces.

C4 has four legs, with $E^0_u$ the incumbent capacity at the start year (§3.10.2) and $U^0$ the set of incumbent units:

$$\text{(a)}\; e_{u,t_0} = E^0_u \quad \forall u \in U^0 \qquad \text{(b)}\; e_{u,t} \le \eta_{u,t}\,E^0_u \quad \forall u \in U^0,\, t \qquad \text{(c)}\; e_{u,t} \le e_{u,t-1} \quad \forall u \in U^0,\, t > t_0 \qquad \text{(d)}\; r_{u,t} \ge \big(\eta_{u,t}E^0_u - e_{u,t}\big) - \big(\eta_{u,t-1}E^0_u - e_{u,t-1}\big) \quad \forall u \in U^0,\, t > t_0$$

Leg (a) anchors the start year: the plant is observed running, so it exists. **Leg (b) is C4b,
forced ageing**: capacity that has reached the end of its life is gone whether the model wants it
or not, and this is the half of D11 that can *force* a replacement. It is also the constraint
A7 (the relaxation ladder, §4.2) relaxes third. Leg (c) forbids resurrection. Leg (d) is the half
that *discourages* early retirement: $r_{u,t}$ picks up the **increment** to the gap between what
age alone would have left standing and what the model kept, so only the deliberate part of a
retirement is charged against $\xi$, and plant that simply died of old age is not billed.

**In the slice C4 is an equality**, $e_{u,t} = \eta_{u,t}E^0_u$ (row `C4`), with no $r_{u,t}$ and
no stranding charge, so legs (c) and (d) are not built. It is mechanism and not driver: C2 is an
inequality, so nothing compels an incumbent to run. The minimum-over-hosts rule is not built
either: an incumbent abatement unit ages on its own `commissioned_year` (§5.3.1).

**C5 — No building in the start year.** $n_{u,t_0} = 0 \;\; \forall u$.

**C6 — Unit stability.** A two-legged ramp limit on how fast a unit's activity may change
between periods. $\sigma$ is measured against deliverable output
$\bar z_{u,t} = a_{u,t}\gamma_u\alpha_u$, not against installed capacity.

**C7 — Known changes.** Announced commitments fix or bound $z_{u,t}$ or $a_{u,t}$.

**C8 — Carrier balance. This is the core change.** For every carrier at every period, at the
premise:

$$\sum_{u \in U} \;\sum_{\theta \,\in\, \Theta_{u,c}} \Big( \mathbb{1}[\theta \neq \texttt{primary\_output}]\, z_{u,t} \;+\; \mathbb{1}[\theta = \texttt{primary\_output}]\, z^{\circ}_{u,t} \Big)\,\iota_{u,c,\theta}
\;+\; \sum_{c'' :\, f(c'') = f(c),\ \hat g(c'') > \hat g(c)} h_{c'' \to c,t} \;-\; \sum_{c' :\, f(c') = f(c),\ \hat g(c') < \hat g(c)} h_{c \to c',t}
\;+\; \sum_{k \in \mathcal{K}} \big(m_{c,k,t} - x_{c,k,t}\big) \;+\; m_{c,t} \;-\; d_{c,t} \;-\; \sum_{u \in U^{\text{abate}}} \Gamma_{u,c,t} \;=\; 0 \qquad \forall c \in \mathcal{C},\, t$$

with $m_{c,k,t} = m_{c,t} = 0$ where `carrier.may_import` is false and $x_{c,k,t} = 0$ where
`carrier.may_export` is false (D16); of the two import terms **exactly one is declared** for a
carrier the flag admits — $m_{c,k,t}$ where a `premise_connection` row carries $c$, $m_{c,t}$
where none does (§5.2) — and $x_{c,k,t} = 0$ where the premise has no connection carrying $c$,
since an export must go onto a network. Both cascade sums are empty where $c$ is not gradeable,
and $d_{c,t} = 0$ where `carrier.may_dispose` is false. **A capture train's `emission_input` rows
are not in the first sum**: they are rates, not coefficients per unit of output (§3.6), and the
train's draw enters as $-\Gamma_{u,c,t}$ from C14 instead. Its other rows, a reboiler's fuel and
the CO₂ A6 derives from it, enter the first sum like any unit's. Every carrier balances, including
electricity: that is what makes onsite generation, CHP and export expressible at all.

**Three things the form settles.** A unit's inputs, co-products and reject heat scale with
its *total* activity — a CHP makes electricity whether its heat went to a duty or to the
steam node. Its primary output enters the balance only for the activity not dispatched to a
duty, so the same PJ of heat cannot both satisfy a duty in C1 and feed another unit here;
$\iota_{u,c^{\star}_u,\,\text{primary\_output}}$ is 1 per output unit by §3.6's definition.
**The inner sum runs over roles, and the indicator is on the role rather than on the
carrier** — $\Theta_{u,c}$ is the set of roles $u$ holds on $c$, usually one. Keying the
sum on $c = c^{\star}_u$ instead would misread every store, whose charge row and discharge row
sit on the same carrier and scale with different activity variables. And $h$ is the cascade
the architecture calls a one-way ordering in the balance: heat may flow down a grade at no
cost, never up, which is what lets a kiln's reject heat at one band be drawn by a heat pump
whose input row sits at a lower one. Cooling runs the other way — sub-zero cooling may flow up
to the chilled-water node, never down — and no $h$ joins a heat carrier to a cooling one.

**An internal product reaches its consumer here, and only here.** Because D16 gives it no duty,
its maker's whole activity enters this balance through $z^{\circ}$ and the downstream unit's
input coefficient draws it out; the node closes and the maker's activity is pinned by the draw.
That is what settles the double-count a downstream product consumer would otherwise raise: with
a duty as well, C1 would require the output to be dispatched and C8 to be released, satisfying
both would count the same tonne twice, and satisfying either alone would fail the other. One
constraint now owns the flow.

**C9 — Infrastructure availability (D7).** A unit whose carrier is unavailable at the premise
in a period cannot run, and where a cap is specified the premise's draw respects it. This
covers `biomethane` as well as hydrogen and CO₂ transport: biomethane's real constraint is a
shared catchment, which D2 forbids modelling per premise.

**In the slice C9 is enforced only as the CO₂ export gate**: an upper bound of zero on $x_{c,t}$ in
every period the premise's cluster (§3.1 `cluster_id`) cannot take the carrier, read from the
`co2_transport` rows of §3.7. A bound and not a constraint row, because the window is a
parameter and the LP has no decision to make about whether a pipeline exists. Hydrogen
import availability and `capacity_limit` are not yet enforced.

**C10 — Grade cascade, heat, drying and cooling.** A unit may serve a graded duty only in its own grade
family and only at or below its output grade in service rank:

$$z_{u,q,t} = 0 \quad \text{where } f\big(c^{\star}_u\big) \neq f\big(\text{carrier}(q)\big) \;\text{ or }\; \omega_{f}\,\text{grade\_out}(u) < \hat g\big(\text{carrier}(q)\big), \qquad h_{c \to c',t} \text{ exists only where } f(c') = f(c),\ \hat g(c') < \hat g(c)$$

with $f$ the duty carrier's family. For heat and drying, $\omega_f = +1$ and the test is the
familiar $\text{grade\_out}(u) < g$; for cooling, $\omega_f = -1$ and it becomes
$\text{grade\_out}(u) > g$ — a chiller whose coldest band is warmer than the duty's cannot
serve it. In practice the first is enforced by **eligibility at load** rather than as a row in
the LP — a unit failing it is not in $U_q$, so the variable is never created — which is why
V19 (no unit eligible beyond its `grade_out`) is a load-scope test. The second is the
declaration set of $h$, so no variable against the cascade exists to relax. Stating both as
constraints keeps §5 complete; implementing them as filters keeps the problem small. **The slice
applies C10 as an eligibility filter** when it builds $U_q$ (`carb3/src/carb3/sets.py`).

**High grade may serve a low-grade duty, never the reverse — and for cooling, cold is high
grade.** A steam boiler at 150–400 °C serves a 120 °C duty; a heat pump capped at 100 °C does
not. A −25 °C brine chiller serves a 7 °C chilled-water duty; a cooling tower does not serve a
freezer store. Stating it as physics rather than as a technology-to-process mapping is what
lets a new unit be added without editing a mapping table. Drying air runs as heat does: a
200 °C gas dryer serves every segment of a spray dryer, and a 100 °C heat-pump dryer the two
lowest only. The cascade has two sides and the
algebra covers both: on the duty side a unit in several $U_q$ serves each through its own
$z_{u,q,t}$, sharing one capacity through C2; on the carrier side $h$ in C8 carries heat down
the heat ladder, drying air down the drying ladder and cooling up the cooling ladder, and
nothing carries any of them the other way or into another family.

**The direction is data, not code.** It is read from `carrier.grade_family` through
$\omega_f$, so an implementation holds one comparison on $\hat g$ rather than a branch per
family. A heat-family `grade_out` compared against a cooling duty's rank is meaningless, and
the family test above is what stops it: without it a boiler with `grade_out` 3 would pass the
heat test against a rank-2 cooling duty, and against a rank-2 drying duty, which it cannot
serve because it makes no hot air.

**The slice branches on the family instead.** Its eligibility filter (`sets.py`) compares
`grade_out` against the duty's rank with a test written per family (cooling the other way round)
and reads no $\omega_f$ from data. The result is the same for the three families that exist; a
new family would need a code change there.

**C11 — Connection capacity.** Per connection, never summed across connections, and over
**connection-indexed flows only** — a delivered fuel arriving at $m_{c,t}$ with no connection
row (§5.2) has no connection to bound and never enters this constraint:

$$P^{\text{peak}}_{k,t} \;\le\; \overline{P}^{\text{imp}}_{k} + w_{k,t} + \sum_{u} \beta_u\,a_{u,t} \qquad \forall k \in \mathcal{K},\, t$$

and export bounded by $\sum_c x_{c,k,t} \le \overline{P}^{\text{exp}}_k$ after conversion to
power. Peak is rebuilt from the solved pathway from `process_load_shape` and a diversity step that
must not be skipped. §5.6 defines the peak factor $\lambda$ it uses; the rest of the method is open
under T23 (complete §5). **The slice does not build C11.**

**$\beta$ is how storage earns its keep here**, and it is the one place a standalone battery
is worth building: it contributes firm capacity linearly, with no dependence on a sizing
ratio, so it needs no hybrid pairing.

**C12 — Siting cap.** Area-bound units are bounded by usable area, each at its own footprint:

$$\sum_{u \in U^{\text{area}}} \mu_u\, a_{u,t} \;\le\; \sum_{k \in \mathcal{K}} A_k \qquad \forall t$$

Without this the LP builds unbounded PV and exports it. This constraint is the reason
`available_area` is the highest-priority missing input.

**The coefficient is per unit, and the sum runs over area-bound units only.** One site-wide
area density applied to every generator would cap a CHP at the footprint of the PV array
that fits on the same roof, which is not a constraint a CHP has. A CHP, an engine or a
boiler house carries no `area_per_capacity` and is outside the sum; PV and solar thermal
carry theirs. Area is summed across connections here, unlike capacity in C11, because roof
and land are one estate however many supplies serve it.

**C13: a cap is not routed through a consumer.** `max_share` (§3.5) bounds a unit's own
dispatch, $z_{u,q,t} \le s_{u,q} D_{q,t}$, and a 0.00 prohibition removes $u$ from $U_q$. Once
units feed each other through the balance (primary output through $z^{\circ}$, reject heat, a
co-product), a consumer can lift a capped unit's output into the very duty it is capped on, one
unit away or several: a gas boiler barred from a process rejects `reject_flue_clean` that
`economiser_flue_condensing` turns back into heat for that process. So each capped unit $k$ gets a **tracer**:
its energy, followed through every unit and energy carrier on the premise, and the cap bounds
the energy of $q$ that came from $k$.

A cap is read **per process**, as `unit_eligibility` states it, and covers the process's
duties in the same carrier family (§3.4 `grade_family`) as $k$'s own output: a heat boiler's
cap reaches the process's heat duties, not its motive power. A 0.00 prohibition is a cap of 0.

For each capped $k$ and period $t$, with $I_w$ and $O_w$ the energy unit $w$ draws and makes per
unit of activity (energy carriers only; a mass carrier carries no tracer), $o_{w,c}$ its net
output of by-product $c$, and $\eta_w = \min(1, O_w/I_w)$:

$$\text{src}_{k,c,t} \;=\; \sum_{w} \zeta^{\text{in}}_{k,w,c,t} + \upsilon_{k,c,t} \qquad \text{(each carrier } c\text{)}$$

$$\text{src}_{k,c,t} = \text{out}_{k,c,t} \;+\; \sum_{w \neq k} \frac{\eta_w\, o_{w,c}}{O_w} \sum_{c'} \zeta^{\text{in}}_{k,w,c',t} \;+\; \sum_{w:\, c^\star_w = c} \zeta^{\text{rel}}_{k,w,t}$$

$$\sum_{q \in Q_w} \zeta^{\text{duty}}_{k,w,q,t} + \zeta^{\text{rel}}_{k,w,t} \;=\; \frac{\eta_w}{O_w} \sum_{c'} \zeta^{\text{in}}_{k,w,c',t} \qquad (w \neq k,\ c^\star_w \text{ an energy carrier})$$

$$z_{k,q,t} + \sum_{w} \zeta^{\text{duty}}_{k,w,q,t} \;\le\; s_{k,q}\, D_{q,t} \qquad \forall (k,q) \text{ capped},\ t$$

where $\text{out}_{k,c,t}$ is $k$'s own output on $c$, **net of its own draw** as C8 sees it,
times the variable C8 scales it by ($z^{\circ}_{k,t}$ for primary output, $z_{k,t}$ otherwise).
Across tracers, the shares of a draw, a duty column, a release and what leaves the site never
exceed the thing itself: $\sum_k \zeta^{\text{in}}_{k,w,c,t} \le |\iota_{w,c}|\, z_{w,t}$,
$\sum_k \zeta^{\text{duty}}_{k,w,q,t} \le z_{w,q,t}$, $\sum_k \zeta^{\text{rel}}_{k,w,t} \le
z^{\circ}_{w,t}$, $\sum_k \upsilon_{k,c,t} \le d_{c,t} + x_{c,t}$.

**What the tracer guarantees.** A unit never creates $k$'s energy ($\eta_w \le 1$): a heat pump's
ambient gain is not credited to $k$, so `heat_pump_ht` making a PJ from 0.524 PJ of $k$'s heat
carries 0.524 PJ of it. Inside a unit, $k$'s energy leaves on every output **in the fixed
proportion the unit makes them**, which is linear because the coefficients are per unit of
activity: a turbine fed by a capped boiler sends that boiler's share into its reject heat too.
There is no hop limit, so a chain or the heat loop in the reference data
(`heat_exchanger_spc_steam` → `heat_lt60` → `heat_pump_lt_reject` → `heat_60_100` →
`heat_pump_ht` → `heat_100_150`) is followed all the way round.

**What the LP still chooses.** Which drawer of a pooled carrier, and which of one unit's duty
columns or its release, carries $k$'s energy. Pooled heat, and a unit's single output stream,
carry no source; the cap holds when some attribution respects it. An export, a disposal or an
uncapped duty therefore absorbs a capped unit's energy rather than barring it. Strict
proportional mixing at a pool would be bilinear and is not used.

**Nothing is built where nothing is traced.** A premise with no capped unit, or none whose
energy another unit draws, gets no tracer variable and no C13 row. A capped unit with no
traced energy reaching its capped duty keeps only its bound on $z_{k,q,t}$. Checked by V35.

**C14: a capture train treats its hosts' flue gas.** A real train treats a flue gas and takes the
same fraction of every CO₂ stream in it. Written directly, "the same fraction of each stream" is a
fraction variable times the streams, which are themselves variables: bilinear. C14 keeps it
linear by treating a **share of each host's activity**. For every train $u \in U^{\text{abate}}$,
host $u'$ and period:

$$\Gamma_{u,c,t} \;\equiv\; \nu_{u,c} \sum_{u' \in H_u} \iota^{\text{gross}}_{u',c,t}\, z^{\text{host}}_{u,u',t} \qquad\qquad z_{u,t} \;=\; 10^{-3} \sum_{c} \Gamma_{u,c,t} \qquad\qquad \sum_{u \,:\, u' \in H_u} z^{\text{host}}_{u,u',t} \;\le\; z_{u',t}$$

$\Gamma_{u,c,t}$, kt/yr, is an expression and not a variable, and C8 on $c$ takes $-\Gamma_{u,c,t}$.
The equality makes the train's activity, Mt of `co2_captured`, the mass it captures. A train in
the model with no rate, or with no host making any of its carriers, has no $z^{\text{host}}$ and
its activity is held at zero.

**A design point left for the owner: credit pumping.** Because a kt of captured biogenic CO₂
earns a credit, a biogenic host whose output may be disposed of could be run harder than its
duties need, purely to make more biogenic CO₂ for its train to capture and be credited for; C14
does not forbid it, and whether the credit should be capped by the host's duty-driven activity
is not settled here.

**The bound is summed over the trains on one host, and that is load-bearing.** Every dry cement
kiln hosts five trains (§3.5.3). A bound per train, $z^{\text{host}}_{u,u',t} \le z_{u',t}$, would
let two trains each treat the whole kiln and capture 180% of its CO₂. Summed, one flue is treated
once. A second train stacked on the residual stream the first vents would need a residual carrier
and is not expressible.

**What it fixes, and what it relaxes.** Within one host the mix is exact: the train treats a
share of that host's activity and takes $\nu_{u,c}$ of every stream that share produces, so the
streams are captured in the host's own proportions by construction. Across hosts it is not: when
a train's capacity binds, the LP may treat one host's flue and not another's, where on a co-fired
line D13 (one primary carrier per unit) has split one physical flue into one unit per fuel. The
relaxation moves no objective: a kt of charged CO₂ captured avoids $10^{-3}\pi_t$, a kt of
biogenic CO₂ captured earns the same as a credit, and the train's costs are per Mt captured
whatever the stream, so only the reported split between hosts can differ, and only in a period
where capacity binds. The per-host split is then an allocation, not a measurement.

**The train's own reboiler is not captured.** A train is never its own host (§3.5.3), so the CO₂
its reboiler burns vents and is charged. COMIT's bundle `ICMKLNMNQ01` applies its one capture
rate to all its fuel CO₂, the CHP's included; that difference is recorded for §10.2's
carrier-equivalent configuration.

**Size.** $\sum_u |H_u| \times |T|$ variables and as many bound rows (one per host and period,
whatever the number of trains), plus $|U^{\text{abate}}| \times |T|$ equalities. No binary, so the
problem stays a linear programme. Checked by V37.

**Non-degeneracy rule.** $p^{\text{exp}}_{c,t} < p^{\text{imp}}_{c,t}$ strictly, per carrier
per period, asserted at load (V21). Equal prices make building and importing exactly
cost-equivalent, and the solver is then free to report either — two identical runs would
disagree on onsite capacity. The deterministic tie-break is lexicographic over
$(\texttt{unit\_id}, \texttt{carrier\_id}, \texttt{role})$ — the §3.6 key, which the pair
stopped being once a store and a fired capture train could hold two rows on one carrier.

**What the slice builds.** C1 (duty satisfaction), C2 (activity limited by available capacity),
C3 (capacity transfer), C4 (incumbent ageing, as an equality), C5 (no building in the start
year) and C8 (carrier balance); C9 (infrastructure availability) as the CO₂ export gate; C10
(the grade cascade) as a filter; C13 (a cap is not routed through a consumer) and C14 (a
capture train treats its hosts' flue gas) in full. **C6 (unit stability), C7 (known changes), C11 (connection
capacity) and C12 (siting cap) are not built.** The notes under each constraint above say where
the slice departs from the form written here. Of the non-degeneracy rule, the price wedge is
asserted by the data validator (`validate_carb3_data.py`), not by the `carb3` load, and the
lexicographic tie-break is not built (§9.3).

### 5.6 The peak factor $\lambda$

**Only the peak factor is defined here. C11 (connection capacity)'s method is not**, and is open
under T23 (complete §5).

Everything upstream is annual energy in PJ/yr, while a connection capacity is instantaneous
power in MW. Where only a schedule is known, mean demand over operating hours follows directly,
from annual energy $E$ in PJ/yr and operating hours $H$ in h/yr:

$$\overline{P} = \frac{E \times 277{,}778}{H}\;[\text{MW}]$$

**A schedule alone gives a mean, and the difference matters.** Treating $\overline{P}$ as the
peak assumes demand is flat whenever the site is open, which no real site is: start-up surges,
batch cycles and non-coincident equipment all push the true maximum above the mean. A
schedule-derived peak is a **lower bound**, and using it unadjusted understates reinforcement
need, which is the dangerous direction. The peak factor $\lambda$ closes the gap:

$$P^{\text{peak}} = \overline{P} \times \lambda, \qquad \lambda \ge 1$$

$\lambda$ is `premise_operating_profile.within_shift_peak_factor` (§3.12): peak divided by mean
demand during operating hours. It is close to 1 for continuous processes and substantially above
it for batch and single-shift operation. Where a site supplies both a schedule and a measured
peak, $\lambda$ is observed rather than assumed, which is the cheap way to build a credible
per-activity default for sites that have only a schedule. §3.13 gives the defaults used where
$\lambda$ and its process-level counterparts are blank, and they are a floor, never a ceiling.

**$\lambda$ is not $\mu_u$** (the area taken per capacity unit, §5.3), **and not $\xi$** (the
stranding factor).

**What remains open under T23.** The method that rebuilds a connection's peak from the solved
pathway: which year it reads (the base year, on §3.1.1's rule, V24 (one measured row per key at the base year), the **diversity step**
(summing per-process peaks assumes every process peaks at the same instant, which overstates the
site maximum, so where §3.14 weekly profiles exist the diversity is observed and where they do not
a per-activity factor is the fallback), per-connection routing, and calibration against the
measured peak at the base year. The archived COMIT-parity baseline's §5.6 sketches these steps;
this section does not restate them. Until they are written, any peak built from mean flow and
$\lambda$ alone is a floor and must be reported as one.

### 5.7 Pre-solve and post-solve checks

Six checks surround the solve, in this order. Check 1 (the admission screen) drops units and
reports each one. Checks 2 and 3 (an unservable duty, a start-year shortfall), like a non-optimal
solve, are **diagnoses, not exceptions**: they are answers about the data and come back as a blocked
premise carrying the reason. Checks 4, 5 and 6 (the row check, a recovery unit built below its
minimum, the capture check) run after a solve and report.

| # | Check | Where | What it does |
|---|---|---|---|
| 1 | **Admission screen** | `load.screen_units` | Applies the §3.2 rule that a unit the model cannot fully cost does not enter $U$. A unit is admitted only if it has `capex`, `lifetime`, `fixed_opex`, `availability_factor` and `capacity_to_activity_factor`; at least one `unit_input_output` row; a `fuel_input` row where its class requires one (a declared `fuel_carrier_id` with no `fuel_input` row fails); and an `import_price` in **every** period for every carrier it consumes that can be imported. A cost minimiser reads a gap as free energy, so a unit failing any leg is dropped and reported once per leg |
| 2 | **Unservable duties** | `sets.diagnose_unservable_duties` | Before the LP is built, names every duty with an empty $U_q$ in a period, by premise and period, together with the units the screen removed |
| 3 | **Start-year shortfall** | `sets.diagnose_start_year_shortfall` | C1 is an equality, C2 caps each unit at its deliverable capacity, and C5 forbids building in the start year, so the incumbents alone must cover every duty in the first period. This is a transportation problem (incumbents supply, duties demand, an edge wherever the unit is in $U_q$, a `max_share` capping its edge), answered exactly by a **maximum flow**, and the **minimum cut** names the smallest group of duties whose demand exceeds what the incumbents able to serve them can deliver. It is a necessary condition only: units that supply an internal product with no duty (D16) also draw on C2 and are not in the flow |
| 4 | **Row check** | `build.check_constraint_rows` | After the solve, multiplies the built matrix by the returned solution and verifies every row independently of the solver, so a carrier node that does not balance is caught even when the solver reports `optimal`. Violations are reported with the row, not raised; in the command-line run a premise with any violation counts as not solved, and the run exits with status 1, as it does for check 6 |
| 5 | **Recovery unit built below its minimum** | `ledger.check_recovery_scale` | After the solve, lists every recovery unit (§3.5) whose new capacity in a period is positive and below its `min_viable_scale`, with the unit, the period, the capacity built and the floor. The screen in A2 (expanding the premise to duties and candidate units) decides only whether the unit is offered, and the problem has no binary to hold a build at zero or at the floor, so this is reported rather than constrained, as §3.5.1 reports a site whose optimal size lands below a credible minimum. Written to `sub_minimum_recovery.parquet` |
| 6 | **Capture check** | `ledger.check_capture` | After the solve, V37 (a capture rate is a fraction of its hosts' streams) legs (c) to (f), read back from the output tables rather than from the build: (c) no train captures more of a carrier than $\nu$ times its hosts' gross production; (d) within one host the captured streams stand in that host's production proportions; (e) the trains on one host treat at most its activity in total; (f) the carbon term equals the charged venting less $10^{-3}\pi_t\sum\Gamma$ on the `zero_rated` carriers. The hosts are read from `unit_abatement_host`, never from the build, so a train counted as its own host is caught. **Leg (d) is a consistency check, not an independent one**: its expected value is built from the host's production as the output tables report it, so it catches a per-host row that disagrees with those tables, not a wrong $\iota^{\text{gross}}$, which would be wrong on both sides. Violations are reported by leg and fail the run, because each is a build defect rather than an answer about the data |

**The per-premise screen sits between check 1 and the build.** A unit check 1 admits may still be
unable to run at a given premise: it draws a carrier the premise can neither import nor make, or it
is a capture train none of whose hosts (§3.5.3) is in the premise's model and makes a carrier it
captures, judged on the hosts' gross production as C14 reads it, or an abatement unit holding no
rate at all. Either is dropped before the LP is built and reported beside check 1's drops, under its
own leg, because the unit is sound and was offered to a site that cannot use it. A capture train's
`emission_input` rows are rates on its hosts' streams, not draws, so they never strand it here; its
hosts do.

**A2's eligibility refusals come before these checks and are not check 1.** A2 (expanding the premise to duties and candidate units) removes a unit
from a process for three reasons that are statements about the premise, not about the unit's
cost: the duty peaks below the unit's `min_duty` (§3.5.1); its `max_share` there is 0.00; or it is
a recovery unit whose source class the premise's incumbents reject less of, at the base year,
than its `min_viable_scale` (§3.5). Each refusal is reported naming the premise, the process, the
unit and the reason. They are kept apart from check 1 because a unit the admission screen drops
could never have run, so dropping it moves no objective, while a refused recovery unit might have
paid.

§10.5 (failure modes and their handling) lists the failures these guard.

---

## 6. Constraint disposition

*Section last updated: 2026-10-01*

**Not yet written.** Which constraints bind in practice, which are reported rather than
enforced, and the "reported comparison, not constraint" pattern used for the national
emissions cap and for minimum viable scale. Until it is, §5.5's notes under each constraint say
which the slice builds, builds in a reduced form, or leaves out.

---

## 7. Emissions accounting

*Section last updated: 2026-12-05*

Emissions have two sources: combustion of a fuel carrier, and process chemistry tied to
physical throughput. Under D15 both are **carriers**, so this section is a readout of the
balance rather than a calculation beside it:

$$\text{direct emissions}_t \;=\; \sum_{c\,:\,\text{charged}} d_{c,t} \;-\; \sum_{c\,:\,\text{zero\_rated}}\;\sum_{u \in U^{\text{abate}}} \Gamma_{u,c,t}$$

the same expression the objective charges (§5.4), which is what stops the reported total and
the costed total from ever drifting apart. The rules below say how the carriers are produced
and who they are attributed to; none of them is a second calculation.

| # | Rule |
|---|---|
| 7.1 | **Two sources, both carriers (D15).** Fuel CO₂ is **produced by** the unit that burns the fuel, never by the unit that consumes the heat that fuel made; its coefficient is derived in §3.6 over $\mathcal{C}^{\text{burn}}_u$, so a unit's **second and later fuels count exactly like its first** — the role a row carries does not change whether its carbon is released. Process CO₂ is produced by the chemistry unit against its mass denominator (D5) and is declared |
| 7.2 | **Non-CO₂ gases** are tracked separately, are **not** carriers, and **CCS never abates them** |
| 7.3 | **Biomass zero-rating is applied before capture** — the split into `co2_fuel_fossil` and `co2_fuel_biogenic` happens at production (§3.6), so capture of a co-fired stream takes both pro rata and the biogenic share returns a **credit**. Net-negative, not zero. Pro rata holds by construction within each host: C14 (a capture train treats its hosts' flue gas) captures $\nu_{u,c}$ of every stream the treated share of a host makes |
| 7.4 | **Direct versus indirect** is a property of the carrier — `carrier.is_indirect` (§3.4) — not a list held in code |
| 7.5 | **Reporting categories** are derived over units. Categories may overlap, and a unit may appear in more than one |
| 7.6 | **Reconciliation, at the base year.** Reported totals reconcile against `premise_measured_emissions` (§3.11) **at the base year** wherever a row exists there. Other years are a reported trend and never a calibration target. A premise with rows but none at the base year is reported `emissions_year_unmatched` and not reconciled (§3.1.1) |
| 7.7 | **Allocation is reporting, and never a second set of books (D14).** A per-carrier intensity — gCO₂e per kWh of CHP electricity — is derived by allocating a generating unit's fuel emissions across its outputs, and the allocation must sum back to that unit's fuel emissions exactly |
| 7.8 | **An indirect carrier is charged on the import, not on consumption.** Where a premise generates some of its own supply, $\sum_u$ consumption exceeds $\sum_k m_{c,k,t}$, and the grid factor applies only to the second |
| 7.9 | **Disposal is where an emission carrier leaves the site.** $d_{c,t}$ on an `emission` carrier is the venting event and is reported as such (§5.2) |
| 7.10 | **Non-energy use is not combustion.** A `NEUOTH` feedstock carrier is consumed as material and carries no combustion emissions (§3.4) |

**What the slice builds.** Rules 7.1, 7.3, 7.4 and 7.9 hold in the `carb3` slice, since they are
the balance itself; the ledger reports disposal and capture but no separate direct total. Rules 7.2 (non-CO₂ gases), 7.5 (reporting categories), 7.6 (reconciliation), 7.7 (allocation)
and 7.8 (an indirect carrier charged on the import) are not built: no code reads `ef_electricity`
or `premise_measured_emissions`, so indirect emissions are neither charged nor reported, and the
ledger allocates nothing (`ledger.py`).

**Two internal role names appear in the slice and in no input table.** A6 (the problem builder)
files each derived fuel-CO₂ coefficient under the role `emission_derived` (`build.A6_ROLE`), so a
derived row is never confused with a declared `emission` row. And the output ledger files a unit's
dispatch to a duty under the pseudo-role `duty_output` (`ledger.DUTY_OUTPUT_ROLE`), because C1
(duty satisfaction) settles that flow and C8 (carrier balance) does not. Neither is a §3.6 role,
and neither may appear in `unit_input_output`.

**The rule that stops double-counting.** Emissions attach to the unit that consumes a
**primary, non-indirect** carrier — gas, coal, biomass, the fuel oils, the works gases. A unit
consuming an **intermediate** carrier — heat at any grade, steam, recovered heat — adds
nothing. The heat was already paid for upstream, and charging it again at the point of use
would double-count every boiler in the stock.

**Grid electricity is not in that list, and the omission is deliberate.** It is `primary` but
`is_indirect`, so it is charged once on the import under §7.8 and never at the unit. Listing
it here — as an earlier statement of this rule did — charges a premise's own PV and CHP output
the grid factor, which is the error §7.8 exists to close.

**Recovered heat is emissions-free, and that is a real result rather than an accounting
trick.** A kiln's reject heat carries no fuel, so a heat pump drawing on it inherits no
emissions; the fuel that made it stays charged to the kiln. This is precisely why heat
recovery abates, and it works only because the rule above is stated rather than assumed.
V22 asserts all four legs.

### 7.7 Per-carrier intensities, and why they are a separate layer (D14)

A site that runs a CHP wants to know what its electricity is worth in gCO₂e per kWh, and so
does anyone reading its output rows. The number is legitimate; taking it from a second
emission factor is not.

**The trap.** Attach a factor to CHP electricity while also charging the CHP's gas under §7.1
and the same molecules are counted twice — once at the burner, once at the socket — and the
site total inflates by whatever the CHP generated. The same error appears in reverse if a
premise's self-generated electricity is charged the grid factor, which is what §7.8 closes.

**The structure.** Two layers, and they must not be added together:

| Layer | What it is | Sums to |
|---|---|---|
| **Accounted** (§7.1) | Emissions charged to the unit burning the fuel. One place, no allocation | The site's reported total. **This is the model's answer** |
| **Allocated** (§7.7) | Each generating unit's accounted emissions divided across the carriers it produces | Exactly its accounted emissions, by construction |

The allocation is therefore a view over the first layer and changes no total. It is what the
objective does **not** read: $Z^{\text{carbon}}_t$ is computed on the accounted layer, so a
change of allocation convention can never change a pathway.

**The convention.** Three are defensible and the choice must be stated in the scenario rather
than assumed:

| Method | Rule | Note |
|---|---|---|
| **Avoided boiler** (CHPQA) | Heat takes the fuel a reference boiler would have burned; the remainder goes to power | The UK convention, and the easiest to defend to a reviewer. **Recommended default** |
| Energy | Pro rata by output energy | Simplest; flatters power, because a kWh of electricity and a kWh of 90 °C water are not equivalent |
| Exergy | Pro rata by output exergy | The most physically honest and the least familiar |

**A premise's electricity then carries a weighted intensity**, not a single one: grid import at
the scenario's grid series, CHP output at its allocated figure, PV at zero. Which source
serves which load is not determined at annual resolution, so the convention is **pro rata by
generation share** — anything finer is precision the model does not have, and stating it is
what stops two implementations disagreeing.

**Rule (the two layers are reported side by side and never summed).** An output row carrying
an allocated intensity also carries the accounted figure it was derived from. V22 asserts the
accounted total; a further leg asserts that every unit's allocation sums back to it.

---

## 8. Output schema

*Section last updated: 2026-10-01*

**Not yet written.** One row per premise per unit per carrier per period, plus the cost and
network roll-ups. Every row carries its evidence tiers, including `mix_evidence_tier` from
A4 (§4.1) and the archetype tier from §3.17.

The slice's parquet tables are described in `carb3/README.md`, under "Output tables". That is a
description of what the slice writes today and not this section's contract.

---

## 9. Performance and scale

*Section last updated: 2026-12-05*

### 9.1 Problem size

**Not yet written.** The per-premise variable and constraint count, computed from the unit,
carrier-flow and storage families. The `carb3` slice already records and prints each premise's
variable and constraint counts and solve time (`build.solve`, written to `run_report.parquet`),
which starts the G1 (single-premise solve) measurement, and its tests hold the counts to a band
derived from the set sizes (`carb3/tests/test_build.py`).

### 9.2 Scale gates

Four gates must be passed, each measured before the work that depends on it is commissioned.

| Gate | Subject | Requirement |
|---|---|---|
| G1 | Single-premise solve | A representative premise solves within a stated wall-clock budget |
| G2 | Batch solve | A representative batch scales linearly under D2's independence |
| G3 | Full stock | The whole Factory-class stock completes within a stated budget |
| **G4** | **Tier A archetype build** | The full coefficient build completes within a stated wall-clock budget, **measured before the data build is commissioned** |

G1–G3 size the per-premise LP. **G4 exists because Tier A is the expensive new thing:**
hourly dispatch per archetype per hybrid sizing ratio is a few hundred archetypes times
roughly twelve hybrid units, so a few thousand hourly optimisations, each far heavier than
one annual LP. Learning that it is unaffordable early costs days; learning it late costs the
data build.

### 9.3 Determinism

Two identical runs must produce identical results. The tie-break key is lexicographic over
$(\texttt{unit\_id}, \texttt{carrier\_id}, \texttt{role})$ — §3.6's own key, and it takes the
role because the pair alone does not order a store's two rows on one carrier, nor a fired
capture train's. An unordered pair of rows is an unordered pair of columns in the LP, which is
exactly what V10 forbids. The price-wedge rule of §5.5 removes the
degeneracy that would otherwise let the solver report either of two equal-cost answers
(V21, the price wedge).

**The slice does not build the tie-break.** `carb3` pins the solver settings (HiGHS, presolve on,
single-threaded, version pinned) so that runs repeat, but it applies no lexicographic order
and leaves degenerate optima visible (`build.SolverSettings`).

---

## 10. Validation

*Section last updated: 2026-12-05*

### 10.1 Scopes

Every test declares a scope: **load** (asserted once when reference data is read),
**premise** (asserted per premise solve), **batch**, or **release**.

### 10.2 The carrier-equivalent configuration

V1b compares this model against the coupled-off R run of §1.1 on the same 1,026 sites. The
comparison is only meaningful in a configuration where the two can agree, and that
configuration is defined here as precisely as §5.4 defines the pre-D11 cost baseline.
**All five conditions hold together:**

1. **One carrier per unit.** Every unit's carrier mix is pinned to a single primary carrier,
   so a unit's identity determines its fuel. **Automatic under D13** (§3.5, §3.6): this
   stopped being a configuration step and became how the library is keyed, so the condition
   now holds in every run rather than only in the comparison one.
2. **No storage.** No unit with `unit_class = storage`, and no hybrid unit.
3. **No onsite generation.** No unit in $U^{\text{gen}}$.
4. **C10, C11 and C12 inactive.** No grade cascade, no connection limit, no siting cap.
5. **No export.** $x_{c,k,t} = 0$ for every carrier, connection and period, so the objective
   carries no negative term.

Under these five conditions the carrier balance reduces to duty satisfaction plus a fuel
price, which is exactly what the R run computes.

**The comparison point.** One run of COMIT on the reference workbook with its cluster,
national-cap and headroom constraint functions switched off, so that each site is solved on
its own. What it produced is frozen — the objective, per-technology capacity by period, and
the cost, energy and emissions tables — with a manifest naming the workbook hash, the R
package commit, the solver version and the switches used. It is never rerun, and it is a
comparison point rather than ground truth: where the two models disagree, the checks that
need no other model — the invariants of §10.3 and §7.6's reconciliation — decide which one
is wrong. The
[COMIT-parity baseline specification](archive/2026-08-19-carb3-site-decarbonisation-implementation.md)
is what the frozen tables are read through; it is not built.

**The mapping.** COMIT's technology rows and this model's units are related through the
lineage table the data migration produces (Group B): every source row has exactly one
disposition — collapsed into a unit with a carrier binding, preserved as a unit, or dropped
with a reason. V1b compares through that table and nothing else, so a row it drops is
absent from both sides and a row it maps is compared unit for unit.

**The duties.** Both sides are run on the same demand in every period. `duty_scale_index`
(§3.8.1) is set so that $D_{q,t}$ equals the demand the R run was given; an empty table
reproduces a run whose demand is flat. The `carb3` command line can read another index file in
place of the reference root's (`--duty-scale-index`).

**What is compared, and how closely.** Objective per site, and energy per carrier per
period summed over the site. Which constraints bind is not compared: no row mapping exists
between the two models, and the R run has neither the price wedge nor the §9.3 tie-break,
so its degenerate choices are legitimately different. The tolerances are placeholders until
the first comparison confirms them:

| Quantity | Tolerance |
|---|---|
| Objective per site | within 0.5 percent |
| Energy per carrier per period, summed over the site | within 1 percent |

Every site outside tolerance is listed with a reason. The list is the deliverable, not a
pass mark.

### 10.3 Tests

| # | Scope | Blocking | Assertion |
|---|---|---|---|
| V1 | release | yes | The coupled-off R run of §10.2 exists, is bounded and optimal, and is frozen with its tables and manifest. Never rerun; a comparison point, not ground truth |
| **V1b** | release | yes | This model reproduces the R run's objective and per-carrier energy on the same 1,026 sites, in the carrier-equivalent configuration of §10.2, through the lineage table and within §10.2's tolerances |
| V2 | load | yes | `capacity_to_activity_factor` and `io_coefficient` round-trip per unit to 1e-6. Its energy-closure leg (§3.6) is an inequality: for a unit not flagged `draws_ambient`, energy out ≤ energy in + 1e-6, counting only `energy` carriers and a cooling output as heat drawn in, since losses are no carrier. It runs in the data validator and again in the `carb3` load, which refuses a breach `unit_makes_energy` |
| V4 | load | yes | Carrier consistency: every unit's declared carriers appear in `unit_input_output`, and profile uncertainty bands order correctly (R1–R3) |
| V5 | premise | yes | Emissions invariants over units, including biomass zero-rating **before** capture |
| V6 | premise | yes | No component of the objective is assumed non-negative — $Z^{\text{exp}}$ is genuinely negative |
| V10 | release | yes | Determinism: two identical runs agree, under the §9.3 tie-break |
| V11 | load | yes | Process sets resolve to exactly one tier per premise |
| V12 | premise | yes | Capacity bounds hold, including the siting cap, whose sum runs over area-bound units only |
| V16 | batch | yes | Connection peak is rebuilt correctly from the solved pathway |
| V17 | premise | yes | Vintage and stranding per unit. An abatement unit inherits the **minimum** remaining life over the hosts named in `unit_abatement_host` (§3.5.3), and strands nothing while any of them stands |
| **V18** | premise | yes | **Carrier balance closes to 1e-6 at every carrier node, every period** |
| **V19** | load | yes | No unit is eligible for a duty beyond its `grade_out` in service rank, nor for a graded duty outside the `grade_family` of its primary output (C10, the grade cascade): no heat or drying unit above its rank, no cooling unit at a band colder than it reaches. Asserted at load, not per premise |
| **V20** | load | yes | Five legs, all on the archetype and hybrid-unit data — see below |
| **V21** | load | yes | The price wedge $p^{\text{exp}} < p^{\text{imp}}$ holds strictly for every carrier and period. It runs in the data validator; the `carb3` load does not assert it |
| **V22** | premise | yes | Emissions attribution closes across a carrier chain — four legs, see below |
| **V23** | load + premise | yes | A4's carrier mix resolves to exactly one tier per unit, tiers are tried in order, and `mix_evidence_tier` appears on every output row |
| **V24** | load + premise | yes | One measured row per key at the base year or a recorded substitution; no duplicate `(key, year)`; the optional entities of §3.1.1's table report rather than reject |
| **V25** | premise | yes | **History is never read.** Adding history rows at years both **before and after** the base year leaves every §5.3 parameter, every constraint coefficient, the solution, **and every reported reconciliation (§7.6)** identical to 1e-9 |
| **V26** | premise | yes | Validity intervals per `(premise_id, process_id)` are disjoint, at least one row is valid at the base year, and A2, A4 and §3.10.2's cohort read touch no row outside it, and no §3.10.2 cohort under a closed interval has a `commissioned_year` after that interval's `valid_to_year` |
| **V27** | load | yes | **Unit fuel identity (D13).** At most one row per unit carries `role = fuel_input`; two is rejected `unit_multi_fuel`. Auxiliary primary inputs — a capture train's electricity — are permitted and are not counted. Units flagged `draws_ambient` are exempt from V2's energy-closure leg and from nothing else |
| **V28** | load + premise | yes | **Process energy.** §3.3.1's `energy_share` sums to 1.00 ± 0.015 for every `(activity, set, vector)`; renormalisation over absent processes preserves that; a premise's sub-metered quantities never exceed its meter for a vector without being reported `submeter_exceeds_meter`; and `energy_evidence_tier` resolves per `(process, carrier)` |
| **V29** | premise | yes | **Disposal and allocation.** $d_{c,t}$ exists only where `carrier.may_dispose`, and every non-zero disposal appears as an output row. Every generating unit's §7.7 allocated emissions sum to its §7.1 accounted emissions to 1e-6, and no reported total adds the two layers together |
| **V30** | premise | yes | **Emissions close through the balance (D15).** Every emission carrier balances to 1e-6 like any other; §7's reported direct total equals the objective's $Z^{\text{carbon}}_t \div \pi_t \times 10^{3}$ exactly; a fuel's derived fossil and biogenic coefficients sum to its factor; and capture of a `zero_rated` carrier returns a **negative** contribution rather than zero |
| **V31** | load | yes | **Role and sign agree (§3.6).** `(unit_id, carrier_id, role)` is unique; `fuel_input`, `aux_input` and `emission_input` carry a negative coefficient and `primary_output`, `coproduct`, `reject` and `emission` a positive one; `emission` and `emission_input` appear on an emission carrier and no other role does. Exactly one `primary_output` per unit with coefficients |
| **V32** | load + premise | yes | **The site boundary is honoured (D16).** (a) connection-indexed $m_{c,k,t}$ and $x_{c,k,t}$ are declared only where `carrier.may_import` / `carrier.may_export` is true **and** a `premise_connection` row carries the carrier; site-level $m_{c,t}$ only where `may_import` is true and **no** connection carries it; nothing of either kind where the flag is false; (b) no `process_duty` row and no `activity_process_duty_profile` row names a `product` carrier whose `may_export` is false; (c) `may_import` and `may_export` are both false on every `emission` and every `intermediate` carrier. Failure names the carrier |
| **V33** | load + premise | yes | **Plant is named one unit at a time.** (a) every `premise_process_unit` row (§3.10.2) names a unit that `unit_eligibility` admits for that process at the premise's activity, the rows of one parent name a unit twice only with different `commissioned_year` values, and `capacity_share` where given is present on every row of that parent and sums to 1 within 1e-6; (b) every `abatement` unit has at least one `unit_abatement_host` row (§3.5.3), each host is a `converter` eligible (§3.7) at one or more of the `(carb3_activity, process_id)` pairs the train is eligible at, and no unit hosts itself; (c) the remaining life used for an abatement unit equals the **minimum** over its hosts. Failure names the unit |
| **V34** | load | yes | **Duties are services at a grade (§3.3, §3.4).** (a) no `activity_process_duty_profile` or `process_duty` row names a `primary` or `emission` carrier, whatever its family — an `OTH` row on `electricity` fails here; (b) every row on a gradeable carrier carries a `grade_rank`, equal to that carrier's own, and no row on a non-gradeable carrier carries one; (c) each family's rows sit on the carrier §3.4's table names for it — `REF` on a cooling band, the five heat families on a heat band, `DRY` on a drying band, `MOT` on `motive_power` — and no row carries `EN`, `NEUOTH` or `HRS`; (d) every gradeable carrier has a `grade_family` of the three, and `grade_rank` is unique within it; (e) a duty row is `DRY` if and only if its carrier is a drying band; (f) a unit is `DRY` if and only if its primary output is a drying band; (g) no `unit_input_output` input row names a drying band, which is what keeps a dryer's output out of C8 (carrier balance); (h) each drying band's `grade_label` is that of the heat band of the same rank. Legs (d) for the family, and (e) to (g), are refused at load as well. Failure names the row |
| **V35** | premise | yes | **A cap is not routed through a consumer (C13, §5.5).** On fixtures where a capped unit's output pays to launder: (a) with C13 off the unit exceeds its share, so the fixture bites; (b) with C13 on, its own dispatch plus its traced energy in the duty stays within $s\,D$; (c) a 0.00 prohibition blocks routing into its own process but not into another; (d) the route through a capped unit's reject heat, into a unit drawing its reject carrier, is closed as well as the $z^{\circ}$ one; (e) a consumer's output carries the capped unit's energy at $\eta_w$, never its ambient gain; (f) the energy follows a consumer's by-products, not only its primary output; (g) an uncapped use (export, disposal, another duty) absorbs it rather than barring the unit; (h) a release with no duty is followed through to the barred duty; (i) output is read net, so a store is never a source; (j) a premise with nothing traced builds no C13 variable or row. Failure names the unit and the duty |
| **V36** | load | yes | **Reject heat by source class (§3.4, §3.5).** (a) every `reject` row lands on a reject source class or on `heat_lt60`, and each class carrier is `intermediate`, not gradeable, `energy`, `may_dispose` true and `may_import` and `may_export` false; (b) every class is made by at least one `reject` row and drawn by at least one recovery unit, except the classes §3.4's table leaves without one, which nothing may draw; (c) a recovery unit draws exactly one class, and unless it takes a work input its `grade_out` is no hotter than the band §3.4 allows for that class; (d) a recovery unit carries a positive `min_viable_scale` stated in PJ/yr of the class it draws. Failure names the unit or the class |
| **V37** | load + premise | yes | **A capture rate is a fraction of its hosts' streams (§3.6, C14).** At load: (a) every `emission_input` row on an `abatement` unit lies in $[-1, 0)$, an `abatement` unit with any coefficient rows holds at least one such rate, and the emission-coefficient band skips exactly those rows and no others; (b) each carrier a train holds a rate on is produced by at least one of its hosts, with fuel CO₂ re-derived from the hosts' burnt `primary`, non-`is_indirect` carriers and their `biogenic_fraction` as A6 does. After the solve (§5.7, check 6): (c) no train captures more of a carrier than $\nu$ times its hosts' gross production; (d) within one host the captured streams stand in that host's production proportions; (e) the trains on one host treat at most its activity in total; (f) the reported biogenic credit equals $10^{-3}\pi_t\sum\Gamma$ on the `zero_rated` carriers. Failure names the train, the carrier and the leg |
| **V38** | load + premise | yes | **The duty scale index resolves to one whole series (§3.8.1).** At load: (a) every row sets exactly one of `carb3_activity` and `premise_id`, an activity resolves against `activity_process_register`, alone or with its `process_id`, and `scale_index` is present and ≥ 0; (b) no key repeats, and every scope carries one row per period and no other; (c) every scope is 1 in the first period. Per premise: (d) each duty's series comes from exactly one rung of §3.8.1, reported as `scale_tier`, and a row with a blank `process_id` reaches no `standing` process; (e) a premise row names a process the premise runs at the base year and that presents a duty; (f) with the table empty, every §5.3 parameter and the solution are identical to 1e-9 to a run in which every duty is flat, and no base-year quantity (existing capacity, the A4 back-solve) moves under any index. Failure names the scope |

**V20's five legs.**

- (a) ψ, β, χ ∈ [0, 1] and ε > 0 for every unit that declares them.
- (b) Every hybrid unit's `unit_bill_of_materials` shares sum to 1 and reconcile to its capex
  and capacity.
- (c) Every hybrid unit's lifetime is levelised over its components — no component lifetime
  exceeds the unit's $L$ without a replacement charge inside the annuity.
- (d) Every unit with `unit_class = storage` that is **named by no hybrid's bill of
  materials** has β set and ψ, χ, ε unset, since standalone storage may only earn through
  C11. "No hybrid parent" is a lookup against §3.5.2, not a flag: `battery_2h` is a
  component of `pv_battery_2h` and is exempt, `thermal_store_steam` is a component of
  nothing and is not.
- (e) Across the hybrid units sharing a pairing, each coefficient is **concave in the sizing
  ratio**. This is what makes LP interpolation between them err on the safe side, and it
  needs at least three ratios per pairing to be meaningful.

**V22's four legs.**

- (a) Total emissions equal the sum over units consuming **primary, non-indirect** carriers
  only, taken over every consuming role rather than `fuel_input` alone. No unit consuming an
  intermediate carrier contributes, and no unit is charged for the electricity or hydrogen it
  draws, both of which are charged on import under §7.8.
- (b) A chain `gas → boiler → heat@150-400C → dryer` books exactly the boiler's fuel, once.
- (c) A recovered-heat leg contributes zero, and the fuel that produced it remains charged to
  the rejecting unit.
- (d) **A secondary fuel is charged like a first fuel.** A unit holding a combustible
  `primary` carrier on `aux_input` — 55 rows do today — books its carbon. A unit holding
  `electricity` on `aux_input` — 30 rows (as of 2026-12-05) — books none.

**V25 runs in both directions, and that is the point.** History must be added at years
**before and after** the base year. A test that only adds older years passes against an
implementation that silently reads `max(data_year)`, which is the most natural wrong thing to
write. Its scope is the whole built problem, not just A3 and A4: the archetype match (§3.17),
§7.6's reconciliation and, once its method is written under T23 (complete §5), C11's peak (§5.6) all read a year.

### 10.4 What each new mechanism is guarded by

```
  MECHANISM                             GUARDED BY        SCOPE
  ─────────────────────────────────────────────────────────────────
  carrier balance closure          ───▶ V18               premise
  grade cascade, both ways (C10)   ───▶ V19               load
  duties are services at a grade   ───▶ V34               load
  drying is a carrier family       ───▶ V34 (e)-(h)       load
  a cap is not routed (C13)        ───▶ V35               premise
  reject heat by source class      ───▶ V36 (a)-(c)       load
  recovery unit minimum size       ───▶ V36 (d)           load
  capture rates on a train         ───▶ V37 (a)-(b)       load
  a train treats its hosts (C14)   ───▶ V37 (c)-(f)       premise
  duty scale index, the table      ───▶ V38 (a)-(c)       load
  duty scale index, resolution     ───▶ V38 (d)-(f)       premise
  archetype coefficients ψ/β/χ/ε   ───▶ V20 (a)           load
  hybrid unit bill of materials    ───▶ V20 (b)           load
  hybrid unit capex levelisation   ───▶ V20 (c)           load
  standalone storage earns only β  ───▶ V20 (d)           load
  hybrid coefficient concavity     ───▶ V20 (e)           load
  emissions attribution (§7)       ───▶ V22               premise
  A4 carrier-mix tiering           ───▶ V23               load+premise
  A7 ladder rungs C10/C11/C12      ───▶ V23 + A7 report   premise
  Tier A build cost                ───▶ G4                release
  export price wedge               ───▶ V21               load
  connection peak (C11)            ───▶ V16               batch
  siting cap (C12)                 ───▶ V12 + V20         premise
  unit vintage / stranding         ───▶ V17               premise
  parity against the R run         ───▶ V1b               release
  the R run exists and is frozen   ───▶ V1                release
  determinism under the tie-break  ───▶ V10               release
  base-year selection (D12)        ───▶ V24               load+premise
  off-vintage carrier substitution ───▶ V24               premise
  history isolation from the model ───▶ V25               premise
  process validity intervals       ───▶ V26               premise
  one primary carrier per unit     ───▶ V27               load
  ambient heat exempt from closure ───▶ V27 + V2          load
  storage and fired capture trains ───▶ V31               load
  process energy shares (§3.3.1)   ───▶ V28               load+premise
  sub-metered process energy       ───▶ V28               premise
  carrier disposal (§5.2)          ───▶ V29               premise
  emissions allocation (§7.7)      ───▶ V29               premise
  fuel CO2 as a carrier (D15)      ───▶ V30 + V18          premise
  biogenic split before capture    ───▶ V30 + V5           premise
  site boundary on the carrier     ───▶ V32               load+premise
  known plant, one row per unit    ───▶ V33               load+premise
  abatement host set and life      ───▶ V33 + V17          premise
  internal product has no duty     ───▶ V32 (b) + V18      premise
  C11 peak selects the base year   ───▶ (none, method open under T23)
  §1.4 label ranges match the spec ───▶ (none, checked by hand)
```

**Two rows carry no guard, and say so rather than hiding it.** §5.6 defines only the peak factor
$\lambda$, so nothing can assert which year C11's peak method reads; that is closed when the method
is written under T23 (complete §5).
And the label ranges in §1.4 have no automated check for this document: `label_families()`
runs only from the interface-doc generator, which is switched off for this specification
while §8 is unwritten, and even where it runs it checks family *presence*, not range values.
Widening a range is a manual step in the same commit as the label.

### 10.5 Failure modes and their handling

| # | Failure | Guarded by | Handling |
|---|---|---|---|
| 1 | Carrier balance leaks — a unit produces a carrier nothing consumes and it silently vanishes | V18 | Premise assertion |
| 2 | A duty has no eligible unit after screening, so the premise is infeasible | A7 ladder | Relaxation in the §4.2 order, reported. The slice has no ladder: it diagnoses the empty set before the build and reports the premise blocked (§5.7, check 2) |
| 3 | A hybrid unit's capex is not levelised over component lifetimes, so C3's capacity window and C4's stranding charge both key on a wrong $L$ | V20 (c) | Load assertion |
| 4 | Export price ≥ import price in a scenario, giving non-reproducible onsite capacity | V21 | Load assertion |
| 5 | A premise matches no archetype | §3.17 `evidence_tier` | Substitution ladder: `fitted` → `substituted` → `default`, recorded on every output row |
| 6 | Heat or cooling grade unset on a process, making C10 (the grade cascade) vacuous so a heat pump can fire a kiln or a cooling tower can serve a freezer store | V19 + V34 | Load assertion, and `grade_rank` is non-nullable wherever the carrier is gradeable (§3.3) |
| 7 | The option-to-unit join is broken in the reference data | `make data-check` | Load-time validator |
| 8 | ε unset on a flexible-load hybrid, so `electrolyser_battery` is strictly dominated by a bare electrolyser and never built | V20 (a) | Load assertion, and ε is non-nullable on flexible-load hybrids (§3.17) |
| 9 | Two years of the same carrier are averaged, or the later one silently wins, so the back-solve runs on a snapshot that never existed. Or a carrier metered on a different vintage is read as absent, and the site's baseline emissions fall | V24 + V25 | Load and premise assertions, plus §3.1.1's substitution ladder |
| 10 | A premise that changed process route mid-history is back-solved as a blend of both routes | V26 | Premise assertion; A2 and A4 read only base-year-valid rows (§3.10) |
| 11 | A carrier a unit produces and nothing consumes cannot balance, so a physically fine premise is infeasible — vented process CO₂ before capture exists, reject heat before a heat pump is built | V18 + V29 | $d_{c,t}$ (§5.2), gated on `carrier_kind`, and reported as a quantity rather than absorbed |
| 12 | A shared multi-fuel unit carries one capex, one lifetime and one eligibility row for fuels that differ in all three, and `max_share` cannot cap one fuel without capping every fuel | V27 | Load assertion; D13 keys the unit per fuel (§3.5) |
| 13 | A CHP's electricity is given its own emission factor on top of its fuel being charged, and the site total inflates by whatever it generated | V29 | §7.7's two layers; the objective reads only the accounted one |
| 14 | A premise generating its own electricity is charged the grid factor on power that never came off the grid | V29 | §7.8 — an indirect carrier is charged on $m_{c,k,t}$, not on consumption |
| 15 | A product a downstream unit consumes is given a duty as well, so C1 (duty satisfaction) and C8 (carrier balance) compete for the same tonne and one of them must fail | V32 (b) + V18 | Load assertion on the duty tables, premise assertion on the node |
| 16 | A capture train is named one host of several, so two thirds of a co-firing kiln's CO₂ has no route to it and the train's life is read off whichever host happened to be named. Or its rates are read as a fixed blend of streams, so the scarcest stream caps it wherever the fuel mix differs from the one the blend was written for; or two trains on one flue each treat all of it | V33 (b) + V17 + V37 | Load assertion on the host table and the rates, premise assertion on the inherited life, C14's summed host bound, and the post-solve capture check (§5.7) |
| 17 | A unit the model cannot fully cost enters $U$, so the optimiser reads the blank as free energy and builds it or burns the fuel at no price | §5.7 admission screen (`make data-report` counts it) | The unit is dropped at load and reported once per failed leg |
| 18 | The incumbent plant cannot cover the start year's duties, so the LP is infeasible with nothing to say which duty failed | §5.7 start-year shortfall | Diagnosed before the LP is built by a maximum flow; the minimum cut names the duties, and the premise is reported blocked |
| 19 | The solver reports `optimal` but a row of the built matrix is violated | §5.7 row check | Reported with the row, independently of the solver |

---

## 11. Phasing

*Section last updated: 2026-09-02*

**Not yet written.** Which capabilities land in which phase, and the exit criteria for each.

---

## 12. Reference map

*Section last updated: 2026-09-02*

**Not yet written.** Where each reference table lives, who owns it, and what validates it.

---

## 13. Worked examples

*Section last updated: 2026-12-05*

Two examples, both written, each a document of its own because each is long enough to be one
and because both are published as test fixtures. They share a thirteen-section structure so
that the same step can be read side by side in either.

| Example | What it exercises |
|---|---|
| [A cement works](2026-08-28-carb3-site-energy-system-worked-example-cement.md) | **The parity case**, on the `carb3` slice's synthetic premise `mvp-cement`, so every figure checks against a run. One chemistry node at the top grade, a mass denominator (D5), two products and an internal one (D16), tier-1 vintage on every incumbent, the kiln switching from coal to gas and the grinder substituting clinker, a CCS train treating its host's flue gas under C14 (a capture train treats its hosts' flue gas) with a biogenic credit, and §10.2's carrier-equivalent configuration, which V1b (reproduce the R run) is meant to compare but whose condition 5 its CO₂ export breaks (open, below). C11 (connection capacity), C12 (siting cap), PV and stranding are described, not solved |
| [A food and drink site](2026-08-28-carb3-site-energy-system-worked-example-food-drink.md) | **The mechanism case.** `IFDLTH`, `IFDSTM`, `IFDDRY`, `IFDREF` and `IFDMOT`: the cross-sector collapse — 84 low-temperature-heat rows across eleven sectors to eight units, of which this dairy reaches seven — a 120 °C duty with boiler, CHP, heat pump and electric resistance competing under C10, a heat pump refused at the 200 °C drying duty, reject heat on its source-class carriers with the chillers' condenser heat and the CHP's exhaust recovered, an existing CHP made visible by §3.16 and producing heat **and** electricity into the carrier balance, PV bounded by C12 while the CHP is not, and an electricity export priced below the import price that stays at zero because the site never has a surplus |

**In the `carb3` slice the dairy's electricity export is not declared at all**: `export_price`
on `electricity` covers six of the seven periods, with no 2021 row, so the slice refuses the
export (`sets.export_windows`) and it is zero because it does not exist, not because the site has
no surplus.

**Cement alone is not sufficient**, and the reason is structural rather than a matter of
taste: cement carries exactly two process codes, `ICMCLK` and `ICM`. There is no `LTH`, no
`STM`, no `DRY` and no `SPC`, so nothing cascades, the candidates differ by *fuel* rather
than by device, no low-grade duty exists to receive reject heat, and CHP appears only fused
inside bundled capture rows. A worked example on a cement works would demonstrate everything
except the mechanism this model exists for.

**Neither example is sufficient alone, and the pair is deliberate.** Between them they cover
both denominators of D5, the first and third tiers of §4.1's carrier-mix ladder, and both
areas of evidence for C12 (a measured survey and a floorspace proxy). Neither exercises
§3.1.1's substitution from the nearest year, tier 2 of §4.1, or a §7.6 reconciliation that
runs: both premises read every carrier at the base year, and neither carries a base-year
measured emissions row. The food and drink
example is milestone M4's exit gate; the cement one is M2's.

**Both documents carry an open-points table**, and four entries are shared between them: the
absence of any per-premise tier over
[`../notes/data/activity_process_energy_share.csv`](../notes/data/activity_process_energy_share.csv);
C8 (carrier balance)'s lack of a disposal route for a carrier nothing consumes; §7's
attribution once electricity is generated on site; and the service carrier a `MOT` or `REF`
duty needs. All four are closed, and the cement example records them so: by §3.10.1
`premise_process_energy`, by the disposal variable $d_{c,t}$ of §5.2, by §7.7 and §7.8, and by
§3.4's service carriers. A fifth shared entry is closed as well: §3.3.1 makes that file the
input that sizes a premise's processes, not the parity target §3.3 once treated it as.

**One point is open, raised by the cement example: §10.2's condition 5 against a tariffed CO₂
export.** Condition 5 (no export) excludes every $x_{c,k,t}$, but the parity premise captures
CO₂ and can only be rid of it through an export at a tariff, a cost and not a revenue (§5.4).
COMIT's capture bundles keep the captured CO₂ inside the technology, so the R run has no
corresponding flow. Until §10.2 says whether a tariffed `co2_captured` export is compatible
with the comparison, V1b (reproduce the R run's objective and per-carrier energy) cannot
compare a premise that captures. No delivery task owns it yet.

**The cement document's product-carrier point is closed by D16.** It recorded that a `product`
carrier consumed by a downstream unit had no route through C8 (carrier balance) that also
satisfied C1 (duty satisfaction) — the kilns' clinker is drawn by the grinder, C1 wanted it
dispatched to a duty, C8 wanted it released to the balance, and doing both counted the same
tonne twice. D16 removes the duty: an internal product is a carrier with `may_import` and
`may_export` both false, it presents no `process_duty` row (§3.9), and it reaches its consumer
through C8 by way of $z^{\circ}$. V32 guards it.

**The two singular-plant points are closed by a pair of child tables.** Both documents recorded
that one field could name only one unit where D13 (one primary carrier per unit) routinely makes
several: §3.10 named a process's installed plant with a single `unit_id`, and `unit` named a
capture train's host with a single field. Neither survived a co-firing kiln, which is several
units with one capture train bolted to the line. §3.10.2 `premise_process_unit` and §3.5.3
`unit_abatement_host` replace them with one row per unit and one row per host; the train inherits
the earliest remaining life over its hosts (C3, capacity transfer; C4, incumbent ageing) and
strands nothing while any host stands. V33 (plant is named one unit at a time) guards both.
