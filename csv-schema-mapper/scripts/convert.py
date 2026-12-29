#!/usr/bin/env python3
"""Convert a source CSV/Excel file to the target schema using a mapping file.

Usage:
  python3 convert.py SOURCE MAPPING.yaml TARGET.csv --out OUTPUT.csv [--errors ERRORS.csv]
                     [--sheet NAME] [--target-sheet NAME] [--on-error reject_row|blank_field|keep]
                     [--limit N] [--strict]

Writes the converted rows (columns in target order) and an error report with one line
per problem: source row number, target field, source column(s), value and what's wrong.
--limit N converts only the first N rows (for a quick trial).
--strict exits with code 1 if there were any problems.
"""
import argparse, collections, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapper_engine as m  # noqa: E402

try:
    import yaml
except ImportError:
    sys.exit("error: PyYAML is required: pip install pyyaml")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("mapping")
    ap.add_argument("target")
    ap.add_argument("--out", required=True)
    ap.add_argument("--errors")
    ap.add_argument("--sheet")
    ap.add_argument("--target-sheet")
    ap.add_argument("--on-error")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()

    mapping = yaml.safe_load(open(a.mapping, encoding="utf-8")) or {}
    schema = m.load_target(a.target, a.target_sheet)
    todo = [k for k, v in (mapping.get("fields") or {}).items()
            if isinstance(v, dict) and ("TODO" in str(v.get("transform")) or "TODO" in str(v.get("value")))]
    if todo:
        sys.exit(f"error: the mapping still contains TODO values for: {', '.join(todo)}")
    headers, rows = m.read_table(a.source, a.sheet or mapping.get("sheet"))
    problems = m.check_mapping(mapping, headers, schema)
    if problems:
        sys.exit("error: fix the mapping first:\n  - " + "\n  - ".join(problems) +
                 f"\nSource columns available: {', '.join(headers)}")
    if a.limit:
        rows = rows[: a.limit]
    out_rows, errors, stats = m.run_mapping(rows, mapping, schema, a.on_error)

    m.write_csv(a.out, [f["name"] for f in schema["fields"]], out_rows)
    err_path = a.errors or os.path.splitext(a.out)[0] + "_errors.csv"
    m.write_csv(err_path, ["source_row", "target_field", "source_columns", "value", "problem"], errors)

    print(f"Rows read:      {stats['rows_in']}")
    print(f"Rows written:   {stats['rows_out']}  -> {a.out}")
    if stats["on_error"] == "reject_row":
        print(f"Rows rejected:  {stats['rows_rejected']}")
    print(f"Problems:       {stats['problems']}  -> {err_path}")
    if errors:
        by = collections.Counter((e["target_field"], e["problem"].split(":")[0].split(" got ")[0].split(" (")[0]) for e in errors)
        print("\nMost common problems:")
        for (field, problem), n in by.most_common(8):
            print(f"  {n:5}  {field}: {problem}")
    sys.exit(1 if a.strict and errors else 0)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into e.g. `head`
        sys.stderr.close()
    except (ValueError, OSError) as exc:
        sys.exit(f"error: {exc}")
