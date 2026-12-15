# 27. How the duties of a site are derived

*Written 2026-12-06. Status: guide. It describes the `carb3` code on `main` at `c374ae4`
(`carb3/src/carb3/duties.py`, function `derive_duties`) and the live specification, sections
3.1.2, 3.3, 3.9 and 3.10.*

This guide uses short sentences and one meaning for each word, in the manner of ASD-STE100
Simplified Technical English. Table names, column names and identifiers are written as they
are in the files.

## 1. Purpose

This guide tells you:

- what a duty is;
- which tables the code reads to make the duties;
- the rules the code applies, in their order;
- the steps to follow when you add a new site;
- two examples: a cement works, which the model solves, and a steel works, which it does not
  solve yet.

## 2. Terms

| Term | Meaning in this guide |
|---|---|
| Site | One premise. One row in `premise_record.csv`. |
| Process | One step of the site's work, for example `kiln_pyroprocessing`. |
| Unit | One type of equipment, for example `kiln_dry_gas`. A unit operates at a process. |
| Carrier | A thing that flows: an energy form, a product or an emission. One row in `carrier.csv`. |
| Duty | A quantity of one carrier that the model must supply at one process in each period. |
| Product | A carrier with `carrier_kind` = `product`. It is measured by mass (Mt/yr). |
| Sold product | A product with `may_export` = true. It leaves the site. |
| Internal product | A product with `may_export` = false. The site makes it and uses it. |
| Service carrier | A carrier with `carrier_kind` = `intermediate`, for example `motive_power` or `heat_60_100`. It is measured by energy (PJ/yr). |
| Base year | The year in `premise_record.data_year`. |

## 3. The main idea

A duty is a demand. The model must supply each duty in each period. This is constraint C1
(duty satisfaction).

There are two types of duty:

- **A product duty.** The site sells a product. The duty is the mass of that product.
- **An energy duty.** A process needs an energy service. The duty is the quantity of useful
  energy.

An internal product has no duty. The unit that uses the internal product draws it from the
carrier balance, which is constraint C8. The balance then sets the output of the unit that
makes it. This is design decision D16 (an internal product is a carrier, not a duty).

## 4. The tables

Do not confuse these tables. Only the last line is a list of demands.

| Table | Location | What it contains | Is it a list of demands? |
|---|---|---|---|
| `activity_process_register.csv` | `docs/notes/data/` | The processes that each activity can have. | No |
| `activity_process_duty_profile.csv` | `docs/notes/data/` | For each process: the carrier it needs, the grade and the `duty_share`. | No. It is a description. |
| `carrier.csv` | `docs/notes/data/` | Each carrier, its `carrier_kind` and its `may_export` flag. | No |
| `unit_input_output.csv` | `docs/notes/data/` | What each unit makes and what it draws. | No |
| `unit_eligibility.csv` | `docs/notes/data/` | The processes at which each unit can operate. | No |
| `duty_scale_index.csv` | `docs/notes/data/` | A multiplier for each period, by activity, site or process. | No |
| `premise_process_detail.csv` | `carb3/data/premises/` | The processes of the site, their dates and their size (`known_activity`). | No. It gives the size. |
| `premise_process_unit.csv` | `carb3/data/premises/` | The units that the site has at each process. | No |
| `premise_throughput.csv` | `carb3/data/premises/` | The mass of each product that the site makes in a year. | Only for a sold product. |
| The duties | Made by the code, not a file | One line for each process and carrier, with a quantity for each period. | **Yes** |

## 5. The procedure the code follows

The code does these steps for one site.

1. **Find the processes of the site.** Read `premise_process_detail.csv`. Keep the rows that
   are valid in the base year.
2. **Find the units of each process.** If `premise_process_unit.csv` has rows for the
   process, use the units in those rows. If it has no row for the process, use all the units
   that `unit_eligibility.csv` permits there. This includes the units that are permitted for
   the full activity, for example `pv_rooftop`.
3. **Refuse a product process that names no unit.** If the process has no row in
   `premise_process_unit.csv`, and one of the permitted units makes a product, stop the run.
   Without this step, one permitted unit that makes no product causes the test in the
   subsequent step to fail, and the code reads a mass as an energy.
4. **Do the product test on each process.** Look at the primary output of each unit from
   step 2. If each primary output is a product, the process is a product process. Go to
   step 7 for that process. Do not do steps 5 and 6.
5. **Read the size of the process.** Read `known_activity`. If it is blank, the process gets
   no duty. The run report lists the process.
6. **Make the energy duties.** For each row of the process in
   `activity_process_duty_profile.csv`:

   `duty = known_activity × duty_share`

   The duty is on the carrier and the grade of that row.
7. **Make the product duties.** Read `premise_throughput.csv`. Keep the rows of the base
   year. For each row whose carrier is a sold product, make a duty. The quantity is the
   `quantity` of the row. The process is the process whose units make that product. Ignore
   the rows of an internal product.
8. **Apply the scale index.** Multiply each duty by the value of `duty_scale_index.csv` for
   each period. If the index has no row, each period gets the base-year quantity.

## 6. The rules

### 6.1 Rules that decide if a duty exists

| # | Rule | Result |
|---|---|---|
| Rule 1 | The units of a process all make a product. | The process gets no energy duty. Its row in the duty profile is a description only. |
| Rule 2 | A process makes a sold product, and `premise_throughput.csv` has a row for it in the base year. | The process gets one product duty. |
| Rule 3 | A process makes an internal product. | The process gets no duty. Constraint C8 (the carrier balance) sets its output. |
| Rule 4 | A process is not a product process and has a `known_activity`. | The process gets one energy duty for each row of its duty profile. |
| Rule 5 | A process is not a product process and its `known_activity` is blank. | The process gets no duty. This is not an error. |
| Rule 6 | A duty profile row names a carrier that is not a service carrier and not a sold product. | The code ignores the row. |

### 6.2 Rules about quantities and units of measure

- The `duty_share` is a share of **useful energy**, not of fuel (specification, section 3.3).
- The shares of one process must add up to 1.
- `known_activity` is in the output unit of the process. For an energy process it is PJ/yr of
  useful energy. For a product process it is Mt/yr of product.
- `known_activity` cannot be zero. If a process has no demand, leave the field blank.
- A product duty is in Mt/yr. An energy duty is in PJ/yr. Rule Rule 1 keeps a mass from being
  read as an energy.
- The code reads only the base year. Rows of other years are history.

### 6.3 What `known_activity` does on a product process

On a product process the code does not use `known_activity` to make a duty. It uses the field
only to do a check of the minimum size of a unit (`min_duty` in `unit_eligibility.csv`).

Thus, for a product, the same number can be in two tables:

| Number | `premise_throughput.quantity` | `premise_process_detail.known_activity` |
|---|---|---|
| A sold product | The code uses this value as the duty. | The code does not use this value for the duty. |
| An internal product | Evidence only. No code reads it at this time. | Used only for the minimum-size check. |

### 6.4 Conditions that stop the run

| Condition | Message contains |
|---|---|
| No process row is valid in the base year. | `no_process_valid_in_base_year` |
| A process has no row in the duty profile. | `has no activity_process_duty_profile row` |
| A process has no row in `premise_process_unit.csv`, and a unit permitted there makes a product. | `product_process_names_no_unit` |
| A duty is on a graded carrier and the profile row has no `grade_rank`. | `has no grade_rank` |
| Two rows give the same process and carrier. | `is derived twice` |
| A throughput row is on a sold product, and no process of the site makes that product. | `no process valid at the base year runs a unit` |
| A throughput quantity is zero or less. | `requires > 0` |
| The scale index names a process that has no duty. | `duty_scale_no_duty` |

## 7. Steps to add a new site

Do these steps in the order given.

1. **Select the activity and the process set.** Find the activity in
   `activity_process_register.csv`. If the activity has more than one process set, write the
   set in `premise_record.process_set_id`. If you leave the field blank, the model uses the
   default set.
2. **List the processes of the site.** Write one row in `premise_process_detail.csv` for each
   process that the site operates. Give the first year of each process.
3. **Sort the processes into three groups.** For each process, look at the primary output of
   its units in `unit_input_output.csv`, then read `carrier.csv`:
   - Group A: the units make a sold product.
   - Group B: the units make an internal product.
   - Group C: the units make a service carrier, or the process has no unit.
4. **Name the units of each process in groups A and B.** Write them in
   `premise_process_unit.csv`. This step is mandatory. If a process in group A or B has no
   row there, the run stops (`product_process_names_no_unit`).
5. **Give the mass of each sold product (group A).** Write one row in
   `premise_throughput.csv` for the base year. This row is the product duty.
6. **Do not give a duty to an internal product (group B).** The model calculates its output.
   You can write its mass in `known_activity` as evidence.
7. **Give the size of each energy process (group C).** Write `known_activity` in PJ/yr of
   useful energy. If the energy of the process is already in the coefficients of a product
   unit, leave `known_activity` blank. If you do not, the model counts that energy two times.
8. **Make sure that each process has rows in the duty profile.** If the rows are missing,
   the run stops.
9. **Make sure that the internal products are connected.** Each internal product must have a
   unit that makes it and a unit that draws it. Read the coefficients in
   `unit_input_output.csv`.
10. **Make sure that each unit can be costed.** Each carrier that a unit draws must have a
    price for each period, or a unit on the site must make it. The model removes a unit that
    does not obey this rule.
11. **Add scale index rows only for processes that have a duty.** A row for a group B process
    stops the run.
12. **Run the model and read the duty list.** Run `make carb3-run PREMISES="<premise_id>"`.
    Compare the duties with the table that you made in step 3. Read the list of processes
    that have no size.

## 8. Example 1: the cement works (`mvp-cement`)

The model solves this site. The figures below come from the code.

### 8.1 The groups

| Process | Units named | Primary output | Group |
|---|---|---|---|
| `cement_grinding` | `grinder_mixer_elec` | `cement`, sold product | A |
| `kiln_pyroprocessing` | `kiln_dry_coal`, `kiln_dry_gas` | `clinker`, internal product | B |
| `quarrying_crushing` | `motor_elec` | `motive_power` | C |
| `raw_grinding_blending` | `motor_elec` | `motive_power` | C |
| `raw_meal_homogenisation` | `motor_elec` | `motive_power` | C |
| `packing_dispatch` | `motor_elec` | `motive_power` | C |
| `clinker_cooling` | `motor_elec` | `motive_power` | C, no size |
| `site_services` | three units | service carriers | C, no size |

### 8.2 The duties

| Process | Rule | Calculation | Duty |
|---|---|---|---|
| `cement_grinding` | Rule 2 | throughput row for `cement` | 1.13 Mt/yr of `cement` |
| `raw_grinding_blending` | Rule 4 | 0.1008 × 1.0 | 0.1008 PJ/yr of `motive_power` |
| `raw_meal_homogenisation` | Rule 4 | 0.0252 × 1.0 | 0.0252 PJ/yr of `motive_power` |
| `quarrying_crushing` | Rule 4 | 0.021 × 1.0 | 0.021 PJ/yr of `motive_power` |
| `packing_dispatch` | Rule 4 | 0.021 × 1.0 | 0.021 PJ/yr of `motive_power` |
| `kiln_pyroprocessing` | Rules 1 and 3 | none | none |
| `clinker_cooling` | Rule 5 | none | none |
| `site_services` | Rule 5 | none | none |

### 8.3 Points to note

- The kiln has a `known_activity` of 0.85 Mt of clinker. The code does not use it for a duty
  (section 6.3).
- The duty profile gives the kiln a row for heat above 1000 °C. Rule Rule 1 makes this row a
  description. Without Rule 1, the code would read 0.85 Mt as 0.85 PJ of heat.
- The grinder draws clinker. The balance thus sets the kiln output at 0.85 Mt/yr.
- A second grinder unit uses less clinker. The model can select it because clinker has no
  fixed duty.
- `clinker_cooling` has no size because the source data has no electricity figure for it.
  This is a data gap, not a design decision.
- `site_services` has no size for the same reason. `activity_process_energy_share.csv` has
  no `Cement Works` share for it on any vector, so the premise's `known_activity` is blank
  and Rule 5 gives no duty. A cement works does use energy for offices, lighting and space
  heating, so this is also a data gap. When a share is added, the other shares on that vector
  must be lowered to keep their sum at 1.00.

## 9. Example 2: an integrated steel works

**The model does not solve this site at this time.** No steel site is in
`carb3/data/premises/`. Note 26 gives the six gaps and the plan. This example shows only how
the duty rules apply.

The site uses the process set `bf_bof` (blast furnace and oxygen converter). It has nine
processes.

### 9.1 The groups

| Process | Units to name | Primary output | Group |
|---|---|---|---|
| `hot_rolling` | `rolling_mill_reheat_gas` | `steel_hot_rolled`, sold product | A |
| `bof_steelmaking` | `bof_converter_cog` | `steel_crude`, internal product | B |
| `blast_furnace_ironmaking` | `blast_furnace_coke` | `pig_iron`, internal product | B |
| `sinter_plant` | `sinter_plant_coke` | `sinter`, internal product | B |
| `continuous_casting` | a motor | `motive_power` | C |
| `secondary_metallurgy` | a furnace | heat above 1000 °C | C |
| `reheat_furnaces` | a furnace | heat above 1000 °C | C |
| `site_services` | boiler, motor, chiller | four service carriers | C |
| `coke_ovens` | no unit is available | none | C, no unit |

### 9.2 The duties

| Process | Rule | Duty |
|---|---|---|
| `hot_rolling` | Rule 2 | The mass of `steel_hot_rolled` in `premise_throughput.csv`. This is the one product duty. |
| `bof_steelmaking` | Rules 1 and 3 | None. The rolling mill draws 1.19578 Mt of `steel_crude` for each Mt of hot rolled steel. |
| `blast_furnace_ironmaking` | Rules 1 and 3 | None. The converter draws 0.95315 Mt of `pig_iron` for each Mt of crude steel. |
| `sinter_plant` | Rules 1 and 3 | None. The blast furnace draws 1.30573 Mt of `sinter` for each Mt of pig iron. |
| `continuous_casting` | Rule 4 | `known_activity` × 1.0, as `motive_power`. |
| `secondary_metallurgy` | Rule 4 | `known_activity` × 1.0, as heat above 1000 °C. |
| `site_services` | Rule 4 | `known_activity` × 0.595762 (space heat), × 0.347596 (electrical), × 0.031785 (motive), × 0.024857 (cooling). |
| `reheat_furnaces` | Rule 5 | None. Leave `known_activity` blank. |
| `coke_ovens` | Rule 5 | None. Leave `known_activity` blank. |

### 9.3 Points to note

- The chain has three internal products. The cement works has one.
- The duty is on hot rolled steel, not on crude steel. A site that sells slab or billet has no
  sold product carrier at this time.
- Leave `reheat_furnaces` blank. The rolling mill unit already includes its reheat fuel
  (1.382 PJ of natural gas for each Mt). A duty there would count the fuel two times.
- Leave `coke_ovens` blank. Coke is a fuel carrier, not a product. Rule Rule 1 does not apply, so
  a `known_activity` would make a heat duty that no correct unit can supply.
- Name the units of `hot_rolling` and of the three internal product processes (step 4 of
  section 7). If you name none, the run stops.
- If the model selects an electric arc furnace to make `steel_crude`, the converter stops. The
  draw of pig iron and of sinter then goes to zero. No duty keeps the blast furnace in
  operation (note 26).

## 10. Open points

| Point | Status |
|---|---|
| A row for an internal product in `premise_throughput.csv` has no reader in the code. | Open. Raised by Alexandre on 2026-12-05. One option is to permit only sold products in that table. |
| A product figure can be in `premise_throughput.csv` and in `known_activity`. | Open. Related to the point above. |
| A process that has a duty and no row in `premise_process_unit.csv` has no existing plant. The run then has no solution in the first period. | Open. The code does not refuse it at the start. |
| The code cannot calculate a duty from metered energy. | Open. This is algorithm A4 (the back-solve of installed capacity), which is not built. |
| `clinker_cooling` and `site_services` of the cement works have no size. | Open. Data gap. |
| The steel works cannot be solved. | Open. See note 26. |
