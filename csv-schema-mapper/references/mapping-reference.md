# Mapping file reference

A mapping is a YAML file with two parts: `options` and `fields` (plus `sources`, `joins` and `checks` when the data spans several sheets; see [Several sheets or files](#several-sheets-or-files-joins)). Each key under `fields` is a **target** field name (exactly as in the target schema or template).

```yaml
options:
  on_error: reject_row                 # reject_row | blank_field | keep
  date_input_formats: ["%d/%m/%Y"]     # optional default for every date transform

fields:
  customer_id:
    from: "Cust #"                     # one source column (quote names with # : or leading spaces)
    transform: [trim, upper]

  full_name:
    from: [First Name, Last Name]      # several columns
    transform: [{join: " "}, title]

  country_code:
    value: US                          # a constant instead of a source column

  notes: {}                            # left empty (fine unless the field is required)
```

Target fields not listed are left empty. A required field that is empty is reported as a problem. A schema `default` fills empty values.

## Where the value comes from

| Key | Meaning |
|---|---|
| `from: Column` | value of that source column |
| `from: [A, B]` | several columns; combine with `join`, `coalesce` or `pick`, otherwise joined with a space |
| `value: X` | the same constant for every row |
| `calc: "{a.x} * {b.y}"` | arithmetic on columns (see [Calculated fields](#calculated-fields)) |

## Transforms

Listed in order under `transform:`. Empty values skip most steps (except `default`, `map`, `none_if`).

### Text

| Step | Effect | Example |
|---|---|---|
| `trim` | remove spaces at both ends | `" ann "` → `ann` |
| `collapse_spaces` | single spaces, trimmed | `"a   b"` → `a b` |
| `upper` / `lower` | change case | `ab` → `AB` |
| `title` | capitalise words (leaves mixed-case words like `McDonald` alone) | `ana GARCIA` → `Ana Garcia` |
| `{prefix: "X-"}` / `{suffix: "kg"}` | add text | `12` → `X-12` |
| `{replace: {old: "-", new: ""}}` | replace text | `555-0101` → `5550101` |
| `{regex_replace: {pattern: "[^0-9+]", replacement: ""}}` | replace by regular expression | `(415) 555` → `415555` |
| `{regex: "(\\d{5})"}` | keep the first match (group 1 if present); no match is an error | `ZIP 94105-1` → `94105` |
| `digits` | keep digits only | `+1 (415)` → `1415` |
| `{split: {sep: ",", index: 0}}` | split and keep one part (`index: -1` = last) | `Smith, Ann` → `Smith` |
| `{truncate: 50}` | cut to N characters | |
| `{pad: {width: 6, char: "0"}}` | left-pad | `42` → `000042` |

### Combining columns (with `from: [A, B, ...]`)

| Step | Effect |
|---|---|
| `{join: " "}` | join non-empty values with the separator |
| `coalesce` | first non-empty value (e.g. mobile, else landline) |
| `{pick: 1}` | one of the columns by position (0 = first) |

### Values and lookups

| Step | Effect |
|---|---|
| `{map: {Y: active, N: inactive}}` | translate values (case-insensitive). Unlisted values pass through unchanged, so they fail `allowed_values` and appear in the error report |
| `{map: {Y: active, N: inactive}, default: unknown}` | unlisted values become `unknown` |
| `{map: {...}, strict: true}` | unlisted values are an error |
| `{default: "N/A"}` | use this when the value is empty |
| `{none_if: ["N/A", "unknown", "-"]}` | treat these as empty |

`""`, `N/A`, `NA`, `null`, `none`, `-` and `#N/A` are already treated as empty by the engine.

### Numbers

| Step | Effect |
|---|---|
| `number` | parse a number: handles `$1,250.00`, `(5)` as -5, `12%` as 0.12, and `1.234,50` |
| `{number: {decimal: ",", round: 2}}` | force the decimal separator; round |
| `integer` | whole number; `12.5` is an error |
| `{round: 2}` | round an already-numeric value |

With the default `decimal: auto`, the separator is worked out per value. A truly ambiguous value like `1.250` (could be 1.25 or 1250) is reported, not guessed: set `decimal` explicitly.

### Yes/no

| Step | Effect |
|---|---|
| `boolean` | `yes/y/true/1/on/active` → true, `no/n/false/0/off/inactive` → false; anything else is an error |
| `{boolean: {true: [paid], false: [unpaid]}}` | your own words |

Output format comes from the target field's `format`, e.g. `Y|N` or `1|0` (default `true|false`).

### Dates

```yaml
transform:
  - date: {input: ["%m/%d/%Y", "%Y-%m-%d"], output: "%Y-%m-%d"}
```

Each input format is tried in order; the first that fits wins. `output` defaults to the target field's `format`, else `%Y-%m-%d`. Excel date cells are handled directly. Use `datetime` the same way for date and time. Common codes: `%Y` 2024, `%m` 03, `%d` 14, `%b` Mar, `%B` March, `%H:%M` 14:30, `%I:%M %p` 2:30 PM.

Put the most likely format first. A value like `03/04/2024` fits both `%m/%d/%Y` and `%d/%m/%Y`: confirm the order with the user.

## Validation (from the target schema)

After the transforms, each value is checked against the target field: type, `required`, `allowed_values`, `max_length`, `pattern` (whole value must match), `unique`, and date `format`. Every failure becomes a line in the error report; nothing is fixed silently.

## Checks before converting

`convert.py` stops before converting if the mapping names a source column that doesn't exist (it suggests the closest names), uses an unknown transform, lists a field not in the target, leaves a required field unmapped, or still contains `TODO`. With several sheets it also checks that every `alias.column` in `joins` and `checks` exists, and that `calc` formulas only use known columns.

## Several sheets or files (joins)

When the source data is spread over several tabs of a workbook (or several files), add `sources`, `base` and `joins`. The engine joins the tabs into one wide table first, and then maps it like a single sheet. Columns are then named `alias.Column Name`, in `from:`, `calc:` and checks alike.

```yaml
sources:
  holdings: {sheet: Holdings}
  models:   {sheet: "Models & Sleeves"}       # quote names with & : # or leading spaces
  accounts: {sheet: Accounts}
  prices:   {file: prices.csv}                # another file, next to the source workbook

base: holdings          # one output row per row of this source (before joins that fan out)

joins:
  - from: [holdings.Model Code, holdings.Sleeve ID]   # composite key: all columns must match
    to:   [models.Model Code, models.Sleeve ID]
    type: one           # exactly one match expected
  - from: models.Model Code
    to:   accounts.Model Code
    type: many          # repeat the row for every matching account
  - from: holdings.Ticker
    to:   prices.Symbol
    type: one
    required: false     # keep the row (with empty price columns) when nothing matches
    ignore_case: true   # "exdv" matches "EXDV"
```

| Join key | Meaning |
|---|---|
| `from` | column(s) of a source already joined (the base, or an earlier join) |
| `to` | column(s) of the source being added |
| `type: one` | each row must find exactly one match. No match, or several, goes to the error report as `(join)` |
| `type: many` | each match produces its own output row (one model, many accounts) |
| `required` | default `true`: a row with no match is dropped and reported. `false`: kept with the new columns empty |
| `ignore_case` | compare keys without regard to case. Spaces around keys are always ignored |

Joins run in the order listed; each one can use columns of any source joined before it. Error report rows name every source row involved, for example `Holdings row 6, Models & Sleeves row 5, Accounts row 7`. `convert.py` prints the row count after each join, so an unexpected fan-out is easy to spot.

`profile.py` and `suggest_mapping.py` look at all sheets of a workbook when no `--sheet` is given, find columns whose values link the sheets (including two-column keys), and draft `sources`, `base` and `joins` for you. Check every guess: a link found from data is a hint, not proof.

### Calculated fields

```yaml
  target_value:
    calc: "{accounts.Market Value} * {models.Sleeve Target %} / 100 * {holdings.Weight in Sleeve}"
    transform: [{round: 2}]
```

`calc` evaluates arithmetic on columns: `+ - * /`, brackets, numbers, and `round`, `abs`, `min`, `max`. Each `{alias.column}` is read as a number with the same rules as the `number` transform (currency, thousands separators, brackets for negatives). Nothing else can run. An empty or non-numeric value, or a division by zero, is a problem for that row in the report. Transforms run on the result.

Mind the percentages. A cell typed `60%` in a CSV is read as 0.6, Excel percent cells hold fractions (0.7 shown as 70%), and a plain `60` stays 60. Look at `profile.py` examples to see which one you have, and write the formula for it.

### Checks across sheets

`checks` run on the source tabs **before** joining. Each failing check is one line in the error report. With `reject_rows: true`, the source rows involved are left out, so no output is built from them (each skipped output row is reported).

```yaml
checks:
  - sum: models.Sleeve Target %       # values per group must add up to a total
    by: models.Model Code             # one column or a list
    equals: 100                       # default 100
    tolerance: 0.01                   # default 0.01
    reject_rows: true
  - unique: [holdings.Model Code, holdings.Sleeve ID, holdings.Ticker]
    reject_rows: true
  - exists: accounts.Model Code       # every value must appear in another source
    in: models.Model Code
```

`output_checks` run on the **converted** rows (target field names), after validation:

```yaml
output_checks:
  - sum: target_weight_pct
    by: account_number
    equals: 100
    reject_rows: true                 # hold back ALL rows of a failing account
  - unique: [account_number, ticker]
```

Use an output check when a partial result would be worse than none: if one position of an account fails validation, holding back the whole account stops a half-built portfolio from being loaded.

### One workbook, several target files

If the target system wants separate files (an accounts file, a models file, a positions file), write one mapping per target. A mapping without joins can still use `sources` to point at a sheet, or simply use `--sheet`. Add `exists` checks to the child mappings so broken links are caught in every file.
