# csv-schema-mapper

A Claude skill that converts a source **CSV or Excel** file into a **target CSV format**, explains every row it couldn't convert, and leaves you a reusable mapping file and a standalone Python script.

**Use it when** you need to get data from one system into another system's import format: a CRM export into a new CRM, supplier price lists into your product catalogue, survey results into a reporting template, or any monthly export that must match a fixed layout. **Not for** huge datasets that belong in a database or ETL pipeline (millions of rows, joins across many tables), or for one-off edits easier to do by hand in a spreadsheet.

**Time saved:** a careful first conversion of a messy export (10–30 columns, a few thousand rows) typically takes half a day to two days by hand in spreadsheets or ad-hoc scripts; with the skill it's about 30–60 minutes, mostly spent confirming the mapping. Re-running on next month's file takes seconds. Estimates; see the [full breakdown](../README.md#how-much-time-csv-schema-mapper-saves).

## How to use it

### 1. Install the skill (one time)

**Claude Code**, in a terminal:

```bash
git clone https://github.com/mailsunil123/cervia-claude-skills.git
cp -r cervia-claude-skills/csv-schema-mapper ~/.claude/skills/
```

Or with the skills installer:

```bash
npx skills add mailsunil123/cervia-claude-skills --skill csv-schema-mapper
```

**Claude app (web or desktop):** download this `csv-schema-mapper` folder, zip it (the zip should contain the folder, with `SKILL.md` inside it) and add it in the skills section of your Claude settings, where your plan allows custom skills.

Running the scripts needs **Python 3.9+** with `pip install pyyaml openpyxl`.

### 2. Have ready

- **The source file:** `.csv`, `.tsv` or `.xlsx` (old `.xls`: re-save as `.xlsx` or `.csv` first).
- **The target format, described in a CSV**, either:
  - a **schema CSV**: one row per target field with its type and rules (see [`examples/target_schema.csv`](examples/target_schema.csv)):

    | field | type | required | unique | format | allowed_values | max_length | pattern |
    |---|---|---|---|---|---|---|---|
    | customer_id | string | yes | yes | | | 6 | `C\d{5}` |
    | signup_date | date | yes | | `%Y-%m-%d` | | | |
    | status | string | yes | | | `active\|inactive` | | |

  - or a **template CSV**: just the target file's header row, optionally with an example row (see [`examples/target_template.csv`](examples/target_template.csv)). Claude can turn it into a schema CSV so you can add rules.

### 3. Ask Claude

For example:

> Convert `crm_export.xlsx` into the format in `target_schema.csv`.

> Map this supplier price list to our product import template, `product_template.csv`. Prices use commas for decimals.

> Re-run last month's customer mapping on `crm_export_jan.csv`.

### 4. What happens next

1. **Claude profiles both files:** column types, empty values, examples, date formats, and the target's rules.
2. **Claude drafts the mapping:** matches columns (including synonyms like "E-mail Address" → `email`), combines first and last names, suggests date formats, and pre-fills value lookups (Y/N → active/inactive, country names → codes).
3. **You review it together.** Claude asks about anything ambiguous, such as whether `03/04/2024` is March or April, or what to do with a status of "maybe".
4. **Claude converts the file** (a 20-row trial first for big files) and gives you:
   - `output.csv`: clean rows in the target layout;
   - `output_errors.csv`: every problem, with its source row number, field, value and reason (bad email, duplicate ID, impossible date...).
5. **Claude summarises the results**, fixes any mapping mistakes, and re-runs.
6. **You get the reusable pieces:** `mapping.yaml` (readable, editable) and a standalone script:
   ```bash
   python convert_customers.py next_month.csv output.csv
   ```
   It runs without Claude, needing only Python (plus openpyxl for Excel input).

### Re-using it later

Ask Claude to *"re-run the customer mapping on this new file"*, or run the standalone script yourself. If the source layout changes (a renamed column), the script stops and says which column is missing instead of producing bad data.

## What it handles

- Mixed date formats (`03/14/2023` and `2024-01-05` in one column), Excel date cells.
- Currency, thousands separators, negatives in brackets, percentages, European decimals (`1.234,50`). Truly ambiguous numbers (`1.250`) are reported, not guessed.
- Combining, splitting and cleaning columns; value lookups; defaults; regular expressions.
- Validation against the target: type, required, unique, allowed values, max length, pattern, date format.
- Three ways to handle bad rows: reject (default), blank the bad field, or keep as-is.
- Semicolon- and tab-separated files, Windows encodings, byte-order marks.

## What's in this folder

| Path | Purpose |
|---|---|
| `SKILL.md` | Instructions Claude follows (6 steps) |
| `scripts/profile.py` | Describe the source and target; `--write-schema` turns a template into an editable schema CSV |
| `scripts/suggest_mapping.py` | Draft `mapping.yaml` with matches, transforms and TODOs |
| `scripts/convert.py` | Check the mapping, convert, write output and error report |
| `scripts/export_script.py` | Make a standalone Python conversion script |
| `scripts/mapper_engine.py` | Shared engine (reading, transforms, validation) |
| `references/mapping-reference.md` | Every mapping option and transform, with examples |
| `examples/` | A messy CRM export, a schema CSV, a template CSV and a finished mapping |

## Try it without Claude

```bash
cd cervia-claude-skills/csv-schema-mapper
pip install pyyaml openpyxl
python scripts/profile.py examples/crm_export.csv --target examples/target_schema.csv
python scripts/suggest_mapping.py examples/crm_export.csv examples/target_schema.csv --out my_mapping.yaml
python scripts/convert.py examples/crm_export.csv examples/crm_mapping.yaml examples/target_schema.csv --out customers.csv
python scripts/export_script.py examples/crm_mapping.yaml examples/target_schema.csv --out convert_customers.py
```

The example export has four deliberately bad rows (an invalid email, a duplicate ID, an impossible date and an unknown status): you'll see 5 clean rows in `customers.csv` and the reasons for the other 3 in `customers_errors.csv`.
