# Verification report, lane vf_duty (2026-12-07)

**Plain answer:** I checked 42 fixes from four lanes. 41 can be applied: 21 as proposed and 20 with my corrections. One is rejected. Most corrections are only page pointers. Two need more than that. The FCC (fluid catalytic cracker) pair keeps its current share and only changes tier, because the proposed share is on the wrong basis. OPT-010 had a clause no source supports, which I removed.

| Verdict | Count | Findings |
|---|---|---|
| confirmed | 21 | DA-026 to DA-029, DB-017 to DB-020, OPT-001, OPT-009, OPT-012, OPT-022, OPT-024, OPT-025, SH-002 to SH-007, SH-011 |
| corrected | 20 | DA-011, DA-025, DB-003 to DB-012, DB-015, DB-023, DB-024, DB-026 to DB-029, OPT-010 |
| rejected | 1 | DB-025 |
| unverifiable | 0 | |

I opened every source fresh into `downloads/` and got HTTP 200 for each. Nothing was blocked. I did the arithmetic again for every share, and every one reproduces.

## Rejection

- **DB-025** (Motor Vehicle Works, space_heating to heat_lt60): the register lists this process's plant as "gas-fired make-up air units; space heating boilers". Boilers mean a wet circuit, which is the very case note 20 item 73 gave as the argument against heat_lt60. The finding's claim that "the register names warm-air or radiant heaters" does not hold for this row.

## Corrections that change substance

- **DB-009, DB-010** (refinery `fcc`, MOT 0.206 / PHEAT 0.794): the arithmetic is right but the basis is wrong.
  - The FCC fuel figure in ESREF Table 3 (105.1 TBtu, about 57 kBtu/bbl) is external fuel only. It cannot include the catalyst coke burnt in the regenerator.
  - The REF BREF (p164) says the regenerator supplies "virtually all the heat required in a FCC".
  - UK refinery fuel statistics count that coke: it is 24.8% of UK refinery fuel in the oil roadmap, Section 3.3.4.
  - So on the spec's useful-energy basis, the MOT share would be several times lower than 0.206.
  - No source I read gives coke burn per tonne of feed, so I cannot replace the number. The correction keeps 0.03/0.97 and retiers both rows to `fallback`/`low`, which spec §3.3 requires for a vector-weight derivation.
- **OPT-010**: the clause "a Scunthorpe EAF has planning permission (2024)" is in neither cited source. I replaced it with the National Audit Office (NAO) wording: Jingye declined the £500m conversion offer of 24 March 2025.

## Corrections to pointers only (value applies as proposed)

- **DB-003 to DB-008, DB-011, DB-012, DB-015**: ESREF Table 3 is on printed p24 (pdf p29), not p23. The register and the `references.csv` note carry the same wrong page.
- **DB-023, DB-024, DB-026 to DB-029**: DESNZ_LCHC_NONDOM2022 Table 1 is on pp. 10-11, not pp. 12-13. Note 20 item 73 (line 1273) and `references.csv:337` carry the same error.
- **DA-011**: the malleable-iron footnote belongs to BAT 24, Table 4.7 note (2), not "BAT 30".
- **DA-025**: the options row cites [REF_DESNZ_ELEC] for "Low-temp heat pump duties", not only for the technology readiness level (TRL).

## Paired edits the coordinator must make that are not rows in to_verify.csv

- DB-015: retier the `utilities_steam` STM row (0.90, line 426) the same way.
- SH-011: add two new rows to `activity_default_unit.csv`, boiler_lt_gas at 0.69929 and boiler_lt_oil at 0.05676.
- OPT-022, OPT-024, OPT-025: change the relationship too, which the notes give but `proposed_value` does not.
  - battery_electric_nrmm: none to is_unit.
  - wetted_drained_cathode: none to enables.
  - waste_heat_recovery_process: none to is_unit, on two rows.
- OPT-022, OPT-024, OPT-025: edit the JOIN entries in `build/build_eligibility.py` and regenerate. Options rows feed `unit_eligibility.csv`.
- DB-023 to DB-029 (as applied): regenerate the eligibility join. The space_heating rows in `unit_eligibility.csv` still say "serves SPC on heat_60_100 (rank 2)". After applying, also update the "34 of 48 at band 1, 14 at band 2" count in note 20 (line 323).
- OPT-001: update `trl_basis` to say the TRL 6 rating dates from 2023. Its own text records an industrial delivery announced in 2026. Also update the copy in `process_decarbonisation_options.csv:206`.

## Patterns of error

1. **Inherited page pointers.** Three of the four pointer errors were already in `references.csv` notes or the register, and the reviewers copied them. A pass over `references.csv` notes against the PDFs would find more.
2. **Basis traps in process energy balances.** A process that heats itself (the FCC regenerator) looks like a fired heater in an external-fuel table. Before calling a ratio a "useful energy" share, check what the fuel column includes.
3. **Extending an owner decision beyond its scope.** Note 20 item 73 was decided for site_services rows. Six of the seven extensions fit its argument, but one row's own register contradicts it. Each extension needs checking against that row's equipment.
4. **Unsourced detail in status strings.** OPT-010 added one plausible clause to two quoted sources that do not contain it.
5. **Minor, not acted on.** DA-026 to DA-029 move the tier to `fallback` but leave confidence at `medium`, so the coordinator may want `low`. For SH-002 to SH-007, `references.csv` describes ECUK_2025_U4 as the 2025 edition, while the DUKES 7.4 workbook now also has a 2025 column. Using 2024 for both is consistent and correct.

## Knock-on

I list knock-on per finding in `verdicts.csv`. No affected row is in `carb3/data/reference_mvp/`: its duty profile covers only Cement Works and Food Processing Centre. No `carb3` test quotes a changed value. The quoting files are:
- `DONE_duty_b.md` (lines 120, 126 to 129)
- `DONE_default_unit.md:61` (the 0.264)
- note 20 lines 63, 65, 322 to 323, 1273 and 1459 to 1463
- the register's ESREF page citations
