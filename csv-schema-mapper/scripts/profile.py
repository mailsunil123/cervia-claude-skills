#!/usr/bin/env python3
"""Describe a source file and/or a target schema, to plan a mapping.

Usage:
  python3 profile.py SOURCE [--sheet NAME] [--target TARGET.csv] [--json]

For each source column: guessed type, how many values are empty, distinct values,
examples, longest value, and date formats that fit every value.
A workbook with several sheets (and no --sheet) is profiled sheet by sheet, followed by
the links found between sheets (shared key columns, one-to-one or one-to-many).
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
    sheets = [] if a.sheet else m.sheet_names(a.source)
    target = m.load_target(a.target, a.target_sheet) if a.target else None
    if len(sheets) > 1:
        return profile_workbook(a, sheets, target)
    headers, rows = m.read_table(a.source, a.sheet)
    cols = profile(headers, rows)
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
    print_columns(cols)
    print_target(target)


def print_columns(cols):
    print(f"{'column':28} {'type':9} {'empty':>6} {'distinct':>8}  examples")
    for c in cols:
        ex = " | ".join(c["examples"])[:60]
        print(f"{c['column'][:28]:28} {c['type']:9} {str(c['empty_pct']) + '%':>6} {c['distinct']:>8}  {ex}")
        if c["date_formats"] and c["type"] != "integer":
            print(f"{'':28} date formats that fit: {', '.join(c['date_formats'])}")


def profile_workbook(a, sheets, target):
    tables, out = {}, []
    for n in sheets:
        h, r = m.read_table(a.source, n)
        al = m.alias_for(n, tables)
        tables[al] = {"headers": h, "rows": r, "label": n}
        out.append({"sheet": n, "alias": al, "rows": len(r), "columns": profile(h, r)})
    rels = m.find_relationships({k: v for k, v in tables.items() if v["headers"]})
    base, joins, unreached = m.plan_joins({k: v for k, v in tables.items() if v["headers"]})
    if a.json:
        print(json.dumps({"source": {"file": a.source, "sheets": out}, "relationships": rels,
                          "suggested": {"base": base, "joins": joins, "unlinked": unreached}, "target": target},
                         indent=2, default=str))
        return
    print(f"Workbook: {a.source}  ({len(sheets)} sheets)")
    for sh in out:
        print(f"\n== Sheet {sh['sheet']!r} (alias {sh['alias']}): {sh['rows']} rows, {len(sh['columns'])} columns")
        print_columns(sh["columns"])
    print("\n== How the sheets link (values of one found in the other)")
    shown = set()
    for r in sorted(rels, key=lambda r: (r["type"] != "one", r["left"], r["right"])):
        key = (frozenset([r["left"], r["right"]]), tuple(r["left_cols"]))
        if key in shown:
            continue
        shown.add(key)
        lab = lambda al: tables[al]["label"]
        kind = "exactly one" if r["type"] == "one" else "several"
        print(f"  {lab(r['left'])} [{' + '.join(r['left_cols'])}] -> {lab(r['right'])} [{' + '.join(r['right_cols'])}]: "
              f"each {lab(r['left'])} row matches {kind}; {round(100 * r['overlap'])}% of keys found")
    print(f"\nSuggested plan: start from {tables[base]['label']!r} (base: {base})")
    for j in joins:
        print(f"  join {j['from']} -> {j['to']}  (type {j['type']})")
    for al in unreached:
        print(f"  {tables[al]['label']!r} shares no key with the others")
    print("suggest_mapping.py writes this plan into a draft mapping.")
    print_target(target)


def print_target(target):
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
