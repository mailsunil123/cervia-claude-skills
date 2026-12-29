---
name: csv-schema-mapper
description: Convert a source CSV or Excel file, including workbooks whose data is spread over several linked tabs, into a target CSV format described by a schema or template CSV, with a reviewable mapping file, a row-by-row error report and a standalone Python script. Use when someone needs to map, transform, clean or migrate spreadsheet data into another system's import format, match columns between files, join tabs (such as accounts, models and holdings), calculate fields, or reuse a conversion on new exports.
---

# CSV schema mapper

Turns messy source data (CSV, TSV or Excel) into a clean CSV that matches a target format, and explains every row it could not convert. The mapping lives in a small YAML file that people can read, review and re-run, and it can be exported as a standalone Python script.

`SKILL_DIR` is the folder containing this file. Scripts need Python 3.9+, `pip install pyyaml openpyxl` (openpyxl only for Excel).

## Inputs

- **Source:** `.csv`, `.tsv`, `.txt` or `.xlsx` (pick the sheet with `--sheet NAME|NUMBER`). Old `.xls` must be re-saved as `.xlsx` or `.csv`. Delimiter and encoding are detected.
- **Workbooks with several linked tabs** (for example accounts, models and holdings): leave out `--sheet` and the scripts read every tab, find how they link, and the mapping joins them. See "Several tabs" below.
- **Target**, described in a CSV (or `.xlsx`) in one of two shapes:
  - **Schema CSV:** one row per target field. Columns: `field`, `type` (string, integer, number, boolean, date, datetime, email), and optionally `required`, `unique`, `format` (date format such as `%Y-%m-%d`, or `yes|no` for booleans), `allowed_values` (separated by `|`), `max_length`, `pattern` (regular expression), `default`, `description`. Quote any value containing a comma. See `examples/target_schema.csv`.
  - **Template CSV:** just the target file's header row, optionally with example rows. Types are guessed from the examples, and there are no rules (required, allowed values and so on). Offer to turn it into a schema CSV with `profile.py --write-schema` so the user can add rules.

## Workflow

### 1. Understand both sides

```bash
python3 SKILL_DIR/scripts/profile.py SOURCE --target TARGET
```

Shows each source column (guessed type, % empty, distinct values, examples, date formats that fit) and each target field with its rules. Read it carefully: it tells you which columns map, which need combining or splitting, and where the data is messy. If the target is a template, ask whether to add rules (required fields, allowed values, uniqueness) with `--write-schema`.

### 2. Draft the mapping

```bash
python3 SKILL_DIR/scripts/suggest_mapping.py SOURCE TARGET --out mapping.yaml
```

Matches columns by name and common synonyms, combines first and last names into a full name, suggests date formats that cover mixed values, pre-fills value maps (yes/no to allowed values, country names to ISO codes), and marks everything uncertain with `# TODO` or `# check`.

### 3. Review and finish the mapping (your main job)

Open `mapping.yaml` and go through **every** field using [references/mapping-reference.md](references/mapping-reference.md):
- Fix wrong matches; map fields the script couldn't (by meaning, not just name).
- Resolve every `TODO`. Conversion refuses to run while any remain.
- Confirm date day/month order with the user when it's ambiguous (e.g. `03/04/2024`).
- For value maps, decide with the user what to do with values that don't fit. Leaving them unmapped makes those rows show up in the error report, which is usually better than guessing.
- Keep it simple: prefer built-in transforms over clever regex.

Show the user the finished mapping, in plain words for anything non-obvious, before converting the full file.

### 4. Convert

```bash
python3 SKILL_DIR/scripts/convert.py SOURCE mapping.yaml TARGET --out output.csv [--limit 20]
```

Try `--limit 20` first on large files. The script first checks the mapping itself (unknown columns, transforms or fields, unmapped required fields) and refuses to run with a clear list if anything is wrong. It then writes:
- `output.csv`: converted rows, columns in target order;
- `output_errors.csv`: one line per problem: source row number (as in a spreadsheet, header = row 1), target field, source column, value, and what's wrong.

`options.on_error` (or `--on-error`) decides what happens to a row with problems: `reject_row` (default; it goes only to the error report), `blank_field` (keep the row, empty the bad field) or `keep` (keep the raw value; for inspection only).

### Several tabs (joins)

When the rows the target needs are spread over several tabs or files, the mapping gets `sources`, `base` and `joins` ([reference](references/mapping-reference.md#several-sheets-or-files-joins)); `profile.py` and `suggest_mapping.py` draft them when given a workbook without `--sheet`. Settle these with the user before converting:

- **Grain:** what one output row is (one holding per account? one account?). That decides the `base` and which joins are `type: many`. Show the row count after each join (`convert.py` prints it) and confirm a fan-out is expected.
- **Keys:** check each guessed join. Two-column keys (model + sleeve) are common; a key that isn't unique on the `one` side shows up as "several rows match".
- **Calculations:** write `calc` formulas with the user, and check percentage formats first: Excel percent cells hold fractions (0.7), a CSV `60%` reads as 0.6, a plain `60` stays 60. Verify a few results by hand, and add a total check where one exists (weights per account add up to 100, values add up to the market value).
- **Integrity:** add `checks` (sums per group, unique keys, values that must exist in another tab) and, where a partial result is dangerous, `output_checks` with `reject_rows: true` so a whole account is held back rather than half-exported.
- **Several target files** from one workbook: one mapping per target file.

`examples/wealth/` is a worked example (accounts, models and sleeves, holdings → one positions file) with deliberate errors.

### 5. Review the results with the user

Summarise: rows in, rows out, rows rejected, and the most common problems. Look at a few output rows and a few errors yourself. Fix mapping mistakes and re-run; problems in the source data itself are for the user to correct at the source or accept.

### 6. Hand over

```bash
python3 SKILL_DIR/scripts/export_script.py mapping.yaml TARGET --out convert_<name>.py
```

Creates a standalone script (Python 3.9+, no other packages except openpyxl for Excel input) that embeds the mapping, the target rules and the engine:

```bash
python convert_<name>.py new_export.csv output.csv
```

Deliver the output CSV, the error report, `mapping.yaml` and the standalone script, and tell the user how to re-run it on next month's file.

## Rules

- Never silently drop or guess data. Uncertain values belong in the error report, not the output.
- Don't edit the user's source file. Write new files.
- Treat ambiguous numbers and dates as questions for the user: `1.250` (one and a quarter, or twelve hundred and fifty?) and `03/04/2024` (March or April?).
- Never present calculated money or weights without checking totals against the source (for example, positions per account summing to the account's market value).
- Personal data stays local: don't paste whole files into chat or send them anywhere; show only the few rows needed to explain a problem.
