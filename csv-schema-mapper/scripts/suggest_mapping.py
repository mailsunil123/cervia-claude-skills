#!/usr/bin/env python3
"""Draft a mapping file (YAML) from a source file to a target schema.

Usage:
  python3 suggest_mapping.py SOURCE TARGET --out mapping.yaml [--sheet NAME] [--target-sheet NAME]

Matches columns by name (with common synonyms) and adds transforms suited to each
target type (dates, numbers, yes/no, emails). It is a starting point: review every
line, fix wrong matches, combine or split columns, and fill the TODOs.
"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapper_engine as m  # noqa: E402

try:
    import yaml
except ImportError:
    sys.exit("error: PyYAML is required: pip install pyyaml")


def q(s):
    return yaml.safe_dump(s, default_flow_style=True, allow_unicode=True).strip().removesuffix("...").strip()


COUNTRIES = {
    "united states": "US", "united states of america": "US", "usa": "US", "us": "US", "america": "US",
    "canada": "CA", "united kingdom": "GB", "uk": "GB", "great britain": "GB", "england": "GB", "britain": "GB",
    "india": "IN", "australia": "AU", "japan": "JP", "germany": "DE", "france": "FR", "spain": "ES", "italy": "IT",
    "netherlands": "NL", "ireland": "IE", "mexico": "MX", "brazil": "BR", "china": "CN", "singapore": "SG",
    "new zealand": "NZ", "south africa": "ZA", "sweden": "SE", "norway": "NO", "denmark": "DK", "finland": "FI",
    "switzerland": "CH", "austria": "AT", "belgium": "BE", "portugal": "PT", "poland": "PL", "israel": "IL",
    "united arab emirates": "AE", "uae": "AE", "saudi arabia": "SA", "south korea": "KR", "korea": "KR",
    "philippines": "PH", "indonesia": "ID", "malaysia": "MY", "thailand": "TH", "vietnam": "VN", "argentina": "AR",
    "chile": "CL", "colombia": "CO", "nigeria": "NG", "kenya": "KE", "egypt": "EG", "turkey": "TR", "pakistan": "PK",
}


def guess_allowed(value, allowed):
    """Best guess for which allowed value a source value means, or 'TODO'."""
    v = value.strip()
    low = {a.lower(): a for a in allowed}
    if v.lower() in low:
        return low[v.lower()]
    if all(len(a) == 2 and a.isupper() for a in allowed) and COUNTRIES.get(v.lower()) in allowed:
        return COUNTRIES[v.lower()]
    yes = [a for a in allowed if a.lower() in m.BOOL_TRUE]
    no = [a for a in allowed if a.lower() in m.BOOL_FALSE]
    if len(yes) == 1 and v.lower() in m.BOOL_TRUE:
        return yes[0]
    if len(no) == 1 and v.lower() in m.BOOL_FALSE:
        return no[0]
    for a in allowed:
        if a.lower().startswith(v.lower()) or v.lower().startswith(a.lower()):
            return a
    return "TODO"


def suggest_transforms(field, samples):
    t = field["type"]
    if t in ("date", "datetime"):
        fmts = m.date_formats_matching(samples)
        note = ""
        if len(fmts) > 1:
            note = f"  # check: several formats fit ({', '.join(fmts[:3])}); confirm day/month order"
            fmts = fmts[:1]
        elif not fmts:
            fmts, share = m.date_formats_covering(samples)
            note = (f"  # check: mixed formats; these cover {share:.0%} of values" if fmts
                    else "  # TODO: no known date format fits; check the source")
        steps = {"input": fmts or ["%Y-%m-%d"], "output": field["format"] or ("%Y-%m-%d" if t == "date" else "%Y-%m-%d %H:%M:%S")}
        return [{t: steps}], note
    if t == "integer":
        return ["trim", "integer"], ""
    if t == "number":
        return ["trim", "number"], ""
    if t == "boolean":
        return ["trim", "boolean"], ""
    if t == "email":
        return ["trim", "lower"], ""
    steps = ["trim", "collapse_spaces"]
    if field["max_length"]:
        steps.append({"truncate": field["max_length"]})
    return steps, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("target")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet")
    ap.add_argument("--target-sheet")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if os.path.exists(a.out) and not a.force:
        sys.exit(f"error: {a.out} exists (use --force to overwrite)")
    headers, rows = m.read_table(a.source, a.sheet)
    schema = m.load_target(a.target, a.target_sheet)

    # best source column per target field, each source column used once
    pairs = sorted(((m.name_score(f["name"], h), f["name"], h) for f in schema["fields"] for h in headers), reverse=True)
    chosen, used = {}, set()
    for score, fname, h in pairs:
        if score < 0.62 or fname in chosen or h in used:
            continue
        chosen[fname] = (h, score)
        used.add(h)

    combos = {}
    lowered = {m.norm_name(h): h for h in headers}
    first = next((lowered[k] for k in ("first_name", "firstname", "given_name", "forename", "fname") if k in lowered), None)
    last = next((lowered[k] for k in ("last_name", "lastname", "surname", "family_name", "lname") if k in lowered), None)
    for f in schema["fields"]:
        if f["name"] not in chosen and m.norm_name(f["name"]) in ("full_name", "name", "customer_name", "contact_name") and first and last:
            combos[f["name"]] = [first, last]
            used.update([first, last])

    lines = [
        "# Mapping from source to target. Generated by suggest_mapping.py: REVIEW EVERY FIELD.",
        f"# source: {os.path.basename(a.source)}" + (f" (sheet {a.sheet})" if a.sheet else ""),
        f"# target: {os.path.basename(a.target)} ({schema['kind']})",
        "#",
        "# Each target field takes `from: <source column>` (or a list of columns), or `value: <constant>`,",
        "# then an optional list of `transform` steps applied in order. See references/mapping-reference.md.",
        "",
        "options:",
        "  on_error: reject_row   # reject_row | blank_field | keep",
        "",
        "fields:",
    ]
    for f in schema["fields"]:
        rule = [f["type"]] + (["required"] if f["required"] else []) + (["unique"] if f["unique"] else [])
        if f["allowed"]:
            rule.append("one of " + "/".join(f["allowed"]))
        lines.append(f"  {q(f['name'])}:   # {', '.join(rule)}")
        if f["name"] in chosen:
            h, score = chosen[f["name"]]
            samples = [r.get(h) for r in rows]
            steps, note = suggest_transforms(f, samples)
            if f["allowed"]:
                vals = sorted({m._to_str(v).strip() for v in samples if not m.is_empty(v)})[:25]
                if not set(vals) <= set(f["allowed"]):
                    table = {v: guess_allowed(v, f["allowed"]) for v in vals}
                    steps = ["trim", {"map": table}]
                    note = ("  # TODO: map each source value to an allowed value" if "TODO" in table.values()
                            else "  # check: values were guessed; confirm each one")
            conf = "" if score >= 0.9 else f"   # guessed match ({score:.2f}): check"
            lines.append(f"    from: {q(h)}{conf}")
            lines.append(f"    transform: {q(steps)}{note}")
        elif f["name"] in combos:
            lines.append(f"    from: {q(combos[f['name']])}   # check: combined first + last name")
            lines.append(f"    transform: {q([{'join': ' '}, 'collapse_spaces', 'title'])}")
        else:
            lines.append("    from: null   # TODO: no matching source column; pick one, combine several, use value:, or leave empty")
    unused = [h for h in headers if h not in used]
    if unused:
        lines += ["", "# Source columns not used yet:"] + [f"#   - {h}" for h in unused]
    open(a.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"Draft mapping written to {a.out}")
    print(f"  matched {len(chosen)} of {len(schema['fields'])} target fields; {len(unused)} source columns unused")
    todo = sum(1 for l in lines if "TODO" in l or "check" in l)
    print(f"  {todo} lines marked TODO/check: review them before converting")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into e.g. `head`
        sys.stderr.close()
    except (ValueError, OSError) as exc:
        sys.exit(f"error: {exc}")
