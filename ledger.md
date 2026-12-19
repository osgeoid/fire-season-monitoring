# Source ledger

Every number or fact in a chapter that is not the output of a cell in that same chapter needs a row here.
`tools/prepare.py` turns the table below into the sources page of the website (in both languages), and
"ledger L1" in a chapter becomes a link to row L1.

How to add a row:

- Give it the next free ID: L followed by a number. IDs never change once used, so links keep working.
- **MEASURED**: say what was computed and name the command, script or notebook run that produced it,
  with the date. Anyone with the repository should be able to repeat it.
- **CITED**: say what the source states, link to the primary source (the agency, the paper, the official
  documentation, not a blog that repeats it), and give the date you read it.
- **VERIFY**: a fact you believe but have not confirmed. Chapters do not use these rows until they are
  MEASURED or CITED.
- Keep the Fact column to what the source supports. If a later run or a newer source disagrees, update the
  row and its date rather than adding a second one.

Everything above the first `##` heading is for maintainers and does not appear on the website.

## Ledger

| ID | Fact | Status | Source |
|---|---|---|---|
| L1 | `sample-data/rainfall.csv` is made-up data, not observations: daily rainfall for three imaginary stations ("Station A", "B", "C") for every day of 2023, 1,095 rows, generated with numpy's random generator and seed 42. A day is rainy with probability 0.55 from November to April and 0.12 from May to October; rain amounts are drawn from a gamma distribution (shape 0.8, scale 12 mm times 1.0, 0.7 and 1.3 for the three stations). SHA-1 of the file: d64d4813804b2f18e06b2a1b9f08f1f95ba124be | MEASURED 2026-11-30 | `sample-data/make_sample.py` |
| L2 | Quarto has five types of callout box (note, warning, important, tip, caution) and three appearances (default, simple, minimal) | CITED 2026-11-30 | <https://quarto.org/docs/authoring/callouts.html> |
