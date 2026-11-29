#!/usr/bin/env python3
"""
Append "(Graphic Novel)" to the Campfire adaptations (ids 1629-1636) so they
stay distinct from the prose editions of the same works already in the library.

Runs INSIDE the calibre-web container. Dry-run by default.
  python3 /config/tools/campfire_titles.py
  python3 /config/tools/campfire_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"
SUFFIX = " (Graphic Novel)"
IDS = range(1629, 1637)


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title", "--limit", "100000",
            "--for-machine"))}

    plan = []
    for bid in IDS:
        b = rows.get(bid)
        if not b:
            print(f"  !! {bid} not found")
        elif b["title"].endswith(SUFFIX):
            print(f"  -- {bid} already suffixed")
        else:
            plan.append((bid, b["title"], b["title"] + SUFFIX))

    for bid, old, new in plan:
        print(f"  {bid:>4}  {old}\n     -> {new}")
    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Run volfix.py 1629 1636 --apply next.")


if __name__ == "__main__":
    main()
