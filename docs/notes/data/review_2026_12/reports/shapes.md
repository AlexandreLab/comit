# Lane `shapes` (SH): process load shapes and activity default units

Reviewed 2026-12-07. Files: `findings.csv` (24 findings), `references_new.csv` (6 references),
`blocked_urls.txt` (3 URLs), scripts in `scripts/` (stdlib only).

## The plain answer

- **The CHP shares in `activity_default_unit.csv` need rework, and two of them are wrong now.**
  The arithmetic reproduces exactly from the editions it cites. But the ECUK edition it divides
  by has been replaced, and the "Other industries" share is wrong whichever edition is used:
  83% of its numerator is sewage works and waste sites running on biogas.
- **Load-shape magnitudes stay blank.** I found no published process-level duty factor or
  peak-to-mean ratio, which confirms the original lane's result. I could raise the evidence
  behind a few shape classes and seasonalities, not fill the numbers.

## Coverage and how far I got

1. Priority 1 (values the model reads): all 10 `sector_statistic` CHP rows recomputed from
   DUKES 2026 Table 7.4 and both ECUK 2025 and ECUK 2026 end-use tables (`scripts/chp_share.py`).
   I also looked at the residual boiler rows and the fuel splits by eye, and found the distillery
   error and the paper-mill gap. Cement kiln fuel split checked against MPA 2025.
2. Priority 2 (low and assumed rows): I could not re-research the 474 `assumed` default-unit
   rows one by one. Most are `motor_elec`, `chiller_electric` or `generic_process_elec`, the only
   unit in their family, so a source would not change them. For load shapes I raised the evidence
   behind about 22 of the 360 low rows: brick kiln, five beet-sugar campaign rows and 16
   refrigeration rows.
3. Priority 3 (superseded sources): ECUK 2025 has been superseded (SH-001). DUKES_7_4 is already
   the 2026 edition.
4. Spot-check: 15 non-low rows, below.
5. Labels and enums: every enum value is valid in both tables. I found no label errors.

## Findings by severity and type

| Severity | Type | Count |
|---|---|---|
| P1 | unit_or_basis_error | 7 (6 are the paired Other-industries rows, 1 is the fuel-basis flag) |
| P1 | value_disagrees | 4 |
| P1 | outdated_source | 1 (covers 238 rows) |
| P1 | other (question) | 1 |
| P2 | better_source_found | 7 |
| P2 | citation_mismatch | 2 |
| P2 | gap_confirmed | 2 |

No P0. Actions: 16 `fix`, 7 `flag`, 1 `question`. The slice does not read `activity_default_unit`
yet (§3.16), so none of these changes a solve today.

## The five findings that matter most

1. **SH-002 to SH-007:** the 0.264 CHP share on Industrial NEC, Works and Large industrial NEC
   counts sewerage and waste-management CHP. These are 2105 of 2545 GWh, and 84% of the sector's
   CHP fuel is biogas. Counting only the manufacturing rows (wood, plastics) over the same ECUK
   SIC scope gives **0.05291**. I give it as a fix with the paired boiler residual 0.94709.
2. **SH-001:** ECUK 2026 (24 September 2026) replaced Table U4's "Low temperature process" and
   "Drying / separation" columns with temperature bands and restated 2021 to 2025. The method
   cannot be reproduced on the current edition. On the like-for-like <200°C band, chemicals CHP
   heat fuel exceeds the sector's whole end use (ratio 1.54). The denominator needs an owner
   decision, and the 228 ECUK-derived fuel splits need rebasing with it.
3. **SH-009/010:** Beet Sugar Factory gets the food-sector average of 0.235 CHP. British Sugar,
   which runs every UK beet factory, says its plants raise process steam through CHP (boilers
   feeding turbo-alternators). The share should be near 1.00. No unit in `unit.csv` matches that
   plant form, so this is flagged, not fixed.
4. **SH-011:** Distillery `distillation` gives its whole 0.765 boiler residual to
   `boiler_lt_biomass`, although its provenance cites the ECUK food split. The same activity's
   `milling_mashing` row uses that split as gas 0.914, oil 0.074, biomass 0.012. Fix: biomass
   0.00895, plus new gas 0.69929 and oil 0.05676 rows.
5. **SH-013:** the cement kiln WDF share of 0.39 is copied from the worked example, which cites
   no source. MPA's 2025 progress report gives **54%** of UK kiln thermal input from waste-derived
   fuel. Flagged, because changing it moves the worked example.

Also worth your time: **SH-012** (Paper Mill has no heat-supply incumbent at all, although
`paper_dryer_elec` consumes 4.03 units of `heat_100_150` per unit and paper is a large CHP
sector) and **SH-008** (the CHP numerator counts biomass and biogas CHP, while ECUK U4's
denominator excludes bioenergy by its own note 3. Scaling to gas CHP gives food 0.199 and
chemicals 0.560).

## Spot-check: 15 non-low rows, 14 hits

| Rows | Cited source | Result |
|---|---|---|
| 6 Beet Sugar shape rows | VOA rating manual s.100, §6.3 | Hit: wording matches, re-read today |
| 2 Pottery firing rows | DECC/BIS 2015 ceramic roadmap §3.3.1 | Hit (printed p.25) |
| Asphalt `screening_mixing` | ENERGY STAR 2023, §1.1 p.2 | Hit on substance; the quote is a paraphrase in quotation marks (SH-022) |
| Putrescible `digester_mixing_pumping` | IEA Bioenergy 2018, Table 5 p.20 | **Miss**: the quoted phrase is not in the source (SH-021) |
| 4 CHP rows (chemicals 0.690, food 0.235, vehicles 0.026, other 0.264) | DUKES 7.4.A + ECUK 2025 U4 | Hit: every number reproduces. The scope error in "other" is separate (SH-002) |
| Cement kiln split | Cement worked example §1.12 | Hit: copied verbatim. Disagrees with MPA (SH-013) |

## Gaps I could not close

- **`duty_factor` and `peak_to_mean`, all 370 rows (SH-023).** I looked in DUKES chapter 7, ECUK
  2026, Carbon Trust CTV076, the DECC ceramic roadmap, the VOA manual, British Sugar notices, the
  MPA roadmap, ENERGY STAR and IEA Bioenergy. None gives a process-level magnitude. The JRC
  cement and lime BREF refused automated download. I did not open Elexon profile classes, which
  are whole-site anyway.
- **Asphalt seasonality (SH-024).** I found no UK source for plant output by season. MPA
  publishes seasonally adjusted figures only, as far as I could see.
- **Campaign seasonality at maltings and distilleries.** Not searched beyond what the original
  lane did. Leave as `none`.

## Questions for the owner

1. SH-001: which ECUK 2026 end uses should form the CHP denominator: <200°C, <500°C, or all heat
   end uses? The choice moves food between 0.24 and 0.32 (2024) and decides whether chemicals
   is a share at all.
2. SH-008: should a gas CHP share count only gas-fired CHP fuel (scale the numerator), or should
   biomass CHP get its own default rows?
3. SH-009/010: for beet sugar, which unit stands in for "gas boiler plus back-pressure steam
   turbine", or does `unit.csv` need one?
4. SH-012: which unit supplies a paper mill's drying heat in the base year?
5. SH-013: should the cement worked example move to MPA's 54% WDF?

## For other lanes

- **units:** no unit for a boiler feeding a back-pressure steam turbine (beet sugar, SH-009/010).
  Also check whether `paper_dryer_elec` should be paired with a heat supplier (SH-012).
- **eligibility:** CHP and boiler units are eligible at Paper Mill only on `site_services`, not on
  `paper_machine_drying` (SH-012).
- **refs:** `CARB3_SPEC_IMPL` in `references.csv` has no url, accessed or note fields. 361
  load-shape rows cite it. `ECUK_2025_U4` should carry a note that ECUK 2026 supersedes it.
- **duty_a/duty_b and prices:** anything else that cites `ECUK_2025_U4` or `ecuk_u4_2024.json`
  inherits SH-001. ECUK 2026 restates the industrial end-use split under a new method (Energy
  Trends June 2026 special article).
- **spec / worked examples:** the food-and-drink example's 0.60 CHP (note 20 item 9) would be
  between 0.24 and 0.32 on ECUK 2026, or about 0.20 on gas only. The cement example's 0.39 WDF
  disagrees with MPA's 54%.
