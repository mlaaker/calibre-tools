#!/usr/bin/env python3
"""
Normalise three Kirkman series whose titles carry the creator credits:

  "Outcast By Kirkman and Azaceta #27"        -> "Outcast #27"
  "Oblivion Song By Kirkman & De Felici #10"  -> "Oblivion Song #10"

The credit belongs in the author field, not the title. Every spelling
variation in the data is handled - "and", "&", "n", "N", "AND", "Kirman",
"Azeceta" - so the whole run lands in one series.

Also sets authors and swaps the uncategorized tag for real ones.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/kirkman.py
  python3 /config/tools/kirkman.py --apply
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# series name -> (title/series regex, author, tags to add, tags to drop)
SERIES = {
    "Outcast": (
        re.compile(r"^Outcast\b.*?(?:Azaceta|Azeceta)?\s*(#\d+|,\s*Vol\.\s*\d+.*)$",
                   re.I),
        "Robert Kirkman & Paul Azaceta",
        ["magic", "horror"], ["uncategorized"]),
    "Oblivion Song": (
        re.compile(r"^Oblivion\s*song\b.*?(?:Felici)?\s*(#\d+|,\s*Vol\.\s*\d+.*)$",
                   re.I),
        "Robert Kirkman & Lorenzo De Felici",
        ["fantasy", "space", "aliens"], ["uncategorized"]),
    "Super Dinosaur": (
        None,
        "Robert Kirkman & Jason Howard",
        ["action", "kids", "dinosaurs"], ["uncategorized"]),
}

# search that finds every record of each run, however it is spelled
FIND = {
    "Outcast": 'title:Outcast or series:Outcast',
    "Oblivion Song": 'title:"Oblivion" or series:"Oblivion"',
    "Super Dinosaur": 'title:"Super Dinosaur" or series:"Super Dinosaur"',
}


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


def new_title(series, old):
    """Pull the issue number or volume off the end and rebuild cleanly."""
    m = re.search(r"#\s*(\d+)\s*$", old)
    if m:
        return f"{series} #{int(m.group(1))}", int(m.group(1))
    m = re.search(r",?\s*Vol\.?\s*(\d+)\s*(?::\s*(.*))?$", old, re.I)
    if m:
        sub = (m.group(2) or "").strip()
        t = f"{series}, Vol. {int(m.group(1))}"
        return (t + (f": {sub}" if sub else "")), int(m.group(1))
    return None, None


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,series,tags", "--limit", "100000",
            "--for-machine"))}

    plan = []
    for series, (_re_, author, want, drop) in SERIES.items():
        ids = [int(x.split()[0]) for x in
               run("list", "--fields", "id", "--search", FIND[series]
                   ).splitlines()[1:] if x.strip()]
        for bid in ids:
            b = rows.get(bid)
            if not b:
                continue
            title, idx = new_title(series, b["title"])
            if title is None:
                print(f"  ?? {bid} {b['title']!r} - no issue/volume found, "
                      f"skipped")
                continue
            f = []
            if title != b["title"]:
                f += ["--field", f"title:{title}"]
            if (b.get("series") or "") != series:
                f += ["--field", f"series:{series}"]
            if idx is not None:
                f += ["--field", f"series_index:{idx}"]
            f += ["--field", f"authors:{author}",
                  "--field", f"author_sort:{sort_form(author)}"]
            cur = taglist(b)
            new = [t for t in cur if t not in drop]
            for t in want:
                if t not in new:
                    new.append(t)
            if new != cur:
                f += ["--field", "tags:" + ",".join(new)]
            plan.append((bid, b["title"], title, f))

    for bid, old, new, _f in sorted(plan):
        mark = "  " if old == new else "->"
        print(f"  {bid:>5}  {old}\n      {mark} {new}")
    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, (bid, _o, _n, f) in enumerate(plan, 1):
        run("set_metadata", *f, str(bid))
        if i % 25 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
