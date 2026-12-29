# Mapping file reference

A mapping is a YAML file with two parts: `options` and `fields`. Each key under `fields` is a **target** field name (exactly as in the target schema or template).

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

`convert.py` stops before converting if the mapping names a source column that doesn't exist (it suggests the closest names), uses an unknown transform, lists a field not in the target, leaves a required field unmapped, or still contains `TODO`.
