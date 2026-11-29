#!/usr/bin/env python3
"""
Set #media_type to Book on the prose titles in the Be the Change bundle.

That bundle imported as Comic, but roughly a third of it is prose, essays and
illustrated non-fiction rather than comics. Everything not listed here stays
Comic.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/btc_types.py
  python3 /config/tools/btc_types.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

BOOKS = [965, 966, 969, 974, 975, 979, 983, 986, 987, 989, 990, 994, 999,
         1005, 1011, 1014, 1016, 1018, 1021, 1022, 1023, 1027, 1028, 1029,
         1030, 1031, 1034, 1035, 1036, 1037, 1038, 1040, 1041, 1045, 1046,
         1047, 1049]


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,*media_type", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid in BOOKS:
        b = rows.get(bid)
        if not b:
            missing.append(bid)
        else:
            plan.append((bid, b["title"], b.get("*media_type")))

    for bid, title, cur in plan:
        print(f"  {bid:>4}  {title[:58]:<58} {cur or '(unset)'} -> Book")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))
    print(f"\n{len(plan)} book(s) to reclassify.")

    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _t, _c in plan:
        run("set_metadata", "--field", "#media_type:Book", str(bid))
    print(f"Set {len(plan)} to Book.")


if __name__ == "__main__":
    main()
