# 26. Offering the electric arc furnace at an integrated steel site: plan

*Written 2026-12-05. Status: plan, not started; reviewed once (section 9). Decided by
Alexandre on 2026-12-05: an electric arc furnace should be an option for a steel site.*

## 1. The short answer

Offering the arc furnace is one row in `unit_eligibility.csv`. That row does nothing today,
because **no steel site can be solved yet, on either route**. Six gaps sit in front of it, and
this plan orders them. The row itself is the last task.

The question left open on 2026-12-05 is answered: **when the arc furnace is chosen, pig iron
and sinter production fall away on their own**, with one condition. The rolling mill draws
blast furnace gas, which only the blast furnace and the converter make, so today the balance
would keep them running at about 4% of crude steel to feed the mill. Decision D-D below removes
that draw, and after it nothing else holds the iron route up.

## 2. How a steel site works in the model

The site's product duty is on `steel_hot_rolled`, the only steel carrier with `may_export`
true. (Other processes, such as `site_services`, carry energy duties only if the premise gives
them a magnitude.)
Everything upstream is an internal product, which D16 (an internal product is a carrier, not a
duty) hands to C8 (the carrier balance):

| Step | Unit | Makes | Draws per unit of output |
|---|---|---|---|
| Rolling | `rolling_mill_reheat_gas` | `steel_hot_rolled` | 1.19578 `steel_crude` |
| Steelmaking | `bof_converter_cog` | `steel_crude` | 0.95315 `pig_iron` |
| Steelmaking | `eaf_elec` | `steel_crude` | no iron input at all |
| Ironmaking | `blast_furnace_coke` | `pig_iron` | 1.30573 `sinter` |
| Sintering | `sinter_plant_coke` | `sinter` | coke |

The rolling mill draws crude steel from the balance, and any admitted unit that makes
`steel_crude` at one of the premise's processes may supply it. If the arc furnace supplies it,
the oxygen converter runs at zero, draws no pig iron, and C8 lowers the blast furnace and the
sinter plant to zero with it. No duty holds them up, and nothing else does: C2 (activity
limited by capacity) is an inequality, C4 (incumbent ageing) pins capacity and not activity,
and no steel eligibility row carries a `min_duty`.

## 3. Where the arc furnace is mentioned today

| Where | What it says |
|---|---|
| `unit.csv`, `unit_input_output.csv` | `eaf_elec`: electricity 1.67, natural gas 0.18235, coke 0.23609, `heat_100_150` 0.03085 per unit of crude steel; process CO₂ 10.04711 |
| `unit_eligibility.csv` | One row: Iron and/or Steel Works, `eaf_melting` |
| `activity_process_register.csv` | Two process sets for the activity: `eaf` (the default, 8 processes) and `bf_bof` (9 processes). `eaf_melting` is only in `eaf`; `bof_steelmaking` only in `bf_bof` |
| `process_decarbonisation_options.csv` | `h2_dri_eaf` at (`bf_bof`, `blast_furnace_ironmaking`) and at (`eaf`, `eaf_melting`); `hbi_dri_charging_eaf` and `eaf_scrap_preheating` at `eaf_melting` |
| Data-migration document, item C3 | Asks for a `route_change` flag for whole-route options, H2-DRI with an arc furnace among them. Not built |
| Live spec, `carb3` code | No mention |

A premise picks one process set. A `bf_bof` premise has no `eaf_melting` process, so the arc
furnace's one eligibility row never reaches it.

## 4. The six gaps

Checked on 2026-12-05 against `fork/main` at `b0a6fba`, by running `carb3`'s admission screen
(`load.screen_units`) on the reference tables.

1. **No steel premise exists.** `carb3/data/premises/` holds `mvp-minimal`, `mvp-dairy` and
   `mvp-cement`. Nothing below has been seen in a run.
2. **Coke has no price, so the screen drops the arc furnace itself.** `eaf_elec` consumes coke
   and is refused: "consumes coke, which has no import_price for every period". The same leg
   drops `blast_furnace_coke` (coke, coking coal, and heavy fuel oil priced for 2021 only),
   `sinter_plant_coke` and `tgr_blast_furnace_coke`. Of the pig iron makers only `hisarna_coal`
   is admitted.
3. **Nothing makes coke oven gas.** `coke_oven_gas` is `may_import` false and no unit puts it
   out: the `coke_ovens` process has no unit (note 20 item 30), and COMIT has no coke oven
   technology to reuse. `bof_converter_cog` burns it, and the blast furnace and both rolling
   mills draw it. What the code does with that depends on the premise. The premise screen
   (`build.screen_premise`) drops every unit that draws a carrier nothing at the premise
   makes, which here removes the converter, the gas rolling mill and the blast furnaces, so
   hot rolled steel has no maker. A unit the premise names as existing plant is never dropped:
   it stays, C8 holds it at zero, and C1 (duty satisfaction) is infeasible.
4. **The rolling mills draw blast furnace gas and coke oven gas on every route.** Their
   coefficients are COMIT's integrated-works average. At an arc furnace site nothing makes
   either gas, so the default `eaf` route cannot make hot rolled steel either.
5. **The arc furnace makes steel from no metal.** There is no scrap carrier in `carrier.csv`
   and COMIT has none. Scrap is free and unlimited to the model, when its price and supply are
   what limit the route in practice.
6. **Blast furnace gas cannot be flared.** It is a `primary` carrier, so `may_dispose` is
   false, and the blast furnace makes 3.44781 PJ of it per Mt of pig iron. Whatever the rolling
   mill and `hisarna_coal` do not take must go to `chp_bfg_gas_turbine`, which is eligible at
   `site_services`. That CHP then makes electricity, 0.7 per unit of heat, and electricity
   cannot be disposed of either. Its export is refused at every premise because `export_price`
   has no 2021 row. The reviewer's estimate is about 1.18 PJ of electricity per Mt of hot
   rolled steel against about 0.63 PJ of process draws, so unless the site's other electric
   duties absorb the rest the run is infeasible.

Two smaller points, not gaps for this plan:

- `ccs_amine_ironmaking` has no `unit_input_output` rows and is dropped.
- `dri_midrex_gas` makes `steel_crude` directly, is admitted, and has no eligibility row
  anywhere (note 20 item 80, part a, in PR #108). The row in Task 7 is the pattern that would
  place it.

## 5. Decisions

Each has a recommendation. D-A and D-B are Alexandre's to confirm before Task 5.

**D-A. How the arc furnace reaches an integrated site.**

- *Option 1 (recommended): one eligibility row,* `eaf_elec` at Iron and/or Steel Works,
  `bof_steelmaking`. The process then reads as "the steelmaking step", served by either
  furnace. It needs no new mechanism: C8 already chooses between two makers of one internal
  product.
- *Option 2: a route switch between process sets.* The premise would move from `bf_bof` to
  `eaf` as a modelled decision. That is the `route_change` idea of the data-migration
  document's item C3: a new decision variable, new constraints and a new spec section.
- What option 1 leaves out: the two processes only the `eaf` set has, `scrap_handling_preparation`
  and `fume_extraction_auxiliaries`, both small motor duties. A converted site would not carry
  them.
- What option 1 bends: spec §3.5 says a chemistry unit is node-keyed, and the eligibility
  builder deliberately keeps a chemistry unit on its own node. That is why the `h2_dri_eaf`
  option never placed the arc furnace at `blast_furnace_ironmaking`. The row is an exception
  to that rule and Task 7 states it in the spec. Nothing blocks it mechanically: the builder
  keeps a hand row whose `provenance_ref` it does not own, the rebuild drops only `proxy`
  rows, and the dead-row advisory skips product makers.

**D-B. Scrap.** Recommended: add a `scrap_steel` carrier (`primary`, mass, `may_import` true)
and an input row on `eaf_elec`. Both the tonnes of scrap per tonne of steel and the price need
a source; under the always-cite rule they stay a named gap until one is found, and Task 5 does
not close without it. A cap on how much scrap a site can buy is out of scope.

**D-C. Coke oven gas.** Recommended: add a coke oven unit at `coke_ovens` that makes coke and
coke oven gas from coking coal, sourced from the iron and steel BREF. The cheaper alternative
is to zero the gas draws where no oven exists, which misstates an integrated works. Note 20
item 30 records two blockers that need a decision first. A6 (the problem builder) derives
fuel CO₂ from each fuel burned, so it would charge the coking coal's carbon and then the
coke's. And coke is a fuel carrier, not a `product`, so the `coke_ovens` process would not be
read as a product-making node and its profile row would become an energy duty.

**D-D. Rolling mill gas draws.** Recommended: move the two gas draws off the shared rolling
mill units, so an arc furnace site's mill runs on natural gas and electricity alone. An
integrated works would then burn its surplus gas in the CHP units instead. This changes two
COMIT-reused coefficient sets and needs its provenance stated.

## 6. Tasks

One PR per task unless stated. Each ends with `make check` green.

| # | Task | Changes | Done when |
|---|---|---|---|
| 1 | Build a synthetic premise `mvp-steel` on the `bf_bof` set with one `steel_hot_rolled` throughput row. State which processes get a `known_activity` (leave `coke_ovens` and `reheat_furnaces` blank: the first has no unit, the second would double-count the mill's gas) and which units are named as existing plant, since that decides how gap 3 fails | `carb3/data/premises/*.csv`, premise README | The run's failure is recorded, gap by gap. It is expected to fail; the record is the deliverable |
| 2 | Price coke, coking coal and heavy fuel oil in every period | `scenario_parameters.csv`, `reference_sources`, note 20 items 48 and 49 | `eaf_elec`, `blast_furnace_coke` and `sinter_plant_coke` pass the admission screen |
| 3 | Coke oven unit (D-C), after its two blockers are decided | `unit.csv`, `unit_input_output.csv`, `unit_eligibility.csv`, note 20 item 30 | `coke_oven_gas` and coke have a maker at `coke_ovens`; coal carbon is charged once; the energy-closure check passes |
| 4 | Rolling mill gas draws (D-D), the blast furnace gas surplus and the CHP electricity it turns into (gap 6): size the premise's electric duties to take it, or add a 2021 `export_price` row and an `export_capacity` | `unit_input_output.csv`, `scenario_parameters.csv`, the premise tables | `mvp-steel` solves on blast furnace and converter alone, and its objective is pinned by a test |
| 5 | Scrap carrier and the arc furnace's scrap input (D-B) | `carrier.csv`, `unit_input_output.csv`, `scenario_parameters.csv`, spec §3.4 carrier list | `eaf_elec` draws priced scrap; every value has a source |
| 6 | A second synthetic premise on the `eaf` set, or a second case of `mvp-steel` | `carb3/data/premises/*.csv` | The default route solves, which proves gaps 2, 4 and 5 are closed there too |
| 7 | The arc furnace row (D-A option 1) | One row in `unit_eligibility.csv`, with a provenance other than `proxy` and a `provenance_ref` the builder does not own, so both build scripts keep it; the exception stated in spec §3.5; tests | See section 7 |
| 8 | Write it up | Spec §3.2 on process sets, note 20, `carb3/README.md` objectives | The new premise and its objective are documented |

Tasks 2 and 3 are independent of each other. Task 4 needs 1 to 3. Task 7 needs 4 and 5.

## 7. Tests for Task 7

- `eaf_elec` is in the supply set for `steel_crude` at `mvp-steel`, beside `bof_converter_cog`.
- With the arc furnace forced, pig iron and sinter activity are zero from 2025 on and the run
  is feasible. This is the claim in section 1, pinned. Two details: force it by leaving the
  converter out of the fixture's eligibility, because `max_share` is keyed by duty and is
  ignored on a unit that supplies an internal product; and assert from 2025, because C5 (no
  building in the start year) means the existing converter must make the 2021 steel.
- With both offered, the run is feasible and the objective is recorded. Which furnace wins is
  an output, not an assertion.
- The existing converter and blast furnace, given an age under D11 (existing plant has an
  age), run at zero and are not rebuilt when the arc furnace takes over. Their fixed opex is
  still paid: the model has no stranding charge.
- The three existing premises' objectives do not move.

## 8. What this plan does not do

- No route switch between process sets (D-A option 2).
- No scrap supply cap, no steel quality grades, no direct reduced iron.
- No change to the R model.

## 9. Review record

Reviewed 2026-12-05 by a fresh-context reviewer against the data, the spec and the `carb3`
code at `b0a6fba`. It confirmed every coefficient, carrier flag, process-set and screen claim
in sections 2 to 4, and that an eligibility row at `bof_steelmaking` does put `eaf_elec` in
the supply set for `steel_crude`. Its findings, all folded in above:

| Finding | Where it landed |
|---|---|
| `max_share` cannot force the arc furnace: it is ignored on an internal-supply unit | Section 7, second test |
| "Zero in every period" is unreachable: nothing is built in the start year | Section 7, second test |
| The iron route falls away only after the rolling mill's gas draws go | Section 1 |
| Gap 3 did not say what the premise screen does | Section 4, gap 3; Task 1 |
| The blast furnace gas surplus becomes an electricity surplus that cannot be exported | Section 4, gap 6; Task 4 |
| The coke oven unit has two recorded blockers | D-C; Task 3 |
| The row is an exception to the node-keyed rule; the build scripts already keep it | D-A; Task 7 |
| "One duty" and "stranded" were loose | Sections 2 and 7 |
