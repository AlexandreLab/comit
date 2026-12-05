# What the MVP does — compared with COMIT, and what parity means

> **Status (2026-12-05):** Partly built: the pre-M2 demonstration slice runs in `carb3/` on three premises (see [note 21](21_mvp_slice_implementation_plan.md)); the full MVP, and the parity comparison against the R run, are not started. This note is the reasoning the build rests on, written before the slice.

The CaRB3 site energy system is specified, and only the pre-M2 demonstration slice is built
([note 21](21_mvp_slice_implementation_plan.md)); the full MVP is not. This note says, for someone deciding
whether the first build is the right cut, **what a minimum viable product (MVP) of it does that
COMIT does not, what it deliberately does not do yet, and what "parity" with COMIT means as a
test rather than a slogan.** It walks two premises through both models so the difference is
concrete. The feature list and the build milestones are in
[18_mvp_feature_prioritisation.md](18_mvp_feature_prioritisation.md); this note is the why,
that one is the what and when. The decisions of 2026-09-08 are stated in full in note 18's "Decisions this note rests on"; the paragraph below repeats them for the reader of this note alone.

Two decisions taken on 2026-09-08 frame everything below. **The build is in Python, for
everything**; nothing in `R/` is wrapped or kept, and the Python stack is the one
[08_python_redesign_approach.md](08_python_redesign_approach.md) recommends: linopy over
HiGHS, xarray for dimensioned data, pandera for table schemas, parquet as the native format.
(As built, `carb3/pyproject.toml` declares `pandera` and `pydantic`, but nothing in `carb3/src/` imports
either: the table schemas are hand-written in `carb3/src/carb3/load.py`.)
**The R model is to be run once more, with its coupling switched off, to produce a comparison point
(not yet done: there are no frozen R tables and no manifest). It is not ground truth.** Its tables are frozen and compared against; the model itself is not
kept on the path.

Companion documents: the
[overview](../specs/2026-08-28-carb3-site-energy-system-overview.md) says why the system is
shaped this way; the
[implementation specification](../specs/2026-08-28-carb3-site-energy-system-implementation.md)
is the normative contract and every `§` reference below points into it; the
[archived baseline specification](../specs/archive/2026-08-19-carb3-site-decarbonisation-implementation.md)
is the frozen document parity is measured against. Notes
[09](09_objective_function.md), [10](10_site_level_pathways.md) and
[13](13_emissions_calculation.md) describe how COMIT behaves today and are the source for the
"through COMIT" halves of the examples.

---

## COMIT today

COMIT solves **one coupled linear programme for the whole of Great Britain**: 16 modelled
sectors, 10 active clusters, and a table of 397 technologies keyed on
*(sector × process × equipment × fuel)*. A site is a row inside a sector, and its energy is
back-derived from its share of the sector's reported emissions
([04](04_site_energy_estimation.md)). Every technology row is a fixed bundle of device and fuel,
so the only lever the model has is to move activity from one row to another. Heat quality is a
suffix in the process code (`LTH`, `HTH`, `STM`, `DRY`) and a technology-to-process mapping
table decides what may serve what. Electricity is a priced fuel with unlimited supply, which is
why onsite generation has to be faked at the grid price and storage is worth nothing
([09](09_objective_function.md)). A national carbon cap, cluster infrastructure and grid
headroom couple every site to every other, and a binary per technology per site turns the LP
into a MILP whenever a minimum hydrogen plant size is set.

## The MVP

The MVP takes **one CaRB3 Factory-class premise at a time** and solves an independent annual
LP for it (D2). The premise's record states what it consumes by carrier and what it produces;
the model expands that into **duties** (a carrier at a grade, §3.9), chooses **units** to meet
them (§3.5), and puts a **carrier balance** between the two (C8). Heat is a set of graded
carriers with a one-way cascade (C10). Onsite generation is an ordinary unit whose output enters
the balance beside imports, export is a real negative cost term, and the connection's import
limit and the roof area bound what can be built (C11, C12). Nothing couples premises, so a
stock run is a batch of independent solves and the national picture is a roll-up afterwards
(S9). The emissions budget is **reported and compared, never enforced**. The problem stays a
pure LP throughout (§5.2).

The MVP is the smallest build that does two things in order: first it **reproduces the frozen
baseline** in a configuration where the two must agree, and then it **demonstrates the one
mechanism the model exists for** on a real site. Storage, and the offline dispatch layer that
gives storage a value (PD1, S0), are deliberately after the MVP.

## Side by side

| Dimension | COMIT today | MVP |
|---|---|---|
| Unit of analysis | Sector × cluster; sites are emissions-share slices | One premise, solved on its own (D2) |
| Baseline energy | Back-derived from the site's share of sector emissions | Supplied per premise by the CaRB3 stock model, by carrier and by year (D4, D12) |
| What the model chooses | One of 397 fixed (device, fuel) technology rows | A unit, and separately the carrier it consumes (§3.5, §3.6) |
| Heat quality | A suffix in the process code plus a mapping table | Graded heat carriers with a one-way cascade (§3.4, C10) |
| Onsite generation | Cannot be expressed; priced at grid rate as a workaround | PV and CHP are ordinary units feeding the carrier balance (C8) |
| Export | None | A negative objective term, bounded by export capacity, priced strictly below import (§5.4, V21) |
| Storage | Worth exactly zero in an annual model | Not in the MVP; arrives later as hybrid units valued offline (PD2, S0) |
| Existing plant | Linear decay of available capacity | Same decay as the MVP fallback tier; ageing with a stranding charge later (D11, C4) |
| Emissions cap | Enforced as a national constraint | Reported and compared against the budget, never constrained (§2.3) |
| Infrastructure | Pipeline and network build-out co-optimised | Exogenous availability and tariff per cluster per period (D7, §3.7) |
| Minimum plant size | A binary per technology per site (MILP) | Eligibility screening before the LP, then reporting; no binaries (§3.5.1, §5.2) |
| Site-specific knowledge | None; sites in a sector are copies | Tiered: known site detail replaces activity defaults, every output row carries its evidence tier (D10) |
| Language and stack | R, golem/Shiny, `ROI`/`highs` | Python, linopy, HiGHS, xarray, pandera, parquet |

---

## Parity, defined

"Parity" here means one comparison, not a proof. The rewrite's dominant risk is silent
divergence: a Python model that runs, looks plausible, and disagrees with the R model by a few
percent for reasons nobody can locate ([08 §1](08_python_redesign_approach.md)). Parity makes
that divergence visible and explainable. It does **not** make the R model right.

The specification writes parity as a two-hop chain: V1, the archived baseline specification
reproduces coupled-off COMIT, then V1b, the live model reproduces that baseline (§1.1, §10.3).
V1 assumed the baseline would be built. With Python for everything it never is, so the chain
collapses to one hop against the R run itself, and the baseline specification stays as the
document that says what those tables mean. That is a specification change and is recorded in
[note 18](18_mvp_feature_prioritisation.md)'s cross-check.

### The comparison point: one R run with coupling off

*Status (2026-12-05): not started. No frozen R-run tables, no manifest and no V1b (the live model reproduces the baseline) test exist; the slice in `carb3/` stands on its own checks (hand-computed arithmetic and `build.check_constraint_rows`, [note 21](21_mvp_slice_implementation_plan.md) section 5.3). Whether the uncoupled R problem is bounded and sensible is likewise unchecked.*

Run COMIT once on the reference workbook with the cluster, national-cap and headroom
constraint functions switched off through its `constraints_to_include` sheet, so that each
site is solved on its own. Freeze what it produces: the objective, the per-technology capacity
by period, and the cost, energy and emissions tables, with a manifest naming the workbook
hash, the R package commit, the solver version and the switches used. **The R model is a
comparison point, not ground truth.** Where the two models disagree, the question is which one
is wrong, and the oracle-free checks below are what answer it.

### V1b: the MVP reproduces the comparison point

Run the MVP in the **carrier-equivalent configuration** (§10.2) on the same 1,026 sites. All
five conditions hold together:

1. **One carrier per unit.** Every unit's carrier mix is pinned to one primary carrier, so a
   unit's identity determines its fuel.
2. **No storage.** No unit with `unit_class = storage`, and no hybrid unit.
3. **No onsite generation.** No unit in the generation set.
4. **C10, C11 and C12 inactive.** No grade cascade, no connection limit, no siting cap.
5. **No export.** Export is zero for every carrier, connection and period, so the objective
   carries no negative term.

Under these conditions the carrier balance collapses to duty satisfaction plus a fuel price,
which is exactly what the R run computes. V1b asserts that the MVP reproduces the comparison
point's objective and per-carrier energy on those sites (§10.3). COMIT's technology rows are
mapped to the MVP's units and carrier bindings through the lineage table the data migration
produces, one disposition per source row, so the two sets of numbers are comparable at all.

### What is compared, and at what tolerance

Tolerances apply to the quantities an LP determines uniquely, and are **not** applied cell by
cell. Per-site fuel splits and build timing can be degenerate, meaning several solutions are
cost-equivalent and the solver may legitimately pick a different one on a different machine
([08 §4](08_python_redesign_approach.md), §9.3). The price wedge and the lexicographic
tie-break (§5.5, §9.3) remove most of that degeneracy in the MVP, but the R run has neither,
so the comparison has to be robust to it. The placeholder tolerances, confirmed at the first
milestone, are:

| Quantity | Tolerance |
|---|---|
| Objective per site | within 0.5 percent |
| Energy per carrier per period, summed over the site | within 1 percent |
| Which constraints bind | not compared; no row mapping exists between the two models |

Every site outside tolerance is listed with the reason, and the list is the deliverable of the
gate rather than a pass mark.

### What stands beside the comparison

The comparison catches drift from COMIT. It cannot say whether COMIT was right. Four checks
that need no other model carry that weight, and they are Must features that land before the
comparison runs:

- **Analytical fixtures.** Tiny scenarios whose least-cost answer is computed by hand,
  starting from the linopy proof-of-concept's objective of 1425 and adding one with a carrier
  balance, a graded duty and an export.
- **Constraint-row satisfaction.** After every solve, multiply the built constraint matrix by
  the returned solution and check every row, independently of the solver.
- **Metamorphic relations.** Scale all costs and the objective scales; tighten the carbon
  price and emissions do not rise; make one unit strictly dominant and it is built wherever
  eligible.
- **Base-year reconciliation.** The back-solved baseline reproduces the premise's metered
  energy by carrier, and its emissions match the measured figure where one exists (§7.6).

The committed coupled COMIT run under `outputs/` is a bounded sanity check on aggregate
totals only. Coupling changes the answer by design, so it is never a parity target.

---

## Worked example A — a food and drink site (the mechanism case)

**All figures in this example are illustrative** and chosen only to make the mechanics
visible. The real, recomputed example is delivery task T16 (the food and drink worked example) and now exists in §13 of the
implementation specification, re-solved on the data (see the
[food and drink worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md)).

### The site

A dairy in the CaRB3 activity *Food and drink*. Its CaRB3 record carries: the activity, energy
by carrier for the base year, physical throughput, one electricity connection with an import
limit, a gas connection, and an available roof area.

| Input | Illustrative value |
|---|---|
| Natural gas | 0.30 PJ/yr, one connection |
| Electricity | 0.06 PJ/yr, one connection, import limit 4 MW, export limit 2 MW |
| Roof area | 12,000 m² |
| Processes at the site | `IFDLTH` hot water, `IFDDRY` spray drying, `IFDREF` refrigeration, `IFDMOT` motors |

### Through COMIT

The dairy is not a thing COMIT can see. It is a fraction of the Food and drink sector's
low-temperature heat process, and that process is served by **eight technology rows that
differ only by fuel**. The model may move activity from the gas-boiler row to the hydrogen-boiler
row or the electric-boiler row, and to a heat-pump row if the mapping table lists one; the
heat pump's coefficient is the same flat figure used for steam, which the architecture document
records as physically wrong. If the real dairy already runs a CHP, COMIT cannot know it and
cannot build one either, because a CHP produces electricity and electricity is a fuel with no
balance. PV is impossible for the same reason. Whether the dairy decarbonises at all is decided
by the national cap and by whether its cluster gets hydrogen; the dairy's own roof and
connection play no part.

### Through the MVP

**S1 ingest.** The record is validated, its activity checked against the 55 Factory-class
activities, its base year resolved, and it is assigned to the nearest in-scope cluster.

**S2 expand to duties and candidate units.** The activity's default process set and duty
profile (§3.2, §3.3) turn the metered energy into duties, and `unit_eligibility` (§3.5.1)
names the units that may serve each one.

| Duty | Carrier and grade | Candidate units (illustrative) |
|---|---|---|
| Hot water for cleaning and pasteurising | `heat@60-150C` | gas boiler · electric resistance · heat pump · CHP |
| Spray drying | `heat@150-400C` | gas burner · electric heater · CHP (steam side) |
| Refrigeration | `electricity` into a `REF` duty | electric chiller |
| Motors and pumps | `electricity` into a `MOT` duty | electric motor |
| Supply-side candidates | produce carriers, serve no duty directly | rooftop PV · grid import · export |

**S3, S4 baseline.** Gas is allocated to the two heat carriers and electricity to the two
electrical duties; the implied incumbent capacity is back-solved with the carrier-mix rule
(§4.1) and tagged `mix_evidence_tier = activity_default` because the site supplied no process
detail.

**S6, S7 solve.** The LP minimises present-value cost over the horizon subject to duty
satisfaction (C1), capacity (C2, C3), the carrier balance at every carrier node (C8),
infrastructure availability (C9), the grade cascade (C10) and the roof cap (C12). What the
balance lets happen, and COMIT could not:

- **The heat pump may serve hot water and is refused for drying.** Its output grade is
  `heat@60-150C` (notation for a heat band; the data's carriers are `heat_lt60`, `heat_60_100`,
  `heat_100_150` and `heat_150_400`). As built (note 25), a drying duty sits on a `drying_*`
  carrier that only dryers make, so a heat pump, which makes a heat carrier, is refused for
  drying by carrier family, not by a mapping table and not by the grade comparison.
- **A CHP produces two carriers at once.** Its `unit_input_output` rows consume gas and produce
  heat and electricity; the electricity offsets imports, and any surplus is exported at a
  price strictly below the import price (V21), so the model cannot arbitrage it.
- **PV is bounded by the roof.** C12 caps generation capacity at the area times the configured
  power density, so the LP cannot build unbounded PV and export it.
- **Electrification is checked against the connection.** The MVP reports whether the
  electrified peak exceeds the 4 MW import limit; costing a reinforcement (C11 with the
  reinforcement variable) is a later feature.

**S8 output.** One row per unit per carrier per period, each carrying its evidence tiers. An
illustrative slice for the hot-water duty in one period:

| Unit | Carrier | Flow | Evidence |
|---|---|---|---|
| gas boiler | gas in, `heat@60-150C` out | 0.10 PJ | `activity_default` |
| heat pump | electricity in, `heat@60-150C` out | 0.12 PJ heat from 0.04 PJ electricity | `activity_default` |
| rooftop PV | `electricity` out | 0.02 PJ | area tier `fallback` if the roof came from a per-activity fraction |

**Where emissions attach.** The boiler's gas is charged to the boiler because it consumes the
primary carrier (§7.1); the heat pump carries no direct emissions; the electricity it draws is
an indirect emission of the imported carrier, and self-consumed PV displaces that import. The
heat carrier itself never carries emissions, so nothing is double-counted (V22).

**S9 roll-up.** The dairy's rows are summed with every other premise's; the national total is
compared with ECUK and the inventory and with the emissions budget, and the comparison is a
reported number rather than a constraint.

---

## Worked example B — a cement works (the parity case)

This is the example the frozen archived worked example already walks, and delivery task T10
has rewritten it for the live specification, re-solved on `mvp-cement` (see the
[cement worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md)). It exercises everything the model **must not get
wrong** rather than the new mechanism, which is why it is the parity site.

- **The duty is a mass**, 0.85 Mt of clinker in the archived example, not an energy quantity
  (D5), and the emissions factor is kilotonnes of CO₂ per megatonne of product.
- **The kiln is a chemistry unit**, node-keyed on `ICMCLK`, not a member of a duty family.
- **A CCS train is a separate unit.** It consumes the kiln's CO₂ carriers, names its host
  kiln units one row each in `unit_abatement_host` (§3.5.3), inherits the earliest remaining
  life among them and strands nothing while any host stands (C4, V17).
- **Run in the carrier-equivalent configuration**, one carrier per unit, no generation, no
  export, no cascade, the cement works' problem is duty satisfaction plus fuel prices, and V1b
  compares its objective and per-carrier energy with the R run's.

Cement carries exactly two process codes, `ICMCLK` and `ICM`, so there is nothing at a
low grade and nothing to cascade. That is why the specification says **cement alone is not
sufficient** (§13) and the MVP's exit is the food and drink example, not this one.

---

## What the MVP gives up relative to COMIT

Each item names its category in [note 18](18_mvp_feature_prioritisation.md).

- **Cluster and national coupling.** No shared hydrogen pipeline or CO₂ network is sized by
  the model; availability and tariff arrive as a scenario (D7). *Won't*, by design decision.
- **Cap enforcement.** A scenario can overshoot the budget, and the roll-up says so. *Won't*.
- **The Shiny interface.** Not ported. The MVP is a package with a command-line entry point.
  *Won't* for the MVP.
- **Minimum hydrogen plant size as a hard constraint.** Replaced by eligibility screening and
  reporting, so no MILP. *Must*, in its new form.

## What the MVP defers relative to the specification

- **Storage value.** Hybrid units and the offline Tier A dispatch layer that produces
  ψ, β, χ and ε (PD1, PD2, S0). Hybrid units on default-tier coefficients are *Should*; the
  full Tier A build is *Could*, gated on the G4 wall-clock budget.
- **Waste heat recovery.** Needs the reject-heat coefficients (data-migration B5) before the
  cascade has anything to cascade. *Should*, first after MVP exit. Phase 1 is built (three
  recovery units, [note 23](23_reject_heat_recovery_plan.md) section 10); phase 2 (the 34
  process-exhaust rows) is open.
- **Connection reinforcement.** C11's peak rebuild (§5.6, unwritten) and the reinforcement
  variable. *Should*.
- **Plant ageing in full.** The stranding charge and early-retirement variable (D11, C4); the
  MVP keeps only the fallback tier, which is COMIT's linear decay. *Should*.
- **Measured history.** The base-year substitution ladder and history isolation (D12, V24–V26).
  *Should*.
- **Declared forward process switch** (T24), unit stability and known changes (C6, C7).
  *Could*.

Two constraints the slice added are in no sentence of this note: C13 (a cap is not routed
through a consumer) and C14 (a capture train treats its hosts' flue gas); see
[note 21](21_mvp_slice_implementation_plan.md) and [note 24](24_ccs_per_stream_capture_plan.md).

---

## Sources

- Implementation specification §1.1, §1.2, §2.1–§2.3, §3.1–§3.9, §5.2, §5.4, §5.5, §7, §9.3,
  §10.2, §10.3, §13.
- Overview document, "Why it is built this way" and "Programme decisions".
- Architecture document, "Three layers, one balance" and "Hybrid units".
- Notes [04](04_site_energy_estimation.md), [08](08_python_redesign_approach.md),
  [09](09_objective_function.md), [13](13_emissions_calculation.md) for COMIT's current
  behaviour.
