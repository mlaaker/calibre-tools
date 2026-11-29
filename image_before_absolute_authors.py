#!/usr/bin/env python3
"""
Set authors on the Image Comics "Before Absolute" bundle (ids 7761-7838).

All 72 surviving records imported with author "Unknown"; authorfix.py could
recover nothing, because the .cbz archives carry no author metadata and the
PDFs' embedded fields are junk. These credits are researched instead.

Convention: writer(s) & primary interior artist(s), ampersand-separated so
Calibre treats each as a separate author. Colorists and letterers are left
out, matching how the DSTLRY bundle was credited.

Runs INSIDE the calibre-web container. Dry run by default.

  cal image_before_absolute_authors.py
  cal image_before_absolute_authors.py --apply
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


SUFFIX = {"iv", "iii", "ii", "jr.", "jr", "sr.", "sr"}


def one_sort(name):
    p = name.strip().split()
    if len(p) < 2:
        return name.strip()
    if p[-1].lower() in SUFFIX:
        return p[-2] + ", " + " ".join(p[:-2]) + ", " + p[-1]
    return p[-1] + ", " + " ".join(p[:-1])


def author_sort(authors):
    return " & ".join(one_sort(x) for x in authors.split("&"))


LEMIRE_NGUYEN = "Jeff Lemire & Dustin Nguyen"
LEMIRE_SORRENTINO = "Jeff Lemire & Andrea Sorrentino"
LEWIS_SHERMAN = "Sean Lewis & Hayden Sherman"
EOW = "Jonathan Hickman & Nick Dragotta"
ICM = "W. Maxwell Prince & Martín Morazzo"
UC = ("Scott Snyder & Charles Soule & Giuseppe Camuncoli "
      "& Leonardo Marcello Grassi")

AUTHORS = {
    7761: "Deniz Camp & Stipan Morian",
    7762: LEWIS_SHERMAN,
    7763: "Scott Snyder & Jeff Lemire",
    7764: "Scott Snyder & Jeff Lemire",
    7770: "Kelly Thompson & Meredith McClaren",
    7771: "Kelly Thompson & Meredith McClaren",
    7772: LEMIRE_SORRENTINO,
    7773: LEMIRE_SORRENTINO,
    7774: LEMIRE_SORRENTINO,
    7775: "Jason Aaron & Mahmud Asrar",
    7777: "Kelly Thompson & Mattia De Iulis",
    7795: "Jeff Lemire & Phil Hester & Eric Gapstur",
    7796: "Jeff Lemire & Phil Hester & Eric Gapstur",
    7797: "Jeff Lemire & Phil Hester & Eric Gapstur",
    7798: LEWIS_SHERMAN,
    7799: "Jeff Lemire",
    7806: "Jason Aaron & R. M. Guéra",
    7807: "Jason Aaron & R. M. Guéra",
    7808: "Pornsak Pichetshote & Alexandre Tefenkgi",
    7809: "Pornsak Pichetshote & Alexandre Tefenkgi",
    7810: "Various",
    7821: "Scott Snyder & Tony S. Daniel",
    7822: "Scott Snyder & Tony S. Daniel",
    7823: "Scott Snyder & Tony S. Daniel",
    7824: "Jeff Lemire & Gabriel Hernández Walta",
    7825: "Jeff Lemire & Gabriel Hernández Walta",
    7826: "Jeff Lemire & Gabriel Hernández Walta",
    7827: LEMIRE_SORRENTINO,
    7828: "Jeff Lemire",
    7829: "Jason Aaron & Dennis Hallum & Stephen Green",
    7830: "Jason Aaron & Dennis Hallum & Stephen Green",
    7831: "Scott Snyder & Scott Tuft & Attila Futaki",
    7832: "Jason Aaron & Jason Latour",
    7833: "Jason Aaron & Jason Latour",
    7834: "Jason Aaron & Jason Latour",
    7835: LEWIS_SHERMAN,
    7836: UC,
    7837: UC,
    7838: "Scott Snyder & Jock",
}

# Ascender 1-4
for i in range(7765, 7769):
    AUTHORS[i] = LEMIRE_NGUYEN
# Descender 1, 3-6 (7779 / Vol. 2 was deduped into record 844)
for i in (7778, 7780, 7781, 7782, 7783):
    AUTHORS[i] = LEMIRE_NGUYEN
# East of West (7788 / Vol. 5 was deduped into record 3143)
for i in (7784, 7785, 7786, 7787, 7789, 7790, 7791, 7792):
    AUTHORS[i] = EOW
# Gideon Falls 1-6
for i in range(7800, 7806):
    AUTHORS[i] = LEMIRE_SORRENTINO
# Ice Cream Man 2-11
for i in range(7811, 7821):
    AUTHORS[i] = ICM


def main():
    apply_ = "--apply" in sys.argv[1:]

    rows = json.loads(cdb("list", "--fields", "id,title,authors",
                          "--limit", "100000", "--for-machine"))
    present = {r["id"]: r for r in rows if LO <= r["id"] <= HI}

    print("plan covers %d ids; library has %d in range %d-%d\n"
          % (len(AUTHORS), len(present), LO, HI))

    missing = sorted(i for i in AUTHORS if i not in present)
    if missing:
        print("!! in plan but not in library: %s" % missing)
    extra = sorted(i for i in present if i not in AUTHORS)
    if extra:
        print("!! in library but not in plan: %s" % extra)
    if missing or extra:
        print()

    n = 0
    for bid in sorted(AUTHORS):
        if bid not in present:
            continue
        au = AUTHORS[bid]
        sort = author_sort(au)
        print("%-6d %s" % (bid, present[bid].get("title", "")))
        print("       authors: %s" % au)
        print("       sort   : %s" % sort)
        if apply_:
            cdb("set_metadata",
                "--field", "authors:" + au,
                "--field", "author_sort:" + sort, str(bid))
        n += 1

    print()
    if apply_:
        print("Wrote authors for %d book(s)." % n)
    else:
        print("Dry run. %d book(s) would change. "
              "Re-run with --apply to write." % n)


if __name__ == "__main__":
    main()
