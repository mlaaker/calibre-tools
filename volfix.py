#!/usr/bin/env python3
"""
Normalise volume numbering in Calibre titles.

  Elfquest: The Final Quest Volume 1   ->  Elfquest: The Final Quest, Vol. 1
  Bravest Warriors, Issue 21           ->  Bravest Warriors #21
  Lumberjanes: Issue 13                ->  Lumberjanes #13
  The Mask Omnibus Volume 1            ->  The Mask, Omnibus Vol. 1
  Usagi Yojimbo Saga Volume 1          ->  Usagi Yojimbo, Saga Vol. 1

The comma goes before an edition qualifier ("Omnibus", "Saga") when one
directly precedes the volume marker; otherwise it goes before "Vol.".

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/volfix.py 192 205
  python3 /config/tools/volfix.py 192 205 --apply
  python3 /config/tools/volfix.py --all          # every book in the library

Sort fields are rebuilt for every book in range, not just retitled ones —
calibredb leaves title_sort and author_sort stale whenever a title or author
changes, and Calibre-Web browses on the sort keys. Pass --no-sort to skip.
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# Edition descriptors that take the comma before THEM, not before "Vol."
# Deliberately short: "Archives" and "Collection" are usually part of the
# series name (Creepy Archives, Vol. 1), so they are NOT listed here.
QUALIFIERS = {"omnibus", "saga"}

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
           "twelve": 12}

VOL = re.compile(
    r"(?:,\s*)?"                                   # existing comma, if any
    r"(?:\b(?P<qual>[A-Za-z]+)\s+)?"               # optional qualifier word
    r"\bVol(?:ume)?\b\.?\s*"                       # Vol / Volume / Vol.
    r"(?P<num>\d+|" + "|".join(WORDNUM) + r")\b",  # 1 / One
    re.IGNORECASE)


def volfix(title):
    m = VOL.search(title)
    if not m:
        return title
    num = m.group("num").lower()
    num = str(WORDNUM.get(num, num))
    raw_qual = m.group("qual") or ""
    if raw_qual and raw_qual.lower() in QUALIFIERS:
        qual = raw_qual
        start = m.start()              # move the qualifier along with "Vol."
    else:
        qual = ""                      # part of the series name — keep it put
        start = m.end("qual") if raw_qual else m.start()
    head = title[:start].rstrip()
    tail = title[m.end():]
    piece = (f"{qual} Vol. {num}" if qual else f"Vol. {num}")
    # after a colon or an empty head, no comma
    sep = "" if (not head or head.endswith((":", "-", "—"))) else ","
    return f"{head}{sep} {piece}{tail}".strip()


ISSUE_WORD = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
              "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
              "eleven": 11, "twelve": 12}

ISSUE_RE = re.compile(
    r"[,:]?\s*\bIssue\s+(?P<num>\d+|" + "|".join(ISSUE_WORD) + r")\b"
    r"(?P<tail>.*)$", re.IGNORECASE)


def issuefix(title):
    """', Issue 21' / ': Issue Three'  ->  ' #21' / ' #3'."""
    m = ISSUE_RE.search(title or "")
    if not m:
        return title
    num = m.group("num").lower()
    num = str(ISSUE_WORD.get(num, num))
    head = title[:m.start()].rstrip(" ,:")
    return f"{head} #{num}{m.group('tail')}".strip()


def title_sort(t):
    return re.sub(r"^(The|A|An)\s+", "", t or "").strip()


def author_sort(a):
    """calibredb --for-machine may hand back a list or a string."""
    if isinstance(a, list):
        a = " & ".join(a)
    a = (a or "").strip()
    if not a or "&" in a or "," in a:
        return None                     # multi-author: leave Calibre's version
    p = a.split()
    return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else a


def run(*args, check=True):
    """calibredb wrapper. With check=False, returns None instead of raising
    so a caller can degrade gracefully rather than kill the whole run."""
    r = subprocess.run(["calibredb", *args, "--with-library", LIBRARY],
                       capture_output=True, text=True)
    if r.returncode:
        if check:
            raise subprocess.CalledProcessError(
                r.returncode, r.args, output=r.stdout, stderr=r.stderr)
        msg = (r.stderr or r.stdout).strip().splitlines()
        print("  !! calibredb %s: %s"
              % (args[0] if args else "?", msg[0] if msg else "failed"))
        return None
    return r.stdout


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
    apply_ = "--apply" in argv
    books = json.loads(run("list", "--fields", "id,title",
                           "--limit", "100000", "--for-machine"))
    ids = parse_range(argv)
    if "--all" in argv and "--apply" in argv and "--yes" not in argv:
        sys.exit("--all --apply touches EVERY book and can take hours.\n"
                 "Use a range, or add --yes if you really mean the whole "
                 "library.")
    if ids is None and "--all" not in argv:
        sys.exit("usage: volfix.py 1200 1300 | --range 1200-1300 | --all "
                 "[--apply]")
    if ids is not None:
        books = [b for b in books if b["id"] in ids]

    fix = lambda t: issuefix(volfix(t))
    changes = [(b["id"], b["title"], fix(b["title"]))
               for b in books if fix(b["title"]) != b["title"]]

    print(f"scanned {len(books)} book(s); {len(changes)} would change\n")
    for bid, old, new in changes:
        print(f"  {bid:>4}  {old}")
        print(f"        -> {new}")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return
    for bid, _old, new in changes:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print(f"\nUpdated {len(changes)} title(s).")

    if "--no-sort" in argv:
        return

    # Only touch records whose sort fields are actually WRONG. Rewriting all
    # of them costs one subprocess per book - on a full library that is hours.
    #
    # title_sort is NOT a listable field (calibredb list --help shows the set,
    # and neither "sort" nor "title_sort" is in it), so it has to come through
    # a template. author_sort is a real field. If this query fails we skip the
    # sort refresh rather than abort: the titles above are already written, and
    # batch.py treats a non-zero exit here as the whole job failing, which
    # silently costs smartquotes and the series pass.
    out = run("list", "--fields", "id,title,authors,author_sort,template",
              "--template", "{title_sort}",
              "--limit", "100000", "--for-machine", check=False)
    if out is None:
        print("Skipping sort-field refresh; titles above were still written.")
        return
    rows = json.loads(out)
    for b in rows:                      # templated title_sort arrives as
        b["sort"] = b.get("template")   # "template"; keep the old key name
    ids = {b["id"] for b in books}
    todo = []
    for b in rows:
        if b["id"] not in ids:
            continue
        f = []
        want_t = title_sort(b["title"])
        if (b.get("sort") or "") != want_t:
            f += ["--field", "title_sort:" + want_t]
        want_a = author_sort(b.get("authors"))
        if want_a and (b.get("author_sort") or "") != want_a:
            f += ["--field", "author_sort:" + want_a]
        if f:
            todo.append((b["id"], f))

    if not todo:
        print(f"Sort fields already correct on {len(ids)} book(s).")
        return
    print(f"Rebuilding sort fields on {len(todo)} of {len(ids)} book(s)...")
    for i, (bid, f) in enumerate(todo, 1):
        run("set_metadata", *f, str(bid))
        if len(todo) > 100 and i % 50 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    print(f"Rebuilt sort fields on {len(todo)} book(s).")


if __name__ == "__main__":
    main()
