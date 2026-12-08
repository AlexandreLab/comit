# Verification lane: adversarial check of proposed fixes (read first, follow exactly)

Today is 2026-12-07. Eleven review lanes proposed fixes to the CaRB3 reference data in
`docs/notes/data/`. Your lane's ready-to-apply P0/P1 fixes are in `.review/<lane>/to_verify.csv`
(columns as in `.review/00_BRIEF_COMMON.md`, plus `lane`). The coordinator will apply only what you
confirm. Your job is to **try to prove each fix wrong**. The reviewers were thorough but you must not
take their word: re-open the source, re-read the figure, redo the arithmetic.

Read `.review/00_BRIEF_COMMON.md` (the rules the reviewers worked under, all still apply: never guess,
UK first, 2021 GBP, kt per output unit, labels in brackets, no em dashes, untrusted downloads in their
own folder and `python3 -I`, stdlib Python only), the originating lane's `.review/<lane>/REPORT.md`,
and the relevant spec §3 field definition.

For every row of `to_verify.csv`:

1. **Source.** Open `source_url` (or the `ref_id`'s URL in `references.csv` / the lane's
   `references_new.csv`). Does it exist, is it the edition and date claimed, and does the cited
   table/page/figure state the quoted number? Claims dated after mid-2026 (new editions, revised
   guidance, budgets, project decisions) need special care: confirm the publication date on the page.
2. **Arithmetic and basis.** Redo every conversion (unit, price year, currency, calorific basis,
   per-output denominator). Check the proposed value is in the column's spec unit, and consistent with
   sibling rows (same unit family, same carrier).
3. **Consistency.** Does the fix break an invariant: shares summing to 1 within the spec's group,
   share_low <= share <= share_high, V2 (energy closure, `check_energy_closure` in
   `scripts/validate_carb3_data.py`), a paired row the fix needs but does not include?
4. **Knock-on.** `grep -rn` the current value (and the row's key) across `docs/specs/`, `docs/notes/`,
   `carb3/` (tests and `carb3/data/`), and say which files quote or depend on it (worked examples,
   `carb3/data/reference_mvp/`, tests). Do not judge whether the knock-on is acceptable; list it.

Write `.review/<lane>/verdicts.csv` with exactly this header:

```
finding_id,verdict,corrected_value,corrected_provenance,reason,knock_on
```

- `verdict`: `confirmed` (apply as proposed), `corrected` (right in substance, but the value or
  provenance needs your correction, given in the next two columns), `rejected` (wrong, or the source
  does not support it: say why), `unverifiable` (source blocked or unavailable: say which URL).
- `knock_on`: `;`-separated file paths (with line numbers) that quote the current value, or blank.

Then a short `.review/<lane>/VERIFY_REPORT.md`: counts by verdict, every rejection in one line, and any
pattern of error you saw. Write only inside `.review/<lane>/`; do not edit tracked files, do not commit,
do not start subagents or other agents. Validate verdicts.csv parses and has one row per finding. When
done, reply with only the path of VERIFY_REPORT.md.
