# 29. The carrier balance and the four ways a stream leaves a site

*Written 2026-12-08. Status: explainer. It describes the live specification
(`docs/specs/2026-08-28-carb3-site-energy-system-implementation.md`) §3.4, §5.2, §5.4 and
§5.5, the `carb3` slice on `main`, and `docs/notes/data/carrier.csv` as of `fork/main` at
this date.*

This note explains how the model keeps every carrier in balance at a premise, and which
carriers may be made in excess and then disposed of or exported. It also explains three
`carrier.csv` columns that decide this: `may_dispose`, `may_export` and `is_indirect`.

## 1. One equation balances every carrier: C8 (carrier balance)

For every carrier $c$ in every period $t$ at the premise (spec §5.5, C8), in plain words:

> **unit outputs + imports + heat cascaded down from a hotter band**
> **= unit inputs + exports + disposal + capture + heat cascaded to a colder band**

| Term | Symbol | What it is |
|---|---|---|
| Unit flows | $\iota_{u,c,\theta}$ × activity | Every row of `unit_input_output.csv`: fuel drawn, co-products, reject heat, CO₂ produced |
| Import | $m_{c,k,t}$ (at a connection) or $m_{c,t}$ (delivered by road or rail) | Declared only where `may_import` is true |
| Export | $x_{c,k,t}$ | Declared only where `may_export` is true **and** a `premise_connection` row carries the carrier |
| Disposal | $d_{c,t}$ | Declared only where `may_dispose` is true |
| Capture | $\Gamma_{u,c,t}$ | A capture train's draw on a CO₂ carrier, set by C14 (a capture train treats its hosts' flue gas) |
| Cascade | $h_{c \to c',t}$ | Heat flows down a band and cooling up one, at no cost, and never the reverse |

C8 is an **equality**. A surplus with no permitted exit therefore makes the premise
infeasible. **The flags decide which surpluses are permitted:** a variable that is never
declared is an exit that does not exist.

Spec §3.4's boundary rule states the consequence: every stream ends in exactly one of four
ways. It is **delivered to a duty**, **exported**, **disposed of**, or **lost inside a unit**
(the shortfall between a unit's inputs and its outputs).

## 2. How C1 (duty satisfaction) and C8 share a unit's output

This split is what makes a surplus possible at all.

- A unit's activity has two parts: $z_{u,q,t}$, dispatched to a duty, and $z^{\circ}_{u,t}$,
  released into the carrier balance. Total activity is their sum (§5.2).
- **The primary output enters C8 only through $z^{\circ}$.** The part dispatched to a duty is
  counted in C1 instead, so the same PJ cannot both meet a duty and feed another unit.
- **Co-products, reject heat, inputs and CO₂ scale with total activity.** A CHP makes
  electricity whether its heat went to a duty or not, and that electricity always lands in C8.
- C1 is also an equality, $\sum_{u \in U_q} z_{u,q,t} = D_{q,t}$, so a unit cannot
  over-supply a duty. A surplus of a primary output has to go through $z^{\circ}$ and then
  leave by export, by disposal, or into another unit.
- **An internal product reaches its consumer only through C8** (D16, an internal product is a
  carrier, not a duty). A kiln's `clinker` has no duty; the kiln's whole activity is
  $z^{\circ}$, and the cement mill's draw pins it.

## 3. Which carriers may be in surplus, by kind

The flags as they stand in `carrier.csv`:

| `carrier_kind` | Carriers | `may_import` | `may_export` | `may_dispose` | Where a surplus can go |
|---|---|---|---|---|---|
| `primary`, bought in | `natural_gas`, `coal`, `hydrogen`, `biomethane`, `lpg`, the oils, the biomasses, `coke`, `coking_coal`, `waste_derived_fuel`, `organic_waste`, `petroleum_products_misc` | yes | no | **no** | Nowhere, by design: the model cannot buy gas and dump it |
| `primary`, `electricity` | `electricity` | yes | **yes** | no | Export only |
| `primary`, site by-product | `blast_furnace_gas`, `coke_oven_gas` | no | no | **no** | **Nowhere.** Every PJ made must be burnt on site (section 6) |
| `intermediate` | the heat, drying and cooling bands, `motive_power`, `electric_service`, the five reject source classes | no | no | **yes** | Disposal, or the cascade to a lower band |
| `emission` | `co2_process`, `co2_fuel_fossil`, `co2_fuel_biogenic` | no | no | **yes** | Vented (carbon charged where `carbon_charge` is `charged`) or captured |
| `product`, internal | `clinker`, `sinter`, `pig_iron`, `quicklime`, `steel_crude`, the two `paper_before_*` | no | no | **no** | Nowhere: the downstream unit's draw fixes how much is made |
| `product`, sold | `cement`, `steel_hot_rolled`, `lime`, `glass`, `aluminium`, `ammonia`, `hvc`, `paper_basic`, `petroleum_products`, `co2_captured` | no | **yes** | no | Export only |

**`may_dispose` is derived, not chosen** (§3.4): true for `intermediate` and `emission`,
false for `primary` and `product`. The rule is the safety argument in §5.2. Disposing of a
primary carrier would let the model import gas and dump it; disposing of a product would let
it build a kiln and throw the clinker away. Neither is optimal, but neither should be
expressible. The column exists so the LP builder reads the value rather than re-deriving it.

### 3.1 What disposal means for high-grade heat

A $d_{c,t}$ on `heat_gt1000` does not stand for a quench or a dump stack. Heat that a real
furnace fails to deliver is already modelled elsewhere, as `reject` rows onto the flue-gas
source classes (`reject_flue_clean` and the others) or as losses inside the unit. A disposal
on a heat band means only "made at that grade and given to nothing". Because heat costs fuel
and disposal earns nothing, the solver uses it only when something forces a surplus: a
minimum load or `min_duty`, incumbent plant that must run, or a unit run for another output.

## 4. Conditions an export must meet

`may_export` is necessary, not sufficient. An export also needs all of:

1. **A connection carrying the carrier.** Leaving the site means going onto a network (§5.2).
2. **A price or tariff in every period.** A carrier with an export variable and neither an
   `export_price` nor a `co2_transport_tariff` series complete in every period is refused at
   load, because an unpriced export is free disposal (§5.4). Captured CO₂ has a tariff and no
   price, so exporting it is a cost.
3. **C11 (connection capacity).** Export at a connection is bounded by its export rating. A
   blank `premise_connection.export_capacity` is 0 for an energy carrier, and does not bound a
   mass carrier.
4. **C9 (infrastructure availability).** CO₂ cannot be exported before the cluster's
   transport window opens.
5. **C13 (a cap is not routed through a consumer).** A capped unit's energy leaving by export
   or disposal is traced through $\upsilon_{k,c,t}$, so an export counts as an uncapped use.

**In today's data only `co2_captured` passes condition 2.** Its `co2_transport_tariff` covers
all seven periods. `electricity` has `export_price` rows for 2025 to 2050 and **none for
2021**, so its export variable is never declared and surplus electricity has no exit. No
`product` carrier has an `export_price` row.

## 5. Two related columns

**`is_indirect`** marks a carrier whose emissions happen where it was made, not where the site
uses it. Two carriers carry it: `electricity` and `hydrogen`.

- A6 (the problem builder) derives fuel CO₂ only for carriers that are `primary` and **not**
  `is_indirect` (§3.4, §5.1's $\mathcal{C}^{\text{burn}}_u$). An electric boiler or a hydrogen
  burner therefore makes no CO₂ carrier.
- §7.8 (an indirect carrier is charged on the import) charges the grid factor on $m_{c,k,t}$,
  the import, so self-generated power is not charged as if it came from the grid. Hydrogen is
  indirect because burning it makes water; its CO₂ belongs to whoever produced it.
- It is configuration, not a list in code (§7.4), unlike COMIT's `R/fct_emissions.R:180-183`.

**`carbon_charge`** decides whether a disposed emission carrier costs money: the carbon term in
§5.4 sums $d_{c,t}$ over `charged` carriers only. Disposal of an energy carrier has no cost
and no reward.

## 6. What the `carb3` slice builds, against the spec

| Spec element | In the slice |
|---|---|
| $z^{\circ}$ for every unit | Only for supply units (a kiln's `clinker`, a capture train's `co2_captured`) and duty units whose primary output another unit draws. Other units cannot make a surplus of their primary output |
| Cascade $h$ in C8 | **Not built.** C10 (the grade cascade) is an eligibility filter on duties only, so a heat surplus at one band cannot feed a unit whose input sits at a lower band |
| C11 per connection | **Not built.** Export is bounded by `export_capacity` summed over the connections, run flat out ($\text{MW} \times 0.031536$ PJ/yr) |
| Connection-indexed import | Imports are site-level $m_{c,t}$ only |
| C9 | Only as the CO₂ export window |
| §7.8 | **Not built.** Indirect emissions are neither charged nor reported, so imported electricity and hydrogen carry no carbon in the slice's results |

## 7. Open points

1. **The steel by-product gases have no exit.** Both are `primary` with all three flags
   false, so C8 forces every PJ to be consumed on site. Nothing makes `coke_oven_gas` at all
   (no unit has a `coproduct` row on it), so every unit drawing it, `blast_furnace_coke` and
   the rolling mills among them, is held at zero. `blast_furnace_gas` is made at 3.44781 PJ per
   Mt of pig iron; what the rolling mill and `hisarna_coal` do not take must go to
   `chp_bfg_gas_turbine`, whose electricity has no exit either (section 4). Real works flare
   the surplus. Both gaps are recorded in [note 26](26_arc_furnace_at_steel_site_plan.md),
   blockers 3 and 6. The options are a flare unit that turns the gas into vented CO₂, or a
   change to the boundary rule.
2. **Disposal of energy is free.** The model can run a unit for one output and dispose of the
   other at no cost. A CHP run for its electricity with its heat dumped is the clearest case;
   real sites pay for a dump radiator or bypass and lose efficiency. Setting `may_dispose`
   false on the hot bands is the wrong fix: it contradicts §3.4's derivation and turns forced
   surplus into infeasibility. A small dump cost per PJ of disposed heat, possibly on the hot
   bands only, would close it, and it is a §5.4 objective change.
3. **Surplus electricity has no exit.** Until `export_price` has a 2021 row, any premise whose
   generation exceeds its electric draws in some period is infeasible (section 4).
4. **High-temperature supply is thin.** One unit (`kiln_ht_gas`) has `heat_gt1000` as its
   primary output, against 18 rows of `activity_process_duty_profile.csv` that name the band. For
   >1000 °C, missing supply is the larger risk than excess disposal.
