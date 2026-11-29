#!/usr/bin/env python3
"""
Normalise typography across the library: straight quotes become real
apostrophes and curly quotation marks.

    Jim Henson's        ->  Jim Henson’s
    "For Whom..."       ->  “For Whom...”
    O'Neill             ->  O’Neill

Apostrophes (') always become U+2019. Double quotes are paired within each
field: the first becomes U+201C, the next U+201D, and so on.

By default it touches title, series, publisher and authors. Comments are left
alone unless you pass --comments, since descriptions often contain markup.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/smartquotes.py
  python3 /config/tools/smartquotes.py --range 522-570
  python3 /config/tools/smartquotes.py --apply

Options:
  --range A-B   limit to an id range (default: whole library)
  --comments    also normalise the description field
  --apply       write the changes
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

RSQUO, LDQUO, RDQUO = "\u2019", "\u201c", "\u201d"
FIELDS = ["title", "series", "publisher", "authors"]


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def curl(s):
    """Straight quotes -> typographic. Double quotes paired left to right."""
    if not s:
        return s
    s = s.replace("'", RSQUO)
    out, open_ = [], True
    for ch in s:
        if ch == '"':
            out.append(LDQUO if open_ else RDQUO)
            open_ = not open_
        else:
            out.append(ch)
    return "".join(out)


def title_sort(t):
    return re.sub(r"^(The|A|An)\s+", "", t or "").strip()


def author_sort(a):
    a = (a or "").strip()
    if not a or "&" in a or "," in a:
        return None
    p = a.split()
    return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else a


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
    fields = FIELDS + (["comments"] if "--comments" in argv else [])
    ids = parse_range(argv)

    rows = json.loads(run("list", "--fields", ",".join(["id"] + fields),
                          "--limit", "100000", "--for-machine"))
    if ids is not None:
        rows = [b for b in rows if b["id"] in ids]

    plan = []
    for b in rows:
        changes = {}
        for f in fields:
            v = b.get(f)
            if isinstance(v, list):
                v = " & ".join(v)
            if not isinstance(v, str) or not v:
                continue
            nv = curl(v)
            if nv != v:
                changes[f] = (v, nv)
        if changes:
            plan.append((b["id"], changes))

    print(f"{len(rows)} book(s) scanned; {len(plan)} need changes\n")
    for bid, changes in plan:
        for f, (old, new) in changes.items():
            print(f"  {bid:>4}  {f}")
            print(f"        {old}")
            print(f"     -> {new}")
    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    if len(plan) > 100:
        print(f"writing {len(plan)} book(s)...", flush=True)
    for i, (bid, changes) in enumerate(plan, 1):
        args = []
        for f, (_old, new) in changes.items():
            args += ["--field", f"{f}:{new}"]
        if "title" in changes:
            args += ["--field", "title_sort:" + title_sort(changes["title"][1])]
        if "authors" in changes:
            asrt = author_sort(changes["authors"][1])
            if asrt:
                args += ["--field", "author_sort:" + asrt]
        run("set_metadata", *args, str(bid))
        if len(plan) > 100 and i % 50 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"\nUpdated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
