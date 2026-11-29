#!/usr/bin/env python3
"""
Set a series (and index) on specific books, when the automatic derivation in
import_bundle.py --series-only gets it wrong or can't tell.

Index comes from each title where possible ("Issue 7", ", Vol. 2", "#3"),
otherwise books are numbered sequentially from --start in id order.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/setseries.py --series "RoboCop: Dead or Alive" --ids 635-643
  python3 /config/tools/setseries.py --series "Parker" --ids 469,470,471,468 --start 1
  python3 /config/tools/setseries.py --clear --ids 490

Options:
  --series NAME  series to assign
  --ids LIST     ids; accepts 1,2,3 and 1-9 ranges. Order matters with --start
  --start N      ignore titles, number sequentially from N in the order given
  --clear        remove the series instead of setting one
  --apply        write the changes
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

INDEX_RE = [re.compile(r"[,:]?\s*Issue\s+(\d+)\s*$", re.I),
            re.compile(r"[,:]\s*Vol\.\s*(\d+)\s*(?:\([^)]*\))?\s*$", re.I),
            re.compile(r"#(\d+)\s*$"),
            re.compile(r",?\s*(\d+)\s+of\s+\d+\s*$", re.I)]


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def expand(spec):
    out = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(chunk))
    return out


def index_of(title):
    for r in INDEX_RE:
        m = r.search(title or "")
        if m:
            return m.group(1)
    return None


def parse_range(argv):
    """
    Accept any of these, so the tools all take the same thing:
        1200 1300          positional
        --range 1200-1300
        --range 1200
        --ids 1200-1300,1400
        --all
    Returns a set of ids, or None for "everything".
    """
    if "--all" in argv:
        return None
    spec = ""
    for flag in ("--range", "--ids"):
        if flag in argv:
            spec = argv[argv.index(flag) + 1]
            break
    if not spec:
        pos = []
        skip = False
        VALUE = {"--range", "--ids", "--tag", "--source", "--strip", "--expand",
                 "--series", "--start", "--keep", "--subdir", "--min",
                 "--publisher", "--type", "--limit", "--skip-dirs"}
        for a in argv:
            if skip:
                skip = False
                continue
            if a.startswith("--"):
                skip = a in VALUE
                continue
            pos.append(a)
        if len(pos) == 2 and all(x.isdigit() for x in pos):
            spec = f"{pos[0]}-{pos[1]}"
        elif len(pos) == 1 and pos[0].isdigit():
            spec = pos[0]
    if not spec:
        return None
    out = set()
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(chunk))
    return out


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    clear = "--clear" in argv
    series = opt("--series")
    ids = expand(opt("--ids")) if opt("--ids") else \
        sorted(parse_range(argv) or [])
    start = opt("--start")
    if not ids or (not series and not clear):
        sys.exit(__doc__)

    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,series", "--limit", "100000",
            "--for-machine"))}

    plan = []
    for n, bid in enumerate(ids):
        b = rows.get(bid)
        if not b:
            print(f"  !! {bid} not found")
            continue
        if clear:
            plan.append((bid, b["title"], None, None))
            continue
        idx = str(int(start) + n) if start else index_of(b["title"])
        if idx is None:
            print(f"  !! {bid} no index in title: {b['title']!r} "
                  f"- use --start")
            continue
        plan.append((bid, b["title"], series, idx))

    for bid, title, ser, idx in plan:
        was = rows[bid].get("series") or "(none)"
        now = "(cleared)" if ser is None else f"{ser} ({idx})"
        print(f"  {bid:>4}  {title}\n        {was}  ->  {now}")

    if not apply_:
        print(f"\n{len(plan)} book(s). Dry run; re-run with --apply.")
        return
    for bid, _t, ser, idx in plan:
        if ser is None:
            run("set_metadata", "--field", "series:", str(bid))
        else:
            run("set_metadata", "--field", f"series:{ser}",
                "--field", f"series_index:{idx}", str(bid))
    print(f"\nUpdated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
