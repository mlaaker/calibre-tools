#!/usr/bin/env python3
"""
Recover real authors from the book files.

Some imports land with a junk author - "Book", "Unknown", "Calibre" - because
the container's metadata reader picked up the wrong field. The actual author is
still inside the EPUB/MOBI/PDF, so read it back out with ebook-meta and fix the
record.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/authorfix.py --author Book
  python3 /config/tools/authorfix.py --author Book --apply
  python3 /config/tools/authorfix.py --author Book --range 4606-6922 --apply
  python3 /config/tools/authorfix.py --author Unknown --limit 50

Options:
  --author NAME  the junk author to replace (default: Book)
  --range A-B    restrict to these ids (positional "A B" and --ids also work)
  --limit N      only process the first N (useful for a quick sample)
  --apply        write the changes
"""
import json
import os
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# never accept these as a "real" author
JUNK = {"", "book", "unknown", "calibre", "none", "n/a", "author",
        "unknown author", "anonymous", "epub", "ebook", "kindle"}


def parse_range(argv):
    if "--all" in argv:
        return None
    spec = ""
    for flag in ("--range", "--ids"):
        if flag in argv:
            spec = argv[argv.index(flag) + 1]
            break
    if not spec:
        pos, skip = [], False
        VALUE = {"--range", "--ids", "--author", "--limit"}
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
    if not spec:
        return None
    out = set()
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        elif chunk:
            out.add(int(chunk))
    return out


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def read_author(path):
    """Ask ebook-meta what the file itself says the author is."""
    try:
        out = subprocess.run(["ebook-meta", path], capture_output=True,
                             text=True, timeout=60).stdout
    except Exception:
        return None, None
    name = sort = None
    for line in out.splitlines():
        if line.startswith("Author(s)"):
            v = line.split(":", 1)[1].strip()
            m = re.match(r"^(.*?)\s*\[(.*)\]\s*$", v)
            if m:
                name, sort = m.group(1).strip(), m.group(2).strip()
            else:
                name = v
            break
    if not name or name.lower() in JUNK:
        return None, None
    # ebook-meta often reports the SORT form ("Cline, Eric H.") with no
    # bracketed display name. Flip it so the record reads naturally.
    if sort is None and "," in name:
        sort = name
        name = flip(name)
    return name, sort


def flip(a):
    """'Cline, Eric H.' -> 'Eric H. Cline'; handles & between authors."""
    out = []
    for part in a.split("&"):
        part = part.strip()
        if "," in part:
            last, _, first = part.partition(",")
            part = f"{first.strip()} {last.strip()}".strip()
        out.append(part)
    return " & ".join(out)


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    opt = lambda n, d="": argv[argv.index(n) + 1] if n in argv else d
    junk = opt("--author", "Book")
    limit = int(opt("--limit", "0") or 0)
    ids = parse_range(argv)

    rows = json.loads(run("list", "--fields", "id,title,authors,formats",
                          "--limit", "100000", "--for-machine"))
    todo = []
    for b in rows:
        a = b.get("authors")
        if isinstance(a, list):
            a = " & ".join(a)
        if (a or "").strip().lower() != junk.strip().lower():
            continue
        if ids is not None and b["id"] not in ids:
            continue
        todo.append(b)
    if limit:
        todo = todo[:limit]

    print(f"{len(todo)} record(s) with author {junk!r}\n")

    fixed, blank, n = [], [], 0
    for b in todo:
        n += 1
        if n % 100 == 0:
            print(f"  ...read {n}/{len(todo)}", flush=True)
        paths = b.get("formats") or []
        name = sort = None
        for p in paths:                      # try each format until one talks
            name, sort = read_author(p)
            if name:
                break
        if name:
            fixed.append((b["id"], b["title"], name, sort))
        else:
            blank.append((b["id"], b["title"]))

    print(f"\n{len(fixed)} recoverable, {len(blank)} still unknown\n")
    for bid, title, name, _s in fixed[:40]:
        print(f"  {bid:>5}  {title}\n         -> {name}")
    if len(fixed) > 40:
        print(f"  ... and {len(fixed) - 40} more")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return
    print(f"\nwriting {len(fixed)} author(s)...", flush=True)
    for i, (bid, _t, name, sort) in enumerate(fixed, 1):
        f = ["--field", f"authors:{name}"]
        if sort:
            f += ["--field", f"author_sort:{sort}"]
        run("set_metadata", *f, str(bid))
        if i % 50 == 0:
            print(f"  {i}/{len(fixed)}", flush=True)
    print(f"Updated {len(fixed)} book(s); {len(blank)} left as {junk!r}.")


if __name__ == "__main__":
    main()
