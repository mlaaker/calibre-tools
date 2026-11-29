#!/usr/bin/env python3
"""
Merge duplicate Calibre records: move formats from one book onto another,
then remove the now-empty duplicate.

Use when the same book got imported twice because its filenames differed too
much to group automatically (Legoadventurevol1.epub vs
LEGOAdventureBookVol11421975366.pdf).

Runs INSIDE the calibre-web container. Dry-run by default.

  # merge 498 into 497, 501 into 500, ...
  python3 /config/tools/merge.py --pairs 497:498,500:501,503:502

  # also delete records outright (browser "(1)" re-downloads)
  python3 /config/tools/merge.py --pairs 497:498 --delete 519 --apply

Options:
  --pairs K:E,...   keep K, move E's formats onto it, then remove E
  --delete A,B      remove these records outright (no merge)
  --apply           write the changes
"""
import json
import os
import subprocess
import sys

LIBRARY = "/books/Calibre"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def ext(path):
    return os.path.splitext(path)[1].lstrip(".").lower()


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    pairs = []
    for chunk in opt("--pairs").split(","):
        if ":" in chunk:
            k, e = chunk.split(":", 1)
            pairs.append((int(k), int(e)))
    deletes = [int(x) for x in opt("--delete").split(",") if x.strip()]
    if not pairs and not deletes:
        sys.exit(__doc__)

    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,formats", "--limit", "100000",
            "--for-machine"))}

    moves, drop, problems = [], [], []
    for keep, extra in pairs:
        k, e = rows.get(keep), rows.get(extra)
        if not k or not e:
            problems.append(f"{keep}:{extra} - id not found")
            continue
        have = {ext(f) for f in (k.get("formats") or [])}
        gain = [f for f in (e.get("formats") or []) if ext(f) not in have]
        clash = [f for f in (e.get("formats") or []) if ext(f) in have]
        if clash:
            problems.append(
                f"{keep}:{extra} - {keep} already has "
                + "/".join(sorted({ext(f) for f in clash}).__iter__())
                + "; those file(s) would be lost")
        if gain:
            moves.append((keep, extra, gain))
            drop.append(extra)
        elif not clash:
            problems.append(f"{keep}:{extra} - nothing to move")

    print("=== merges ===")
    for keep, extra, gain in moves:
        print(f"  {keep:>4} {rows[keep]['title'][:40]:<40}")
        print(f"       += {', '.join(ext(f) for f in gain)}  (from {extra}, "
              f"then {extra} is removed)")
    if deletes:
        print("\n=== delete outright ===")
        for d in deletes:
            t = rows[d]["title"] if d in rows else "(id not found)"
            print(f"  {d:>4} {t}")
    if problems:
        print("\n=== NOT done ===")
        for p in problems:
            print("  " + p)

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    for keep, _extra, gain in moves:
        for f in gain:
            run("add_format", str(keep), f)
    gone = drop + [d for d in deletes if d in rows]
    if gone:
        run("remove", ",".join(str(x) for x in gone))
    print(f"\nMerged {len(moves)}, removed {len(gone)} record(s).")


if __name__ == "__main__":
    main()
