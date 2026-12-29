"""Core engine for csv-schema-mapper: read tables, load target schemas, apply mappings, validate.

Standard library only (openpyxl is imported lazily for .xlsx files). This file is also embedded
verbatim into the standalone scripts made by export_script.py, so keep it self-contained.
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
import os
import re
from difflib import SequenceMatcher

# ------------------------------------------------------------------ reading
def read_table(path, sheet=None, delimiter=None, encoding=None):
    """Return (headers, rows) where rows is a list of dicts. Supports .csv/.tsv/.txt and .xlsx/.xlsm."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return _read_xlsx(path, sheet)
    if ext == ".xls":
        raise ValueError("Old .xls files are not supported: open the file in Excel and save it as .xlsx or .csv.")
    raw = open(path, "rb").read()
    text = None
    for enc in ([encoding] if encoding else ["utf-8-sig", "cp1252", "latin-1"]):
        try:
            text = raw.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    if text is None:
        raise ValueError(f"Could not decode {path}; pass the encoding explicitly.")
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = "\t" if ext == ".tsv" else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [r for r in reader]
    while rows and not any(c.strip() for c in rows[0]):  # skip leading blank lines
        rows.pop(0)
    if not rows:
        return [], []
    headers = _unique_headers(rows[0])
    out = []
    for r in rows[1:]:
        if not any(c.strip() for c in r):
            continue
        r = r + [""] * (len(headers) - len(r))
        out.append(dict(zip(headers, r[: len(headers)])))
    return headers, out


def _read_xlsx(path, sheet=None):
    try:
        import openpyxl
    except ImportError:
        raise ValueError("Reading Excel needs openpyxl: pip install openpyxl")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if sheet is None:
        ws = wb.worksheets[0]
    elif isinstance(sheet, int) or str(sheet).isdigit():
        ws = wb.worksheets[int(sheet)]
    else:
        if sheet not in wb.sheetnames:
            raise ValueError(f"No sheet named {sheet!r}. Sheets: {', '.join(wb.sheetnames)}")
        ws = wb[sheet]
    it = ws.iter_rows(values_only=True)
    headers = None
    for r in it:
        if r and any(v not in (None, "") for v in r):
            headers = _unique_headers(["" if v is None else str(v) for v in r])
            break
    if headers is None:
        return [], []
    out = []
    for r in it:
        if not r or all(v in (None, "") for v in r):
            continue
        vals = list(r) + [None] * (len(headers) - len(r))
        out.append({h: ("" if v is None else v) for h, v in zip(headers, vals)})
    wb.close()
    return headers, out


def _unique_headers(cells):
    seen, out = {}, []
    for i, c in enumerate(cells):
        name = (c or "").strip() or f"column_{i + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        out.append(name)
    return out


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in headers})


# ------------------------------------------------------------------ type inference
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%m-%d-%Y", "%d.%m.%Y", "%Y/%m/%d",
                "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%Y%m%d"]
DATETIME_FORMATS = ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M",
                    "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M", "%m/%d/%Y %I:%M %p"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
BOOL_TRUE = {"true", "yes", "y", "1", "t", "on", "active"}
BOOL_FALSE = {"false", "no", "n", "0", "f", "off", "inactive"}
STRICT_BOOL = {"true", "false", "yes", "no", "y", "n", "t", "f"}  # for guessing types; "active" etc. stay text
EMPTY = {"", "n/a", "na", "null", "none", "-", "--", "nan", "#n/a"}


def is_empty(v):
    return v is None or (isinstance(v, str) and v.strip().lower() in EMPTY)


def date_formats_covering(values, formats=None, target=0.95):
    """Smallest list of formats (greedy) that together parse at least `target` of the non-empty values."""
    vals = [str(v).strip() for v in values if not is_empty(v) and not isinstance(v, (_dt.date, _dt.datetime))]
    if not vals:
        return [], 1.0
    def ok(v, fmt):
        try:
            _dt.datetime.strptime(v, fmt)
            return True
        except ValueError:
            return False
    left, chosen = set(range(len(vals))), []
    while left:
        best = max(formats or DATE_FORMATS + DATETIME_FORMATS, key=lambda f: sum(ok(vals[i], f) for i in left))
        hit = {i for i in left if ok(vals[i], best)}
        if not hit:
            break
        chosen.append(best)
        left -= hit
        if 1 - len(left) / len(vals) >= target:
            break
    return chosen, 1 - len(left) / len(vals)


def date_formats_matching(values, formats=None):
    """Formats (from `formats`) that parse every non-empty sample value."""
    vals = [str(v).strip() for v in values if not is_empty(v) and not isinstance(v, (_dt.date, _dt.datetime))]
    if not vals:
        return []
    good = []
    for fmt in formats or DATE_FORMATS + DATETIME_FORMATS:
        try:
            for v in vals:
                _dt.datetime.strptime(v, fmt)
            good.append(fmt)
        except ValueError:
            pass
    return good


def infer_type(values):
    vals = [v for v in values if not is_empty(v)]
    if not vals:
        return "string"
    if all(isinstance(v, _dt.datetime) for v in vals):
        return "datetime" if any(v.time() != _dt.time() for v in vals) else "date"
    if all(isinstance(v, _dt.date) for v in vals):
        return "date"
    s = [str(v).strip() for v in vals]
    # Phone numbers, codes with leading zeros and long digit strings stay text.
    textish = any(x.startswith("+") or (len(x) > 1 and x.startswith("0")) or len(x.lstrip("-")) > 12 for x in s)
    if not textish and all(re.fullmatch(r"-?\d+", x) for x in s):
        return "integer"
    if not textish and all(_parse_number(x) is not None for x in s):
        return "number"
    if all(x.lower() in STRICT_BOOL for x in s) and len({x.lower() for x in s}) <= 2:
        return "boolean"
    if all(EMAIL_RE.match(x) for x in s):
        return "email"
    if date_formats_matching(s, DATE_FORMATS):
        return "date"
    if date_formats_matching(s, DATETIME_FORMATS):
        return "datetime"
    return "string"


# ------------------------------------------------------------------ target schema
SCHEMA_TYPES = {"string", "text", "integer", "int", "number", "decimal", "float", "boolean", "bool", "date", "datetime", "email"}
TYPE_ALIASES = {"text": "string", "int": "integer", "decimal": "number", "float": "number", "bool": "boolean"}


def _truthy(v):
    return str(v).strip().lower() in ("y", "yes", "true", "1", "required", "x")


def load_target(path, sheet=None):
    """Load a target description from CSV/Excel. Two shapes are accepted:

    * schema file: one row per target field, with columns such as
      field (or name/column), type, required, format, allowed_values, max_length, pattern, unique, default, description
    * template file: the header row IS the list of target columns; optional example rows are used to guess types.
    """
    headers, rows = read_table(path, sheet)
    if not headers:
        raise ValueError(f"{path} is empty")
    low = {h.strip().lower().replace(" ", "_"): h for h in headers}
    name_col = next((low[k] for k in ("field", "field_name", "name", "column", "column_name", "target_field") if k in low), None)
    type_col = next((low[k] for k in ("type", "data_type", "datatype") if k in low), None)
    if name_col and type_col:
        fields = []
        get = lambda r, *keys: next((str(r[low[k]]).strip() for k in keys if k in low and not is_empty(r.get(low[k]))), "")
        for r in rows:
            name = str(r[name_col]).strip()
            if not name:
                continue
            t = str(r[type_col]).strip().lower() or "string"
            t = TYPE_ALIASES.get(t, t)
            if t not in SCHEMA_TYPES:
                raise ValueError(f"Field {name!r}: unknown type {t!r}. Use string, integer, number, boolean, date, datetime or email.")
            allowed = get(r, "allowed_values", "allowed", "values", "enum")
            ml = get(r, "max_length", "maxlength", "length")
            fields.append({
                "name": name, "type": t,
                "required": _truthy(get(r, "required", "mandatory", "not_null")),
                "format": get(r, "format", "date_format"),
                "allowed": [a.strip() for a in re.split(r"[|;]", allowed) if a.strip()] if allowed else [],
                "max_length": int(float(ml)) if ml else None,
                "pattern": get(r, "pattern", "regex"),
                "unique": _truthy(get(r, "unique", "primary_key")),
                "default": get(r, "default", "default_value"),
                "description": get(r, "description", "notes", "comment"),
            })
        if not fields:
            raise ValueError(f"{path} looks like a schema file but lists no fields")
        return {"kind": "schema", "fields": fields}
    fields = []
    for h in headers:
        samples = [r.get(h) for r in rows]
        t = infer_type(samples)
        fmt = ""
        if t in ("date", "datetime"):
            m = date_formats_matching(samples, DATE_FORMATS if t == "date" else DATETIME_FORMATS)
            fmt = m[0] if m else ""
        fields.append({"name": h, "type": t, "required": False, "format": fmt, "allowed": [], "max_length": None,
                       "pattern": "", "unique": False, "default": "", "description": "inferred from template"})
    return {"kind": "template", "fields": fields}


# ------------------------------------------------------------------ transforms
class TransformError(ValueError):
    pass


def _guess_decimal(s):
    """Which character is the decimal point in s: '.', ',' or None if ambiguous."""
    has_dot, has_comma = "." in s, "," in s
    if has_dot and has_comma:
        return "," if s.rfind(",") > s.rfind(".") else "."
    sep = "." if has_dot else "," if has_comma else None
    if sep is None:
        return "."
    groups = s.split(sep)
    if len(groups) > 2:  # 1,234,567 or 1.234.567: thousands separators
        return "," if sep == "." else "."
    after = groups[-1]
    if len(after) == 3 and groups[0].lstrip("+-") not in ("", "0"):
        return None if sep == "." else "."  # "1,250" = 1250 (US style); "1.250" is ambiguous
    return sep


def _parse_number(v, decimal="auto"):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("\u00a0", "").replace(" ", "")
    s = re.sub(r"^[+-]?[$\u20ac\u00a3\u00a5\u20b9]|[$\u20ac\u00a3\u00a5\u20b9]$", lambda mm: mm.group(0)[0] if mm.group(0)[0] in "+-" else "", s)  # currency symbol at either end
    pct = s.endswith("%")
    s = s.rstrip("%")
    if decimal == "auto" or decimal is None:
        decimal = _guess_decimal(s)
        if decimal is None:
            return None  # ambiguous, e.g. "1,234" vs "1.234": caller should set decimal explicitly
    if decimal == ",":
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        n = float(s)
    except ValueError:
        return None
    if neg:
        n = -n
    return n / 100 if pct else n


def _to_str(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, _dt.datetime):
        return v.isoformat(sep=" ") if v.time() != _dt.time() else v.date().isoformat()
    return str(v)


def apply_transform(value, step, ctx):
    """Apply one transform step. `step` is a name or a one-key dict {name: argument}."""
    if isinstance(step, str):
        name, arg = step, None
    elif isinstance(step, dict) and len(step) >= 1:
        name = next(iter(step))
        arg = step[name]
        extra = {k: v for k, v in step.items() if k != name}
        if extra and isinstance(arg, dict):
            arg = {**arg, **extra}
        elif extra:
            arg = {"_": arg, **extra}
    else:
        raise TransformError(f"bad transform step {step!r}")

    if isinstance(value, list) and name not in ("join", "coalesce", "pick"):
        value = " ".join(_to_str(x).strip() for x in value if not is_empty(x))

    if name == "join":
        sep = arg if isinstance(arg, str) else " "
        parts = value if isinstance(value, list) else [value]
        return sep.join(_to_str(x).strip() for x in parts if not is_empty(x))
    if name == "coalesce":  # first non-empty of several source columns
        parts = value if isinstance(value, list) else [value]
        return next((x for x in parts if not is_empty(x)), "")
    if name == "pick":  # one element of a multi-column source by index
        return value[int(arg)] if isinstance(value, list) else value
    if name == "none_if":
        vals = {str(x).strip().lower() for x in (arg if isinstance(arg, list) else [arg])}
        return "" if _to_str(value).strip().lower() in vals else value
    if name == "default":
        return arg if is_empty(value) else value
    if is_empty(value) and name not in ("map",):
        return ""

    s = _to_str(value)
    if name == "trim":
        return s.strip()
    if name == "collapse_spaces":
        return re.sub(r"\s+", " ", s).strip()
    if name == "upper":
        return s.upper()
    if name == "lower":
        return s.lower()
    if name == "title":
        return " ".join(w[:1].upper() + w[1:].lower() if w.isupper() or w.islower() else w for w in s.split(" "))
    if name == "prefix":
        return f"{arg}{s}"
    if name == "suffix":
        return f"{s}{arg}"
    if name == "replace":
        return s.replace(str(arg.get("old", "")), str(arg.get("new", "")))
    if name == "regex_replace":
        return re.sub(arg["pattern"], arg.get("replacement", ""), s)
    if name == "regex":
        m = re.search(arg if isinstance(arg, str) else arg["pattern"], s)
        if not m:
            raise TransformError(f"no match for pattern {arg!r}")
        return m.group(1) if m.groups() else m.group(0)
    if name == "digits":
        return re.sub(r"\D", "", s)
    if name == "split":
        sep = arg.get("sep", " ") if isinstance(arg, dict) else " "
        idx = int(arg.get("index", 0)) if isinstance(arg, dict) else 0
        parts = [p.strip() for p in s.split(sep)] if sep != " " else s.split()
        if idx >= len(parts) or idx < -len(parts):
            return ""
        return parts[idx]
    if name == "truncate":
        return s[: int(arg)]
    if name == "pad":
        width = int(arg.get("width", 0)) if isinstance(arg, dict) else int(arg)
        ch = str(arg.get("char", "0")) if isinstance(arg, dict) else "0"
        return s.rjust(width, ch)
    if name == "map":
        table = arg.get("values", arg) if isinstance(arg, dict) and "values" in arg else arg
        table = {k: v for k, v in table.items() if k not in ("default", "strict", "_")} if isinstance(table, dict) else {}
        key = s.strip()
        lowered = {str(k).strip().lower(): v for k, v in table.items()}
        if key.lower() in lowered:
            return lowered[key.lower()]
        if isinstance(arg, dict) and "default" in arg:
            return arg["default"]
        if isinstance(arg, dict) and arg.get("strict"):
            raise TransformError(f"value {key!r} is not in the map")
        return value
    if name in ("number", "integer"):
        decimal = arg.get("decimal", "auto") if isinstance(arg, dict) else "auto"
        n = _parse_number(value, decimal)
        if n is None:
            hint = " (ambiguous separator: set decimal: '.' or ',' on the number transform)" if re.fullmatch(r"[^\d]*[\d.,]+[^\d]*", s) else ""
            raise TransformError(f"{s!r} is not a number{hint}")
        if name == "integer":
            if abs(n - round(n)) > 1e-9:
                raise TransformError(f"{s!r} is not a whole number")
            return int(round(n))
        places = arg.get("round") if isinstance(arg, dict) else None
        return round(n, int(places)) if places is not None else n
    if name == "round":
        n = _parse_number(value)
        if n is None:
            raise TransformError(f"{s!r} is not a number")
        return round(n, int(arg or 0))
    if name == "boolean":
        t = {str(x).lower() for x in (arg.get("true", []) if isinstance(arg, dict) else [])} or BOOL_TRUE
        f = {str(x).lower() for x in (arg.get("false", []) if isinstance(arg, dict) else [])} or BOOL_FALSE
        k = s.strip().lower()
        if k in t:
            return True
        if k in f:
            return False
        raise TransformError(f"{s!r} is not a recognised yes/no value")
    if name in ("date", "datetime"):
        a = arg if isinstance(arg, dict) else {}
        out_fmt = a.get("output") or ctx.get("format") or ("%Y-%m-%d" if name == "date" else "%Y-%m-%d %H:%M:%S")
        if isinstance(value, (_dt.datetime, _dt.date)):
            d = value
        else:
            ins = a.get("input") or ctx.get("date_input_formats") or (DATE_FORMATS + DATETIME_FORMATS)
            ins = [ins] if isinstance(ins, str) else ins
            d = None
            for fmt in ins:
                try:
                    d = _dt.datetime.strptime(s.strip(), fmt)
                    break
                except ValueError:
                    continue
            if d is None:
                raise TransformError(f"{s!r} does not match date format(s) {', '.join(ins)}")
        return d.strftime(out_fmt)
    raise TransformError(f"unknown transform {name!r}")


# ------------------------------------------------------------------ validation
def coerce_and_check(value, field):
    """Return (value as output string, problem or None) for a target field."""
    t = field["type"]
    if is_empty(value) or value == "":
        if field.get("default") not in (None, ""):
            value = field["default"]
        elif field.get("required"):
            return "", "required value is missing"
        else:
            return "", None
    try:
        if t == "integer":
            n = _parse_number(value)
            if n is None or abs(n - round(n)) > 1e-9:
                return _to_str(value), f"expected a whole number, got {_to_str(value)!r}"
            out = str(int(round(n)))
        elif t == "number":
            n = _parse_number(value)
            if n is None:
                return _to_str(value), f"expected a number, got {_to_str(value)!r}"
            out = _to_str(n)
        elif t == "boolean":
            if isinstance(value, bool):
                b = value
            else:
                k = _to_str(value).strip().lower()
                if k in BOOL_TRUE:
                    b = True
                elif k in BOOL_FALSE:
                    b = False
                else:
                    return _to_str(value), f"expected true/false, got {_to_str(value)!r}"
            fmt = field.get("format") or "true|false"
            yes, _, no = fmt.partition("|")
            out = yes if b else (no or "false")
        elif t in ("date", "datetime"):
            fmt = field.get("format") or ("%Y-%m-%d" if t == "date" else "%Y-%m-%d %H:%M:%S")
            if isinstance(value, (_dt.date, _dt.datetime)):
                out = value.strftime(fmt)
            else:
                out = _to_str(value).strip()
                try:
                    _dt.datetime.strptime(out, fmt)
                except ValueError:
                    return out, f"expected a {t} in format {fmt}, got {out!r} (add a date transform)"
        elif t == "email":
            out = _to_str(value).strip()
            if not EMAIL_RE.match(out):
                return out, f"not a valid email address: {out!r}"
        else:
            out = _to_str(value)
    except Exception as exc:  # defensive: never crash a whole run on one cell
        return _to_str(value), f"could not convert ({exc})"
    if field.get("allowed") and out not in field["allowed"]:
        return out, f"{out!r} is not one of the allowed values: {', '.join(field['allowed'])}"
    if field.get("max_length") and len(out) > field["max_length"]:
        return out, f"longer than {field['max_length']} characters ({len(out)})"
    if field.get("pattern") and not re.fullmatch(field["pattern"], out):
        return out, f"does not match the required pattern {field['pattern']}"
    return out, None


# ------------------------------------------------------------------ mapping
TRANSFORMS = {"trim", "collapse_spaces", "upper", "lower", "title", "prefix", "suffix", "replace", "regex_replace", "regex",
              "digits", "split", "truncate", "pad", "map", "number", "integer", "round", "boolean", "date", "datetime",
              "join", "coalesce", "pick", "none_if", "default"}


def check_mapping(mapping, headers, schema):
    """Problems with the mapping itself (before any row is converted)."""
    problems = []
    names = {f["name"] for f in schema["fields"]}
    fmap = mapping.get("fields") or {}
    if not isinstance(fmap, dict):
        return ["`fields:` must map target field names to their settings"]
    for k in fmap:
        if k not in names:
            problems.append(f"target field {k!r} is not in the target schema")
    for k, spec in fmap.items():
        if spec is None:
            continue
        if not isinstance(spec, dict):
            spec = {"from": spec}
        cols = spec.get("from")
        for c in (cols if isinstance(cols, list) else [cols] if cols is not None else []):
            if c not in headers:
                close = sorted(headers, key=lambda h: -name_score(c, h))[:3]
                problems.append(f"{k}: source column {c!r} not found (closest: {', '.join(close)})")
        steps = spec.get("transform") or []
        if not isinstance(steps, list):
            problems.append(f"{k}: `transform` must be a list")
            continue
        for st in steps:
            n = st if isinstance(st, str) else next(iter(st), None) if isinstance(st, dict) else None
            if n not in TRANSFORMS:
                problems.append(f"{k}: unknown transform {n!r}")
    missing = [f["name"] for f in schema["fields"] if f.get("required") and not f.get("default") and f["name"] not in fmap]
    for name in missing:
        problems.append(f"required target field {name!r} has no mapping")
    return problems


def run_mapping(rows, mapping, schema, on_error=None, first_row_number=2):
    """Apply `mapping` to source rows and validate against `schema`.

    Returns (output_rows, error_records, stats). Each error record:
    {source_row, target_field, source_columns, value, problem}.
    """
    fields = schema["fields"]
    fmap = mapping.get("fields") or {}
    opts = mapping.get("options") or {}
    on_error = on_error or opts.get("on_error", "reject_row")
    if on_error not in ("reject_row", "blank_field", "keep"):
        raise ValueError("on_error must be reject_row, blank_field or keep")
    unknown = [k for k in fmap if k not in {f["name"] for f in fields}]
    if unknown:
        raise ValueError(f"mapping has fields that are not in the target schema: {', '.join(unknown)}")

    out_rows, errors, seen_unique = [], [], {f["name"]: {} for f in fields if f.get("unique")}
    rejected = 0
    for i, src in enumerate(rows):
        line = first_row_number + i
        out, row_errors = {}, []
        for field in fields:
            spec = fmap.get(field["name"]) or {}
            if not isinstance(spec, dict):
                spec = {"from": spec}
            cols = spec.get("from")
            try:
                if "value" in spec:
                    value = spec["value"]
                elif cols is None:
                    value = ""
                elif isinstance(cols, list):
                    missing = [c for c in cols if c not in src]
                    if missing:
                        raise TransformError(f"source column(s) not found: {', '.join(missing)}")
                    value = [src.get(c) for c in cols]
                else:
                    if cols not in src:
                        raise TransformError(f"source column {cols!r} not found")
                    value = src.get(cols)
                ctx = {"format": field.get("format"), "date_input_formats": opts.get("date_input_formats")}
                for step in spec.get("transform") or []:
                    value = apply_transform(value, step, ctx)
                if isinstance(value, list):
                    value = " ".join(_to_str(x).strip() for x in value if not is_empty(x))
                result, problem = coerce_and_check(value, field)
            except TransformError as exc:
                result, problem = _to_str(value if not isinstance(value, list) else " ".join(map(_to_str, value))), str(exc)
            if problem is None and field["name"] in seen_unique and result != "":
                first = seen_unique[field["name"]].get(result)
                if first is not None:
                    problem = f"duplicate value {result!r} (first seen in source row {first})"
                else:
                    seen_unique[field["name"]][result] = line
            if problem:
                row_errors.append({"source_row": line, "target_field": field["name"],
                                   "source_columns": ", ".join(cols) if isinstance(cols, list) else (cols or ("(constant)" if "value" in spec else "(unmapped)")),
                                   "value": result, "problem": problem})
                if on_error == "blank_field":
                    result = ""
            out[field["name"]] = result
        errors += row_errors
        if row_errors and on_error == "reject_row":
            rejected += 1
            continue
        out_rows.append(out)
    stats = {"rows_in": len(rows), "rows_out": len(out_rows), "rows_rejected": rejected,
             "problems": len(errors), "on_error": on_error}
    return out_rows, errors, stats


# ------------------------------------------------------------------ name matching (for suggestions)
SYNONYMS = [
    {"email", "e_mail", "mail", "email_address", "e_mail_address"},
    {"phone", "telephone", "tel", "mobile", "cell", "phone_number", "contact_number"},
    {"zip", "zip_code", "postal_code", "postcode", "post_code"},
    {"first_name", "firstname", "given_name", "forename", "fname"},
    {"last_name", "lastname", "surname", "family_name", "lname"},
    {"company", "company_name", "organization", "organisation", "org", "business", "account", "account_name"},
    {"dob", "date_of_birth", "birth_date", "birthday", "birthdate"},
    {"country", "country_code", "nation"},
    {"state", "province", "region", "county"},
    {"city", "town"},
    {"address", "street", "address_line_1", "address1", "street_address"},
    {"customer_id", "cust_id", "cust_number", "customer_number", "customer_no", "client_id", "client_number", "account_number", "account_id"},
    {"full_name", "name", "customer_name", "contact_name", "client_name"},
    {"id", "identifier", "number", "no", "num", "code", "key"},
    {"created", "created_at", "created_date", "date_created", "signup_date", "joined", "join_date", "registered"},
    {"status", "state_flag", "active", "is_active", "enabled"},
    {"amount", "total", "value", "price", "revenue"},
]


def norm_name(name):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(name))
    s = s.replace("#", " number ").replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def name_score(a, b):
    na, nb = norm_name(a), norm_name(b)
    if na == nb:
        return 1.0
    if na.replace("_", "") == nb.replace("_", ""):
        return 0.97
    for group in SYNONYMS:
        if na in group and nb in group:
            return 0.9
    ta, tb = set(na.split("_")), set(nb.split("_"))
    overlap = len(ta & tb) / max(len(ta | tb), 1)
    return max(SequenceMatcher(None, na, nb).ratio() * 0.85, overlap * 0.9)
