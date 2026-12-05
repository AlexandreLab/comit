# The pre-M2 demonstration slice — implementation plan

> **Status (2026-12-05):** Built 2026-09-19 to 2026-09-20 (first commit 0f9ed6a), all fourteen tasks T1 to T14 (section 11) done; the slice solves `mvp-minimal`, `mvp-dairy` and `mvp-cement` (`carb3/README.md` has the current objectives). Read as a plan written before the build: counts, line numbers and the stack description below are as at 2026-09-19 to 2026-09-20 unless a "now" note says otherwise.

*Written 2026-09-18, revised 2026-09-19 after `/plan-eng-review`, and again 2026-09-20
once the cement premise actually ran. Plans the first Python build of the CaRB3 site energy
system: a running least-cost model over three synthetic premises, on the real reference
tables.*

This note plans **code**, not specification. The specification it builds against is the
live [implementation spec](../specs/2026-08-28-carb3-site-energy-system-implementation.md)
§5, and the feature and milestone vocabulary is
[note 18](18_mvp_feature_prioritisation.md)'s. Nothing here proposes a specification change,
with one exception recorded in §6.4.

> **Revised after review.** The first draft dropped the disposal variable $d_{c,t}$ and
> charged carbon on fuel. Both were wrong, and together they made the slice unsolvable at
> both example premises. §2 and §4 below are rewritten. The review's full finding list is in
> the report at the foot of this file.
>
> **Revised again, 2026-09-20, after contact with the cement premise.** Two more things
> were wrong and each stopped `mvp-cement` solving on its own. §3.3's minimal A2 read two
> tables and needed three: the duty profile carries no mass carrier, so 1.13 Mt of cement
> arrived as 1.13 PJ of motive power, and §3.1.2 had already said the duty comes from
> `premise_throughput`. And §2.2 dropped $x_{c,k,t}$, which pinned `co2_captured` to zero
> and made every capture train unbuildable — the cement works' whole decarbonisation
> option. §2.2, §2.3, §3.1, §3.3, §3.4, §9 and §11 are amended and §4.4 is new.

---

## 1. What this is, and why it is not M2

[Note 18](18_mvp_feature_prioritisation.md) defines the MVP as features `MF-01`–`MF-80`
under MoSCoW, delivered across milestones M0–M6. The build planned here maps onto **M2
(walking skeleton, trusted solve)** but sits deliberately *below* its exit gate.

M2 exits on: the cement fixture (`MF-22`) matching its expected tables within the `MF-58`
tolerances; V10 (determinism) passing on two machines; V29 (every emission carrier balances)
and V30 (the fossil/biogenic split before capture) green; and `G1` (single-premise wall clock)
measured and recorded. That is a demanding first build — it asks for a trustworthy answer
before anything has produced an answer at all.

This slice asks for less: **a model that solves, over three premises, and whose answer can be
checked by hand.** It is the rung below M2, and M2's gate is what it hands off to.

| | This slice | M2 |
|---|---|---|
| Premises | Three, synthetic | One, the cement fixture |
| Answer trusted to | Hand-computed arithmetic, plus a post-solve constraint-row check | `MF-58` tolerances against `MF-22`'s expected tables |
| Determinism | Not addressed; degenerate optima left visible | V10 on two machines, tie-break as a second-objective solve |
| Emissions | Carbon priced on disposal; no attribution layer, no evidence tiers | `MF-52`, `MF-53`, `MF-79`, `MF-80`; V29 and V30 |
| On-site generation | None, though nothing enforces it (item 52) | CHP, PV, export |
| Export | `co2_captured` only, where a connection and a price exist | Every `may_export` carrier |

**Three premises rather than M2's one is a breadth gain, not a depth gain.** Once one premise
solves, a second is a loop rather than a structure. It is in scope because the demonstration
this slice exists to give is *comparative*, and one site cannot be comparative.

---

## 2. The model — §5 with terms switched off

Every symbol below is the live spec's §5. Nothing is invented for this slice; features are
removed, never added.

### 2.1 Objective

$$\min \; Z = \sum_{t} \delta_t \big( Z^{\text{capex}}_t + Z^{\text{opex}}_t + Z^{\text{fuel}}_t + Z^{\text{carbon}}_t \big)$$

(The table below also takes $Z^{\text{exp}}$ in, narrowly, so five of the spec's eight objective terms are in the slice; `COST_TERMS` in `carb3/src/carb3/ledger.py` lists five. The formula as first written omits it.)

with $\delta_t$ the present-value factor at the `discount_rate` of 0.035 held in
`scenario_parameters.csv`, and capex annuitised over each unit's `lifetime`.

**$\delta_t$ aggregates over each period's own span, which is not constant.** See §6.4.

| §5.4 term | In this slice | Why |
|---|---|---|
| $Z^{\text{capex}}$ | **In**, annuitised | Investment is the decision being demonstrated |
| $Z^{\text{opex}}$ | **In** | `unit.fixed_opex`, present for every admitted unit |
| $Z^{\text{fuel}}$ | **In** | `import_price` by carrier and period, for the five carriers that have one (§3.1) |
| $Z^{\text{carbon}}$ | **In**, charged on **disposal**, per §5.4 as written | The only dynamic input in the dataset; see §4 |
| $Z^{\text{infra}}$ | Out | No reinforcement variable; C11 (connection capacity) is out |
| $Z^{\text{net}}$ | Out | Tariffs are a refinement on a cost already dominated by carbon |
| $Z^{\text{exp}}$ | **In**, narrowly | Captured CO₂ has to leave, and exporting it is a **cost**. See §2.2 |
| $Z^{\text{strand}}$ | Out | No early retirement, so nothing strands |

**Carbon is charged on venting, not on fuel.** $Z^{\text{carbon}}_t$ reads $d_{c,t}$ over
carriers where `carrier.carbon_charge` is `charged`, less the biogenic credit, exactly as
§5.4 writes it. The first draft charged it on fuel consumed and claimed equivalence. That
claim was false on three counts: the spec's subtrahend is the **`zero_rated` credit**, not a
capture credit, and `biomethane`, `solid_biomass`, `wood_pellets` and `organic_waste` all
carry `biogenic_fraction` 1.0; process CO₂ reaches the objective through `co2_process`, which
fuel-charging cannot produce and which is the majority of a cement kiln's emissions; and
`electricity` is `is_indirect`, so it is never disposed of on site and its carbon belongs to
the §7.7 allocation layer rather than to the objective.

### 2.2 Decision variables

| §5.2 variable | In this slice | Why |
|---|---|---|
| $n_{u,t}$ new capacity built | **In** | The investment decision. Bounded to zero before `earliest_year` (§3.1) |
| $a_{u,t}$ capacity available | **In** | Bounds dispatch through C2 |
| $z_{u,q,t}$ activity dispatched to duty | **In** | Duty-indexed, per §5.2 — one boiler in several $U_q$ must not be credited twice |
| $e_{u,t}$ surviving incumbent capacity | **In** | Carries D11 (existing plant has an age). Mechanism only; see §4.3 |
| $m_{c,t}$ / $m_{c,k,t}$ import | **In** | Site-level for delivered fuels, connection-indexed for networked carriers, per D16 (the site boundary on the carrier) |
| $d_{c,t}$ **disposal** | **In** | **Restored after review.** Without it C8 has no sink and the model cannot solve; see below |
| $h_{c \to c',t}$ heat cascaded | Out | C10 (heat grade cascade) is enforced by eligibility instead — see §6.2 |
| $z^{\circ}_{u,t}$ undispatched primary output | **In**, for carriers with no duty, and (from 2026-10-01) for duty units whose output another unit draws | `mvp-cement`'s kilns make `clinker` and `ccs_amine` makes `co2_captured`; neither carries a duty, so neither had an activity variable. `heat_pump_ht` draws `heat_60_100`, which only duty units make, so it had no source in C8 (carrier balance) until those units could release to it |
| $r_{u,t}$ early retirement | Out | Retirement is by survival function only |
| $x_{c,t}$ export | **In**, narrowly | Restored 2026-09-20. Without it no capture train can ever be built; see below. Site-level, for the same reason $m_{c,t}$ is |
| $w_{k,t}$ reinforcement | Out | C11 out |

**Why $d_{c,t}$ is not optional.** `unit_input_output.csv` carried **59 rows with
`role = reject`**, from 59 distinct units, every one of them into `heat_lt60` (as at
2026-09-19; now 62 `reject` rows from 62 units, 34 on `heat_lt60` and 28 on five source-class
reject carriers, see [note 23](23_reject_heat_recovery_plan.md) section 10).
`carrier.csv` makes `heat_lt60` an `intermediate` at `grade_rank` 1, `may_dispose` TRUE,
`may_import` FALSE — and exactly one unit in the whole table consumes it,
`heat_pump_lt_reject`. Grade 1 is the bottom, so there is nothing to cascade *to*. With no
disposal variable, C8 at that node forces every fuel-fired low-temperature-heat boiler to
zero unless a reject heat pump is co-built in fixed proportion, which is a physical coupling
that does not exist. The same holds for `co2_process`: 34 producing units, two consumers
(`ccs_amine`, `tgr_blast_furnace_coke`), so a cement kiln cannot run without a capture train
and `mvp-cement` is infeasible rather than unchanged.

**It is gated on `carrier_kind`, and the gate is the whole safety argument** (§5.2).
`intermediate` and `emission` carriers may be disposed of; `primary` and `product` may not.
Otherwise the model could import gas and dump it.

**Restoring $d_{c,t}$ pulls `MF-77` and `MF-78` forward from M2.** Emission carriers, the
derived fuel-CO₂ coefficients and the fossil/biogenic split are now in scope. This is the
largest single change the review made to the slice's size, and it is not optional.

**Why $x_{c,t}$ is not optional either.** `co2_captured` appears exactly once in
`unit_input_output.csv`, as `ccs_amine`'s `primary_output`, and **nothing consumes it**. It
is `carrier_kind` `product`, so the §5.2 disposal gate above forbids disposing of it — and
rightly, since a model that could dump captured CO₂ would capture it for nothing. Its
`may_export` is TRUE and the first draft of this slice dropped the export variable, so C8
pinned that node, and with it every capture train, to **zero however cheap it was**. The
cement premise's whole decarbonisation option was unreachable, and `ccs_amine`'s
`earliest_year` 2035 was untestable because it gated a unit that could never be built. That
was [note 20](20_reference_data_open_questions.md) item 53.

The variable is declared narrowly, on three tests, each of which closes a hole:

| Test | Source | What it stops |
|---|---|---|
| `carrier.may_export` is TRUE | §3.4 | Exporting a carrier the site may not sell |
| A `premise_connection` row carries the carrier | §3.1.3, §5.2 | "Leaving the site means going onto a network" |
| A complete price series covers **every** period | §3.8 | An unpriced export is **free disposal**, and §5.2 forbids disposing of a `primary` carrier at all |

The third is the one that bites today. `export_price` covers `electricity` at six of the
seven periods and **not 2021**, which is `heavy_fuel_oil`'s single `import_price` row one
table away — the partial case that looks present until it is indexed. So electricity export
is refused at all three premises and reported, rather than becoming a sink a CHP could
overbuild into.

**Exporting CO₂ costs money; it does not earn it.** §5.4 writes $Z^{\text{exp}}$ as a
revenue entering with a negative sign, and captured CO₂ inverts that: the site pays a
transport-and-storage tariff. §3.7 already has the column for it, `unit_tariff`, and it is
**blank on all 63 `co2_transport` rows**, as is `capacity_limit`; there is no `export_price`
for `co2_captured` either. `scenario_parameters.csv` therefore carries a new, clearly
synthetic `co2_transport_tariff` — £40/t flat, from the reported Track-1 cluster expectation
at start of operations — and §4.4 reports the sensitivity, because the number is an
assumption and the reader needs to know how much the answer leans on it. The unit cost of an
export is $\tau_{c,t} - p^{\text{exp}}_{c,t}$, so the term carries whichever sign the data
gives it.

**What leaves through the pipe is not vented, and so is not charged.** Carbon is charged on
$d_{c,t}$ (§5.4) and on nothing else. Getting that wrong inverts the result — it would make
capture pay the carbon price twice, or not at all — so it is asserted algebraically at every
CO₂ node rather than inferred from a total: production splits into what the train draws and
what is vented, and only the vented half carries a charge.

### 2.3 Constraints

| §5.5 constraint | In this slice | Why |
|---|---|---|
| C1 duty satisfaction | **In** | The model's purpose. Carries the `max_share` upper bound (§3.1) |
| C2 activity limited by available capacity | **In** | What makes the LP split across units rather than picking one |
| C3 capacity transfer between periods | **In** | What makes it a pathway rather than seven independent years |
| C4 incumbent ageing | **In**, fallback tier only | `MF-43`. Mechanism only — it binds on nothing in this slice; see §4.3 |
| C5 no building in the start year | **In** | One line; prevents the base year absorbing the whole pathway |
| C8 carrier balance | **In** | "The core change"; every carrier node, every period, with the disposal term |
| C10 heat grade cascade | **In**, via eligibility | Without it the gas boiler and the heat pump never contend; see §6.2 |
| C6 unit stability | Out | `MF-51`, a Could, deferred by note 18's temporal-coverage review |
| C7 known changes | Out | No announced commitments in synthetic premises |
| C9 infrastructure availability | **Partly in** | For the export of CO₂ only, as a bound of zero on $x_{c,t}$. Real, sourced data, and better evidence than the `earliest_year` column; see below |
| C11 connection capacity | Out | Needs the §5.6 peak rebuild, which is a milestone of its own |
| C12 siting cap | Out | Exists because PV is otherwise unbounded; no area-bound units in scope |

*Since written:* two constraints were added to the slice that this inventory does not list. C13 (a cap is not routed through a consumer) is built in `carb3/src/carb3/build.py`, and C14 (a capture train treats its hosts' flue gas) is built there too, per [note 24](24_ccs_per_stream_capture_plan.md). The slice therefore has nine of the spec's fourteen constraints.

**C9 is partly in, and it is the better-sourced gate.** `infrastructure_scenario.csv`
carries 63 `co2_transport` rows across nine clusters: **four turn available at 2030 —
`teesside`, `humber`, `humber2`, `mersey` — and five never do.** That is a real statement,
with provenance, about when a premise can send CO₂ anywhere, and it is stronger evidence
than `unit_eligibility.earliest_year`, which says only that a technology exists. Both are
now applied. At `mvp-cement`, which sits at `humber`, C9 opens at 2030 and `earliest_year`
2035 binds first; at a premise in `grangemouth` or `south_wales` the export window never
opens at all and the variable is bounded to zero throughout, which is the honest answer for
a site with no pipeline.

**`earliest_year` had to be taught to reach a unit with no duty.** The column is keyed by
duty and every capture train sits in no $U_q$, so `ccs_amine`'s 2035 row — the only
`earliest_year` in the table that gates a train at a premise that can host one — reached
nothing. Nothing else about C9 is in: no `capacity_limit`, because §3.7 leaves it blank on
every one of those 63 rows, and no hydrogen or `grid_headroom` gating.

**The problem is a pure LP and must stay one.** No binaries, per §5.2. Minimum viable scale
is handled by the `min_duty` screen at load (§3.1), never by a fixed-charge binary.

---

## 3. The data — real reference tables, synthetic premises

The reference side is **read, not written**. The premise side is synthetic. This split is
what the slice exists to test: whether the reference tables built over the last month are
actually sufficient to construct a problem.

### 3.1 Read from a configurable reference root, default `docs/notes/data/`

The root is a parameter with a documented default resolved from the repo root, never a path
literal and never relative to the caller's working directory. **CLAUDE.md's line "COMIT never
reads it" is corrected in the same commit**: the directory is now an input to `carb3`.

| Table | Rows | What the model takes from it |
|---|---|---|
| `carrier.csv` | 44 (now 57) | `carrier_kind`, `grade_rank`, `may_import`, `may_dispose`, `is_indirect`, `biogenic_fraction`, `carbon_charge` |
| `unit.csv` | 137 (now 148) | `capex`, `fixed_opex`, `lifetime`, `availability_factor`, `capacity_to_activity_factor`, `grade_out`, `grade_in_max`, `duty_family` |
| `unit_input_output.csv` | 446 (now 477) | Signed coefficients $\iota_{u,c,\theta}$ by role, **including `reject` and `emission`** |
| `unit_eligibility.csv` | 2612 (now 3676) | $U_q$, **and** `earliest_year`, `max_share`, `min_duty` |
| `scenario_parameters.csv` | 155 | `import_price`, `carbon_price`, `discount_rate`, `ef_natural_gas`, `ef_electricity` |
| `activity_process_duty_profile.csv` | 427 (now 538) | Duty structure: which duties, on which carrier, at which `grade_rank` |
| `activity_process_register.csv` | 376 (now 375) | The process set behind each `carb3_activity` |
| `infrastructure_scenario.csv` | 189 | C9's gate on CO₂ transport: 63 `co2_transport` rows, `available` by cluster and period |

Row counts are as at 2026-09-19 and are descriptive, not asserted. `infrastructure_scenario.csv` was added on 2026-09-20 with C9's partial return (§2.3); `scenario_parameters.csv` gained seven `co2_transport_tariff` rows on the same day and is now 162. The counts in the Rows column were re-counted on 2026-12-05 and the current figure is beside each; `infrastructure_scenario.csv` is unchanged at 189.

**`unit_eligibility.csv` is a three-table join, not a lookup.** It is keyed
`(unit_id, carb3_activity, process_id)` — by *process*, not by duty — with no carrier or
grade column, and **142 rows carry a blank `process_id`** and are activity-level supply.
Building $U_q$ means joining it to `activity_process_duty_profile` for the duty and to
`unit.grade_out` for C10. Its three constraint columns are all live and all honoured:

| Column | Rows | Values | Where it lands |
|---|---|---|---|
| `earliest_year` | 9 | 2030, 2035, 2040 | Upper bound of zero on $n_{u,t}$ before that year. `boiler_lt_hydrogen` 2035, `heat_pump_ht` 2030, every CCS train 2035 or 2040 |
| `max_share` | 4 | 0.00, 0.35, 0.55, 0.60 | Upper bound on that unit's share of the duty in C1. One is `boiler_lt_coal` at `Food Processing Centre`, `max_share` 0.00 — a hard prohibition at the dairy |
| `min_duty` | 15 | 0.01 to 0.50 | Screens the unit out where the duty is smaller. `heat_pump_lt_air` carries 0.01, so `mvp-minimal`'s duty must clear it |

### 3.2 The admission screen — a unit the model cannot fully cost does not enter $U$

**This is the single most important guard in the build.** `validate_carb3_data.py` reports
24 blocking checks green on data that a cost-minimiser reads as free energy.

A unit is admitted only if **all** of the following hold. Failures are dropped, not fatal;
every drop is listed by `unit_id` with its reason in the run report.

| Requirement | Why | Scale of the gap today |
|---|---|---|
| `capex` present and non-blank | A blank is read as zero and the unit is built free | 15 units blank |
| `lifetime`, `fixed_opex`, `availability_factor`, `capacity_to_activity_factor` present | Annuitisation and C2 are undefined without them | 13, 15, 13, 13 units blank |
| At least one `unit_input_output` row | No rows means no consumption, so output is free | 26 units (as at 2026-09-19; 25 of 148 now) |
| `fuel_input` row present where `unit_class` requires one | Same failure one step along | 37 have none, not all wrongly; but 3 — `lime_kiln_fluidbed_wdf`, `refinery_fixed_mix_gas`, `refinery_flexible_mix_gas` — declare a `fuel_carrier_id` and burn it free |
| **Every consumed carrier has an `import_price` for every period, or is produced on site** | Otherwise the fuel is free | **Only 4 of 15 `may_import` carriers are priced for every period** |

**The worked example of why** (the `file:line` citations here are as at 2026-09-19; the eligibility file was rebuilt since, note 22 Task 10). `unit.csv:12`, `heat_exchanger_lt_steam`: `capex` 0,
`fixed_opex` 0, and no `unit_input_output` rows at all. It produces low-temperature heat from
nothing, for nothing, and `unit_eligibility.csv:1644-1646` makes it eligible on
`hot_water_sterilisation_cleaning`, `scalding_singeing` and `steam_hot_water` — the dairy's
own duties. Unscreened, it serves the whole duty free and the demonstration never happens.

**The price leg bites hardest.** `import_price` covers every period for only `coal`,
`electricity`, `light_fuel_oil` and `natural_gas`. `heavy_fuel_oil` carries a single row, at
2021 — the more dangerous shape, because it looks present until you index it. It is absent
entirely for `hydrogen`,
`biomethane`, `lpg`, `solid_biomass`, `wood_pellets`, `organic_waste`, `waste_derived_fuel`,
`coke`, `coking_coal` and `petroleum_products_misc`. `boiler_lt_hydrogen`,
`boiler_lt_biomass`, `boiler_lt_biomethane` and `boiler_lt_lpg` all have complete capex and
coefficients, so only the price check stops them burning free fuel and winning.

**The screen's output is a work list.** Each dropped unit names the carrier and the periods
whose price is missing, which is precisely what
[note 20](20_reference_data_open_questions.md) needs to record.

The same check lands in `validate_carb3_data.py` as an **advisory** count surfaced by
`make data-report`, not by `make data-check`. Making it blocking would turn 41 units red (40 of 148 now) and
break the green baseline note 18's M1 exit depends on, in the same commit as an unrelated
package.

### 3.3 Duty structure is derived; only magnitudes are synthetic

Spec §3.9 is explicit that `process_duty` is "derived at run time by A2 from
`activity_process_register` and `activity_process_duty_profile`". It is not an input table.

A **minimal A2** therefore reads those two tables to determine which duties each premise has,
on which carrier, at which `grade_rank`. **Only `quantity` is hand-written**, taken from the
worked examples. No premise energy allocation, no A3, no A4 back-solve, no D10 refinement
ladder.

**Two tables are not enough, and this plan was wrong to say they were.**
`activity_process_duty_profile.csv` carries **no mass carrier anywhere** — 427 rows, 26
distinct `carrier_id` values, and neither `cement` nor `clinker` among them. A cement
works' duty is a mass: 1.13 Mt/yr of cement. Read from those two tables alone, A2 took the
1.13 off the `MOT` row at `cement_grinding` and stated it as 1.13 **PJ/yr of motive
power** — a weight labelled as an energy, which the grinders (whose primary output is
`cement`) could not serve, so the duty was unservable and `mvp-cement` did not solve at
all. That was [note 20](20_reference_data_open_questions.md) item 51.

**The specification already resolved it and this plan simply omitted it.** §3.1.2: "A row
is a duty or it is evidence, and `may_export` decides which (D16). Where the `carrier_id`
is a product with `may_export` true, the row is the premise's **duty** on that product
under D5 — a cement works' 1.13 Mt/yr of cement is what C1 makes it produce. Where the
carrier is an **internal** product (`may_export` false), there is no duty to state (§3.9)
and the row is **evidence** instead." So the minimal A2 reads a **third** table,
`premise_throughput`, and:

| Row | Becomes |
|---|---|
| A product with `may_export` TRUE — `cement`, 1.130000 Mt/yr | A C1 (duty satisfaction) duty at that quantity, on the process whose units make it |
| A product with `may_export` FALSE — `clinker`, 0.850000 Mt/yr | **Evidence only.** No duty; C8 (carrier balance) pins its maker through the internal-supply mechanism instead |

Only the base year is read, per D12; units are Mt/yr and the carrier's `denominator_kind`
decides, per D5 (hybrid denominators). A process that makes a `product` therefore yields
**no duty from the profile at all** — its `MOT` or `HTH` row classifies its energy need for
eligibility and grouping, exactly as §3.9 says, and that need reaches C8 through the unit's
own input coefficients. `cement_grinding`'s electricity is 1.130000 × 0.14124 = 0.159601
PJ/yr, drawn in C8, and is not a duty; the works' four remaining motive-power duties sum to
0.168000 PJ/yr, which is the figure the premise README was written against.

This keeps the duty-profile table genuinely read, so the slice proves the grade bands, carrier
bindings and process keys resolve — which is the integration finding worth having. Both
worked-example activities exist in the register: `Cement Works` and `Food Processing Centre`,
of 55.

### 3.4 Synthetic, written under `carb3/data/premises/`

Four premise-side tables, three premises, **CSV** so every file a human edits stays diffable.

| Premise | Cut from | `carb3_activity` | Why it is here |
|---|---|---|---|
| `mvp-minimal` | Written fresh | `Food Processing Centre` | One duty, two eligible units, one incumbent. The case whose optimum is arithmetic. Its duty must clear `min_duty` 0.01 |
| `mvp-dairy` | [food and drink worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md) | `Food Processing Centre` | Low- and mid-grade heat, a genuine heat pump route, and the `max_share` 0.00 row on `boiler_lt_coal` |
| `mvp-cement` | [cement worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md) | `Cement Works` | High-grade duty, delivered fuels, process CO₂ through `co2_process`, and `earliest_year` gating every capture train |

| Table | Spec | What the synthetic rows carry |
|---|---|---|
| `premise_record` | §3.1 | Premise identity, `carb3_activity`, connections for networked carriers (§3.1.3) |
| `premise_process_detail` | §3.10 | Which processes run at the premise, and at what capacity |
| `premise_process_unit` | §3.10.2 | Which units each process runs, one row per cohort, with each cohort's install year. The install year is a mechanism input for C4 (incumbent ageing); see §4.3 for why it changes no result. It carried a separate `premise_process_vintage` table until 2026-10-01 |
| `premise_throughput` | §3.1.2 | Base-year physical output. **Read from 2026-09-20**: it is where the cement works' mass duty comes from (§3.3) |
| `premise_connection` | §3.1.3 | One row per networked connection. **Read from 2026-09-20**: §5.2 declares an export only where one carries the carrier |

`process_duty` is **not** in this list. It is derived (§3.3). Outputs and any fixture written
for M2 are **parquet**.

**Six tables, not the four this plan commissioned.** The premise lane wrote
`premise_throughput`, `premise_connection` and `premise_energy` anyway. §3.1 declares
`premise_energy` and `premise_throughput` required, and `premise_connection` optional; the
plan named four and read four. Two of the three are now read, and each closed one of the
two reasons `mvp-cement` did not solve. `premise_energy` remains written and unread:
nothing in this slice consumes a base-year metered total.

**`premise_record` carries a `cluster_id`, and §3 has no field for it.** §3.7's rule is that
"a premise is assigned to the nearest in-scope cluster on ingest (A1)", and A1 is out of
scope here, so C9 has nothing to read unless the assignment is written down. It is optional
and a premise without one is treated as outside every cluster, which is §3.7's own
beyond-the-radius case. Recorded as a specification gap in
[note 20](20_reference_data_open_questions.md) item 58: §3 states the rule and provides
nowhere to keep its output.

---

## 4. What drives the pathway

### 4.1 Price divergence does not fire

`import_price`, £m/PJ at 2021 prices:

| Year | Electricity | Natural gas | Ratio |
|---|---|---|---|
| 2021 | 31.50 | 7.04 | 4.47 |
| 2025 | 45.14 | 10.53 | 4.29 |
| 2030 | 32.10 | 7.50 | 4.28 |
| 2035 | 30.45 | 7.53 | 4.04 |
| 2040 | 29.39 | 7.56 | 3.89 |
| 2045 | 29.61 | 7.59 | 3.90 |
| 2050 | 30.12 | 7.63 | 3.95 |

The ratio narrows to 2040 and widens again. **There is no crossover anywhere in the horizon.**
Note the 2025 gas spike to 10.53, a 50% rise over 2021 and the largest single move in the
table.

### 4.2 Carbon drives it, and it drives it immediately

The two units that contend for a low-grade heat duty, from `unit.csv` and
`unit_input_output.csv`:

| | `boiler_lt_gas` | `heat_pump_lt_air` |
|---|---|---|
| Output carrier | `heat_100_150` (grade 3) | `heat_60_100` (grade 2) |
| Coefficient | 1.13636 PJ gas per PJ heat (η = 0.88) | 0.3571 PJ electricity per PJ heat (COP 2.80) |
| `reject` row | 0.13636 into `heat_lt60` (0.13668 until note 20 item 70 capped it at the losses) | none |
| `capex` | 5.6421 | 15.2949 |
| `fixed_opex` | 0.11284 | 0.3059 |
| `lifetime` | 25 | 20 |
| `availability_factor` | 0.9823 | 0.9808 |

**The decision is between a new heat pump and an incumbent boiler's *avoidable* cost.** The
incumbent's capex is sunk, so it does not appear. At 2025, the first period C5 allows
building, per PJ/yr of `heat_60_100` duty, capex annuitised at 3.5%:

| £m/yr | New heat pump | Gas incumbent, avoidable only |
|---|---|---|
| Annuitised capex | 1.08 | — (sunk) |
| Fixed opex | 0.31 | — (on standing capacity either way) |
| Fuel | 16.12 | 11.97 |
| Carbon @ £259.70/t | 3.26 | 15.09 |
| **Total** | **20.76** | **27.06** |

The heat pump wins by 23% at the **first** opportunity, at every premise, at every vintage.

**The carbon term is the only dynamic input in the dataset.** `ef_natural_gas` is flat at
51.12 kt/PJ across the horizon while `ef_electricity` falls 58.02 → 0.67 kt/PJ from 2021 to
2050, against a `carbon_price` rising £244.47 → £378.09/t.

Capacity figures above omit the $1/(\gamma\alpha)$ factor, understating both capex rows by
about 2%. Directionally irrelevant; the analytic tests in §5.2 carry it.

### 4.3 C4 and the vintages are mechanism, not driver

**They change no number in this slice, and the plan no longer claims they do.** C2 is an
inequality and C1 is an equality, so nothing compels an incumbent to run; idling costs only
`fixed_opex` on standing capacity. Given §4.2, the model abandons the incumbent at the first
buildable period regardless of how old it is.

C4, $e_{u,t}$, the survival function and `premise_process_unit.commissioned_year` are all built anyway,
because `MF-43` is a Must at M2 and the survival function is a short pure-parameter routine.
The test asserts **the decay itself** — that surviving incumbent capacity falls as
$\eta_{u,t}$ says — not that a build waits for it.

**What would make the pathway gradual is C6 (unit stability), not C4.** C6 is `MF-51`, a
Could, and stays out. The slice's honest expected answer is a step at the first buildable
period, staggered only where `earliest_year` gates a technology.

### 4.4 The CO₂ transport tariff, and how much the answer leans on it

> **Superseded by [note 24](24_ccs_per_stream_capture_plan.md) (built 2026-10-07, re-solved 2026-10-12).** This section records the defect as it stood: the `ccs_amine` coefficients were fixed stream masses and capped capture at 0.02276 Mt/yr. They are now capture rates (-0.9 of each hosting stream), `mvp-cement` captures 0.511187 Mt/yr from 2035, its objective is £3,640.0994m (`carb3/README.md`), and the breakeven tariff below no longer holds. Keep the section as the "before".

The tariff is an assumption, not a lookup (§2.2), so the number that matters is not the
objective at £40/t — it is the tariff at which capture stops paying. **Against the
reference tables as this section was first written, that number did not exist: capture was
never built, at any tariff, including zero.**

| `co2_transport_tariff` | `mvp-cement` objective, before the fix below | Capture built? |
|---|---|---|
| £20/t | £2,205.6742m | no |
| £40/t (central) | £2,205.6742m | no |
| £60/t | £2,205.6742m | no |
| £0/t | £2,205.6742m | no |

An answer that does not move with the assumption is not a robust answer, it is a broken
model or broken data, and here it was the data. **`kiln_dry_coal`, `kiln_dry_gas` and
`kiln_dry_wdf` declared `co2_process` at 0.52500 where spec §3.6 says the figure is "525 kt
CO₂ per Mt of clinker".** Every other kiln in `unit_input_output.csv` was already on the
kt basis — `kiln_dry_oil` and `kiln_calcium_looping_coal` at 602.53064, `kiln_fluidbed_wdf` at
616.92145, `lime_kiln_dry_gas` at 159.51915 — so the three dry-kiln rows were a
thousandfold under-statement, and `ccs_amine`'s three `emission_input` rows were on the same
wrong basis. At the cement works this made process CO₂ **0.44625 kt/yr against a true
446.25**, so the capture route had almost nothing worth capturing and £55m/yr of reboiler
gas, auxiliary power, capex and opex to pay for it. Recorded as
[note 20](20_reference_data_open_questions.md) item 56, with the six rows named.

**The six rows were corrected on 2026-09-20** — the three kilns to 525, `ccs_amine` to
−557.55, −352.57 and −89.88 kt per Mt of `co2_captured` — and a blocking check in
`validate_carb3_data.py` now bands every emission coefficient against what stoichiometry
permits, so the basis cannot silently slip again. Item 56 carries the detail.

**Against the corrected tables the tariff sensitivity is legible.** The figures below were
first measured on a scratch copy of the reference root and are unchanged when re-measured
on the corrected tables themselves.

| `co2_transport_tariff` | Objective | Capture first built | Captured, Mt CO₂/yr |
|---|---|---|---|
| £20/t | £4,552.9458m | 2035 | 0.02276 |
| £40/t (central) | £4,557.0832m | 2035 | 0.02276 |
| £60/t | £4,561.2205m | 2035 | 0.02276 |

**The breakeven is a staircase, because the carbon price rises through the horizon.**
Capture is worth doing later before it is worth doing at all:

| Tariff | Capture first built |
|---|---|
| ≤ £217/t | 2035, the first period `earliest_year` allows |
| £218–£239/t | 2040 |
| £240–£261/t | 2045 |
| £262–£285/t | 2050 |
| **≥ £286/t** | **never** |

So **£286/t is the breakeven** and the central £40/t sits at about a seventh of it. The
answer does not lean on the tariff at all in the range anyone would argue about: capture
pays at £20, £40 and £60 by a factor of seven, and the assumption would have to be wrong by
600% to change the decision. What the answer *does* lean on, heavily, is the coefficient
above and the volume below.

**The volume is capped at 3% of the stack, and that is a second data finding.**
`ccs_amine`'s three `emission_input` coefficients — −557.55 `co2_process`, −352.57
`co2_fuel_fossil`, −89.88 `co2_fuel_biogenic`, in kt per Mt of `co2_captured` — are a
**fixed stream composition**, and they sum to 1000 kt, which is the one Mt of CO₂ the
train produces: the shares themselves are 0.55755, 0.35257 and 0.08988, summing to 1.
They match the cement worked example's premise, which fires waste
derived fuel and so has 71.93 kt/yr of biogenic CO₂ to offer. `mvp-cement` has no WDF
kiln — `waste_derived_fuel` carries no `import_price` and the §3.2 screen drops
`kiln_dry_wdf` — so its only biogenic CO₂ is natural gas's 1.15% `biogenic_fraction`:
2.02061 kt/yr from the kiln, plus 0.02541 from the train's own reboiler gas, 2.04602 in
all. C8 at that node caps the train at 2.04602 ÷ 89.88 = **0.02276 Mt/yr, against 773.92
kt/yr of charged emissions at the base year — 2.9% of the stack.** A capture train written
as a fixed blend can only run at the premise it was written for. Recorded as item 57.

---

## 5. Build

### 5.1 Layout

```
carb3/                          # new; R/ is untouched
  pyproject.toml                # linopy, pandas, xarray, pandera, pydantic, pyarrow; HiGHS pinned
                                #   (pandera and pydantic are declared, and nothing in src/ imports either)
  src/carb3/
    load.py                     # reference + premise tables -> typed records; the §3.2 screen
    sets.py                     # minimal A2; Q, U, U_q via the three-table join; C10 widening;
                                #   earliest_year / max_share / min_duty; unservable-duty diagnosis
    survival.py                 # D11 survival function, computed before the LP
    build.py                    # variables, C1-C5, C8, C10, objective, solve
    ledger.py                   # cost by term, carrier mix, dispatch, build, disposal -> parquet
    report/                     # renders the site report
  data/premises/*.csv
  tests/
```

The layout above is the plan as reviewed. Since 2026-12-05 the five top-level modules are split by subject into twenty (see §7 and the table in `carb3/README.md`); the `report/` subpackage renders the site report. As built (2026-12-05) the tree also holds `src/carb3/__main__.py` (the command-line entry point), `carb3/README.md`, `carb3/uv.lock`, `data/reference_mvp/` (generated tables), `data/build_reference_mvp.py` and `data/scenarios/duty_scale_index_example.csv`. One line, `^carb3$`, is added to `.Rbuildignore` so `R CMD check` ignores the directory.

**Nothing in the stack was installed when this was written (2026-09-19); it is now installed through `carb3/uv.lock`.** Of numpy, pandas, xarray, linopy, highspy,
pandera and pyarrow, only `pydantic` was present. The slice introduces a second Python
environment, and the stdlib-only generators under `docs/notes/examples/` must not share it.

### 5.2 Infeasibility is an expected outcome, not an error

Spec §13's failure-mode table routes "a duty has no eligible unit after screening" to the A7
ladder. The §3.2 screen makes that likelier, not less likely.

**Before building the LP**, check every duty has a non-empty eligible-unit set and report by
name any that does not, with its premise, its period and the units the screen removed. Handle
a non-optimal solver status explicitly and print it rather than raising.

**No A7 relaxation ladder.** Of its eight rungs only C10 and C1 exist here, and at three
premises knowing which duty is unservable is worth more than automatically working around it.

### 5.3 Tests — every path, not only the arithmetic

Full coverage of all 25 traced codepaths. Four are **critical**: no test, no error handling,
and a silent wrong answer rather than a crash.

| Path | Asserts | Critical |
|---|---|---|
| Admission screen, capex leg | Blank and zero-capex units dropped and reported | **yes** |
| Admission screen, coefficient leg | `heat_exchanger_lt_steam` specifically refused | **yes** |
| Admission screen, price leg | `boiler_lt_hydrogen` dropped, naming carrier and periods | **yes** |
| Lifetime conversion | $\ell_u$ from actual years, not a uniform Δ | **yes** |
| Solver status | Non-optimal reported, not raised | **yes** |
| C8 closure | Matrix × solution checked per node per period, independent of the solver | **yes** |
| Loader fail-loud | Missing file, missing column, unknown column | |
| Type coercion | `period` stays integer through CSV | |
| FK resolution | Synthetic premise `unit_id` and `process_id` resolve against the reference tables | |
| Minimal A2 | Duty profile rows resolve; `grade_rank` present where gradeable | |
| C10 direction | Grade-3 unit serves a grade-2 duty, **refused** a grade-4 duty | |
| `earliest_year` | $n_{u,t} = 0$ before the year; positive after | |
| `max_share` | `boiler_lt_coal` held at zero share at the dairy | |
| `min_duty` | Unit screened out below its floor | |
| Unservable duty | Named with premise and period before the LP is built | |
| Survival decay | $e_{u,t}$ falls as $\eta_{u,t}$ says | |
| Survival edges | Unit past lifetime at $t_0$; unit with no vintage row | |
| One duty, one unit | Cost = duty × coefficient × price | |
| Cheaper uncapped | All flow to the cheaper | |
| Cheaper capped | Split exactly at the cap; C2 binds | |
| C3 transfer | Capacity persists across periods | |
| Disposal | `heat_lt60` reject disposed of; boiler runs without a reject heat pump | |
| Carbon on and off | Ranking inverts per §4.2 | |
| Objective decomposition | Terms sum to the reported objective | |
| Problem size | Variable and constraint counts within a band derived from screened set sizes | |

**The size assertion exists because a dense formulation is invisible here.**
[PyPSA/linopy #248](https://github.com/PyPSA/linopy/issues/248) documents that an
ineffective mask silently produces a dense model rather than an error. At three premises
HiGHS solves either version in under a second, so the mistake would surface at M5 instead.
Counts and solve time per premise are printed, which also starts the `G1` measurement.

### 5.4 Exit

- All 25 paths tested and passing.
- All three premises solve, and a non-optimal status would be reported rather than thrown.
- C8 closes at every carrier node in every period, checked post-solve against the built matrix.
- `mvp-dairy` switches and `mvp-cement` does not, and both are explicable from §4.2.
  **Reached 2026-09-20, and `mvp-cement` now solves too** — it switches its kiln from
  coal to gas and substitutes clinker in the grinder, and it does not build capture,
  for the reasons §4.4 gives.
- The screen's dropped-unit list is written to the run report and folded into note 20.
- `make check` is still green, and no file under `docs/notes/data/` has changed.

---

## 6. Deliberate deviations, to be repaid

### 6.1 C10 enforced by eligibility, not by a cascade variable

§5.5's C10 admits $h_{c \to c',t}$. This slice widens $U_q$ at load so a unit is eligible for
any duty at or below its `grade_out`, which is what `MF-41` describes.

**Not a debt** — `MF-41` is the Must form and this is it. Recorded because the variable's
absence from §2.2 would otherwise read as a gap.

### 6.2 No determinism work

`MF-45` (price wedge and lexicographic tie-break) and `MF-74` (determinism made real) are
both Musts and both out. Degenerate optima are left **visible** rather than silently resolved.

**Repaid at:** M2, where V10 (determinism) is on the gate.

### 6.3 No emissions attribution layer

`MF-52` (§7's attribution rules), `MF-53` (evidence tiers) and `MF-79` (an indirect carrier
charged on import) are out. `MF-77` and `MF-78` are **in**, pulled forward by §2.2.

**Repaid at:** M2. `MF-79` (electricity charged on import) cannot bite here: the slice
admits on-site generation (a gas CHP is built at mvp-dairy) but §7.8's allocation
layer is not yet in scope, so consumption and its carbon intensity are both unassigned.

### 6.4 Periods are a vector, not a formula — a spec defect

*Closed: the live spec's §5.1 now states that the periods are data, not a formula, and converts lifetimes against actual years.*

Spec §5.1 assumes a uniform timestep: $y_t = y_{t_0} + \Delta t$ and
$\ell_u = \lceil L_u / \Delta \rceil$. **The real periods are 2021, 2025, 2030, 2035, 2040,
2045, 2050 — a 4-year first gap and 5-year gaps thereafter.** Neither formula holds.

This slice carries the explicit year vector, derives each gap, aggregates $\delta_t$ over each
period's own span, and converts lifetimes against actual years remaining.

**This is a defect in §5.1, not in the slice.** It is the one item in this note that owes the
specification a change.

---

## 7. Decisions taken at review

| Question | Decision |
|---|---|
| Module count | Five, not seven: `load`, `sets`, `survival`, `build`, `ledger`. **Lifted 2026-12-05:** the five had grown to 6,300 lines (`build.py` alone 2,489), so each was split by subject into the twenty modules listed in `carb3/README.md`. `carb3/tests/test_package.py` still holds the list, so a new module remains a deliberate edit |
| Uncosted units | Load-time admission screen, fail loud, listed and skipped (§3.2) |
| Infeasibility | Pre-solve diagnosis, explicit solver status, no A7 ladder (§5.2) |
| `process_duty` | Minimal A2 derives structure; magnitudes hand-written (§3.3) |
| Reference-data location | Configurable root, default `docs/notes/data`, CLAUDE.md corrected |
| Stack | Full note 08 stack: linopy, pandas, xarray, pandera, pydantic, parquet |
| File format | CSV for hand-authored inputs, parquet for outputs and fixtures |
| Validator | Advisory in `validate_carb3_data.py`, blocking in `carb3` |
| Test scope | All 25 paths |
| Problem size | Asserted in tests, printed per premise |
| Disposal | $d_{c,t}$ restored; carbon charged on venting; `MF-77`/`MF-78` in scope |
| C4 and vintages | Kept as mechanism; end-of-life narrative withdrawn; test rewritten |
| Fuel prices | Folded into the admission screen |
| Eligibility columns | `earliest_year`, `max_share`, `min_duty` all honoured; $U_q$ built as the real join |
| Timestep | Explicit year vector; §5.1 owed a correction |

---

## 8. What already exists

| Thing | Reused? |
|---|---|
| `docs/notes/examples/comit_mini_linopy.py` | **Yes.** 131 lines, two sites, three techs, three years, with a hand-computed optimum in its docstring and an honest note on degeneracy. It did not run when this was written (no pandas); `carb3/` now has a uv environment with pandas, though the generator folder stays stdlib-only. Not re-run. It is the reference for objective shape and for `build.py`'s linopy idiom. The first draft of this plan did not mention it |
| The 13 reference tables under `docs/notes/data/` | **Yes**, read unmodified through a configurable root |
| `validate_carb3_data.py` | **Yes**, extended with the advisory cost-completeness count |
| The two worked examples and their `MF-22`/`MF-23` fixtures | **Partly.** Their §1 premises are cut down into the synthetic tables; their expected tables are M2's gate, not this slice's |
| `R/` — the running national model | **No.** Untouched. The comparison against it is M3 |

---

## 9. NOT in scope

| Deferred | Rationale |
|---|---|
| A7 relaxation ladder | Only two of eight rungs exist here; diagnosis beats automatic relaxation at three premises |
| Determinism (`MF-45`, `MF-74`) | Degenerate optima are more useful visible than hidden at this rung |
| Emissions attribution (`MF-52`, `MF-53`, `MF-79`, `MF-80`) | Reporting layers; none changes a pathway |
| C6, C7, C11, C12 | Each needs machinery the slice has no use for; C12 exists for PV, which is out |
| ~~C9~~ | **Partly in scope from 2026-09-20** (§2.3). The export of CO₂ is bounded to zero where `infrastructure_scenario` marks the premise's cluster unavailable. Still out: `capacity_limit` (blank on all 63 `co2_transport` rows), hydrogen, and `grid_headroom` |
| PV, storage, grid capacity | Excluded because they add machinery the slice does not need; CHP is **in** (a gas CHP builds at mvp-dairy). C11 and C12, which would gate them, remain out |
| ~~Export~~ | **In scope from 2026-09-20** (§2.2), for carriers that pass the connection and price tests. Today that is `co2_captured` at `mvp-cement` and nothing else: electricity is refused because its `export_price` misses 2021 |
| Collapsing $m_{c,k,t}$ to $m_{c,t}$ | The connection index carries no information while C11, $Z^{\text{net}}$ and export are all out, and `import_price` has no connection dimension. Left as-is to stay close to §5.2; see the TODO |
| A PyPSA / Calliope spike | Note 08 §2 names it as a prerequisite — "a spike might show 70% of COMIT is configuration rather than code" — and it has never been run. Not blocking a first slice, but it is owed before the architecture hardens |
| CI, packaging, distribution | No `.github/` exists and `make check` has no `carb3` target. The package's tests would sit outside every gate in the repo. A separate call, flagged rather than silently dropped |
| Filling the 10 missing `import_price` carriers | A sourcing task with real scenario implications, especially hydrogen. The screen makes the gap visible and precise instead |

### Deferred, in order of value

Post-MVP: where to go next. Ordered by value; dependencies on later items are noted inline, and an item may call for a user decision.

1. **Non-energy use (§7.10) vs A6 fuel CO₂ derivation** – A non-energy carrier is one a process consumes but does not burn; `petroleum_products_misc` is a `fuel_input` of one CHP, an `aux_input` of four kilns, and a feedstock or coproduct on five steam crackers (note 20 item 67), so a per-carrier exemption would delete real emissions; decide per unit or per role, then update the reference tables and A6's derivation.

2. **Capture train life bounded by its host (§3.5.3)** – The CCS train's remaining life is the minimum over its abatement hosts; mvp-cement kilns retire 2034 and `ccs_amine` is available from 2035, so the bound would prevent CCS unless new-build kilns are deemed hosts. Also requires Z^strand (item 12) to report stranded capture capacity.

3. **Survival tiers 2 and 3 with vintage_default defined** – Tier 1 vintage is all that exists today; tiers 2 and 3 require `activity_default_unit` and a `vintage_default` scenario setting (§5.3.1; it is not a per-unit column), which the stock model supplies.

4. **Emissions output table (note 12 categories)** – Eight parquet tables today (`LEDGER_TABLES` in `carb3/src/carb3/ledger.py`, still eight); add the emissions ledger with CO₂ flow by carrier, period, fate (vented / captured) and evidence tier (accounted / allocated).

5. **V10 (determinism)** – Requires the lexicographic tie-break over $(\texttt{unit\_id}, \texttt{carrier\_id}, \texttt{role})$ on M2's gate.

6. **§7.8 indirect emissions on electricity imports** – A unit consuming imported electricity is charged the grid carbon factor per §7.8; requires the allocation layer.

7. **A3 and A4** – The energy-share split and the carrier-mix tiering, both today unwritten (A4, the carrier-mix rule, is now written in spec §4.1 but not implemented in `carb3`); A3 feeds forward to §3.1.1's duty derivation.

8. **A7 relaxation ladder** – Six of eight rungs above what is built (C10 and C1 alone); the machinery is there, the step function on infeasibility is not.

9. **C6 and C7** – Unit stability (a two-legged ramp limit, still a pure LP) and known changes (announced retirements and expansions); both are Could (`MF-51`, as the constraint inventory in section 2.3 says), not MustHave.

10. **C11 with T23 and C12** – Connection capacity and siting bounds; C11 gates CHP and infrastructure, C12 gates PV; T23 (complete §5) owns both.

11. **Cascade variable h and connection-indexed import/export** – §5.2 admits $h_{c \to c',t}$; m and x today are site-level for simplicity; connection indexing and the cascade follow.

12. **Z^strand and early retirement r** – The stranding charge and early-retirement variable; both driven by D11 (plant age) but neither exists in the slice, so neither can be studied.

13. **§7.6 reconciliation against premise_measured_emissions** – Reported as a data difference, never enforced; requires §3.11's `premise_measured_emissions` table to be present.

14. **Scale gates G2–G4** – Multi-premise, multi-sector and GB-level solve time and memory; only G1 (single-premise wall clock) exists today.

15. **Tier A archetypes (S0, T19)** – The offline hourly dispatch and the archetype set definition; unlocks the full emission attribution machinery of §7.7.

---

## 10. Failure modes

| Codepath | Realistic failure | Test? | Error handling? | Silent? |
|---|---|---|---|---|
| Admission screen | A blank capex is read as zero and a unit is built free | yes | drop + report | would have been |
| Admission screen, price leg | An unpriced carrier burns free | yes | drop + report | would have been |
| Minimal A2 | A premise names an activity absent from the register | yes | fail loud at load | no |
| $U_q$ join | A blank-`process_id` row is mapped to a duty it should not reach | yes | documented rule | **partly** |
| `earliest_year` | A capture train is built in 2025 | yes | bound | would have been |
| Survival | A 25-year life read as 25 periods | yes | assertion | would have been |
| C8 | A carrier node does not balance and the solver hides it | yes | post-solve matrix check | would have been |
| Solve | Status is infeasible and the run reports a pathway anyway | yes | explicit status | would have been |
| Problem size | Mask ineffective, model built dense | yes | count assertion | **yes, until M5** |

**No critical gaps remain** — every silent failure mode above now has both a test and a
handler. The two marked were critical before this review.

---

## 11. Implementation Tasks

Synthesized from the review's findings. Each derives from a specific finding above.

- [x] **T1 (P1, human: ~1 day / CC: ~30min)** — scaffolding — Create `carb3/` with `pyproject.toml`, the five modules, `.Rbuildignore` entry, and a `carb3` target in the Makefile
  - Surfaced by: Step 0 complexity check; NOT-in-scope CI gap
  - Files: `carb3/`, `Makefile`, `.Rbuildignore`
  - Verify: `uv run pytest` collects; `make check` still green
- [x] **T2 (P0, human: ~1 day / CC: ~35min)** — load — Admission screen over capex, lifetime, opex, coefficients and fuel prices; dropped units reported
  - Surfaced by: Architecture issue 2 and issue 14 — `unit.csv:12`; only 4 of 15 `may_import` carriers priced for every period
  - Files: `carb3/src/carb3/load.py`
  - Verify: `heat_exchanger_lt_steam` and `boiler_lt_hydrogen` both dropped with reasons
- [x] **T3 (P0, human: ~2 days / CC: ~60min)** — build — Restore $d_{c,t}$ gated on `carrier_kind`, add its term to C8, charge carbon on venting per §5.4
  - Surfaced by: Outside voice issue 11 — 59 `reject` rows into `heat_lt60` (62 now, see section 2.2); 34 `co2_process` producers, 2 consumers
  - Files: `carb3/src/carb3/build.py`
  - Verify: `boiler_lt_gas` runs without a co-built reject heat pump; `mvp-cement` solves
- [x] **T4 (P1, human: ~1 day / CC: ~40min)** — sets — Build $U_q$ as the three-table join; honour `earliest_year`, `max_share`, `min_duty`; rule for the 142 blank-`process_id` rows
  - Surfaced by: Outside voice issue 15 — `max_share` 0.00 at `Food Processing Centre`
  - Files: `carb3/src/carb3/sets.py`
  - Verify: no capture train built before its `earliest_year`; `boiler_lt_coal` held at zero at the dairy
- [x] **T5 (P1, human: ~1 day / CC: ~45min)** — sets — Minimal A2: duty structure from `activity_process_duty_profile` and `activity_process_register`
  - Surfaced by: Architecture issue 4 — spec §3.9 derives `process_duty` at run time
  - Files: `carb3/src/carb3/sets.py`
  - Verify: both premises' duties resolve with `grade_rank` where gradeable
- [x] **T6 (P1, human: ~2h / CC: ~15min)** — sets — Pre-solve unservable-duty diagnosis and explicit solver-status handling
  - Surfaced by: Architecture issue 3 — plan mentioned infeasibility zero times
  - Files: `carb3/src/carb3/sets.py`, `carb3/src/carb3/build.py`
  - Verify: a duty with an empty $U_q$ is named with premise and period
- [x] **T7 (P2, human: ~4h / CC: ~25min)** — build — Explicit period year vector; per-period $\delta_t$ and lifetime conversion
  - Surfaced by: Outside voice issue 16 — first gap is 4 years, the rest 5
  - Files: `carb3/src/carb3/build.py`, `carb3/src/carb3/survival.py`
  - Verify: 2021→2025 discounting differs from 2025→2030
- [x] **T8 (P1, human: ~3 days / CC: ~90min)** — tests — All 25 paths per §5.3, including the four critical and the problem-size assertion
  - Surfaced by: Test review — 6 of 25 paths planned
  - Files: `carb3/tests/`
  - Verify: `uv run pytest` green; coverage report shows no untested branch
- [x] **T9 (P2, human: ~3h / CC: ~20min)** — data — Advisory cost-completeness count in `validate_carb3_data.py`, surfaced by `make data-report`
  - Surfaced by: Code quality issue 8 — root cause, `make data-check` is blind
  - Files: `docs/notes/examples/validate_carb3_data.py`
  - Verify: `make data-check` still green; `make data-report` names the count
- [x] **T10 (P2, human: ~1h / CC: ~10min)** — docs — Correct CLAUDE.md's "COMIT never reads it" line; fold the screen's dropped-unit list into note 20
  - Surfaced by: Architecture issue 5
  - Files: `CLAUDE.md`, `docs/notes/20_reference_data_open_questions.md`
  - Verify: no stale claim remains
- [x] **T11 (P2, human: ~2h / CC: ~15min)** — spec — Raise §5.1's uniform-Δ assumption as a defect; carry the year vector to explicit period-span aggregation
  - Surfaced by: §6.4
  - Files: live spec §5.1 (~lines 1691-1736)
  - Verify: year vector present, per-period $\delta_t$ aggregation holds

- [x] **T12 (P0)** — sets — Minimal A2 reads `premise_throughput` for product duties (§3.3);
      a process that makes a `product` yields no profile duty
  - Surfaced by: [note 20](20_reference_data_open_questions.md) item 51 — the duty profile
    carries no mass carrier, so 1.13 Mt of cement was stated as 1.13 PJ of motive power
  - Files: `carb3/src/carb3/sets.py`, `carb3/src/carb3/load.py`
  - Verify: `mvp-cement` derives a `cement` duty of 1.130000 Mt/yr and solves
- [x] **T13 (P0)** — build — Restore $x_{c,t}$ (§2.2); its term in C8 and its tariff in the
      objective; C9's availability bound; the export price screen
  - Surfaced by: item 53 — `co2_captured` has no sink, so no capture train is buildable
  - Files: `carb3/src/carb3/build.py`, `carb3/src/carb3/sets.py`, `carb3/src/carb3/ledger.py`
  - Verify: export is zero before 2030 at `humber` and throughout at `grangemouth`;
    exported CO₂ carries no carbon charge; `cost_by_term` sums to the objective
- [x] **T14 (P1)** — data — A synthetic `co2_transport_tariff` in `scenario_parameters.csv`,
      £40/t flat, with its provenance and its `references.csv` row
  - Surfaced by: `unit_tariff` blank on all 63 `co2_transport` rows; no `export_price` for
    `co2_captured`
  - Files: `docs/notes/data/scenario_parameters.csv`, `docs/notes/data/references.csv`
  - Verify: `make data-check` still reports 24 blocking checks green

---

## 12. Parallelisation

| Step | Modules touched | Depends on |
|---|---|---|
| T1 | `carb3/` root, `Makefile`, `.Rbuildignore` | — |
| T2 | `carb3/src/carb3/load.py` | T1 |
| T5 | `carb3/src/carb3/sets.py` | T2 |
| T4 | `carb3/src/carb3/sets.py` | T5 |
| T3 | `carb3/src/carb3/build.py` | T1 |
| T7 | `carb3/src/carb3/build.py`, `survival.py` | T3 |
| T6 | `carb3/src/carb3/sets.py`, `build.py` | T4, T7 |
| T8 | `carb3/tests/` | T6 |
| T9 | `docs/notes/examples/` | — |
| T10 | `CLAUDE.md`, `docs/notes/` | — |
| T11 | `docs/specs/` | — |

```
                    ┌─ Lane B: T2 → T5 → T4 ─┐
   Lane A: T1 ──────┤                        ├──→ Lane E: T6 → T8
                    └─ Lane C: T3 → T7 ──────┘

   Lane D: T9, T10, T11   (independent of carb3 entirely, parallel from the start)
```

- **Lane A** — T1 alone. Blocks B and C; nothing else can start inside `carb3/`.
- **Lane B** — T2 → T5 → T4, sequential, all on `load.py` then `sets.py`.
- **Lane C** — T3 → T7, sequential, both on `build.py` and `survival.py`.
- **Lane D** — T9, T10, T11. Three different trees (`examples/`, `CLAUDE.md` plus note 20,
  `specs/`), no shared file, launchable immediately.
- **Lane E** — T6 then T8. T6 spans `sets.py` **and** `build.py`, so it cannot run beside
  either B or C.

**Conflict flag:** T6 is the only task touching two modules owned by different lanes. Run it
after both merge, never inside one of them.

**Execution order:** launch A and D together. On A's merge, launch B and C in parallel
worktrees. Merge both, then E.

---

## Sources

- [Live implementation specification](../specs/2026-08-28-carb3-site-energy-system-implementation.md) §3, §4.2, §5, §13
- [Note 18](18_mvp_feature_prioritisation.md) — feature IDs, MoSCoW, milestones M0–M6
- [Note 17](17_mvp_what_it_does.md) — what the MVP does relative to COMIT
- [Note 08](08_python_redesign_approach.md) — the Python target architecture, the library recommendation, and the unrun PyPSA/Calliope spike
- [Note 20](20_reference_data_open_questions.md) — where the screen's findings get recorded
- [`examples/comit_mini_linopy.py`](examples/comit_mini_linopy.py) — the runnable proof-of-concept
- [Cement worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-cement.md) §12 — the `MF-22` fixture settings
- [Food and drink worked example](../specs/2026-08-28-carb3-site-energy-system-worked-example-food-drink.md)
- [PyPSA/linopy #248](https://github.com/PyPSA/linopy/issues/248) — sparsity and masking
- `docs/notes/data/` — read 2026-09-19

---

## GSTACK REVIEW REPORT

| Review | Trigger | Why | Runs | Status | Findings |
|--------|---------|-----|------|--------|----------|
| CEO Review | `/plan-ceo-review` | Scope & strategy | 0 | — | — |
| Outside Review | Claude subagent (Codex `model_unusable`) | Independent 2nd opinion | 1 | completed | 6 findings, 2 P0, all verified independently |
| Eng Review | `/plan-eng-review` | Architecture & tests (required) | 1 | clean | 16 issues, 0 critical gaps remaining |
| Design Review | `/plan-design-review` | UI/UX gaps | 0 | — | not applicable, no UI |
| DX Review | `/plan-devex-review` | Developer experience gaps | 0 | — | — |

**OUTSIDE COVERAGE:** provider `codex`, status **unavailable** — the preflight returned
`model_unusable` (`gpt-6-astra` is not supported on a ChatGPT account; fix with
`GSTACK_CODEX_MODEL=<supported-model>`). A native Claude subagent ran the fallback and
completed. Same harness, so model identity is unknown and its agreement is weaker evidence
than a true outside model; every load-bearing claim it made was re-verified against the
reference CSVs before being acted on, and one claim (`premise_connection` not being a §3
entity — it is §3.1.3) was rejected as wrong, with three row counts corrected.

**CROSS-MODEL:** no tension. The outside voice did not disagree with the native review; it
found two P0 defects the native review missed, both of which were errors in the plan's own
§2.2 and §6.1 rather than contested judgements. Verified and accepted.

**VERDICT:** ENG CLEARED — plan reworked, 16 findings folded, ready to implement.

NO UNRESOLVED DECISIONS
