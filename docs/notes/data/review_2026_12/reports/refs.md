# Lane REFS: report on `references.csv` and how the other tables cite it

Reviewed 2026-12-07. Outputs: `findings.csv` (100 rows), `references_new.csv` (9 rows),
`blocked_urls.txt` (70 URLs), scripts and raw results in `scripts/`, downloads in `downloads/`.

## The plain answer

The list is in good order: every `[REF_ID]` cited in the data tables exists in `references.csv`
(0 missing), and 270 of 345 links load. The problems that change numbers are not broken links
but **sources that have been replaced under the same URL or by a newer edition**. Three rows
of the file also parse wrongly.

## What I covered and how far I got

1. **Links, complete.** All 332 URLs checked (11 rows are in-repo documents with no URL; 2 more have a non-URL in the field because of the shifted rows).
   270 return 200, 50 return 403 (bot walls, in `blocked_urls.txt`), 3 return 404, 8 fail at
   connection level (whole host unreachable from this network), 1 returns 202. Another 12 return
   200 but serve a bot challenge, a 500 or a generic page (also in `blocked_urls.txt`). The 18
   200-responses that redirect to a different path were compared with their targets.
2. **Bibliographic accuracy, sample.** All 140 reachable HTML pages had their `<title>` and
   headings compared with the row's title by word overlap, and the 17 below 0.4 were read by
   hand: 13 had zero overlap (10 bot-challenge or error pages, an empty title, the generic "WBDG" and Briggs
   home-page titles), the other 4 were abbreviated titles. One real mismatch (VOA) was found by reading the page. 20
   journal articles were checked against Crossref by DOI or title: 16 match on title and year;
   4 differ on year or publisher only (online year vs issue year, or host site named as
   publisher). No wrong paper found. Not checked: the 50 bot-blocked pages themselves.
3. **Superseded editions, complete for the series named in the brief.** Checked against GOV.UK's
   content records and page text. See the five findings below.
4. **Integrity across tables, complete.** 12,835 provenance cells in 16 CSVs (20 columns)
   scanned for `[REF_ID]` tokens, plus the READMEs and build notes. Results: **0 cited ids missing**;
   14 refs cited nowhere in any column (orphans, `flag` only: 12 are mentioned nowhere in
   `docs/`, `carb3/`, `R/` or tests; UNIDO2019 and IS_BREF2012 are mentioned in a build note and
   note 20); 16 more are cited only as bare ids without brackets; 14 duplicate pairs; 3 rows of
   `references.csv` malformed.
5. **Fields.** 52 blank `year`; 11 blank `url` (all in-repo, acceptable); 0 blank `publisher`;
   1 blank `accessed` (a shifted row); 36 lower-case ids (style only).

## Findings by severity and type (100 rows)

| Severity | Count | | Type | Count |
|---|---|---|---|---|
| P0 | 1 | | broken_link | 25 |
| P1 | 12 | | gap_filled (year candidates) | 16 |
| P2 | 87 | | duplicate_reference | 14 |
| | | | orphan_reference | 14 |
| | | | other (malformed rows, notes) | 13 |
| | | | outdated_source | 8 |
| | | | citation_mismatch | 6 |
| | | | unsourced_value, gap_confirmed, label_error | 4 |

## The five that matter most

1. **GB_SUPP_TABLES_2023 now serves a different workbook** (REFS findings on `GB_SUPP_TABLES_2023`, P0).
   The cited URL redirects to `data_tables_1-18-oct-2026.xlsx` (GOV.UK update of 2 November 2026): Table 19
   (GDP deflator) is gone, carbon values and retail prices are now real **2025** prices, and
   Tables 16-18 hold the fossil fuel price assumptions. `scenario_parameters.csv` has 51 cells citing
   "Table 19" and tables 1, 3, 4-13 at the 2023 vintage, so every price-year conversion that rests on
   them needs re-reading (prices lane).
2. **ECUK 2025 Table U4 has been retired.** ECUK 2026 (24 September 2026) rebuilt the industrial end
   uses from the Spanish IDAE survey (Energy Trends special article, 30 June 2026; I read the PDF).
   228 cells in `activity_default_unit.csv` cite `ECUK_2025_U4` (P1).
3. **Electricity Generation Costs 2025** (14 January 2026) supersedes both cited editions
   (`DESNZ_EGC2023`, `BEIS_EGC2016`), four editions apart for the 2016 one. `unit.csv` cites each twice (P1).
4. **Three rows of `references.csv` are malformed** (unquoted commas): `CARB3_SPEC_IMPL` (cited
   ~3,500 times, every field of its row is shifted), `CARB3_WE_FOODDRINK`, and `ONS_YBGB`
   (10 fields; it holds the deflator arithmetic). Corrected rows are in `findings.csv` (P1).
5. **Dead or unverifiable sources behind data rows:** `FOYLE_EA` (the 44% refrigeration and 11% compressed-air
   shares) and `PRINTCITY` (printing shares) return 404, and the PrintCity title ("Web Lines Special Report
   No.4") is not supported by trade-press coverage. `BSUGAR_EVAP` is fixed (use bbc.co.uk).

Also worth a look: `NSTA_EMR` is two editions behind (2025 and 2026 now out); `VOA_RM_BEET_SUGAR`
points at a page titled "section 5a", not "section 6 part 3"; `BEIS_STORAGE2018` is a 2018 battery cost
source with a DESNZ update commissioned in January 2026 but not yet published.

## Spot-check hit rates

| Check | Sample | Hits |
|---|---|---|
| Page title vs row title (reachable HTML) | 140 | 126 match or abbreviate; 13 bot walls or generic titles; 1 real mismatch (VOA) |
| Journal article vs Crossref | 20 | 16 exact; 4 year/publisher variance; 0 wrong paper |
| Links that resolve | 332 | 270 return 200 (81%); 18 of those redirect to a new path |
| `[REF_ID]` tokens resolving | 12,835 cells | 100% (0 missing) |

## Gaps I could not close

- **50 bot-blocked pages and 8 unreachable hosts** are not read (`blocked_urls.txt`; for 16 journal
  articles the Crossref record already confirms title and year, noted on each line). The 8
  unreachable hosts all have a Wayback snapshot listed by the availability API, **which I did not
  open**.
- **PRINTCITY and FOYLE_EA**: no live copy found. FOYLE_EA has a Wayback snapshot (2026-01-19, unopened).
- **Blank years:** 16 candidates from page metadata (may be modified dates, so mostly `flag`); the other
  ~36 have no date on the page or are PDFs I did not parse.
- **Hydrogen production costs:** no DESNZ report after "Hydrogen Production Costs 2021" found. EGC 2025 and
  the NESO levelised-cost datasets are candidates; I did not read their values.
- I did not re-check any value that cites a superseded ref (the brief says not to).

## Questions for the owner

1. Merge the 14 duplicate ref pairs (re-pointing provenance cells in other tables), or keep both ids with
   an alias note? I left it as `flag`.
2. Rename the 36 lower-case ids to UPPER_SNAKE? Only style; costs many provenance edits.
3. Should the 595 `engineering judgement` rows in `process_decarbonisation_options.csv` (54% of that table)
   stay as honest labels, or be given a source or a `low` confidence marker?
4. Bare ids in prose (16 refs, 44 mentions): bracket them all?

## For other lanes

Tables citing a superseded or moved reference (count of provenance cells):

| Ref | Newer / changed | Cited in |
|---|---|---|
| `GB_SUPP_TABLES_2023` | Oct 2026 workbook, 2025 prices, no Table 19 | scenario_parameters.csv 51, carrier.csv 1 (**prices lane**) |
| `QEP_MANUF_FUEL_PRICES` | URL now serves a different vintage | scenario_parameters.csv 5 (prices) |
| `HMT_GREEN_BOOK_2026` | file re-uploaded (same edition) | scenario_parameters.csv 1 (prices) |
| `ECUK_2025_U4` | ECUK 2026 and the new U4 method | activity_default_unit.csv 228 (duty/default-unit lanes) |
| `DESNZ_EGC2023`, `BEIS_EGC2016` | Electricity Generation Costs 2025 | unit.csv 2 + 2 (units lanes) |
| `NSTA_EMR` | 2025 and 2026 editions | activity_process_duty_profile 2, energy_share 2, register 2 (duty lanes) |
| `BEIS_STORAGE2018` | DESNZ review commissioned Jan 2026 | unit.csv 2 (units lanes) |
| `DESNZ_H2COSTS2021` | see EGC 2025 hydrogen section, NESO | build/DONE_units.md only |
| `FOYLE_EA`, `PRINTCITY` | link 404 | activity_process_energy_share.csv and register (duty lanes; confirm the cited shares) |
| `VOA_RM_BEET_SUGAR` | title mismatch, "Section 6.3" quote | activity_process_* (duty lanes) |

Provenance format, for the labels lane and the README: 4 tables (`unit`, `unit_eligibility`,
`unit_input_output`, `unit_bill_of_materials`) split `provenance` (a basis class such as `bref`, `proxy`)
from `provenance_ref` (the `[REF_ID] pointer`); other tables hold both in one column. Rows with no
`[REF_ID]` in the free-text column, by table: process_decarbonisation_options 597 of 1,105;
activity_default_unit 109 of 564; activity_process_energy_share 103 of 489; activity_process_register 63
of 375; carrier 15 (+11 blank) of 57; activity_process_duty_profile 9 of 538; unit_abatement_host 2 of 37;
unit_input_output 4 of 477 (`provenance_ref`).

Removing a `[REF_ID]` format error in `decarbonisation_options_library.csv` (bare ids) is for the options lane.
