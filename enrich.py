#!/usr/bin/env python3
"""
Enrich Calibre books with real metadata from Humble Bundle bundle pages.

Reads the humble-*.json files dumped from the bundle pages and sets
title, author, and description (Calibre's "comments" field) on books whose
current filename-derived title matches.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /books/_import/enrich.py 48 103
  python3 /books/_import/enrich.py 48 103 --apply

Options:
  --apply       actually write the changes
  --no-desc     set title and author only, leave descriptions alone
  --json DIR    where the humble-*.json files live (default /books/_import)
"""
import glob
import json
import os
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# Titles Humble gets wrong or renders differently from the book cover.
# Keyed by the normalised form of Humble's title.
OVERRIDES = {
    "id": "I.D.",
    "eightbilliongenies": "Eight Billion Genies, Vol. 1",
    "spaceoperaxanadaxacrosstheunknowndimensionsofthegalaxy":
        "Space Opera Xanadax Across The Unknown Dimensions Of The Galaxy, Vol. 1",
    "aintnogravevol1": "Ain't No Grave, Vol. 1",
    "rockstarsoftboy": "Rockstar & Softboy",
    "youlldobadthings": "You'll Do Bad Things",
    "jackkirbyssilverstar": "Jack Kirby's Silver Star",
    "meyouloveindarkvol1": "The Me You Love In The Dark, Vol. 1",
    "longhotsummer": "Long Hot Summer",
    "vampirehunterdomnibusbookone": "Vampire Hunter D, Omnibus Vol. 1",
}

# Calibre-side titles whose normalised key can't reach the Humble entry
# (vendor SKU suffixes and the like). Maps normalised Calibre key -> Humble key.
ALIASES = {
    "eightbilliongeniestpimg25qk4b": "eightbilliongenies",
    "vampirehunterdomnibusvol1": "vampirehunterdomnibusbookone",
}

# Words left lowercase inside a title (never first or last).
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in",
         "into", "nor", "of", "on", "onto", "or", "the", "to", "vs", "with"}

# Fragments that must keep a fixed casing wherever they appear.
FIXED = {"tp": "TP", "tpb": "TPB", "hc": "HC", "us": "US", "ai": "AI",
         "dlx": "Dlx", "ed": "Ed", "vol": "Vol", "ii": "II", "iii": "III",
         "iv": "IV", "bprd": "B.P.R.D.", "xanadax": "Xanadax"}


def norm(s):
    """Collapse a title to a comparable key."""
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\(digital\)", "", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    for a, b in (("volumeone", "vol1"), ("volume", "vol"),
                 ("issue", ""), ("secondedition", "")):
        s = s.replace(a, b)
    s = re.sub(r"^the", "", s)
    s = re.sub(r"(image|darkhorse|fantagraphics)$", "", s)
    s = re.sub(r"(tpb|tp|hc)$", "", s)
    return s


def loose(s):
    """Looser key: also drop 'and', edition markers and a trailing volume."""
    s = norm(s)
    s = s.replace("and", "").replace("dlxed", "").replace("deluxeedition", "")
    s = re.sub(r"vol\d+$", "", s)
    return s


def titlecase(s):
    """Convert an ALL CAPS title to title case, leaving mixed-case alone."""
    letters = [c for c in s if c.isalpha()]
    if not letters or not all(c.isupper() for c in letters):
        return s  # already properly cased — don't touch it
    words = s.split()
    out = []
    for i, w in enumerate(words):
        core = re.sub(r"[^A-Za-z0-9']", "", w).lower()
        if core in FIXED:
            new = w.replace(re.sub(r"[^A-Za-z0-9']", "", w), FIXED[core])
        elif core in SMALL and 0 < i < len(words) - 1:
            new = w.lower()
        else:
            new = w[:1].upper() + w[1:].lower()
            new = re.sub(r"(?<=\bMc)([a-z])", lambda m: m.group(1).upper(), new)
        out.append(new)
    return " ".join(out)


def volfmt(s):
    """Humble writes 'Foo Volume 1: Bar'; prefer 'Foo, Vol. 1: Bar'."""
    return re.sub(r",?\s+Vol(?:ume)?\.?\s+(\d+)", r", Vol. \1", s,
                  flags=re.IGNORECASE)


def calibredb(*args):
    return subprocess.run(["calibredb", *args, "--with-library", LIBRARY],
                          capture_output=True, text=True, check=True).stdout


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    no_desc = "--no-desc" in argv
    jdir = "/books/_import"
    if "--json" in argv:
        jdir = argv[argv.index("--json") + 1]
    pos = [a for a in argv if not a.startswith("--") and a != jdir]
    if len(pos) != 2:
        sys.exit("usage: enrich.py FIRST_ID LAST_ID [--apply] [--no-desc]")
    first, last = int(pos[0]), int(pos[1])

    files = sorted(glob.glob(os.path.join(jdir, "humble-*.json")))
    if not files:
        sys.exit(f"no humble-*.json found in {jdir}")
    index, loose_index = {}, {}
    for f in files:
        for it in json.load(open(f))["items"]:
            key = norm(it["title"])
            title = OVERRIDES.get(key) or volfmt(titlecase(it["title"]))
            rec = {"title": title, "author": it.get("author", ""),
                   "desc": it.get("description", "")}
            index.setdefault(key, rec)
            loose_index.setdefault(loose(it["title"]), []).append(rec)
    print(f"loaded {len(index)} entries from {len(files)} bundle file(s)")

    books = json.loads(calibredb("list", "--fields", "id,title",
                                 "--limit", "100000", "--for-machine"))
    books = [b for b in books if first <= b["id"] <= last]

    plan, unmatched = [], []
    for b in books:
        key = norm(b["title"])
        hit = index.get(ALIASES.get(key, key))
        if not hit:
            cands = loose_index.get(loose(b["title"]), [])
            hit = cands[0] if len(cands) == 1 else None
        if not hit and len(key) >= 20:
            # filename was truncated mid-word: unique prefix wins
            pre = [v for k2, v in index.items() if k2.startswith(key)]
            hit = pre[0] if len(pre) == 1 else None
        (plan.append((b, hit)) if hit else unmatched.append(b))

    print(f"\n=== {len(plan)} matched ===")
    for b, h in plan:
        print(f"  {b['id']:>4}  {b['title'][:38]:<38} -> {h['title']}")
        print(f"        author: {h['author'] or '(none)'}"
              f"   desc: {len(h['desc'])} chars")
    if unmatched:
        print(f"\n=== {len(unmatched)} unmatched — fix by hand ===")
        for b in unmatched:
            print(f"  {b['id']:>4}  {b['title']}")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    for b, h in plan:
        fields = [f"title:{h['title']}"]
        if h["author"]:
            fields.append(f"authors:{h['author']}")
        if h["desc"] and not no_desc:
            fields.append(f"comments:{h['desc']}")
        args = []
        for f in fields:
            args += ["--field", f]
        calibredb("set_metadata", *args, str(b["id"]))
    print(f"\nApplied to {len(plan)} books.")


if __name__ == "__main__":
    main()
