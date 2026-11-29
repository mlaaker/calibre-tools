#!/usr/bin/env python3
"""
Title fixes for the IDW Creators Showcase import (ids 678-758).

These are cases where retitle.py's library-dump match would have been WORSE
than the embedded metadata (dropping subtitles, spelling out "and" where the
rest of the library uses "&"), plus a few records whose embedded title was
junk. Set by hand so the series stay internally consistent.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/idw_titles.py
  python3 /config/tools/idw_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

TITLES = {
    # --- Kill Shakespeare: keep the subtitles, match vol. 4's existing form
    701: "Kill Shakespeare, Vol. 1: A Sea of Troubles",
    702: "Kill Shakespeare, Vol. 2: The Blast of War",
    703: "Kill Shakespeare, Vol. 3: The Tide of Blood",
    704: "Kill Shakespeare, Vol. 4: The Mask of Night",
    706: "Kill Shakespeare, Vol. 2: The Blast of War",

    # --- Locke & Key: "&" everywhere, matching ids 456-461
    708: "Locke & Key: Grindhouse",
    710: "Locke & Key: Guide to the Known Keys",
    711: "Locke & Key, Vol. 1: Welcome to Lovecraft",
    712: "Locke & Key, Vol. 2: Head Games",
    713: "Locke & Key, Vol. 3: Crown of Shadows",
    714: "Locke & Key, Vol. 4: Keys to the Kingdom",
    715: "Locke & Key, Vol. 5: Clockworks",
    716: "Locke & Key, Vol. 6: Alpha & Omega",

    # --- Winterworld: keep subtitles, drop the stray full stop
    749: "Winterworld, Vol. 1: La Ni\u00f1a",
    750: "Winterworld, Vol. 2: The Stranded",

    # --- junk embedded titles, recovered from filenames
    692: "Frankenstein Alive, Alive! #2",
    693: "Frankenstein Alive, Alive! #3",
    725: "Joe Hill\u2019s The Cape",
    726: "Joe Hill\u2019s The Cape: 1969",

    # --- plain case fixes
    707: "Little Nemo: Return to Slumberland",
    717: "Night of 1,000 Wolves",
    719: "Richard Stark\u2019s Parker: Slayground",
    722: "Richard Stark\u2019s Parker: The Score",
    731: "The Hollows",
    737: "The Maxx: Maxximized, Vol. 4",
    738: "The Maxx: Maxximized, Vol. 5",
    741: "The October Faction, Vol. 1",
    744: "The Squidder",
    747: "Winterworld",
}


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid, new in sorted(TITLES.items()):
        b = rows.get(bid)
        if not b:
            missing.append(bid)
        elif b["title"] != new:
            plan.append((bid, b["title"], new))

    for bid, old, new in plan:
        print(f"  {bid:>4}  {old}")
        print(f"     -> {new}")
    if missing:
        print("\n  !! ids not found: " + ", ".join(str(m) for m in missing))

    dupes = {}
    for bid, _o, new in plan:
        dupes.setdefault(new, []).append(bid)
    same = {t: ids for t, ids in dupes.items() if len(ids) > 1}
    if same:
        print("\n  note - these will share a title (dedupe.py will cluster them):")
        for t, ids in same.items():
            print(f"    {', '.join(str(i) for i in ids)}  {t}")

    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Run volfix.py next to rebuild sort fields.")


if __name__ == "__main__":
    main()
