# Lane `duty_a` (DA): review report

**The plain answer.** The share sums are all correct. Most temperature bands check out against
the EU BREFs and the PBL sugar study. I would change four band placements, and three more need
an owner decision. The bigger problem is evidence labelling, not wrong values:

- 54 energy-share rows have no source at all but are marked `engineering`.
- 20 duty rows are marked `published_sec` but take their temperature from the internal options
  table, not from the report they cite.
- 9 of the 20 citations I spot-checked fail for that reason.
- Every citation I checked that points straight at a document (11 of 11) holds.

## What I covered, and how far I got

Scope: the 28 activities in `activities.txt`. That is 282 duty-profile rows, 268 energy-share
rows and 200 register rows.

- **Sums.** All three tables checked mechanically:
  - duty shares, per process (± 0.015): all pass;
  - energy shares, per activity, set and vector: all 80 groups pass;
  - every `[REF_ID]` resolves to `references.csv`.
- **Fallback and low-confidence duty rows (priority 1 and 2).** 132 of them. 97 are
  `site_services` bundles that rest on [BEES2016] Table B.3; I checked that arithmetic and it
  holds. Of the other 35, I researched 14 against a read source:
  - aluminium (3), beet sugar (3), foundry (2), lime (2), dairy and brewing (4);
  - also the abattoir, coke and steel rows, which were cited at document level only.
- **Not reached.** Chemical Works (distillation, drying, utility steam), Artificial Fibre Works,
  Cement Tile coating, Distillery grain DDGS drying, Asphalt, and the `cooling_0_15` bands on
  the generic `process_cooling` rows. These still sit on their fallback analogues. The LVOC and
  polymers BREFs are on the INERIS mirror and are the next places to look.
- **Energy-share fallbacks.** I did not re-research the 24 fallback rows. I did check the two
  big generic-manufacturing blocks: Factory against MECS NAICS 333, and Aircraft works against
  NAICS 3364. Both reconstructions are exact.
- **ECUK.** ECUK 2026 was published on 2026-09-24. It supersedes the 2025 edition, which the
  brief and `references.csv` (ECUK_2025_U4) both name. It also changes the industrial end-use
  method and categories (see "For other lanes").
- **Register.** I read all 200 rows. Process names and equipment examples are plausible for
  their activities. 33 rows cite no reference (DA-098).

## Counts

99 findings: 0 P0, 71 P1, 28 P2.

| Issue type | P1 | P2 |
|---|---:|---:|
| unsourced_value | 54 | 1 |
| value_disagrees | 7 | 0 |
| citation_mismatch | 5 | 4 |
| other (tier or band inconsistencies) | 4 | 6 |
| better_source_found | 1 | 14 |
| gap_confirmed, label_error, broken_link | 0 | 3 |

- **By action:** 30 fix, 61 flag, 8 question.
- **The 54 unsourced rows (DA-044 to DA-097)** are one finding per row so that they can be
  applied mechanically. They are P1 because they size duties, but each is a relabel to
  `fallback` and `low`, not a value change.
- **How to apply a provenance-only fix:** it has `column = provenance`, a blank
  `proposed_value` and the new string in `proposed_provenance`.
- **Tier fixes** have `column = evidence_tier` and carry the new provenance and confidence with
  them.

## The five findings that matter most

1. **Lime calcination should be band 6 under the spec's own placement rule (DA-001, DA-002).**
   The CLM BREF (pp. 193 to 194) says lime is burnt at 900 to 1200 °C and held at 1000 to
   1200 °C. PBL (p. 20) gives 830 to 1200 °C for a sugar-factory kiln. This answers the lime
   half of note 20 item 27. In practice the effect is limited: the kilns are converters, so the
   change works through the eligibility join, where `furnace_ht_hydrogen` (grade 5) drops out.
2. **UK beet pulp dryers run at 950 °C, which is above every drying band (DA-003).** The FDM
   BREF (p. 612) says UK practice is 950 °C drying gas. `drying_150_400` is the hottest drying
   carrier there is. Two ways out:
   - add a drying band above 400 °C; or
   - keep band 4 on the superheated-steam-dryer reading (260 °C steam, p. 608).
3. **Generic manufacturing process heat is hotter than its band (DA-035 to DA-037).**
   ECUK 2026 Table U7 shows how much of each sector's gas goes to heat above 500 °C and to heat
   at 200 to 500 °C:

   | Sector | Above 500 °C | 200 to 500 °C | Band today |
   |---|---:|---:|---|
   | SIC 28 (Factory) | 0.135 | 0.094 | 100 to 150 °C |
   | Other manufacturing (Industrial NEC) | 0.164 | 0.422 | 100 to 150 °C |
   | SIC 30 (Aircraft works) | 0.312 | 0.034 | 150 to 400 °C |

   Each activity carries a single `process_heating` row in a band below 400 °C. ECUK's band
   edges do not match CaRB3's, so this needs a decision rather than a paste.
4. **The temperatures in 20 rows marked `published_sec` come from the options table, not from
   the cited source (DA-018 to DA-021, DA-025 to DA-029, and the tier-only DA-030 to DA-034).** Two cases:
   - The DESNZ/ERM electrification report never mentions aerospace or anodising. The options
     table cites it for TRL only.
   - The STAR page states no CIP or pasteurisation range.

   Most of these bands are still right: the FDM BREF confirms CIP up to 90 °C, HTST 72 to 75 °C
   and wort boiling. So the fix is mostly to the tier and the citation, and I have given read
   sources where I found them.
5. **54 energy-share rows have no `[REF_ID]` yet are tiered `engineering` (DA-044 to DA-097).**
   The provenance is "rated-equipment logic". Most of them are medium confidence. Examples:
   - all four Concrete Block electricity rows;
   - Flour Mill gas at 1.0 to `site_services`;
   - all seven Artificial Fibre rows.

   They size `MOT`, `OTH` and `PHEAT` duties directly.

## Spot-check hit rates (20 citations)

| Group | Hits | What was checked |
|---|---:|---|
| Direct citations | 11 of 11 | [BEES2016] Table B.3 (site_services split arithmetic); [BREF_SLAUGHTER] p ii (45 to 90 %); [DECC2015FD] 3.2.7 p35, meat 50 % and breweries 35 %; [PBL_SUGAR] evaporator 135 °C; [MECS2022_T52] NAICS 336, 3364 and 333 (three checks); [SLAB2011] Table 7 p16; [UKSI_2007_191] Schedule 2 1(f); [REG853_2004] Annex III Section IX Chapter II I.1 |
| "Via `process_decarbonisation_options.csv`" citations | 0 of 9 | [REF_DESNZ_ELEC] on 5 rows; [STAR_HP] on 4 rows. In every case the quoted range is the options table's own text |
| Not counted | | [FOYLE_EA]: unverifiable, the URL returns 410 (DA-099) |

Physical bands checked against read sources:

- **Confirmed (16):** diffuser, evaporator, HTST, CIP (×2), wort boil, spray-dryer inlet,
  potline, anode baking, hot-box cores, ferrous melting, sinter, coke ovens (×2), hot blast,
  pig scalding.
- **Disagreed (4):** lime (×2), pulp drying, sugar pans.

## Gaps I could not close

- **Aluminium `cast_house` temperature (DA-009).** The NFM BREF describes the holding furnaces
  but states no temperature. The band rests on aluminium's 660 °C melting point.
- **Brewery `packaging` pasteuriser temperature (DA-021).** Neither the FDM BREF nor STAR
  gives one.
- **`share_low` and `share_high` on duty rows.** No source I read gives a range for a duty
  split, as opposed to a temperature range.

## Questions for the owner

1. **Is a duty's temperature the product's or the heating medium's?** This decides three
   placements:
   - the lime kilns (decomposition from 800 °C, operated at 1000 to 1200 °C);
   - the sugar pans (product 70 to 80 °C, vapour near 115 °C, DA-004);
   - pulp drying (product 60 to 70 °C, gas at 950 °C).

   The written rule says "hottest temperature it needs". Which reading should apply?
2. **Should the drying family gain a band above 400 °C (DA-003)?**
3. **Should `process_heating` at Factory, Industrial NEC and Aircraft works be split by the
   ECUK 2026 temperature proportions (DA-035 to DA-037)?** The alternative is to keep one row
   until a process-level source exists.
4. **Should the four standalone `space_heating` rows follow note 20 item 73 to `heat_lt60`
   (DA-038 to DA-041)?** Item 73 moved only the `site_services` rows. Its rationale (factories
   heated by warm air and radiant tubes) applies equally to these four.
5. **Is `DRY` the right family for Foundry `core_making` (DA-010)?** Hot-box cores are cured by
   a heated metal box, not by hot air on the product.
6. **Does one band-2 row now cover the abattoir boiler (DA-024)?** The Slaughterhouses BREF
   puts washdown at 60 to 65 °C, the same band as the 82 °C steriliser. That would close the
   abattoir entry of note 20 item 1b. The 45 °C figure came only from the Foyle permit, which
   is now offline.

## For other lanes

- **`ECUK_2025_U4` is superseded (units or default_unit, and refs).** ECUK 2026 (published
  2026-09-24) changes three things:
  - It replaces Table U4 with U4.1, U4.2 and U7.
  - It uses a new data source and method for industrial end use (Note 3, Energy Trends June
    2026).
  - It drops the columns "Low temperature process" and "Drying / separation" that
    `ECUK_2025_U4`'s note says the CHP-share denominator uses. That denominator needs
    re-deriving or an explicit decision to keep 2025.
- **Duplicate reference (refs).** The shapes lane registered the same file as
  `ECUK_2026_ENDUSE_SH`. My `ECUK_2026_EU_DA` should merge into it.
- **`REF_DESNZ_ELEC` year (refs).** `references.csv` says 2024. The document's own title page
  says "October 2023", dated 06/11/23. It was published on gov.uk later.
- **`FOYLE_EA` link is dead (refs).** HTTP 404 on the PDF, 410 "Page Archived" on the
  consultation page (DA-099).
- **BREF hosting (refs).** The JRC host rejects automated downloads, so I read the INERIS AIDA
  mirror (see `blocked_urls.txt`). The [SF_BREF2024] and [IS_BREF2013] URLs in `references.csv`
  point at the JRC host.
- **Options lane.** `process_decarbonisation_options.csv` cites [REF_DESNZ_ELEC] and [STAR_HP]
  in its source column. Its temperature notes are read downstream as if those sources stated
  them. Either mark them as engineering judgement or attach the temperature source.
- **Eligibility rebuild.** If DA-001 and DA-002 are applied, run
  `build/rebuild_eligibility_join.py`; the Industrial Minerals NEC `kiln_calcination` family
  rows change.

## Files

- `findings.csv`: 99 rows; parses with `csv.DictReader`.
- `references_new.csv`: 3 rows, every URL opened on 2026-12-07.
- `blocked_urls.txt`: the JRC copies.
- `scripts/`:
  - `build_findings.py` regenerates the findings from the live tables;
  - `pg.py` locates pages in the PDF text;
  - `xlsx.py` is a stdlib xlsx reader.
- `downloads/`: the PDFs and xlsx I read.
