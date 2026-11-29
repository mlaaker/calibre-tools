#!/usr/bin/env python3
"""
Import a Humble Bundle folder into Calibre, keeping multiple formats of the
same book on ONE record.

Files sharing a basename (bone.epub / bone.pdf) become one Calibre book with
both formats attached. The format with the best embedded metadata is added
first so Calibre reads title/author/publisher from it; the rest are attached
with `calibredb add_format`.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/import_bundle.py "/books/Humble Bundle Peanuts"
  python3 /config/tools/import_bundle.py "/books/Humble Bundle Peanuts" --apply

Options:
  --apply          actually import
  --type X         value for the #media_type column (default Comic)
  --tag "..."      collection tag (default: the folder name)
  --limit N        only process the first N groups (for a cautious first run)
  --allow-dupes    pass --duplicates to calibredb. Needed when many files share
                   a junk embedded title ("Layout 1", "Untitled"), which makes
                   Calibre's title+author duplicate check collapse them.
  --strip w1,w2    noise substrings dropped from the grouping key
                   (optimized,compressed) so alternates merge into one book
  --expand a=b     token expansion for the grouping key (rid=robotsindisguise)
  --keep-dupe-titles  do NOT fall back to the filename when two books in the
                   same import end up with the SAME embedded title. By default
                   the filename wins, because a PDF whose metadata says only
                   "Week 01" is useless next to three others saying the same.
  --no-companions  do NOT copy companion archives (a foo.zip beside foo.epub,
                   usually the book's source code) into the book's folder.
                   By default they are copied in untracked, so Calibre-Web
                   does not list them as a format but the file is kept.
  --no-edition     do NOT append an edition number found in the filename to
                   the title. By default "foo6thedition.epub" / "foo5e.epub"
                   become "... , 6th Edition" / "... , 5th Edition" so that
                   different editions of one book stay distinguishable.
  --top-only       do NOT descend into subdirectories; import only the loose
                   files sitting directly in the folder(s) given
  --skip-dirs a,b  subdirectory names to ignore entirely (default: old,archive,
                   backup) - bundles sometimes keep superseded downloads there
  --prefer-smaller when one book has two files of the same format, LINK the
                   smaller one (e.g. the "optimized" PDF rather than a 2 GB scan)
  --series         derive series + series_index from each final title
                   ("Foo, Vol. 3" -> series Foo, index 3; "Foo #3" likewise).
                   Run this AFTER retitle.py/volfix.py, via --series-only.
  --series-only    skip importing; just do the --series pass over --range
  --range A-B      id range for --series-only (e.g. 339-398)
  --publisher NAME set publisher on every book touched
  --stash          copy the non-linked alternates into the book's library
                   folder anyway. They are kept on disk but Calibre does not
                   track them, so Calibre-Web will not offer them for download.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

LIBRARY = "/books/Calibre"

# Preference order: earlier = richer embedded metadata, so add it first.
PREFERRED = ["epub", "azw3", "azw", "mobi", "pdf", "cbz", "cbr"]

# Real ebook formats we will attach.
KNOWN = set(PREFERRED) | {"txt", "rtf", "djvu", "fb2", "htmlz", "epub3",
                          "lit", "pdb", "prc"}

# Never treat these as books.
SKIP_NAME = re.compile(r"@Syno|^\.DS_Store$|^wget-log|^\._", re.I)
SKIP_EXT = {"1", "2", "log", "part", "tmp", "ds_store"}


def run(*args):
    return subprocess.run(["calibredb", *args, "--with-library", LIBRARY],
                          capture_output=True, text=True)


_CHUNK = 1024 * 1024


def sig(path):
    """(size, hash of first+last 1 MB) - cheap identity check."""
    size = os.path.getsize(path)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read(_CHUNK))
        if size > _CHUNK * 2:
            fh.seek(-_CHUNK, os.SEEK_END)
            h.update(fh.read(_CHUNK))
    return size, h.hexdigest()


EDITION_RE = [re.compile(r"(\d+)(?:st|nd|rd|th)?edition\b"),
              re.compile(r"(\d+)e$")]

def ordinal(n):
    if n % 100 in (11, 12, 13):
        return f"{n}th"
    return f"{n}" + {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def edition_of(stem):
    """Edition number encoded in a filename, or None."""
    key = re.sub(r"[^a-z0-9]", "", stem.lower())
    for r in EDITION_RE:
        m = r.search(key)
        if m:
            n = int(m.group(1))
            if 1 < n < 30:            # sane edition range
                return n
    return None


def has_edition(title, n):
    t = (title or "").lower()
    return "edition" in t or re.search(rf"\b{n}(st|nd|rd|th)\b", t) is not None


def gkey(stem, expand=(), strip=()):
    """Normalised grouping key: alternate encodings of one book collapse here."""
    s = re.sub(r"\.\d+$", "", stem)          # foo.1 -> foo (download dupes)
    s = re.sub(r"[_\-.]+", " ", s.lower())
    s = re.sub(r"\d{6,}", " ", s)           # ISBN / asset ids, glued or not
    toks = [dict(expand).get(t, t) for t in s.split()]
    s = re.sub(r"[^a-z0-9]", "", "".join(toks))
    for w in strip:
        s = s.replace(w, "")
    return s


SKIP_DIRS = {"old", "archive", "backup", "originals", "@eadir"}


# archives and companion documents: kept with their book, never a format
ARCHIVE = {"zip", "rar", "7z", "gz", "tgz",
           "pptx", "ppt", "docx", "doc", "xlsx", "key"}


def collect(folder, expand=(), strip=(), smaller=False, skip_dirs=None,
            top_only=False):
    """Return (groups, oddities, dropped, companions)."""
    groups, odd, companions = {}, [], {}
    skip = {d.lower() for d in (skip_dirs or SKIP_DIRS)}
    base = os.path.abspath(folder)
    for root, dirs, files in os.walk(folder):
        dirs[:] = [] if top_only else [d for d in dirs if d.lower() not in skip]
        # only test components BELOW the bundle folder, so a bundle that is
        # itself called "old" (or lives under one) is not skipped
        rel = os.path.relpath(os.path.abspath(root), base)
        if rel != "." and any(p.lower() in skip for p in rel.split(os.sep)):
            continue
        for fn in files:
            if SKIP_NAME.search(fn):
                continue
            stem, _, ext = fn.rpartition(".")
            ext = ext.lower()
            if not stem or ext in SKIP_EXT:
                continue
            path = os.path.join(root, fn)
            key = gkey(stem, expand, strip)
            if ext in ARCHIVE:
                companions.setdefault(key, []).append(path)
                continue
            if ext not in KNOWN:
                odd.append(path)
                continue
            groups.setdefault(key, []).append(path)

    dropped = {}
    for k in groups:
        groups[k].sort(key=lambda p: (
            PREFERRED.index(p.rpartition(".")[2].lower())
            if p.rpartition(".")[2].lower() in PREFERRED else 99,
            os.path.getsize(p) if smaller else -os.path.getsize(p)))
        seen, keep = {}, []
        for p in groups[k]:
            e = p.rpartition(".")[2].lower()
            if e in seen:
                dropped.setdefault(k, []).append((p, seen[e]))
            else:
                seen[e] = p
                keep.append(p)
        groups[k] = keep

    # an archive with no matching book is just an archive
    for k in [k for k in companions if k not in groups]:
        odd.extend(companions.pop(k))
    return groups, odd, dropped, companions


# tolerate a trailing "(Second Edition)" and/or a per-volume subtitle
# ("Kill Shakespeare, Vol. 1: A Sea of Troubles" -> series "Kill Shakespeare")
_TAIL = r"(?:\s*[:(\u2013\u2014-].*)?\s*$"

_WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
            "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
            "twelve": 12}
SERIES_RE = [re.compile(r"^(.*?)[,:]\s*(?:Omnibus|Saga)\s+Vol\.\s*(\d+)" + _TAIL),
             re.compile(r"^(.*?)[,:]\s*Vol\.\s*(\d+)" + _TAIL),
             re.compile(r"^(.*?)[,:]\s*Book\s+(\d+|" + "|".join(_WORDNUM)
                        + r")\b" + _TAIL, re.I),
             re.compile(r"^(.*?),?\s*(\d+)\s+of\s+\d+" + _TAIL),  # "Witches, 1 of 4"
             re.compile(r"^(.*?)[,:]?\s*Issue\s+(\d+)" + _TAIL, re.I),  # "..., Issue 21"
             re.compile(r"^(.*?)\s*#(\d+)" + _TAIL)]


def parse_ids(argv):
    """
    Same id syntax as the other tools:
        --range 1200-1300     --ids 1200,1400-1410     1200 1300
    Returns a set of ids.
    """
    spec = ""
    for flag in ("--range", "--ids"):
        if flag in argv:
            spec = argv[argv.index(flag) + 1]
            break
    if not spec:
        pos, skip = [], False
        VALUE = {"--range", "--ids", "--publisher", "--tag", "--type",
                 "--strip", "--expand", "--limit", "--skip-dirs"}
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


def apply_series(ids, publisher, apply_):
    """Set series/series_index (and optionally publisher) from final titles."""
    rows = json.loads(run("list", "--fields", "id,title", "--limit", "100000",
                          "--for-machine").stdout)
    rows = [b for b in rows if b["id"] in ids]
    plan = []
    for b in rows:
        hit = next((m for r in SERIES_RE for m in [r.match(b["title"])] if m), None)
        idx = hit.group(2) if hit else None
        if idx and idx.lower() in _WORDNUM:      # "Book Three" -> 3
            idx = str(_WORDNUM[idx.lower()])
        plan.append((b["id"], b["title"],
                     hit.group(1).strip() if hit else None, idx))
    named = [p for p in plan if p[2]]
    print(f"{len(rows)} book(s); {len(named)} with a detectable series")
    for bid, title, ser, idx in plan:
        print(f"  {bid:>4}  {title}\n        "
              + (f"-> {ser} ({idx})" if ser else "-> (no series)"))
    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return
    for bid, _t, ser, idx in plan:
        f = []
        if publisher:
            f += ["--field", f"publisher:{publisher}"]
        if ser:
            f += ["--field", f"series:{ser}", "--field", f"series_index:{idx}"]
        if f:
            run("set_metadata", *f, str(bid))
    print(f"\nApplied to {len(plan)} book(s).")


VALUE_FLAGS = {"--type", "--tag", "--limit", "--strip", "--expand",
               "--skip-dirs", "--publisher", "--range"}


def positionals(argv):
    """Everything that is not a flag or a flag's value."""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a.startswith("--"):
            skip = a in VALUE_FLAGS
            continue
        out.append(a)
    return out


def main():
    argv = sys.argv[1:]
    _o = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    publisher = _o("--publisher")

    # --series-only takes no folder argument
    if "--series-only" in argv:
        ids = parse_ids(argv)
        if not ids:
            sys.exit("--series-only needs ids: --range A-B, --ids "
                     "1,5-9, or positional \"A B\"")
        apply_series(ids, publisher, apply_)
        return

    folders = [f.rstrip("/") for f in positionals(argv)]
    if not folders:
        sys.exit('usage: import_bundle.py "/books/<folder>" ["/books/<more>"] '
                 '[--apply] [--type Comic|Book] [--tag "..."] [--limit N]\n'
                 '       import_bundle.py --series-only --range A-B [--apply]\n'
                 '       (--ids 1,5-9 and positional "A B" also work)\n'
                 '\nSeveral folders are grouped TOGETHER, so the same book in\n'
                 'two bundles becomes one record with the formats of both.')
    folder = folders[0]
    mtype = _o("--type") or "Comic"
    tag = _o("--tag") or os.path.basename(folder)
    limit = int(_o("--limit")) if "--limit" in argv else None
    dupes_ok = "--allow-dupes" in argv
    smaller = "--prefer-smaller" in argv
    stash = "--stash" in argv
    top_only = "--top-only" in argv
    do_companions = "--no-companions" not in argv
    fix_dupe_titles = "--keep-dupe-titles" not in argv
    do_edition = "--no-edition" not in argv
    expand = [tuple(x.split("=", 1)) for x in _o("--expand").split(",") if "=" in x]
    strip = [w for w in _o("--strip").split(",") if w]

    if not os.path.isdir(folder):
        sys.exit(f"not a directory: {folder}")

    skip_dirs = [d for d in _o("--skip-dirs").split(",") if d] or None
    groups, odd, dropped, companions = {}, [], {}, {}
    for f in folders:
        if not os.path.isdir(f):
            sys.exit(f"not a directory: {f}")
        g, o, d, c = collect(f, expand, strip, smaller, skip_dirs, top_only)
        for k, v in g.items():
            groups.setdefault(k, []).extend(v)
        odd.extend(o)
        for k, v in d.items():
            dropped.setdefault(k, []).extend(v)
        for k, v in c.items():
            companions.setdefault(k, []).extend(v)
    # a book present in two folders now has both folders' files: re-apply the
    # one-file-per-format rule across the combined set
    for k, paths in groups.items():
        paths.sort(key=lambda p: (
            PREFERRED.index(p.rpartition(".")[2].lower())
            if p.rpartition(".")[2].lower() in PREFERRED else 99,
            os.path.getsize(p) if smaller else -os.path.getsize(p)))
        seen, keep = {}, []
        for p in paths:
            e = p.rpartition(".")[2].lower()
            if e in seen:
                try:
                    same = sig(p) == sig(seen[e])
                except OSError:
                    same = False
                if same:
                    continue          # identical copy in the other folder
                if (p, seen[e]) not in dropped.get(k, []):
                    dropped.setdefault(k, []).append((p, seen[e]))
            else:
                seen[e] = p
                keep.append(p)
        groups[k] = keep

    names = sorted(groups)
    if limit:
        names = names[:limit]

    multi = sum(1 for n in names if len(groups[n]) > 1)
    for f in folders:
        print(f"folder : {f}" + ("  (top level only)" if top_only else ""))
    print(f"tag    : {tag}")
    print(f"type   : {mtype}")
    print(f"books  : {len(names)}  ({multi} with more than one format)")
    if dupes_ok:
        print("dupes  : --duplicates ON (nothing will be skipped)")
    if odd:
        print(f"\n=== {len(odd)} file(s) skipped (archive / unknown format) ===")
        for p in odd:
            print("   ", os.path.basename(p))
    flat = [x for v in dropped.values() for x in v]
    if flat:
        mb = lambda p: os.path.getsize(p) / 1048576
        print(f"\n=== {len(flat)} alternate file(s) not linked ===")
        print(f"    (same format twice; the {'smaller' if smaller else 'larger'}"
              f" copy is linked"
              + (", the other is copied into the book folder untracked)"
                 if stash else ", the other is skipped)"))
        for p, kept in flat:
            print(f"    link  {os.path.basename(kept)} ({mb(kept):.0f} MB)")
            print(f"    {'stash' if stash else 'skip '} "
                  f"{os.path.basename(p)} ({mb(p):.0f} MB)")

    print("\n=== plan ===")
    for n in names:
        exts = [p.rpartition(".")[2].lower() for p in groups[n]]
        label = os.path.splitext(os.path.basename(groups[n][0]))[0]
        ed = edition_of(label) if do_edition else None
        comp = len(companions.get(n, [])) if do_companions else 0
        print(f"  {label}\n        {exts[0]:<5} + "
              f"{','.join(exts[1:]) or '-'}"
              + (f"   [ed. {ordinal(ed)}]" if ed else "")
              + (f"   [+{comp} companion]" if comp else ""))

    if not apply_:
        print("\nDry run. Re-run with --apply to import.")
        return

    added = dupes = failed = 0
    seen_titles = {}          # embedded title -> (bid, source filename stem)
    imported_ids = []
    for i, n in enumerate(names, 1):
        paths = groups[n]
        r = run("add", *(["--duplicates"] if dupes_ok else []), paths[0])
        m = re.search(r"Added book ids:\s*(\d+)", r.stdout)
        if not m:
            if "already exist" in (r.stdout + r.stderr):
                dupes += 1
                print(f"  [{i}/{len(names)}] dup   {n}")
            else:
                failed += 1
                print(f"  [{i}/{len(names)}] FAIL  {n}: "
                      f"{(r.stderr or r.stdout).strip()[:120]}")
            continue
        bid = m.group(1)
        for extra in paths[1:]:
            run("add_format", bid, extra)
        fields = ["--field", f"tags:{tag}", "--field", f"#media_type:{mtype}"]
        if publisher:
            fields += ["--field", f"publisher:{publisher}"]
        ed = edition_of(os.path.splitext(os.path.basename(paths[0]))[0]) \
            if do_edition else None
        if ed:
            try:
                cur = json.loads(run("list", "--fields", "id,title",
                                     "--search", f"id:{bid}",
                                     "--for-machine").stdout)[0]["title"]
                if not has_edition(cur, ed):
                    fields += ["--field",
                               f"title:{cur}, {ordinal(ed)} Edition"]
                    print(f"       title += {ordinal(ed)} Edition")
            except Exception as e:
                print(f"       edition check failed for {bid}: {e}")
        run("set_metadata", *fields, bid)
        if stash and n in dropped:
            try:
                rec = json.loads(run("list", "--fields", "id,formats",
                                     "--search", f"id:{bid}", "--for-machine").stdout)
                bookdir = os.path.dirname(rec[0]["formats"][0])
                for src, _kept in dropped[n]:
                    shutil.copy2(src, os.path.join(bookdir,
                                                   os.path.basename(src)))
            except Exception as e:
                print(f"       stash failed for {bid}: {e}")
        added += 1
        imported_ids.append(int(bid))
        print(f"  [{i}/{len(names)}] id {bid:<5} {n}  "
              f"(+{len(paths) - 1} format(s))")

        if fix_dupe_titles:
            stem = os.path.splitext(os.path.basename(paths[0]))[0]
            try:
                cur = json.loads(run("list", "--fields", "id,title",
                                     "--search", f"id:{bid}",
                                     "--for-machine").stdout)[0]["title"]
            except Exception:
                cur = None
            if cur:
                prev = seen_titles.get(cur)
                if prev and prev[0] != bid:
                    # same embedded title as an earlier book: filenames differ,
                    # so use them for BOTH records
                    run("set_metadata", "--field", f"title:{prev[1]}",
                        str(prev[0]))
                    run("set_metadata", "--field", f"title:{stem}", str(bid))
                    print(f"         title clash with id {prev[0]} - "
                          f"using filenames for both")
                else:
                    seen_titles[cur] = (bid, stem)
        if do_companions and companions.get(n):
            try:
                rec = json.loads(run("list", "--fields", "id,formats",
                                     "--search", f"id:{bid}",
                                     "--for-machine").stdout)
                bookdir = os.path.dirname(rec[0]["formats"][0])
                for c in companions[n]:
                    shutil.copy2(c, os.path.join(bookdir,
                                                 os.path.basename(c)))
                    print(f"         + companion {os.path.basename(c)}")
            except Exception as e:
                print(f"         companion copy failed for {bid}: {e}")

    print(f"\nadded {added}, duplicates {dupes}, failed {failed}")

    if added and imported_ids:
        lo, hi = min(imported_ids), max(imported_ids)
        print(f"\n=== imported: ids {lo}-{hi} ===")
        try:
            rows = json.loads(run("list", "--fields", "id,title,series,authors",
                                  "--search", f"id:>={lo} and id:<={hi}",
                                  "--limit", "100000",
                                  "--for-machine").stdout)
            for b in sorted(rows, key=lambda r: r["id"]):
                ser = b.get("series")
                a = b.get("authors")
                if isinstance(a, list):
                    a = " & ".join(a)
                print(f"  {b['id']:>5}  {b['title']}")
                extra = []
                if ser:
                    extra.append(f"series: {ser}")
                if a and a != "Unknown":
                    extra.append(f"by {a}")
                if extra:
                    print(f"         {'  |  '.join(extra)}")
        except Exception as e:
            print(f"  (could not list imported books: {e})")

    if added:
        print("\nRestart calibre-web, verify in the web UI, THEN delete the "
              "source folder.")


if __name__ == "__main__":
    main()
