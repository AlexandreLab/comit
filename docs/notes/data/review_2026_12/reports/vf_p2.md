# Verification report, lane vf_p2 (P2 fixes), 2026-12-07

97 findings checked. Verdicts are in `.review/vf_p2/verdicts.csv` (one row per finding, parses cleanly).

| Verdict | Count |
|---|---|
| confirmed | 85 |
| corrected | 8 |
| rejected | 4 |
| unverifiable | 0 |

## Rejections (one line each)
- DA-042: the premise is false. 185 of 538 duty-profile rows have two-decimal shares, so the change to 4 Laboratory rows is cosmetic, partial and has no effect on the loaded value.
- UC-011, UC-015, UC-019 (electrolyser availability 0.95/0.95/0.93 to 0.98/0.98/0.90): the DESNZ annex figures are right, but the current values are the COMIT workbook's own and the rows are `comit_reuse`. Departing from COMIT parity for one column is the owner's decision, not a defect.

## Corrections
- DA-023: apply the new provenance but keep confidence at low (the singeing flame duty is still unsplit).
- DA-024: the Foyle permit PDF returns 404 today, not 410.
- DA-043: the proposed text is in the notes column, not `proposed_provenance`. It applies only to the 18 rows with share 0.595762, not the 31 rows the key wildcard matches. BEES Table B.3 figures re-added and confirmed (14,620 and 9,920 GWh).
- DB-001 and DB-002: arithmetic and sources confirmed, but ESREF2015 Table 3 is on printed p.24 (pdf p.29), not p23. They must go in together.
- LBL-001: structure fix right; neutral note text supplied instead of the reviewer's wording.
- PR-072: the old workbook URL does redirect, but 37 of the 51 citing rows cite "Table 19" (GDP deflator), which does not exist in the October 2026 workbook (tables 1 to 18, 2025 prices). Those rows cannot be repointed to `GB_SUPP_TABLES_2026_PR`.
- UC-026: keep the COMIT coefficient -1.35831 (within 0.25% of DESNZ 1.355); add DESNZ as corroboration only.

## Things the coordinator needs that the findings do not say
- **Battery capex price base (from UC-072).** `unit.csv` rows `battery_2h` and `battery_4h` deflate the BEIS storage figures 2020 to 2021 by 0.99681. The report says all costs are in 2012 prices. ONS YBGB 2021/2012 is 1.187, so both capex and opex rise about 19% (battery_4h 1.1192 to about 1.33 £m/MW). This is a P0/P1 effect hidden in a P2 note fix.
- **Same refinery split elsewhere.** The overstated 0.97/0.03 PHEAT/MOT split that DB-001 fixes for crude/vacuum distillation also sits on hydrotreating, catalytic_reforming, hydrocracking and fcc.
- **Second broken reference row.** `CARB3_WE_FOODDRINK` (references.csv:291) has the same unquoted-comma defect as `CARB3_SPEC_IMPL` and is not in any finding.
- **Orphan reference.** After INF-004, `HYNET_T1_EXPANSION_2026` is cited by nobody and its note no longer matches the page.
- **Discount rate coupling.** PR-073 (new Green Book URL, paragraph 6.54 now 3.00%) must go with the `discount_rate` value 0.035 and the two worked examples, or `scenario_parameters.csv:156` will quote a document that disagrees with it.
- **Table counts.** DA tier changes (4 fallback to published_sec, 5 published_sec to engineering) move the counts in README_duty_profile.md:101 and :192. `grade_in_max` changes move the "8 units" count in DONE_units.md:72. `reference_mvp` copies must be regenerated.
- **Duplicate references.** IS_BREF2012 duplicates IS_BREF2013; ANNEX58_2023 duplicates annex58_t1_2023.
- **Mixed PV sources.** UC-048, UC-049 and UC-054 move `pv_ground_mount` to ARUP/DUKES values while `pv_rooftop` keeps EGC 2023 opex and a 30-year life; `pv_ground_mount` availability 0.11 is also unchanged. Apply with UC-047 (capex) in one pass.

## Pattern of error
- Quotes and numbers were almost always right: every BREF, PBL, HSG274, GS4E, DUKES, ARUP, DESNZ annex, gov.uk and company-page quote I re-opened was found verbatim. The errors are in page pointers (ESREF p23/p24, Carbon Trust p9/p10, one README line 24/25), in a status code (410 vs 404), and in claims that go beyond what the page says (the electrolyser "no source" premise, "every other row uses five decimals").
- Fixes that assume a COMIT value is unsourced need a check against `provenance`: `comit_reuse` rows are deliberate parity values.
- Redirects: all 15 URL fixes serve the same document (PDF first pages or HTML titles compared with the reference titles).

## Limits of my checking
- Global Cement (OPT-008) returned 403 to me. The same claims are on the Coolbrook pilot page, which I read, so the verdict is confirmed.
- The new JRC host (bureau-industrial-transformation.jrc.ec.europa.eu) rejected one of my requests with a "Request Rejected" page, then served the PDFs to later plain requests. A retry with a browser-style header was declined by the permission system and I did not work around it. REF BREF 2015 Table 3.77, section 4.10 and p.433 were read in the reviewers' saved copy (`.review/duty_b/downloads/REFBREF2015`), not my own download.
- Not checked: the STAR heat-pump pages beyond the two claims above, EGC 2025 (exists on gov.uk, not read), and printed page numbers where the PDF text does not show them.
