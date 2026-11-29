#!/usr/bin/env python3
"""
Set final metadata on the Image Comics "Before Absolute" bundle (ids 7761-7838).

Writes per book: title, languages, and series + series_index where the book
belongs to a multi-volume series. Authors are NOT touched -- they were not
supplied and guessing 78 creator teams would be worse than leaving them.

Keyed on the Calibre ids from batch.py's own [N/78] import listing, not on
titles, since most titles came in as run-together slugs.

Runs INSIDE the calibre-web container. Dry run by default.

  docker exec -u abc -e HOME=/config calibre-web \
      python3 /config/tools/image_before_absolute_meta.py
  docker exec -u abc -e HOME=/config calibre-web \
      python3 /config/tools/image_before_absolute_meta.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"
LO, HI = 7761, 7838


def cdb(*args):
    r = subprocess.run(["calibredb", *args, "--with-library", LIBRARY],
                       capture_output=True, text=True)
    if r.returncode:
        print("calibredb failed: " + " ".join(args)[:100], file=sys.stderr)
        print(r.stderr.strip()[:800], file=sys.stderr)
        raise SystemExit(1)
    return r.stdout


def vols(first_id, series, lo, hi, title=None):
    """Consecutive ids mapping to consecutive volume numbers."""
    name = title or series
    out = {}
    for n in range(lo, hi + 1):
        out[first_id + (n - lo)] = ("%s, Vol. %d" % (name, n), series, n)
    return out


# id: (title, series or None, series_index)
BOOKS = {
    7761: ("20th Century Men", None, 0),
    7762: ("Above Snakes", None, 0),
    7763: ("A.D. After Death, Book Two", "A.D. After Death", 2),
    7764: ("A.D. After Death, Book Three", "A.D. After Death", 3),
    7769: ("Assorted Crisis Events, Vol. 1", "Assorted Crisis Events", 1),
    7770: ("Black Cloak, Vol. 1", "Black Cloak", 1),
    7771: ("Black Cloak, Vol. 2", "Black Cloak", 2),
    7772: ("The Bone Orchard Mythos: Passageway",
           "The Bone Orchard Mythos", 1),
    7773: ("The Bone Orchard Mythos: Tenement",
           "The Bone Orchard Mythos", 3),
    7774: ("The Bone Orchard Mythos: Ten Thousand Black Feathers",
           "The Bone Orchard Mythos", 2),
    7775: ("Bug Wars, Vol. 1", "Bug Wars", 1),
    7776: ("Cosmic Detective", None, 0),
    7777: ("Cull, Vol. 1", "Cull", 1),
    7793: ("Exquisite Corpses, Vol. 1", "Exquisite Corpses", 1),
    7794: ("Exquisite Corpses, Vol. 2", "Exquisite Corpses", 2),
    7798: ("The Few", None, 0),
    7799: ("Fishflies, Vol. 1", "Fishflies", 1),
    7810: ("The Horizon Experiment", None, 0),
    7827: ("Primordial", None, 0),
    7828: ("Royal City, Vol. 1", "Royal City", 1),
    7831: ("Severed", None, 0),
    7835: ("Thumbs", None, 0),
    7838: ("Wytches: Bad Egg Halloween Special", None, 0),
}

BOOKS.update(vols(7765, "Ascender", 1, 4))
BOOKS.update(vols(7778, "Descender", 1, 6))
BOOKS.update(vols(7795, "Family Tree", 1, 3))
BOOKS.update(vols(7800, "Gideon Falls", 1, 6))
BOOKS.update(vols(7806, "The Goddamned", 1, 2))
BOOKS.update(vols(7808, "The Good Asian", 1, 2))
BOOKS.update(vols(7821, "Nocterra", 1, 3))
BOOKS.update(vols(7824, "The Phantom Road", 1, 3))
BOOKS.update(vols(7829, "Sea of Stars", 1, 2))
BOOKS.update(vols(7832, "Southern Bastards", 2, 4))
BOOKS.update(vols(7836, "Undiscovered Country", 3, 4))

# East of West imported as 10, 2, 3, 4 ... 9 -- ids are NOT in volume order.
EOW = {7784: 10, 7785: 2, 7786: 3, 7787: 4, 7788: 5,
       7789: 6, 7790: 7, 7791: 8, 7792: 9}
for bid, n in EOW.items():
    BOOKS[bid] = ("East of West, Vol. %d" % n, "East of West", n)

# Ice Cream Man imported as 10, 11, 2, 3 ... 9 -- also not in volume order.
ICM = {7811: 10, 7812: 11, 7813: 2, 7814: 3, 7815: 4, 7816: 5,
       7817: 6, 7818: 7, 7819: 8, 7820: 9}
for bid, n in ICM.items():
    BOOKS[bid] = ("Ice Cream Man, Vol. %d" % n, "Ice Cream Man", n)


def main():
    apply_ = "--apply" in sys.argv[1:]

    rows = json.loads(cdb("list", "--fields", "id,title",
                          "--limit", "100000", "--for-machine"))
    present = {r["id"]: r.get("title", "") for r in rows
               if LO <= r["id"] <= HI}

    print("expected %d books; library has %d ids in range %d-%d\n"
          % (len(BOOKS), len(present), LO, HI))

    missing = sorted(i for i in BOOKS if i not in present)
    if missing:
        print("!! in plan but not in library: %s" % missing)
    extra = sorted(i for i in present if i not in BOOKS)
    if extra:
        print("!! in library range but not in plan: %s" % extra)
    if missing or extra:
        print()

    changed = 0
    for bid in sorted(BOOKS):
        if bid not in present:
            continue
        title, series, idx = BOOKS[bid]
        print("%-6d %s" % (bid, present[bid]))
        print("       now    : %s" % title)
        if series:
            print("       series : %s [%d]" % (series, idx))
        print("       lang   : eng")

        if apply_:
            fields = ["--field", "title:" + title,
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
