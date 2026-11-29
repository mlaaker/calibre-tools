#!/usr/bin/env python3
"""
Turn filename-style titles into real ones.

    amazing-spider-man-01        ->  Amazing Spider-Man #1
    captain-america-comics-1     ->  Captain America Comics #1
    x-men-v2-days-of-future      ->  X-Men, Vol. 2: Days of Future
    casanova-gula-1              ->  Casanova Gula #1

Only touches titles that still LOOK like filenames: all lowercase, and
hyphen- or underscore-separated. Anything with capitals or spaces is left
alone, so real titles are never damaged.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/slugfix.py 4285 4605
  python3 /config/tools/slugfix.py --range 4285-4605 --apply
  python3 /config/tools/slugfix.py --range 4285-4605 --prefix "The " --apply

Options:
  --range A-B   ids to process (positional "A B" and --ids also work)
  --prefix S    put S in front of every generated title
  --apply       write the changes
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# words that stay lowercase inside a title
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "から", "in", "of",
         "on", "or", "the", "to", "vs", "with"}

# tokens with a fixed shape
FIXED = {
    "xmen": "X-Men", "x": "X", "men": "Men",
    "spiderman": "Spider-Man", "spider": "Spider", "man": "Man",
    "antman": "Ant-Man", "shield": "S.H.I.E.L.D.", "aka": "AKA",
    "gn": "GN", "tp": "TP", "tpb": "TPB", "hc": "HC", "ii": "II",
    "iii": "III", "iv": "IV", "vs": "vs.", "usa": "USA", "us": "US",
    "nyc": "NYC", "shsvs": "SHS vs",
}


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
        VALUE = {"--range", "--ids", "--prefix"}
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


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def is_slug(t):
    """
    A title that is still really a filename: entirely lowercase.
    Covers hyphen/underscore slugs AND space-separated ones like
    "yanks in battle 003" or "valora 2 crusade".
    """
    if not t or t != t.lower():
        return False
    if not any(c.isalpha() for c in t):
        return False
    # must have a separator we can actually split on, otherwise capitalising
    # "neilgaimanstrollbridge" just yields "Neilgaimanstrollbridge"
    return any(ch in t for ch in "-_ ")


def word(w, first):
    if w in FIXED:
        return FIXED[w]
    if w in SMALL and not first:
        return w
    return w.capitalize()


def prettify(slug, prefix=""):
    s = slug.replace("_", "-").replace(" ", "-")
    s = re.sub(r"-+", "-", s).strip("-")
    issue = vol = None
    sub = ""

    # "-v2-" splits the name from its subtitle: name, Vol. 2: subtitle
    m = re.search(r"-v(?:ol)?(\d+)(?=-|$)", s)
    if m:
        vol = int(m.group(1))
        sub = s[m.end():].lstrip("-")
        s = s[:m.start()]
        if sub.isdigit():          # "daredevil-v2-10" -> Vol. 2 #10
            issue, sub = int(sub), ""

    tail = sub if sub else s
    m = re.search(r"-(\d{1,3})$", tail)
    if m:
        issue = int(m.group(1))
        tail = tail[:m.start()]
        if sub:
            sub = tail
        else:
            s = tail

    parts = [p for p in s.split("-") if p]
    # keep hyphenated names together: spider-man, x-men, ant-man
    joined, i = [], 0
    while i < len(parts):
        pair = parts[i] + (parts[i + 1] if i + 1 < len(parts) else "")
        if pair in FIXED:
            joined.append(FIXED[pair])
            i += 2
        else:
            joined.append(word(parts[i], not joined))
            i += 1

    title = prefix + " ".join(joined)
    if vol is not None:
        title += f", Vol. {vol}"
    if sub:
        subparts, out, i = [p for p in sub.split("-") if p], [], 0
        while i < len(subparts):
            pair = subparts[i] + (subparts[i + 1]
                                  if i + 1 < len(subparts) else "")
            if pair in FIXED:
                out.append(FIXED[pair])
                i += 2
            else:
                out.append(word(subparts[i], not out))
                i += 1
        if out:
            title += ": " + " ".join(out)
    if issue is not None:
        title += f" #{issue}"
    return title


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    prefix = argv[argv.index("--prefix") + 1] if "--prefix" in argv else ""
    ids = parse_range(argv)
    if ids is None:
        sys.exit(__doc__)

    rows = json.loads(run("list", "--fields", "id,title", "--limit", "100000",
                          "--for-machine"))
    plan = [(b["id"], b["title"], prettify(b["title"], prefix))
            for b in rows if b["id"] in ids and is_slug(b["title"])]

    for bid, old, new in plan:
        print(f"  {bid:>5}  {old}\n         -> {new}")
    skipped = sum(1 for b in rows if b["id"] in ids and not is_slug(b["title"]))
    print(f"\n{len(plan)} to fix; {skipped} already have real titles.")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Run post.py next for series + sort fields.")


if __name__ == "__main__":
    main()
