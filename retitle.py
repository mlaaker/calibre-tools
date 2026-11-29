#!/usr/bin/env python3
"""
Replace junk Calibre titles with real titles from your Humble library dump.

PDFs often carry useless embedded metadata ("Layout 1", "Untitled"), so this
matches on BOTH the current title and the underlying FILENAME, trying the most
confident layers first. Every layer requires a UNIQUE result; ambiguous cases
are reported, never guessed.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/retitle.py 297 350
  python3 /config/tools/retitle.py 297 350 --expand mlp=mylittlepony --strip optimized
  python3 /config/tools/retitle.py 297 350 --apply

Options:
  --apply              write the changes
  --expand a=b,c=d     expand abbreviations before matching (mlp=mylittlepony)
  --strip w1,w2        drop noise words before matching (optimized,final,web)
  --clear-author NAME  reset author to Unknown when it equals NAME
  --json PATH          library dump (default /config/tools/humble-library-all.json)
  --min N              shortest key allowed to prefix/suffix match (default 11)
  --only-junk          only replace titles that look machine-generated
                       (ALL CAPS, "Layout 1", "Untitled", under_scored or
                       runtogetherfilenames). Protects good embedded metadata.
  --source DIR         recover ORIGINAL filenames by matching file size against
                       the source folder. Calibre renames files on import to
                       "Title - Author.pdf", so for PDFs with junk embedded
                       metadata this is the only way back to the real name.
"""
import difflib
import json
import os
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"
DEFAULT_JSON = "/config/tools/humble-library-all.json"


def norm(s, expand=(), strip=()):
    # --- token-level cleanup, while separators still exist ---
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\(digital\)|\(second edition\)", "", s)
    s = re.sub(r"[_\-.]+", " ", s)
    s = re.sub(r"\b\d{6,}\b", " ", s)     # ISBNs / long id tokens only
    for w in strip:
        s = re.sub(r"\b" + re.escape(w) + r"\b", " ", s)
    # --- collapse ---
    s = re.sub(r"[^a-z0-9]", "", s)
    for a, b in (("volumeone", "vol1"), ("volume", "vol"),
                 ("issue", ""), ("secondedition", "")):
        s = s.replace(a, b)
    for a, b in expand:
        if s.startswith(a):
            s = b + s[len(a):]
    return s


JUNK = re.compile(r"^(layout\s*\d*|untitled|unknown|cover|document\d*)$", re.I)


def is_junk(t):
    """True when a title looks machine-generated rather than authored."""
    t = (t or "").strip()
    if not t or JUNK.match(t):
        return True
    if "_" in t:
        return True
    letters = [c for c in t if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        return True                      # ALL CAPS
    if " " not in t and len(t) > 12:
        return True                      # runtogetherfilename
    if letters and t == t.lower():
        return True                      # all lowercase: "coda issue1"
    return False


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          capture_output=True, text=True, check=True).stdout


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    jpath = opt("--json", DEFAULT_JSON)
    source = opt("--source")
    minlen = int(opt("--min", 11))
    clear = opt("--clear-author")
    only_junk = "--only-junk" in argv
    expand = [tuple(p.split("=", 1)) for p in (opt("--expand") or "").split(",") if "=" in p]
    strip = [w for w in (opt("--strip") or "").split(",") if w]
    consumed = {jpath, str(minlen), clear, source, opt("--expand"), opt("--strip")}
    pos = [a for a in argv if not a.startswith("--") and a not in consumed]
    if len(pos) != 2:
        sys.exit(__doc__)
    lo, hi = int(pos[0]), int(pos[1])

    index = {}
    for it in json.load(open(jpath))["items"]:
        index.setdefault(norm(it["title"]), it["title"])
    print(f"library dump: {len(index)} unique titles")
    if expand:
        print(f"expanding   : {expand}")
    if strip:
        print(f"stripping   : {strip}")

    bysize = {}
    if source:
        dupe_sizes = set()
        for root, _d, files in os.walk(source):
            if "@eaDir" in root:
                continue
            for fn in files:
                if re.search(r"@Syno|^\.", fn):
                    continue
                try:
                    sz = os.path.getsize(os.path.join(root, fn))
                except OSError:
                    continue
                if sz in bysize:
                    dupe_sizes.add(sz)
                bysize[sz] = os.path.splitext(fn)[0]
        for sz in dupe_sizes:
            bysize.pop(sz, None)          # ambiguous size, refuse to guess
        print(f"source dir  : {len(bysize)} files matchable by size"
              f" ({len(dupe_sizes)} ambiguous)")

    books = [b for b in json.loads(
        run("list", "--fields", "id,title,formats", "--limit", "100000",
            "--for-machine")) if lo <= b["id"] <= hi]

    def lookup(key):
        if not key:
            return None, None
        if key in index:
            return "exact", index[key]
        if len(key) >= minlen:
            for label, test in (("suffix", str.endswith), ("prefix", str.startswith)):
                c = [v for kk, v in index.items() if test(kk, key)]
                if len(c) == 1:
                    return label, c[0]
        return None, None

    hits, misses, protected = [], [], []
    for b in books:
        if only_junk and not is_junk(b["title"]):
            protected.append(b)
            continue
        fmts = b.get("formats") or []
        stem = os.path.splitext(os.path.basename(fmts[0]))[0] if fmts else ""
        if bysize and fmts:
            try:
                stem = bysize.get(os.path.getsize(fmts[0]), stem)
            except OSError:
                pass
        how = new = None
        for src, raw in (("title", b["title"]), ("file", stem)):
            how, new = lookup(norm(raw, expand, strip))
            if new:
                how = f"{src}/{how}"
                break
        if new and new != b["title"]:
            hits.append((b["id"], b["title"], new, how, stem))
        elif not new:
            misses.append((b["id"], b["title"], stem))

    print(f"\n=== {len(hits)} to retitle ===")
    for bid, old, new, how, _s in hits:
        print(f"  {bid:>4} [{how:<12}] {old[:34]:<34} -> {new}")
    if misses:
        print(f"\n=== {len(misses)} unmatched ===")
        keys = list(index)
        for bid, old, stem in misses:
            k = norm(stem or old, expand, strip)
            near = difflib.get_close_matches(k, keys, n=1, cutoff=0.75)
            tip = f"   ? {index[near[0]]}" if near else ""
            print(f"  {bid:>4}  title={old!r}  file={stem!r}{tip}")

    if protected:
        print(f"\n=== {len(protected)} left alone (title already looks good) ===")
        for b in protected:
            print(f"  {b['id']:>4}  {b['title']}")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    for bid, _o, new, _h, _s in hits:
        fields = ["--field", f"title:{new}"]
        if clear:
            cur = json.loads(run("list", "--fields", "id,authors",
                                 "--search", f"id:{bid}", "--for-machine"))
            if cur and cur[0].get("authors", "").strip() == clear:
                fields += ["--field", "authors:Unknown"]
        run("set_metadata", *fields, str(bid))
    print(f"\nUpdated {len(hits)} book(s).")


if __name__ == "__main__":
    main()
