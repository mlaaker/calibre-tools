#!/usr/bin/env python3
"""
Calibre treats "A, B" as ONE author and "A & B" as two. Convert every
comma-separated author list to ampersand-separated so each creator becomes
findable in its own right.

Also:
  * collapses "A,B" and "A , B" and trailing commas
  * fixes ALL-CAPS credits back to normal case, keeping McFarlane / DeConnick
    style capitals intact
  * applies the per-record corrections in OVERRIDE

Anything that looks like a single author written "Last, First" is NOT
converted - it is listed at the end for you to eyeball.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/authorsplit.py
  python3 /config/tools/authorsplit.py --apply
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# exact credits, applied before anything else
OVERRIDE = {
    438: "Dan Abnett & Dietrich Smith",
    439: "Dan Abnett & Dietrich Smith",
    440: "Dan Abnett & Dietrich Smith",
    441: "Dan Abnett & Dietrich Smith",
    442: "Dan Abnett & Dietrich Smith",
    3561: "Bryan Edward Hill & Matt Hawkins",
}

# names whose capitals are not what .title() would produce
CAPS = {
    "mcfarlane": "McFarlane", "mcneil": "McNeil", "macdonald": "MacDonald",
    "deconnick": "DeConnick", "deforge": "DeForge", "defalco": "DeFalco",
    "rios": "Rios", "ríos": "Ríos", "fernández": "Fernández",
    "zezelj": "Zezelj", "dalrymple": "Dalrymple", "olea": "Olea",
    "de": "de", "la": "la", "van": "van", "von": "von", "der": "der",
    "iii": "III", "ii": "II", "iv": "IV", "jr.": "Jr.", "sr.": "Sr.",
    "e.": "E.", "k.": "K.",
}

# a lone author legitimately written "Last, First" - do not split these
SURNAME_FIRST = re.compile(r"^[A-Z][\w'’\-]+,\s*[A-Z][\w.'’\- ]*$")


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def fix_caps(name):
    """ALL CAPS -> normal case, respecting McFarlane etc."""
    letters = [c for c in name if c.isalpha()]
    if not letters:
        return name
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    if upper_ratio < 0.8:                # normal mixed case, leave alone
        return name
    out = []
    for w in name.split():
        low = w.lower()
        out.append(CAPS.get(low, w.capitalize()))
    return " ".join(out)


# suffixes that belong to the name BEFORE them, not a new author
SUFFIX = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "phd", "ph.d",
          "ph.d.", "md", "m.d.", "esq", "esq.", "dds", "cpa", "mba", "rn",
          "dvm", "llc", "inc", "inc.", "ltd"}


def split_authors(a):
    """
    Split on commas and ampersands, but keep "John Romita, Jr." and
    "Adam Smith, Ph.D." as ONE author - a comma followed by a suffix is
    part of the preceding name.
    """
    parts = [p.strip() for p in re.split(r"[,&]", a) if p.strip()]
    merged = []
    for p in parts:
        if merged and p.lower().rstrip(".") in {s.rstrip(".") for s in SUFFIX}:
            merged[-1] = merged[-1] + ", " + p
        else:
            merged.append(p)
    return " & ".join(fix_caps(p) for p in merged)


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = json.loads(run("list", "--fields", "id,title,authors",
                          "--limit", "100000", "--for-machine"))

    plan, review = [], []
    for b in rows:
        a = b.get("authors")
        if isinstance(a, list):
            a = " & ".join(a)
        a = (a or "").strip()

        if b["id"] in OVERRIDE:
            new = OVERRIDE[b["id"]]
        elif "," not in a:
            continue
        elif SURNAME_FIRST.match(a):
            review.append((b["id"], a, b["title"]))
            continue
        else:
            new = split_authors(a)

        if new != a:
            plan.append((b["id"], a, new, b["title"]))

    for bid, old, new, title in plan:
        print(f"  {bid:>5}  {title[:56]}\n         {old}\n      -> {new}")

    if review:
        print(f"\n  {len(review)} look like a single "
              f"'Last, First' author - NOT changed, check these:")
        for bid, a, t in review:
            print(f"     {bid:>5}  {a:<34} {t[:46]}")

    print(f"\n{len(plan)} record(s) to change.")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, (bid, _o, new, _t) in enumerate(plan, 1):
        run("set_metadata", "--field", f"authors:{new}", str(bid))
        if i % 50 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
