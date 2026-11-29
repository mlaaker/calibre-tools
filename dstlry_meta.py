#!/usr/bin/env python3
"""
Set final metadata on the DSTLRY Humble Bundle import (ids 7722-7755).

Writes, per book: title, authors, author_sort, languages, and series +
series_index where the book belongs to a series.

Keyed on the Calibre ids reported by batch.py's own import listing, NOT on
titles -- Calibre overwrote 24 of the 34 titles with PDF-embedded junk
("page20261016-1-kp909l"), so title matching would misroute.

Runs INSIDE the calibre-web container. Dry run by default.

    cal dstlry_meta.py
    cal dstlry_meta.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"
LO, HI = 7722, 7755


def cdb(*args):
    r = subprocess.run(["calibredb", *args, "--with-library", LIBRARY],
                       capture_output=True, text=True)
    if r.returncode:
        print("calibredb failed: " + " ".join(args)[:100], file=sys.stderr)
        print(r.stderr.strip()[:800], file=sys.stderr)
        raise SystemExit(1)
    return r.stdout


SUFFIX = {"iv", "iii", "ii", "jr.", "jr", "sr.", "sr"}


def one_sort(name):
    """Calibre sort form for a single name, aware of generational suffixes."""
    p = name.strip().split()
    if len(p) < 2:
        return name.strip()
    if p[-1].lower() in SUFFIX:
        return p[-2] + ", " + " ".join(p[:-2]) + ", " + p[-1]
    return p[-1] + ", " + " ".join(p[:-1])


def author_sort(authors):
    return " & ".join(one_sort(x) for x in authors.split("&"))


AZZ = "Brian Azzarello & Stephanie Phillips & Danijel Žeželj"
SPUR = "Simon Spurrier & Matías Bergara"

# id: (title, authors, series or None, series_index)
BOOKS = {
    7722: ("A Mischief of Magpies #1", SPUR, "A Mischief of Magpies", 1),
    7723: ("A Mischief of Magpies #2", SPUR, "A Mischief of Magpies", 2),
    7724: ("Blasfamous Deluxe Hardcover, Vol. 1", "Mirka Andolfo", None, 0),
    7725: ("Come Find Me: An Autumnal Offering", "Various", None, 0),
    7726: ("Endeavour #1", "Stephanie Phillips & Marc Laming", "Endeavour", 1),
    7727: ("Endeavour #2", "Stephanie Phillips & Marc Laming", "Endeavour", 2),
    7728: ("Endeavour #3", "Stephanie Phillips & Marc Laming", "Endeavour", 3),
    7729: ("Galactic #1", "Curt Pires & Amilcar Pinna", "Galactic", 1),
    7730: ("Galactic #2", "Curt Pires & Amilcar Pinna", "Galactic", 2),
    7731: ("Gone Deluxe Hardcover, Vol. 1", "Jock", None, 0),
    7732: ("LIFE #1", AZZ, "LIFE", 1),
    7733: ("LIFE #2", AZZ, "LIFE", 2),
    7734: ("LIFE #3", AZZ, "LIFE", 3),
    7735: ("LIFE #4", AZZ, "LIFE", 4),
    7736: ("LIFE #5", AZZ, "LIFE", 5),
    7737: ("LIFE #6", AZZ, "LIFE", 6),
    7738: ("One for Sorrow #1", "Jamie McKelvie", "One for Sorrow", 1),
    7739: ("Somna Deluxe Hardcover, Vol. 1",
           "Becky Cloonan & Tula Lotay", None, 0),
    7740: ("Spectregraph Deluxe Hardcover, Vol. 1",
           "James Tynion IV & Christian Ward", None, 0),
    7741: ("The Big Burn, Vol. 1", "Joe Henderson & Lee Garbett", None, 0),
    7742: ("The Blood Brothers Mother #1",
           "Brian Azzarello & Eduardo Risso", "The Blood Brothers Mother", 1),
    7743: ("The Blood Brothers Mother #2",
           "Brian Azzarello & Eduardo Risso", "The Blood Brothers Mother", 2),
    7744: ("The Blood Brothers Mother #3",
           "Brian Azzarello & Eduardo Risso", "The Blood Brothers Mother", 3),
    7745: ("The Blood Brothers Mother #4",
           "Brian Azzarello & Eduardo Risso", "The Blood Brothers Mother", 4),
    7746: ("The City Beneath Her Feet #1",
           "James Tynion IV & Elsa Charretier", "The City Beneath Her Feet", 1),
    7747: ("The City Beneath Her Feet #2",
           "James Tynion IV & Elsa Charretier", "The City Beneath Her Feet", 2),
    7748: ("The City Beneath Her Feet #3",
           "James Tynion IV & Elsa Charretier", "The City Beneath Her Feet", 3),
    7749: ("The Devil’s Cut", "Various", None, 0),
    7750: ("The Missionary #1",
           "Ryan Stegman & Jason Howard", "The Missionary", 1),
    7751: ("The Missionary #2",
           "Ryan Stegman & Jason Howard", "The Missionary", 2),
    7752: ("The Missionary #3",
           "Ryan Stegman & Jason Howard", "The Missionary", 3),
    7753: ("Through the Boughs: A Yuletide Offering", "Various", None, 0),
    7754: ("Time Waits Deluxe Hardcover, Vol. 1",
           "Chip Zdarsky & David Brothers & Marcus To", None, 0),
    7755: ("Warm Fusion", "Scott Hoffman & Alberto Ponticelli", None, 0),
}


def main():
    apply_ = "--apply" in sys.argv[1:]

    rows = json.loads(cdb("list", "--fields", "id,title",
                          "--limit", "100000", "--for-machine"))
    present = {r["id"]: r.get("title", "") for r in rows
               if LO <= r["id"] <= HI}
    print("library has %d of %d expected ids in range %d-%d\n"
          % (len(present), len(BOOKS), LO, HI))

    missing = sorted(i for i in BOOKS if i not in present)
    if missing:
        print("!! not in library, will be skipped: %s\n" % missing)

    changed = 0
    for bid in sorted(BOOKS):
        if bid not in present:
            continue
        title, authors, series, idx = BOOKS[bid]
        sort = author_sort(authors)
        print("%d  was: %s" % (bid, present[bid]))
        print("      now: %s" % title)
        print("      authors: %s" % authors)
        print("      sort   : %s" % sort)
        if series:
            print("      series : %s [%d]" % (series, idx))
        print("      lang   : eng")

        if apply_:
            fields = ["--field", "title:" + title,
                      "--field", "authors:" + authors,
                      "--field", "author_sort:" + sort,
                      "--field", "languages:eng"]
            if series:
                fields += ["--field", "series:" + series,
                           "--field", "series_index:%d" % idx]
            cdb("set_metadata", *fields, str(bid))
        changed += 1

    print()
    if apply_:
        print("Wrote metadata for %d book(s)." % changed)
    else:
        print("Dry run. %d book(s) would change. "
              "Re-run with --apply to write." % changed)


if __name__ == "__main__":
    main()
