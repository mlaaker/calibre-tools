#!/usr/bin/env python3
"""
Authors, tags and language for four Image runs.

Run this BEFORE the collect.py folds - it touches every record including the
issues that are about to be folded away, which is harmless, and it means the
surviving volumes carry the right metadata.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/imageseries.py
  python3 /config/tools/imageseries.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

# search -> author, tags to add, tags to drop, language
GROUPS = [
    ('series:"Southern Bastards"',
     "Jason Aaron & Jason Latour",
     ["football", "sports", "action"], ["uncategorized"], None),

    ('series:"Monstress"',
     "Marjorie Liu & Sana Takeda",
     ["fantasy", "magic", "steampunk", "kaiju"], ["uncategorized"], "eng"),

    ('series:"=Low"',
     None,                       # set below, Vol. 1 is credited differently
     ["underwater"], ["uncategorized"], None),

    ('series:"Black Science"',
     None,                       # set below, issues 7-11 differ
     ["space", "time travel", "adventure"], ["uncategorized"], "eng"),
]

# per-run author exceptions, by id
LOW_DEFAULT = "Rick Remender & Greg Tocchini & Dave McCaig"
LOW_VOL1 = 924                    # keeps whatever it already has

BS_DEFAULT = "Rick Remender & Matteo Scalera & Moreno Dinisio"
BS_EARLY = "Rick Remender & Matteo Scalera & Dean White"
BS_EARLY_IDS = {2910, 2911, 2912, 2913, 2914}      # issues 7-11
BS_VOLUMES = {839, 897, 898, 899}                  # collected vols keep theirs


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
        run("list", "--fields", "id,title,tags,languages,series",
            "--limit", "100000", "--for-machine"))}

    plan = []
    for search, author, want, drop, lang in GROUPS:
        ids = [int(x.split()[0]) for x in
               run("list", "--fields", "id", "--search", search
                   ).splitlines()[1:] if x.strip()]
        for bid in ids:
            b = rows.get(bid)
            if not b:
                continue
            a = author
            if search == 'series:"=Low"':
                a = None if bid == LOW_VOL1 else LOW_DEFAULT
            elif search == 'series:"Black Science"':
                if bid in BS_VOLUMES:
                    a = None
                elif bid in BS_EARLY_IDS:
                    a = BS_EARLY
                else:
                    a = BS_DEFAULT

            f, note = [], []
            if a:
                f += ["--field", f"authors:{a}",
                      "--field", f"author_sort:{sort_form(a)}"]
                note.append(a)
            cur = taglist(b)
            new = [t for t in cur if t not in drop]
            for t in want:
                if t not in new:
                    new.append(t)
            if new != cur:
                f += ["--field", "tags:" + ",".join(new)]
                note.append("tags:" + ",".join(want))
            if lang and (b.get("languages") or [""])[0] != lang:
                f += ["--field", f"languages:{lang}"]
                note.append(f"lang:{lang}")
            if f:
                plan.append((bid, b["title"], "  ".join(note), f))

    for bid, title, note, _f in sorted(plan):
        print(f"  {bid:>5}  {title[:46]:<46} {note[:70]}")
    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, (bid, _t, _n, f) in enumerate(sorted(plan), 1):
        run("set_metadata", *f, str(bid))
        if i % 50 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"Updated {len(plan)} book(s). Now run the collect.py folds.")


if __name__ == "__main__":
    main()
