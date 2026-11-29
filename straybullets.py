#!/usr/bin/env python3
"""
Straighten out Stray Bullets.

Two separate series were mixed together:
  * Stray Bullets            - vols 1-6
  * Stray Bullets: Sunshine & Roses - its own 4-volume run

Duplicates are retitled to MATCH their twin so dedupe can compare the files
and keep the better copy, rather than being deleted blind here.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/straybullets.py
  python3 /config/tools/straybullets.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"
SR = "Stray Bullets: Sunshine & Roses"
SB = "Stray Bullets"

# id: (title, series, index)
PLAN = {
    # --- Sunshine & Roses: its own series, real volume subtitles
    949:  (f"{SR}, Vol. 1: Kretchmeyer",           SR, 1),
    7539: (f"{SR}, Vol. 2: Change of Plans",       SR, 2),
    950:  (f"{SR}, Vol. 3: The Queen of Palm Court", SR, 3),
    951:  (f"{SR}, Vol. 4: The Salad Days",        SR, 4),
    # duplicate of 951 - matched so dedupe can pick the better files
    7540: (f"{SR}, Vol. 4: The Salad Days",        SR, 4),

    # --- Stray Bullets proper
    3868: ("Stray Bullets, Vol. 1: Innocence of Nihilism", SB, 1),
    7541: ("Stray Bullets, Vol. 1: Innocence of Nihilism", SB, 1),
    952:  ("Stray Bullets, Vol. 2: Somewhere Out West",    SB, 2),
    7542: ("Stray Bullets, Vol. 2: Somewhere Out West",    SB, 2),
    7544: ("Stray Bullets, Vol. 4: Dark Days",             SB, 4),
    3869: ("Stray Bullets, Vol. 5: Hi-Jinks and Derring-Do", SB, 5),
    954:  ("Stray Bullets, Vol. 6: Killers",               SB, 6),
    7546: ("Stray Bullets, Vol. 6: Killers",               SB, 6),
}

AUTHOR = "David Lapham"
AUTHOR_SORT = "Lapham, David"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,authors,series", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid, (title, series, idx) in sorted(PLAN.items()):
        b = rows.get(bid)
        if not b:
            missing.append(bid)
            continue
        plan.append((bid, b["title"], title, series, idx))

    for bid, old, new, series, idx in plan:
        print(f"  {bid:>5}  {old}\n         -> {new}\n"
              f"            series: {series} #{idx}")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))

    dupes = {}
    for bid, _o, new, _s, _i in plan:
        dupes.setdefault(new, []).append(bid)
    same = {t: i for t, i in dupes.items() if len(i) > 1}
    if same:
        print("\n  intentionally sharing a title (dedupe decides which "
              "files win):")
        for t, i in same.items():
            print(f"    {', '.join(str(x) for x in i)}  {t}")

    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new, series, idx in plan:
        run("set_metadata",
            "--field", f"title:{new}",
            "--field", f"series:{series}",
            "--field", f"series_index:{idx}",
            "--field", f"authors:{AUTHOR}",
            "--field", f"author_sort:{AUTHOR_SORT}", str(bid))
    print(f"Updated {len(plan)} book(s). Next: dedupe --tag uncategorized")


if __name__ == "__main__":
    main()
