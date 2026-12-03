#!/usr/bin/env python3
"""
Set metadata on the Ablaze/NBM "European Comics Showcase" bundle.

Writes per book: title, authors, author_sort, publisher, languages, and
series where the book belongs to a publisher line.

Publishers were determined from ISBN prefixes, not from title guesswork:
  Ablaze  978-1-950912-xxx / 978-1-68497-xxxx  (Simon & Schuster)
  NBM     978-1-68112-xxx  / 978-1-56163-xxxx  (IPG)
26 Ablaze, 13 NBM.

The bundle's filenames are lowercase and several are mangled, so the books
are keyed by their position in import_bundle.py's alphabetical plan order
rather than by title. Pass the first id of the imported range:

  cal european_showcase_meta.py --lo 7839
  cal european_showcase_meta.py --lo 7839 --apply

It refuses to write unless exactly 39 consecutive ids are present, so a
partial import cannot silently shift every book by one.
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"
COUNT = 39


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


A = "Ablaze"
N = "NBM"

# In import_bundle.py's alphabetical plan order.
# (source filename, title, publisher, authors, series or None)
BOOKS = [
    ("a difficult thing",
     "A Difficult Thing: The Importance of Admitting Mistakes",
     A, "Silvia Vecchini & Sualzo", None),
    ("a mans skin", "A Man’s Skin", A, "Hubert & Zanzim", None),
    ("animal castle collection", "Animal Castle", A,
     "Xavier Dorison & Félix Delep", None),
    ("a sister", "A Sister", A, "Bastien Vivès", None),
    ("big scoop of ice cream", "Big Scoop of Ice Cream", N,
     "Conxita Herrero", None),
    ("bubbles and gondola", "Bubbles & Gondola", N, "Renaud Dillies", None),
    ("cocaine coast", "Cocaine Coast", A,
     "Nacho Carretero & Luis Bustos", None),
    ("degas and cassatt", "Degas & Cassatt: A Solitary Dance", N,
     "Salva Rubio & Efa", None),
    ("equinoxes", "Equinoxes", N, "Cyril Pedrosa", None),
    ("eros and psyche", "Eros/Psyche", A, "Maria Llovet", None),
    ("gost 111", "GoSt 111", A,
     "Mark Eacersall & Henri Scala & Marion Mousse", None),
    ("hendrix electric requiem", "Hendrix: Electric Requiem", A,
     "Mattia Colombara & Gianluca Maconi", None),
    ("kalevala graphic novel", "Kalevala: The Graphic Novel", A,
     "Sami Makkonen", None),
    ("kidz", "Kidz", A, "Aurélien Ducoudray & Jocelyn Joret", None),
    ("leonardo da vinci and the renaissance of the world",
     "Leonardo da Vinci: The Renaissance of the World", N,
     "Marwan Kahil & Ariel Vittori", None),
    ("lulu anew", "Lulu Anew", N, "Étienne Davodeau", None),
    ("maria llovets porcelain", "Porcelain", A, "Maria Llovet", None),
    ("marie antoinette phantom queen", "Marie Antoinette, Phantom Queen", N,
     "Rodolphe & Annie Goetzinger", None),
    ("mirka and olfos unandsacred digital omnibus", "Un/Sacred", A,
     "Mirka Andolfo", None),
    ("miss dont touch me", "Miss Don’t Touch Me: The Complete Story", N,
     "Hubert & Kerascoët", None),
    ("monstermind", "MonsterMind: Dealing with Anxiety & Self-Doubt", A,
     "Alfonso Casas", None),
    ("niki de saint phalle", "Niki de Saint Phalle: The Garden of Secrets", N,
     "Dominique Osuch & Sandrine Martin", None),
    ("on the way", "On the Way", A,
     "Paco Hernández & José Ángel Ares", None),
    ("portugal", "Portugal", N, "Cyril Pedrosa", None),
    ("punk rock in comics", "Punk Rock in Comics!", N,
     "Thierry Lamy & Nicolas Finet", "Comics Biographies"),
    ("red lightning", "Red Lightning", A,
     "Marco B. Bucci & Riccardo Atzeni", None),
    ("Red Mother with Child", "The Red Mother with Child", N,
     "Christian Lax", "Louvre Collection"),
    ("rompepistas", "Rompepistas", A, "Rosa Codina", None),
    ("Santania", "Satania", N, "Fabien Vehlmann & Kerascoët", None),
    ("the agent", "The Agent", A,
     "Mathieu Gabella & Fernando Dagnino", None),
    ("the blouse", "The Blouse", A, "Bastien Vivès", None),
    ("the king of moths", "The King of the Moths", A,
     "Ángel Abellán", None),
    ("the library mule of cordoba", "The Library Mule of Cordoba", A,
     "Wilfrid Lupano & Léonard Chemineau", None),
    ("the old geezers digital omnibus", "The Old Geezers", A,
     "Wilfrid Lupano & Paul Cauuet", None),
    ("the voices of water", "The Voices of Water", A,
     "Tiziano Sclavi & Werther Dell’Edera", None),
    ("vampire state building collection", "Vampire State Building", A,
     "Ange & Patrick Renault & Charlie Adlard", None),
    ("wild thing or my life as a wolf", "Wild Thing Or: My Life as a Wolf",
     A, "Clayton Junior", None),
    ("Zerocalcare Forget My Name", "Forget My Name", A, "Zerocalcare", None),
    ("Zerocalcare The Armadillo Prophecy", "The Armadillo Prophecy", A,
     "Zerocalcare", None),
]


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    if "--lo" not in argv:
        raise SystemExit("need --lo FIRSTID (the first id batch.py reported)")
    lo = int(argv[argv.index("--lo") + 1])
    hi = lo + COUNT - 1

    if len(BOOKS) != COUNT:
        raise SystemExit("plan has %d books, expected %d" % (len(BOOKS), COUNT))

    rows = json.loads(cdb("list", "--fields", "id,title",
                          "--limit", "100000", "--for-machine"))
    present = {r["id"]: r.get("title", "") for r in rows if lo <= r["id"] <= hi}

    print("range %d-%d: library has %d of %d\n" % (lo, hi, len(present), COUNT))
    if len(present) != COUNT:
        raise SystemExit(
            "refusing to write: expected %d consecutive ids, found %d. "
            "A gap would shift every book by one." % (COUNT, len(present)))

    for i, (src, title, pub, authors, series) in enumerate(BOOKS):
        bid = lo + i
        sort = author_sort(authors)
        print("%-6d %s" % (bid, present[bid]))
        print("       file   : %s" % src)
        print("       now    : %s" % title)
        print("       authors: %s" % authors)
        print("       sort   : %s" % sort)
        print("       pub    : %s" % pub)
        if series:
            print("       series : %s [1]" % series)
        print("       lang   : eng")

        if apply_:
            fields = ["--field", "title:" + title,
                      "--field", "authors:" + authors,
                      "--field", "author_sort:" + sort,
                      "--field", "publisher:" + pub,
                      "--field", "languages:eng"]
            if series:
                fields += ["--field", "series:" + series,
                           "--field", "series_index:1"]
            cdb("set_metadata", *fields, str(bid))

    print()
    if apply_:
        print("Wrote metadata for %d book(s)." % COUNT)
    else:
        print("Dry run. %d book(s) would change. "
              "Re-run with --apply to write." % COUNT)


if __name__ == "__main__":
    main()
