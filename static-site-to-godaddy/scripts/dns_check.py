#!/usr/bin/env python3
"""Explain a domain's website, email and verification DNS records in plain English.

Usage:
  python3 dns_check.py example.com

Uses Google's public DNS-over-HTTPS service (https://dns.google), so it needs
internet access but no extra packages. Read-only: it changes nothing.
"""
import json, sys, urllib.parse, urllib.request

TYPES = {"A": 1, "CNAME": 5, "MX": 15, "TXT": 16, "AAAA": 28}


def lookup(name, rtype):
    url = "https://dns.google/resolve?" + urllib.parse.urlencode({"name": name, "type": rtype})
    with urllib.request.urlopen(url, timeout=15) as r:
        data = json.load(r)
    return [a["data"].strip('"').replace('" "', "") for a in data.get("Answer", []) if a.get("type") == TYPES[rtype]]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    domain = sys.argv[1].lower().strip().removeprefix("https://").removeprefix("http://").split("/")[0].removeprefix("www.")
    try:
        a, www = lookup(domain, "A"), lookup("www." + domain, "CNAME") or lookup("www." + domain, "A")
        mx, txt = lookup(domain, "MX"), lookup(domain, "TXT")
        dmarc = [t for t in lookup("_dmarc." + domain, "TXT") if t.lower().startswith("v=dmarc1")]
        acme = lookup("_acme-challenge." + domain, "CNAME")
    except Exception as e:
        sys.exit(f"error: could not reach dns.google ({e}). Open https://dns.google/resolve?name={domain}&type=TXT in a browser instead.")

    warn = []
    print(f"DNS check for {domain}\n")

    print("Website")
    print(f"  {domain} -> {', '.join(a) if a else 'no A record (the bare domain will not load)'}")
    print(f"  www.{domain} -> {', '.join(www) if www else 'no record (www will not load)'}")
    if not a:
        warn.append("The bare domain has no A record. Connect the domain in the hosting app, or add the record it shows you.")
    if not www:
        warn.append(f"www.{domain} has no record. Add www as a second domain in the hosting app so both addresses work.")
    print(f"  certificate verification (_acme-challenge): {', '.join(acme) if acme else 'none'}")

    print("\nEmail delivery (MX)")
    if mx:
        for m in sorted(mx):
            host = m.split()[-1].rstrip(".")
            who = ("Microsoft 365" if "outlook.com" in host else "Google Workspace" if "google" in host
                   else "GoDaddy email" if "secureserver" in host else "other provider")
            print(f"  {m}   ({who})")
    else:
        print("  none: this domain cannot receive email")
        warn.append("No MX records: email to this domain bounces. Set up a mailbox or forwarding first.")

    print("\nAllowed senders (SPF)")
    spf = [t for t in txt if t.lower().startswith("v=spf1")]
    if not spf:
        print("  none")
        warn.append("No SPF record: mail sent as this domain is more likely to land in spam.")
    for s in spf:
        print(f"  {s}")
    if len(spf) > 1:
        warn.append("More than one SPF record: that makes SPF fail completely. Merge them into one record.")
    if spf and spf[0].rstrip().endswith("-all"):
        print("  -all means: reject or distrust mail from any server not listed above.")
        warn.append("SPF ends in -all. A new service that sends mail as this domain (for example a website contact form) "
                    "must be added to this record, or its mail will be rejected or quarantined.")

    print("\nSpoofing policy (DMARC)")
    if dmarc:
        print(f"  {dmarc[0]}")
        policy = next((p.split("=")[1].strip() for p in dmarc[0].replace(" ", "").split(";") if p.startswith("p=")), "")
        if policy in ("quarantine", "reject"):
            print(f"  p={policy}: mail that fails SPF and DKIM checks is {'sent to spam/quarantine' if policy == 'quarantine' else 'rejected'}.")
    else:
        print("  none")

    print("\nThings to look at" if warn else "\nNo obvious problems.")
    for w in warn:
        print(f"  - {w}")
    print("\nNever delete or change MX records while fixing a website. Only one SPF record may exist.")


if __name__ == "__main__":
    main()
