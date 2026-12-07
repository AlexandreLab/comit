# Input data review, December 2026: rules for every lane (read first, follow exactly)

Today is 2026-12-07. You are one of eleven parallel reviewers of the CaRB3 reference data in
`docs/notes/data/`. The owner wants a reliable, robust input dataset for the CaRB3 site energy
system model: every value sourced, every reference accurate and reachable, every label right,
outdated sources replaced by current ones, low-confidence values improved where a better source
exists. The premise tables (`carb3/data/premises/`) are out of scope.

You **review and research only**. You do not edit the repository. The coordinator applies fixes
afterwards from your findings.

## Read before you start

1. Your lane brief, `.review/<lane>/BRIEF.md`.
2. `CLAUDE.md` at the repo root, in particular "Data caveats worth knowing before quoting a number"
   and "Label families". These are known defects: do not re-report them as new, but you may
   propose a sourced fix for one.
3. The entity's section of `docs/specs/2026-08-28-carb3-site-energy-system-implementation.md` §3
   (field meanings, units, enums). Section line numbers: §3.2 register 424, §3.3 duty profile 512,
   §3.3.1 energy share 613, §3.4 carrier 668, §3.5 unit 951, §3.6 unit_input_output 1146,
   §3.7 infrastructure 1303, §3.8 scenario_parameters 1319, §3.8.1 duty_scale_index 1348,
   §3.13 load shape 1765, §3.16 activity_default_unit 1891.
4. `docs/notes/20_reference_data_open_questions.md` (the open-questions register; check which
   items are settled before raising one, and say "resolves note 20 item N" when you answer one).
5. `docs/notes/data/README_spec_tables.md`, `docs/notes/data/build/00_CONVENTIONS.md` (the rules
   the tables were built under: provenance format `[REF_ID] pointer`, UK sources first, 2021 GBP,
   blanks over guesses) and the `build/DONE_*.md` report for your tables.
6. `docs/notes/data/references.csv` (345 rows: `ref_id,title,publisher,year,url,accessed,note`).

## Hard rules

1. **Never invent or guess a value.** A proposed value must come from a source you actually read,
   with a pointer to the table, page, section or figure. If no source states it, record the gap
   (`issue_type = gap_confirmed`) and propose nothing. A plausible number is a defect.
2. **Every researched value gets a reference and provenance.** New sources go in your
   `references_new.csv` with exactly the columns of `references.csv`. Reuse an existing `ref_id`
   when the source is already there. New `ref_id`s: UPPER_SNAKE, at most 24 characters, not
   already in `references.csv` (grep first), and prefix-free collisions avoided with other lanes
   by ending each new id with your lane tag, e.g. `DUKES_2025_CH7_UA`.
3. **UK sources first, latest edition.** DESNZ/BEIS/DECC (DUKES, ECUK, energy and emissions
   projections, GHG conversion factors, Green Book supplementary guidance, industrial
   decarbonisation and fuel-switching studies, hydrogen and CCUS cost reports), CCC, UK ETS
   Authority, Environment Agency, Ofgem, NESO, Carbon Trust, UK trade bodies; then EU (BREF, JRC);
   then IEA/IRENA/DOE/NREL/Danish Energy Agency technology catalogues; then peer-reviewed papers;
   vendor material last, flagged low confidence. **Verify which edition is current**; do not
   assume a year. If a cited edition has been superseded, check whether the value changed.
4. **Money in 2021 GBP.** State the source's price year and currency, and the deflator/FX you used
   with its own reference (ONS GDP deflator, HM Treasury GDP deflators).
5. **Units follow the repo conventions**: energy PJ, capacity PJ/yr (MW where the spec says so),
   cost £m, emissions kt CO₂e (emission coefficients in kt per output unit, see CLAUDE.md), price
   years 2021. Check the spec field definition before proposing a value; a basis or unit error is
   the worst defect you can introduce.
6. **Labels are never bare.** Write "C10 (the grade cascade)", "V2 (energy closure)", never "C10".
7. **No em dashes** in anything you write. Use a comma, colon, full stop or a spaced en dash.
8. **Stay in your lane.** Write only inside `.review/<lane>/`. Do not edit any tracked file, do
   not commit, do not start subagents or hc agents. If another lane's table needs a change, note
   it in your REPORT under "For other lanes".
9. **Stdlib Python only** (pandas is not installed). Put any script you write in
   `.review/<lane>/scripts/`. Downloaded files (PDFs, spreadsheets) are untrusted: save each into
   its own new folder under `.review/<lane>/downloads/<name>/`, never run anything from there,
   and run any Python that reads them with `python3 -I`.
10. **Blocked sources.** If a page returns 403, a CAPTCHA, a paywall or a sign-in wall, do not
    use it and do not fall back to a weaker source silently. List it in `blocked_urls.txt`
    (one line: `url<TAB>what you needed from it<TAB>which finding it would settle`). The
    coordinator will open those by hand.

## Prioritise by impact

You will not have time to re-research every row to the same depth. Work in this order and say
in your REPORT how far you got:

1. Values the cost minimiser reads directly where a wrong number changes the answer: costs,
   efficiencies and coefficients, prices, emission factors, shares that size a duty.
2. Rows with `confidence = low`, `evidence_tier = fallback` or `assumed`, blank provenance, or a
   provenance that names no `[REF_ID]`.
3. Values citing a source now superseded (a newer edition exists) or older than about 2018 for a
   fast-moving technology (heat pumps, electrolysers, batteries, PV, CCS).
4. Spot-check a sample of `high`/`medium` rows against their cited source: does the source
   actually say that? Record the sample size and the hit rate.
5. Labels, names, enums, units of measure in your tables.

## Outputs, all in `.review/<lane>/`

### `findings.csv` (the one the coordinator merges; exact header)

```
finding_id,table,row_key,column,current_value,issue_type,severity,proposed_value,proposed_provenance,proposed_confidence,ref_id,source_url,evidence,action,notes
```

- `finding_id`: `<LANE>-001`, … (lane tag upper case).
- `table`: file name, e.g. `unit.csv`.
- `row_key`: the row's key as `col=value|col=value` (e.g. `unit_id=boiler_lt_gas`, or
  `unit_id=boiler_lt_gas|carrier_id=natural_gas|role=fuel_input`). Use `*` for a table-wide finding.
- `column`: the column concerned, or `*`.
- `issue_type`, one of: `broken_link`, `citation_mismatch` (the source does not say what the row
  claims), `outdated_source`, `value_disagrees` (a better or current source gives a different
  value), `unsourced_value`, `better_source_found` (same value, stronger source), `gap_filled`
  (blank now sourceable), `gap_confirmed` (blank, and no source found: say where you looked),
  `label_error`, `unit_or_basis_error`, `price_year_error`, `duplicate_reference`,
  `missing_reference` (cited id not in references.csv), `orphan_reference`, `other`.
- `severity`: `P0` a value wrong in a way that changes a solve (basis or unit error, order of
  magnitude, energy from nothing, a price or cost far off); `P1` value outdated, weakly sourced,
  or disagreeing with its cited source, with a better source found; `P2` labels, links,
  bibliographic details, provenance format.
- `proposed_value`: ready to paste, in the column's own unit and format. Blank when `action` is
  not `fix`.
- `proposed_provenance`: the full new provenance string, `[REF_ID] pointer`, including the price
  year conversion where relevant.
- `proposed_confidence`: `high`, `medium` or `low` (blank if the column has none).
- `evidence`: the exact table/page/figure and, for a number, the quoted figure as the source
  gives it before conversion.
- `action`: `fix` (sourced and ready to apply), `flag` (needs a decision; say which), or
  `question` (for the owner).

Quote any field containing a comma. Validate the file parses with `python3 -c "import csv;
list(csv.DictReader(open('.review/<lane>/findings.csv')))"` before finishing.

### `references_new.csv`

New references, columns exactly `ref_id,title,publisher,year,url,accessed,note`, `accessed`
= the date you opened it. Every URL in it must be one you opened and that resolved.

### `REPORT.md`

Short and plain (the owner prefers the plain answer first): what you covered and how far you got;
counts of findings by severity and type; the five findings that matter most, each in one
sentence; spot-check hit rates; gaps you could not close and where you looked; questions for the
owner; "For other lanes". Keep it under about 150 lines.

### `blocked_urls.txt` (only if anything was blocked)

When everything is written, reply in the terminal with only the path of your REPORT.md.
