#!/usr/bin/env python3
"""Self-checks for csv-schema-mapper. Run:  python3 tests/run_tests.py

Needs PyYAML and openpyxl. Exits 1 if anything fails.
"""
import csv, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import mapper_engine as m  # noqa: E402

failures = []


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, want {want!r}")


def run(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=ROOT)


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


tmp = tempfile.mkdtemp()
ex = os.path.join(ROOT, "examples")

# --- type guessing ---------------------------------------------------------
for vals, want in [
    (["1", "2", "30"], "integer"), (["1.5", "2"], "number"), ([0.7, 0.3, 1.0], "number"),
    (["007", "012"], "string"), (["+4420"], "string"), (["1234567890123"], "string"),
    (["yes", "no"], "boolean"), (["2024-01-31", "2023-12-01"], "date"), (["a@b.co"], "email"),
    (["c00101", "C00102"], "string"),
]:
    check(f"infer_type {vals}", m.infer_type(vals), want)

# --- number parsing --------------------------------------------------------
for v, want in [("$1,234.50", 1234.5), ("1.234,50", 1234.5), ("(12)", -12.0), ("60%", 0.6),
                ("1.250", None), ("abc", None), ("-3", -3.0)]:
    check(f"_parse_number {v}", m._parse_number(v), want)

# --- calc ------------------------------------------------------------------
check("calc basic", m.safe_calc("{a.x} * {b.y} / 100", {"a.x": "$1,000", "b.y": "60"}), 600.0)
check("calc functions", m.safe_calc("round(max({a.x}, 2) / 3, 2)", {"a.x": "1"}), 0.67)
for bad in ["__import__('os')", "{a.x} ** 2", "{a.x} / 0", "open('f')"]:
    try:
        m.safe_calc(bad, {"a.x": "1"})
        failures.append(f"calc should refuse {bad!r}")
    except m.TransformError:
        pass

# --- single sheet: CRM example ---------------------------------------------
out = os.path.join(tmp, "crm.csv")
r = run("scripts/convert.py", f"{ex}/crm_export.csv", f"{ex}/crm_mapping.yaml", f"{ex}/target_schema.csv", "--out", out)
check("crm exit", r.returncode, 0)
check("crm rows", len(read(out)), 5)
check("crm problems", len(read(out.replace(".csv", "_errors.csv"))), 4)

# --- multi sheet: wealth example -------------------------------------------
wb = os.path.join(tmp, "portfolios.xlsx")
run(f"{ex}/wealth/make_workbook.py", wb)
out = os.path.join(tmp, "positions.csv")
r = run("scripts/convert.py", wb, f"{ex}/wealth/positions_mapping.yaml", f"{ex}/wealth/positions_schema.csv", "--out", out)
check("wealth exit", r.returncode, 0)
rows = read(out)
check("wealth accounts", sorted({x["account_number"] for x in rows}), ["A-1001", "A-1003"])
check("wealth rows", len(rows), 8)
totals = {}
for x in rows:
    totals[x["account_number"]] = totals.get(x["account_number"], 0) + float(x["target_value"])
check("wealth A-1001 total", round(totals.get("A-1001", 0), 2), 1250000.0)
check("wealth A-1003 total", round(totals.get("A-1003", 0), 2), 2000000.0)
errs = " ".join(e["problem"] for e in read(out.replace(".csv", "_errors.csv")))
for frag in ["adds up to 90", "duplicate", "'ESG' has no match", "B-ALT", "Market Value", "A-1002"]:
    if frag not in errs:
        failures.append(f"wealth errors should mention {frag!r}")

# standalone script gives the same result
sa = os.path.join(tmp, "standalone.py")
run("scripts/export_script.py", f"{ex}/wealth/positions_mapping.yaml", f"{ex}/wealth/positions_schema.csv", "--out", sa)
out2 = os.path.join(tmp, "positions2.csv")
subprocess.run([sys.executable, "-I", sa, wb, out2], capture_output=True)
check("standalone identical", open(out2).read() if os.path.exists(out2) else None, open(out).read())

# relationship guessing finds the composite key and the fan-out
tables = {}
for n in m.sheet_names(wb):
    h, rr = m.read_table(wb, n)
    tables[m.alias_for(n, tables)] = {"headers": h, "rows": rr, "label": n}
base, joins, unreached = m.plan_joins(tables)
check("plan base", base, "holdings")
check("plan joins", [(j["from"], j["type"]) for j in joins],
      [(["holdings.Model Code", "holdings.Sleeve ID"], "one"), ("models_sleeves.Model Code", "many")])

# a typo in a join column is reported up front
bad = os.path.join(tmp, "bad.yaml")
open(bad, "w").write(open(f"{ex}/wealth/positions_mapping.yaml").read().replace("holdings.Sleeve ID]", "holdings.Sleve ID]"))
r = run("scripts/convert.py", wb, bad, f"{ex}/wealth/positions_schema.csv", "--out", os.path.join(tmp, "x.csv"))
check("typo exit", r.returncode, 1)
if "closest: Sleeve ID" not in r.stderr:
    failures.append("typo message should suggest 'Sleeve ID'")

if failures:
    print("FAILED:\n  " + "\n  ".join(failures))
    sys.exit(1)
print("all checks passed")
