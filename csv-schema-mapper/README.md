# csv-schema-mapper

A Claude skill that converts a source **CSV or Excel** file (including workbooks with several linked tabs) into a **target CSV format**, explains every row it couldn't convert, and leaves you a reusable mapping file and a standalone Python script.

**Use it when** you need to get data from one system into another system's import format: a CRM export into a new CRM, supplier price lists into your product catalogue, survey results into a reporting template, or any monthly export that must match a fixed layout. **Not for** huge datasets that belong in a database or ETL pipeline (millions of rows, dozens of tables), or for one-off edits easier to do by hand in a spreadsheet.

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

> `portfolios.xlsx` has Accounts, Models and Holdings tabs. Produce one positions file per account and holding, with target weights and dollar values, in the format of `positions_schema.csv`.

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

## Workbooks with several tabs

Data often comes split across tabs that point at each other. A wealth-management example (in [`examples/wealth/`](examples/wealth/), all fictional):

| Tab | One row per | Links by |
|---|---|---|
| Accounts | account, with its model and market value | Model Code |
| Models & Sleeves | sleeve of a model, with the sleeve's target % | Model Code + Sleeve ID |
| Holdings | security in a sleeve, with its weight in the sleeve | Model Code + Sleeve ID |

The target wants **one row per account per holding**, with the security's weight in the account and its dollar value. Claude:

1. **Profiles every tab and finds the links**, including two-column keys (model + sleeve) and which side has one or many rows.
2. **Drafts the joins**: start from Holdings, look up exactly one sleeve each, then repeat each row for every account on that model. It shows row counts after each join (11 holdings → 18 account positions), so you can confirm the fan-out is expected.
3. **Writes the calculations with you**: weight in account = sleeve % × weight in sleeve; dollar value = market value × that weight. Percent formats are checked first (Excel stores 70% as 0.7).
4. **Adds integrity checks**: sleeves add up to 100% per model, holdings add up to 100% per sleeve, no duplicate security in a sleeve, every account's model exists, and every exported account adds up to 100%.

The example workbook has five deliberate problems, and every one is caught: a model whose sleeves add up to 90%, a holding in a sleeve that doesn't exist, a duplicated holding, an account on an unknown model, and an account with no market value (held back whole, rather than exported half-built). The two clean accounts come out with values that add up exactly to their market value.

Need separate target files (accounts, models, positions) instead? Use one mapping per file. See the [reference](references/mapping-reference.md#one-workbook-several-target-files).

## What it handles

- Mixed date formats (`03/14/2023` and `2024-01-05` in one column), Excel date cells.
- Currency, thousands separators, negatives in brackets, percentages, European decimals (`1.234,50`). Truly ambiguous numbers (`1.250`) are reported, not guessed.
- Combining, splitting and cleaning columns; value lookups; defaults; regular expressions.
- Several tabs or files joined on one- or multi-column keys (one-to-one and one-to-many), calculated fields, and checks across tabs (totals per group, unique keys, links that must exist).
- Validation against the target: type, required, unique, allowed values, max length, pattern, date format.
- Three ways to handle bad rows: reject (default), blank the bad field, or keep as-is.
- Semicolon- and tab-separated files, Windows encodings, byte-order marks.

## What's in this folder

| Path | Purpose |
|---|---|
| `SKILL.md` | Instructions Claude follows (6 steps) |
| `scripts/profile.py` | Describe the source and target (every tab of a workbook, and how tabs link); `--write-schema` turns a template into an editable schema CSV |
| `scripts/suggest_mapping.py` | Draft `mapping.yaml` with matches, transforms, joins and TODOs |
| `scripts/convert.py` | Check the mapping, convert, write output and error report |
| `scripts/export_script.py` | Make a standalone Python conversion script |
| `scripts/mapper_engine.py` | Shared engine (reading, transforms, validation) |
| `references/mapping-reference.md` | Every mapping option and transform, with examples |
| `examples/` | A messy CRM export, a schema CSV, a template CSV and a finished mapping |
| `examples/wealth/` | A three-tab portfolio workbook (and the script that makes it), a positions schema and a finished multi-tab mapping |
| `tests/run_tests.py` | Self-checks: `python3 tests/run_tests.py` |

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

The multi-tab example:

```bash
python scripts/profile.py examples/wealth/portfolios.xlsx
python scripts/convert.py examples/wealth/portfolios.xlsx examples/wealth/positions_mapping.yaml examples/wealth/positions_schema.csv --out positions.csv
```

You'll get 8 positions for the two clean accounts in `positions.csv`, and the five problems in `positions_errors.csv`.
