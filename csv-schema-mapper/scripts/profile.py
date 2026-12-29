#!/usr/bin/env python3
"""Describe a source file and/or a target schema, to plan a mapping.

Usage:
  python3 profile.py SOURCE [--sheet NAME] [--target TARGET.csv] [--json]

For each source column: guessed type, how many values are empty, distinct values,
examples, longest value, and date formats that fit every value.
With --target: the target fields as understood (type, required, format, allowed values).
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapper_engine as m  # noqa: E402


def profile(headers, rows):
    cols = []
    for h in headers:
        vals = [r.get(h) for r in rows]
        filled = [v for v in vals if not m.is_empty(v)]
        distinct = {m._to_str(v) for v in filled}
        t = m.infer_type(vals)
        fmts = m.date_formats_matching(filled) if t in ("date", "datetime", "string") else []
        cols.append({
            "column": h, "type": t,
            "empty": len(vals) - len(filled), "empty_pct": round(100 * (len(vals) - len(filled)) / max(len(vals), 1)),
            "distinct": len(distinct),
            "examples": [m._to_str(v) for v in list(dict.fromkeys(filled))[:3]],
            "max_length": max((len(m._to_str(v)) for v in filled), default=0),
            "date_formats": fmts[:3],
        })
    return cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--sheet")
    ap.add_argument("--target")
    ap.add_argument("--target-sheet")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-schema", metavar="SCHEMA.csv",
                    help="with --target: save the target as an editable schema CSV (add required/unique/allowed rules there)")
    a = ap.parse_args()
    headers, rows = m.read_table(a.source, a.sheet)
    cols = profile(headers, rows)
    target = m.load_target(a.target, a.target_sheet) if a.target else None
    if a.write_schema:
        if not target:
            sys.exit("error: --write-schema needs --target")
        schema_cols = ["field", "type", "required", "unique", "format", "allowed_values", "max_length", "pattern", "default", "description"]
        m.write_csv(a.write_schema, schema_cols, [{
            "field": f["name"], "type": f["type"], "required": "yes" if f["required"] else "no",
            "unique": "yes" if f["unique"] else "", "format": f["format"], "allowed_values": "|".join(f["allowed"]),
            "max_length": f["max_length"] or "", "pattern": f["pattern"], "default": f["default"], "description": f["description"],
        } for f in target["fields"]])
        print(f"Schema written to {a.write_schema}: edit it to add rules, then use it as the target.\n")
    if a.json:
        print(json.dumps({"source": {"file": a.source, "rows": len(rows), "columns": cols}, "target": target}, indent=2, default=str))
        return
    print(f"Source: {a.source}  ({len(rows)} rows, {len(headers)} columns)\n")
    print(f"{'column':28} {'type':9} {'empty':>6} {'distinct':>8}  examples")
    for c in cols:
        ex = " | ".join(c["examples"])[:60]
        print(f"{c['column'][:28]:28} {c['type']:9} {str(c['empty_pct']) + '%':>6} {c['distinct']:>8}  {ex}")
        if c["date_formats"] and c["type"] != "integer":
            print(f"{'':28} date formats that fit: {', '.join(c['date_formats'])}")
    if target:
        print(f"\nTarget ({'schema file' if target['kind'] == 'schema' else 'template, types guessed from examples'}): {len(target['fields'])} fields\n")
        for f in target["fields"]:
            rules = []
            if f["required"]:
                rules.append("required")
            if f["unique"]:
                rules.append("unique")
            if f["format"]:
                rules.append(f"format {f['format']}")
            if f["allowed"]:
                rules.append("one of " + "/".join(f["allowed"]))
            if f["max_length"]:
                rules.append(f"max {f['max_length']} chars")
            if f["pattern"]:
                rules.append(f"pattern {f['pattern']}")
            if f["default"]:
                rules.append(f"default {f['default']!r}")
            print(f"  {f['name'][:28]:28} {f['type']:9} {', '.join(rules)}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into e.g. `head`
        sys.stderr.close()
    except (ValueError, OSError) as exc:
        sys.exit(f"error: {exc}")
