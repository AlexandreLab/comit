# Lane `duty_b` (tag DB): report

## The plain answer

The 27 activities' tables are mechanically sound: every process's duty shares sum to 1, every vector's energy shares sum to 1, all low/high brackets hold, and every cited `[REF_ID]` exists in `references.csv`. Where a row cites a published table, the citation is almost always right (20 of 22 spot checks were exact).

The weak spots are the multi-duty splits:

- **The refinery's nine splits.** They come from the sector fuel mix and are labelled `published_sec`, but §3.3 forbids that derivation. The refining BREF and the ENERGY STAR refinery guide give per-unit ratios, and on hydrotreating and hydrocracking these put the motive share at 0.20 to 0.25, not 0.03.
- **Paper Mill and salt.** Their coupled splits now have sourced replacements or bounds.
- **Seven space-heating rows** are still at 60–100 °C although their own equipment is warm-air or radiant heaters.

## What I covered and how far I got

- **Scope:** this lane's rows in `activity_process_duty_profile.csv` (256), `activity_process_energy_share.csv` (221) and `activity_process_register.csv` (175).
- **Mechanical checks, done for all rows:**
  - sums per process (§3.3) and per vector (§3.3.1);
  - brackets and key coverage;
  - every reference resolves.
  - Result: 0 failures. Six register processes have no energy-share row, which the build already reported.
- **Priority 1, the multi-duty splits in fallback or forbidden derivations:**
  - done for Oil refinery (9 processes), Paper Mill (2), Mineral Production - Brine `vacuum_evaporation`, and the gas-plant regeneration band;
  - not reached for Shipbuilding, Wafer Fabrication, Large industrial `other_process` and Motor Vehicle Works `paint_shop`. These are the uncoupled cases in note 20 item 1a and need a register split, not a number.
- **Priority 2, fallback/low rows:**
  - the band-only rows (process heating at Large industrial, Works, Workshop; process cooling; Maltings; Mineral Production - Oil) were **not researched**;
  - `site_services` splits are settled by note 20 items 72 and 73 and were not reopened.
- **Priority 3, outdated sources:**
  - ECUK: no row in this lane cites it, and `references.csv` already holds the 2025 edition (`ECUK_2025_U4`).
  - MECS 2022 Table 5.2 is the current edition ("Released: August 2025; next MECS fielded 2027").
- **Priority 4, spot checks:** 22 rows checked against the cited source (below).
- **Priority 5, labels:** one family label error and two citation-context errors.

## Counts

39 findings:

- **By severity:** P0 4 · P1 23 · P2 12.
- **By type:**
  - value_disagrees 21
  - better_source_found 7
  - other 5
  - citation_mismatch 2
  - unsourced_value 2
  - label_error 1
  - broken_link 1
- **By action:** fix 28 · flag 10 · question 1.

New references: 3 (`PPBREF2015_DB`, `HSG274_P2_DB`, `ANDREASEN2020_DB`), in `references_new.csv`.

## The five findings that matter most

1. **DB-003/004 and DB-005/006, P0: refinery hydrotreating and hydrocracking.** Motive power is about 0.20 and 0.25 of useful energy, not 0.03.
   - Sources: ENERGY STAR Table 3, US 2011 per-unit fuel and electricity, with heaters converted at the BREF's 0.85 efficiency. The refining BREF's Tables 3.63 and 3.66 give the ranges (0.05–0.30 and 0.07–0.61).
   - The present 0.03 sits below the BREF minimum for every feed type.
   - Crude/vacuum distillation, reforming, FCC and other units get the same treatment (DB-001/002, 007 to 012).
2. **All nine refinery splits are tiered `published_sec`/medium** although they are the activity's vector shares re-weighted by the sector fuel mix. §3.3 says such a share "can never be tiered above fallback".
   - Hydrogen production (DB-013) and alkylation (DB-014) are flagged: their sources disagree, or the split needs a refrigeration COP.
   - `utilities_steam` (DB-015) has no per-unit source, so only its tier changes.
3. **DB-017 to 020: Paper Mill.** The paper BREF's RCF example mill (Table 6.27, with deinking, as the register describes) gives sourced technical ratios:
   - `paper_machine_drying`: 1,100 kWh/t heat against 60 kWh/t power, so STM 0.948 and MOT 0.052 (now 0.91 and 0.09);
   - `stock_preparation`: 440 kWh/t power against 200 kWh/t disperser heat, so MOT 0.6875 and LTH 0.3125 (now 0.74 and 0.26).
   - This resolves note 20 item 1a for both processes and lifts them from fallback to `published_sec`.
4. **DB-023 to 029: seven standalone `space_heating` rows are still at `heat_60_100`**, at Large industrial NEC, Mill, Motor Vehicle Works, Post Office, Vehicle repair, Works and Workshop.
   - The register lists their plant as warm-air or radiant heaters.
   - Item 73 moved only the `site_services` space heat to `heat_lt60`, so these premises now carry space heat at two grades.
   - The rows still cite the CIBSE Journal article that item 73 says is not to be cited.
   - Fix: `heat_lt60`, rank 1, on `DESNZ_LCHC_NONDOM2022` Table 1. Four more rows in the other lane have the same problem.
5. **DB-022: salt `vacuum_evaporation` motive share 0.29 is twice the ceiling the source allows.**
   - PBL p7 gives 1.6 PJ heat and 0.26 PJ electricity per Mt of salt for the whole site, so MOT ≤ 0.14 even if all electricity were evaporation.
   - Proposed: bound it with share_high. The point value has no source.
   - PBL Table 6 also shows an MVR plant is electricity-dominated, which argues for a named MVR process set.

## Spot-check hit rate

22 rows checked, 20 exact hits and 2 where the quote is real but from the wrong context.

- **Exact hits:**
  - LBNL-50939 Table 2 (compressed air, welding, paint);
  - refining BREF quotes at pdf pages 76, 77, 86, 92, 115 and 124;
  - oil roadmap pp. 31, 36 and 37;
  - DOE stone Tables 9-2 and 9-3;
  - DOE mining bandwidth Exhibit 20;
  - ceramic BREF p96 (bone china firing);
  - tanning BREF pp. 125 and 127;
  - BEES Table B.3 (all five building-services lines and the heating total);
  - MECS 2022 NAICS 332;
  - DESNZ electrification Table 3 (every band placement used);
  - paper roadmap p35;
  - PBL p33.
- **Wrong context:**
  - Hydrocracking's "390 °C and 138 bar" (BREF p433) describes an on-stream catalyst-replacement technique for high-metal feeds (DB-016).
  - Pottery drying's "75–90 °C" is the BREF's figure for **brick** dryers. The tableware drying section gives no temperature, and tile dryers run at 200–350 °C (DB-035).
- **Also noted:** the paper roadmap's Figure 7, the source behind "13% of electrical power", is a chart of **carbon emissions**, not energy (DB-021).

## Gaps I could not close, and where I looked

- **Refinery `utilities_steam`:** no electricity line for utility systems in ENERGY STAR Table 3 or the refining BREF (gap confirmed, DB-015).
- **Paper stock-preparation disperser temperature:** the paper BREF says only "higher temperatures" (pdf p591), so the LTH band stays unsourced.
- **Evaporation share of a salt works' electricity:** PBL gives site totals only; the Salt Association page has no numbers.
- **Amine regeneration temperature:** not found openly. The glycol reboiler at 204 °C (Andreasen 2020) sets the band anyway (DB-033). The EPA glycol page returned 403.
- **PrintCity web-offset report:** returns 404 and has no Wayback copy. Its 13 Newspaper print works citations are unverifiable (DB-036).
- **Not researched for lack of time:**
  - Maltings electricity split (all rows rest on judgement);
  - the process-heating band at Large industrial NEC, Works and Workshop (borrowed annealing furnace);
  - Mill as a whole;
  - Mineral Production - Oil.

## Questions for the owner

1. **Refinery basis.** Take ENERGY STAR Table 3 (US 2011 fleet balance, one number per unit) for the point and the BREF for the range, as proposed? And is the 0.85 heater efficiency the right useful-energy conversion while note 20 item 78b (which stage supplies the incumbent) is open?
2. **Hydrogen production.** The BREF gives a motive share of 0.048 and ENERGY STAR 0.013 (DB-013). Which rules?
3. **Alkylation.** Convert electricity to cooling at `chiller_electric`'s proxy COP of 3, or leave the row fallback (DB-014)?
4. **Gas-plant regeneration.** It moves to 150–400 °C; which family label do you want, PHEAT or STM (DB-033)?
5. **Unsourced energy shares.** 49 energy-share rows labelled `engineering` cite no source (37 at medium confidence; listed in `es_rows_without_ref.txt`). Retier them all to fallback/low (DB-037)?
6. **Vehicle paint drying.** DESNZ Table 3 bands it below 100 °C, the DOE coatings source at 140–180 °C. Keep band 4 (DB-039)?

## For other lanes

- **Lane `duty_a` (or whoever owns those activities):** Aircraft works, Exhaust and tyre centre, Factory and Industrial NEC `space_heating`, plus Laboratory `space_water_heating`, carry the same `heat_60_100` and `CIBSEJ_RETURN` problem as DB-023 to 029. HSG274 Part 2 (2024, para 2.37) replaces the article for any 60 °C hot-water claim.
- **Defaults lane (`activity_default_unit.csv`):**
  - Oil refinery `alkylation` STM at grade 4 defaults to `boiler_lt_gas`, whose output is grade 3. This is note 20 item 25 and not re-reported.
  - If DB-034 moves Mill `other_process` from OTH to MOT, its default-unit row keys on `duty_family` and must move with it.
- **References lane:** PRINTCITY's URL is dead (DB-036). The refining BREF's pdf p105 gives refinery steam networks (MP 7–20 bar at 200–350 °C; LP 3.5–5 bar at 150–200 °C), which would firm up the band-4 refinery steam rows better than the roadmap's pressure-only quote.
- **Eligibility rebuild:** DB-023 to 029 and DB-033 change carriers and grades, so `build/rebuild_eligibility_join.py` and `make data-check` must run after they are applied.

## Files

- `findings.csv` (39 rows; parses).
- `references_new.csv` (3).
- `blocked_urls.txt` (2).
- `es_rows_without_ref.txt` and `reg_rows_without_ref.txt`.
- `scripts/` (extracts and the generators: `write_findings.py`, `refinery_ratio.py`, `find.py`).
- `downloads/`: sources as fetched; nothing in it was executed.
