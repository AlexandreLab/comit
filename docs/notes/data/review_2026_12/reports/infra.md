# Lane `infra` (INF): report

## The plain answer

The CO₂ network dates are right for Teesside and Merseyside, but **the Humber rows are wrong**. They say CO₂
transport reaches `humber` and `humber2` in 2030, citing a DESNZ page that actually puts the East Coast
Cluster "in Teesside" and Viking "in the Humber". The Humber has no final investment decision and no published
operational date. Under the table's own rule (FALSE where no date is published, as for Acorn), those rows
should be FALSE. The cement worked example premise sits at `humber`, so this is the one change that alters a
solve.

The hydrogen rows (FALSE everywhere) are still right. The October 2026 Budget makes them more so: it cut
£500m from hydrogen.

The eligibility constraint values are still the worked examples' own numbers. One of them now contradicts a
real project: `ccs_amine` at a cement works has `earliest_year` 2035, but Padeswood's amine capture train on a
UK cement kiln is commissioning in 2029.

## Coverage and how far I got

| Table | Rows | Covered |
|---|---|---|
| `infrastructure_scenario.csv` | 189 | All 27 (carrier, cluster) series checked against December 2026 evidence. Tariffs and capacity limits searched again |
| `unit_eligibility.csv`, constraint columns | 19 rows with a value | All 19 read. `earliest_year` researched for the cement capture trains. The other values are recorded as unsourced, without new research |
| `duty_scale_index.csv` | 0 (header only) | Nothing to source. The spec allows an empty table; raised as a question |
| `unit_bill_of_materials.csv` | 24 | All rows. Lifetimes sourced from the Danish Energy Agency storage catalogue (updated July 2026). Capex shares cross-checked against `unit.csv` |

Priorities 1 to 3 (values that bite, low or proxy rows, outdated sources) are done for this lane. For
priority 4 (spot-checks), I checked the 11 distinct infrastructure provenances against their cited pages:
**7 of 11 hold.** The four that fail are:
- the two Humber provenances (the cited page does not say what they claim);
- the Merseyside provenance (the quoted sentence is no longer on the page, which was updated 20 Nov 2026);
- the Acorn provenance (its "after the 2025 Spending Review" wording is not on the page).

The eligibility and bill-of-materials rows cite only in-repo worked examples, so there was nothing external to
spot-check them against.

## Counts

28 findings: **3 P0, 19 P1, 6 P2**.

| issue_type | n |
|---|---|
| unsourced_value | 9 |
| citation_mismatch | 4 |
| outdated_source | 5 |
| value_disagrees | 3 |
| gap_filled | 2 |
| gap_confirmed | 2 |
| unit_or_basis_error | 1 |
| other | 2 |

Actions: 13 `fix`, 12 `flag`, 3 `question`.

## The five findings that matter most

1. **INF-001 to INF-003 (P0):** `co2_transport` is TRUE at `humber`/`humber2` from 2030 on a misread source.
   - The facts: ECC's December 2024 FID covers the Teesside network only. NEP's Humber pipeline is at
     development engineering. Viking's development grant runs from April 2026 for 2.5 years, with no FID.
   - The 2030 rows can simply be fixed to FALSE.
   - For 2035 to 2050 you need to choose (see the questions below).
2. **INF-009 (P1):** `ccs_amine` `earliest_year` 2035 at Cement Works should be 2029.
   - Source: Heidelberg Materials, Padeswood FID 25 Sep 2025, "commissioning foreseen in 2029". Brevik has
     been running amine capture on a cement kiln since June 2025.
   - Flagged rather than fixed, because the cement worked example narrates 2035 and must change with it.
3. **INF-020/021 (P1):** `pv_battery_2h`'s capex shares (and its `unit.csv` capex and fixed_opex) still use
   the old battery cost of 0.58 and PV O&M of 0.011.
   - `battery_2h` was re-sourced to 0.6884 and the PV O&M to 0.006, but the hybrid was not updated.
   - New shares: 0.47386 / 0.52614.
4. **INF-022 to INF-026 (P1):** component lifetimes, from the DEA storage datasheet.
   - Li-ion: 15 years is the DEA's 2020 value. A 2025 build gets 20, so still one replacement in 30 years.
   - Hot-water store: the blank can be filled with 40 years (range 30 to 50), and 0 replacements.
5. **INF-006 (P1):** the hydrogen provenance relies on "over £500 million support" (October 2025). The
   28 Oct 2026 Budget saves £500m from hydrogen and names Teesside and Merseyside as the priorities. The values
   stay FALSE.

## Note 20 items touched

- **Item 20** (hydrogen FALSE on all 63 rows): still FALSE on current evidence. The Budget weakens the case
  for the "TRUE from 2035 at four clusters" relaxation. If a runnable hydrogen scenario is wanted, the
  defensible cluster ids are now `teesside` and `mersey` (INF-006).
- **Item 55** (no CO₂ tariff or capacity): I confirmed again that no per-tonne fee is published. Ofgem's CO₂
  transport-and-storage price control sets allowed revenue, not a per-tonne charge (INF-007).
- **Item 13** (`min_duty` unsourced): not re-researched. It is still the worked examples' number.

## Gaps I could not close

- **`earliest_year` for the other units** (INF-010 to INF-013, INF-018): `ccs_amine_mdea`,
  `ccs_oxyfuel(_partial)`, `kiln_calcium_looping_coal` and `heat_pump_ht`.
  - No project or readiness statement was found for most.
  - For full oxyfuel, Holcim Lägerdorf (commissioning reportedly 2028–2029) is the lead. Holcim's page returned
    403, and thyssenkrupp's page loaded but its text could not be extracted. No date is proposed.
- **`max_share`** 0.60 (clinker-substitution grinder), 0.35 (low-carbon cement) and 0.55 (WDF kiln):
  unsourced. I did not open the MPA or BS EN 197 sources.
- **Bill of materials, `capex_share` for the CHP-store, HP-store and electrolyser-battery packages:** blank,
  because the store's cost basis is not in `unit.csv`. DEA sheet 141a gives a specific investment of about
  3.79 M€/GWh storage capacity. That would need a currency-year check and a unit conversion before use, so it
  is not proposed.
- **Grid headroom `capacity_limit`:** not searched. The provenance is reworded to say the TRUE is an
  assumption (INF-008).

## Questions for the owner

1. **Humber 2035 to 2050:** strictly FALSE (as Acorn), or TRUE from 2035 on Harbour's developer target of
   "15 mtpa by 2035" (low confidence)? Either way, the cement worked example's §6.2 "CO₂ transport reaches
   humber in 2030" must change.
2. **`ccs_amine` `earliest_year`:** move the data to 2029 and the cement worked example with it, or keep
   2035 as a deliberate scenario assumption, labelled as such?
3. **Hydrogen `earliest_year` 2035** on `boiler_lt_hydrogen` and `chp_hydrogen_ccgt` (INF-016/017): the food
   and drink example says hydrogen units are held by C9 (infrastructure availability) and not by
   `earliest_year`, yet gives these two a year. Blank them?
4. **`kiln_dry_wdf` `max_share` 0.55** sits on `kiln_pyroprocessing`. That process has no duty under D16 (an
   internal product is a carrier, not a duty), so the cap has nothing to scale. Should it be read against
   `known_activity`, or rejected? It also looks like a fuel-substitution rate rather than an output share
   (INF-019).
5. **`electrolyser_pem`:** DESNZ (2021) replaces PEM stacks, 60% of capex, every 11 years over a 30-year
   life. Should the bill of materials carry a stack component, or do COMIT's costs already include it
   (INF-027)?
6. **`duty_scale_index`** is empty, so every duty stays flat to 2050. Is that intended for the published
   scenario?

## For other lanes

- **units:**
  - `unit.csv` `pv_battery_2h`: capex should be (0.62 + 0.6884) / 1.5 = **0.87227** £m/MW, and fixed_opex
    (0.006 + 0.5 × 0.0105) / 1.5 = **0.0075**. Both still use the old fixtures 0.58 and 0.011.
  - `battery_2h/4h` lifetime 15: DEA sheet 180 gives 20 for 2025 and 30 from 2035.
  - `chp_thermal_store_*` and `hp_thermal_store_*` have no lifetime.
  - `electrolyser_pem` stack basis (INF-027).
- **refs:**
  - `references.csv`, `CARB3_WE_FOODDRINK`: the title contains an unquoted comma, so "food and drink" lands
    in `publisher` and the remaining fields shift. The title also contains an em dash.
  - `ONS_YBGB` parses to 10 fields.
  - `HYNET_T1_EXPANSION_2026`: the page no longer carries the quoted "operational from 2028" sentence.
- **prices:** the synthetic £40/t `co2_transport_tariff` is still the only CO₂ price. No published
  per-tonne transport-and-storage fee was found.
- **Spec and worked examples (coordinator):**
  - The cement example's §1.11, §3.4 and line 970 depend on INF-001 and INF-009.
  - The food and drink example's line 613 conflicts with its own `earliest_year` 2035 on two hydrogen units.

Files: `findings.csv` (28 rows), `references_new.csv` (10 refs, every URL opened 2026-12-07),
`blocked_urls.txt` (2), and `scripts/` (`govtext.py`, `xlsx_dump.py`, `write_findings.py`). The downloads are
under `downloads/`.
