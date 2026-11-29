#!/usr/bin/env python3
"""
Replace the placeholder author "Comic" on the -- SORT -- import.

These files carry "Comic" as their embedded author, so authorfix could not
recover anything better. The credits below are the writers of record.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/sort_authors.py
  python3 /config/tools/sort_authors.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

AUTHORS = {
    7472: "W. Maxwell Prince",
    7478: "S.M. Vidaurri",
    7480: "Adam Smith",
    7481: "Simon Spurrier",
    7482: "Simon Spurrier & Phillip Kennedy Johnson",
    7483: "Various",
    7487: "Daniel Bayliss",
    7488: "Conor Nolan",
    7490: "Jim Henson",
    7492: "S.M. Vidaurri",
    7496: "Delilah S. Dawson",
    7497: "Darcy Van Poelgeest",
    7501: "Kelly Thompson",
    7503: "Marjorie Liu",
    7505: "Marjorie Liu",
    7506: "Marjorie Liu",
    7507: "David Petersen",
    7509: "Tom Siddell",
    7510: "Tom Siddell",
    7514: "Joshua Williamson",
    7515: "Robert Kirkman",
    7516: "Robert Kirkman",
    7519: "Kelly Sue DeConnick",
    7523: "Tim Seeley",
    7524: "Tim Seeley",
    7526: "Tim Seeley",
    7527: "Tim Seeley",
    7528: "Derek Laufman",
    7529: "Declan Shalvey",
    7532: "Alex Alice",
    7533: "Alex Alice",
    7534: "Bryan Lee O\u2019Malley",
    7535: "Bryan Lee O\u2019Malley",
    7536: "Delilah S. Dawson",
    7537: "Josh Tierney",
    7538: "Simon Spurrier",
    7539: "David Lapham",
    7540: "David Lapham",
    7541: "David Lapham",
    7542: "David Lapham",
    7543: "David Lapham",
    7544: "David Lapham",
    7546: "David Lapham",
    7549: "Matthew Dow Smith",
    7552: "Mairghread Scott",
    7555: "Mirka Andolfo",
    7556: "Jackie Ball",
}


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def sort_form(a):
    def one(n):
        p = n.strip().split()
        return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else n.strip()
    return " & ".join(one(x) for x in a.split("&"))


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,authors", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid, name in sorted(AUTHORS.items()):
        b = rows.get(bid)
        if not b:
            missing.append(bid)
            continue
        plan.append((bid, b["title"], name))

    for bid, title, name in plan:
        print(f"  {bid:>5}  {title}\n         -> {name}")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))
    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _t, name in plan:
        run("set_metadata", "--field", f"authors:{name}",
            "--field", f"author_sort:{sort_form(name)}", str(bid))
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
