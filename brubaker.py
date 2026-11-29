#!/usr/bin/env python3
"""
Series, tags and creator credits for the Brubaker/Phillips books:
Criminal, Fatale, The Fade Out and Kill or Be Killed.

Run this BEFORE the collect.py folds - it touches the issues that are about
to be folded away too, which is harmless, and means the surviving collected
volumes carry the right metadata.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/brubaker.py
  python3 /config/tools/brubaker.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

BP = "Ed Brubaker & Sean Phillips"
BPB = "Ed Brubaker & Sean Phillips & Elizabeth Breitweiser"

# --- the two 2019 arcs, by id -> series index
CRUEL = "Criminal (2019-): Cruel Summer"
BAD = "Criminal (2019-): Bad Weekend"
ARCS = {
    5206: (CRUEL, 1), 5210: (CRUEL, 5), 5211: (CRUEL, 6), 5212: (CRUEL, 7),
    5213: (CRUEL, 8), 5214: (CRUEL, 9), 5203: (CRUEL, 10),
    5204: (CRUEL, 11), 5205: (CRUEL, 12),
    5207: (BAD, 2), 5208: (BAD, 3),
}

# --- id groups -> author
CRIMINAL = ([905, 906, 907, 908, 928, 5202, 5215, 5216, 5219, 5220]
            + list(range(5203, 5215))
            + list(range(4350, 4372)))
FATALE = list(range(3173, 3183))
FADEOUT = list(range(3916, 3927))
KILL = [853, 921, 922] + list(range(3284, 3303))

GROUPS = [(CRIMINAL, BP), (FATALE, BP), (FADEOUT, BP), (KILL, BPB)]

ADD = ["crime", "pulp"]
DROP = ["superhero", "uncategorized"]


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def sort_form(a):
    def one(n):
        p = n.strip().split()
        return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else n.strip()
    return " & ".join(one(x) for x in a.split("&"))


def taglist(b):
    t = b.get("tags") or []
    if isinstance(t, str):
        t = [x.strip() for x in t.split(",")]
    return [x for x in t if x]


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,tags,series", "--limit", "100000",
            "--for-machine"))}

    actions, missing = {}, []
    for ids, author in GROUPS:
        for bid in ids:
            b = rows.get(bid)
            if not b:
                missing.append(bid)
                continue
            f = ["--field", f"authors:{author}",
                 "--field", f"author_sort:{sort_form(author)}"]
            cur = taglist(b)
            new = [t for t in cur if t not in DROP]
            for t in ADD:
                if t not in new:
                    new.append(t)
            if new != cur:
                f += ["--field", "tags:" + ",".join(new)]
            actions[bid] = f

    for bid, (series, idx) in ARCS.items():
        if bid not in rows:
            continue
        actions.setdefault(bid, [])
        actions[bid] += ["--field", f"series:{series}",
                         "--field", f"series_index:{idx}"]

    for bid in sorted(actions):
        b = rows[bid]
        arc = ARCS.get(bid)
        note = f"  -> {arc[0]} #{arc[1]}" if arc else ""
        print(f"  {bid:>5}  {b['title'][:52]:<52}{note}")
    if missing:
        print("\n  !! not found (skipped): "
              + ", ".join(str(m) for m in sorted(missing)))
    print(f"\n{len(actions)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, bid in enumerate(sorted(actions), 1):
        run("set_metadata", *actions[bid], str(bid))
        if i % 25 == 0:
            print(f"  {i}/{len(actions)}", flush=True)
    print(f"Updated {len(actions)} book(s). Now run the folds.")


if __name__ == "__main__":
    main()
