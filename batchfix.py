#!/usr/bin/env python3
"""
Batch metadata repair:

  Jim Henson       - "Jimhenson Thedarkcrystal Creationmyths" style run-on
                     titles, wrong authors, and near-duplicate titles that
                     need to MATCH so dedupe can compare the files
  Game of Thrones  - drop ": Comic Book" / ": The Comic Book" from titles
                     and series so all the issues sit in one run
  East of West     - western + scifi instead of uncategorized, type Comic
  Broken Telephone - Ryan Estrada, type Comic, crime + mystery, and a "#"
                     in front of the loose issue numbers

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/batchfix.py
  python3 /config/tools/batchfix.py --apply
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"
JH = "Jim Henson\u2019s"

# id: {title, author, series, tags_add, tags_del, type}
SPEC = {
    # --- Dark Crystal: Creation Myths - three copies, all by Brian Froud
    7484: {"title": f"{JH} The Dark Crystal: Creation Myths, Vol. 1",
           "author": "Brian Froud", "series": f"{JH} The Dark Crystal: "
           "Creation Myths", "index": 1},
    7485: {"title": f"{JH} The Dark Crystal: Creation Myths, Vol. 1",
           "author": "Brian Froud", "series": f"{JH} The Dark Crystal: "
           "Creation Myths", "index": 1},
    7486: {"title": f"{JH} The Dark Crystal: Creation Myths, Vol. 1",
           "author": "Brian Froud", "series": f"{JH} The Dark Crystal: "
           "Creation Myths", "index": 1},

    # --- Storyteller: matched to their twins so dedupe can act
    7489: {"title": f"{JH} The Storyteller: Giants #1",
           "author": "Conor Nolan"},
    7491: {"title": f"{JH} The Storyteller, Vol. 1"},
    7487: {"title": f"{JH} The Storyteller: Dragons #1",
           "series": f"{JH} The Storyteller: Dragons", "index": 1},
    7492: {"title": f"{JH} The Storyteller: Witches #1",
           "author": "S. M. Vidaurri",
           "series": f"{JH} The Storyteller: Witches", "index": 1},

    # --- Game of Thrones: one series, no "Comic Book" in the name
    6944: {"title": "A Game of Thrones #1", "series": "A Game of Thrones",
           "index": 1},
    6945: {"title": "A Game of Thrones #10", "series": "A Game of Thrones",
           "index": 10},
    6946: {"title": "A Game of Thrones #11", "series": "A Game of Thrones",
           "index": 11},
    6950: {"title": "A Game of Thrones #6", "series": "A Game of Thrones",
           "index": 6},
    6951: {"title": "A Game of Thrones #8", "series": "A Game of Thrones",
           "index": 8},
    6952: {"title": "A Game of Thrones #9", "series": "A Game of Thrones",
           "index": 9},
    1842: {"title": "A Game of Thrones #12", "series": "A Game of Thrones",
           "index": 12},
    1843: {"title": "A Game of Thrones #14", "series": "A Game of Thrones",
           "index": 14},
    1845: {"title": "A Game of Thrones #17", "series": "A Game of Thrones",
           "index": 17},
}

# whole-series sweeps: (search, tags to add, tags to drop, type, author)
SWEEPS = [
    ('series:"East of West" or title:"East of West"',
     ["western", "scifi"], ["uncategorized"], "Comic", None),
    ('series:"Broken Telephone" or title:"Broken Telephone"',
     ["crime", "mystery"], ["uncategorized"], "Comic", "Ryan Estrada"),
]

# loose Broken Telephone issues that need a "#"
HASH_ME = list(range(6988, 6997)) + list(range(7000, 7005))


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
        run("list", "--fields", "id,title,authors,series,tags",
            "--limit", "100000", "--for-machine"))}

    actions = {}                       # id -> list of --field args

    def add(bid, *fields):
        actions.setdefault(bid, []).extend(fields)

    # 1. explicit per-record spec
    for bid, o in SPEC.items():
        if bid not in rows:
            print(f"  !! {bid} not found")
            continue
        if o.get("title"):
            add(bid, "--field", f"title:{o['title']}")
        if o.get("author"):
            add(bid, "--field", f"authors:{o['author']}",
                "--field", f"author_sort:{sort_form(o['author'])}")
        if o.get("series"):
            add(bid, "--field", f"series:{o['series']}")
        if o.get("index") is not None:
            add(bid, "--field", f"series_index:{o['index']}")

    # 2. "#" in front of bare issue numbers
    for bid in HASH_ME:
        b = rows.get(bid)
        if not b:
            continue
        m = re.match(r"^(.*?)\s+(\d+)$", b["title"])
        if m:
            add(bid, "--field", f"title:{m.group(1)} #{m.group(2)}")

    # 3. series-wide sweeps
    for search, want, drop, mtype, author in SWEEPS:
        ids = [int(x.split()[0]) for x in
               run("list", "--fields", "id", "--search", search
                   ).splitlines()[1:] if x.strip()]
        for bid in ids:
            b = rows.get(bid)
            if not b:
                continue
            cur = taglist(b)
            new = [t for t in cur if t not in drop]
            for t in want:
                if t not in new:
                    new.append(t)
            if new != cur:
                add(bid, "--field", "tags:" + ",".join(new))
            if mtype:
                add(bid, "--field", f"#media_type:{mtype}")
            if author:
                add(bid, "--field", f"authors:{author}",
                    "--field", f"author_sort:{sort_form(author)}")

    for bid in sorted(actions):
        b = rows[bid]
        shown = " ".join(actions[bid]).replace("--field ", "")
        print(f"  {bid:>5}  {b['title']}\n         {shown[:150]}")
    print(f"\n{len(actions)} record(s) to change.")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, bid in enumerate(sorted(actions), 1):
        run("set_metadata", *actions[bid], str(bid))
        if i % 25 == 0:
            print(f"  {i}/{len(actions)}", flush=True)
    print(f"Updated {len(actions)} book(s). Next: dedupe.")


if __name__ == "__main__":
    main()
