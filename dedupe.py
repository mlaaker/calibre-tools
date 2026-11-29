#!/usr/bin/env python3
"""
Resolve duplicate Calibre records, preserving every distinct FILE.

For each cluster of same-title records it picks one keeper, then for every
format on the other records:

  keeper lacks that format      -> add_format onto the keeper (real merge)
  keeper has an identical file  -> nothing; the copy is redundant
  keeper has a DIFFERENT file   -> copy it into the keeper's directory
                                   untracked, so the bytes survive but
                                   Calibre-Web still links only one

Tags from every record are unioned onto the keeper, then the duplicate
records are removed.

"Identical" = same byte size AND same hash of the first and last 1 MB. That
avoids hashing multi-gigabyte scans in full while being conclusive in
practice.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/dedupe.py
  python3 /config/tools/dedupe.py --keep 147,152
  python3 /config/tools/dedupe.py --keep 147,152 --apply

Options:
  --keep A,B     force these ids to win their cluster
  --tag T        only clusters touching tag T
  --apply        write the changes
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

LIBRARY = "/books/Calibre"
CHUNK = 1024 * 1024


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


JUNK_TITLES = {"untitled", "untitledbook", "layout1", "cover", "unknown",
               "document1", "book1", "newdocument"}


def norm(s):
    s = (s or "").lower().replace("&", " and ")
    # drop only edition/printing parentheticals - a parenthetical that names a
    # different WORK ("(Graphic Novel)", "(Netflix Edition)") must be kept, or
    # an adaptation collapses onto the prose original
    s = re.sub(r"\((?:[^)]*\b(?:first|second|third|fourth|fifth|new|revised|"
               r"reprint|printing|hc|tp|tpb)\b[^)]*)\)", " ", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    for a, b in (("volumeone", "vol1"), ("volume", "vol"), ("issue", ""),
                 ("secondedition", ""), ("deluxeedition", "")):
        s = s.replace(a, b)
    # "2nd edition" / "3rd edition" printings are the same work
    s = re.sub(r"\d(?:st|nd|rd|th)edition", "", s)
    # "vol05" and "vol5" are the same volume
    s = re.sub(r"(vol)0+(\d)", r"\1\2", s)
    return re.sub(r"^the", "", s)


def taglist(b):
    raw = b.get("tags") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    return [t.strip() for t in raw if t.strip()]


def ext(p):
    return os.path.splitext(p)[1].lstrip(".").lower()


def sig(path):
    """(size, hash of head+tail) - cheap but conclusive in practice."""
    size = os.path.getsize(path)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read(CHUNK))
        if size > CHUNK * 2:
            fh.seek(-CHUNK, os.SEEK_END)
            h.update(fh.read(CHUNK))
    return size, h.hexdigest()


def richness(b):
    return sum(1 for k in ("authors", "publisher", "series", "comments")
               if (b.get(k) or "").strip() and b.get(k) != "Unknown")


def mb(n):
    return f"{n / 1048576:.0f} MB"


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    forced = {int(x) for x in opt("--keep").split(",") if x.strip()}
    only_tag = opt("--tag")

    rows = json.loads(run("list", "--fields",
                          "id,title,authors,publisher,series,comments,tags,formats",
                          "--limit", "100000", "--for-machine"))
    clusters = {}
    for b in rows:
        key = norm(b["title"])
        if not key or key in JUNK_TITLES:
            continue          # placeholder titles are not evidence of a match
        clusters.setdefault(key, []).append(b)
    dupes = [(k, v) for k, v in clusters.items() if k and len(v) > 1]
    if only_tag:
        dupes = [(k, v) for k, v in dupes
                 if any(only_tag in taglist(b) for b in v)]
    dupes.sort(key=lambda kv: kv[1][0]["title"].lower())

    adds, stashes, drops, tagups = [], [], [], []
    print(f"{len(rows)} scanned; {len(dupes)} cluster(s)\n")

    for _k, group in dupes:
        group.sort(key=lambda b: (b["id"] not in forced, -richness(b),
                                  -len(b.get("formats") or []), b["id"]))
        keep = group[0]
        kdir = os.path.dirname((keep.get("formats") or [""])[0])
        kmap = {ext(f): f for f in (keep.get("formats") or [])}
        print(f"  {keep['title']}")
        print(f"    KEEP  {keep['id']:>4}  "
              f"[{','.join(sorted(kmap)) or '-'}]  {', '.join(taglist(keep))}")
        for b in group[1:]:
            print(f"    dup   {b['id']:>4}  "
                  f"[{','.join(sorted({ext(f) for f in b.get('formats') or []}))}]"
                  f"  {', '.join(taglist(b))}")
            for f in b.get("formats") or []:
                e = ext(f)
                if e not in kmap:
                    adds.append((keep["id"], f))
                    print(f"          + {e} has no counterpart -> attach")
                    continue
                try:
                    same = sig(f) == sig(kmap[e])
                except OSError as err:
                    print(f"          ! cannot read {f}: {err}")
                    continue
                if same:
                    print(f"          = {e} identical ({mb(os.path.getsize(f))})"
                          f" -> redundant")
                else:
                    stashes.append((f, kdir, b["id"]))
                    print(f"          ~ {e} DIFFERS "
                          f"({mb(os.path.getsize(f))} vs "
                          f"{mb(os.path.getsize(kmap[e]))}) -> stash alongside")
            drops.append(b["id"])
        union = list(dict.fromkeys(t for b in group for t in taglist(b)))
        missing = [t for t in union if t not in taglist(keep)]
        if missing:
            tagups.append((keep["id"], union))
            print(f"          tags += {', '.join(missing)}")
        print()

    print(f"attach {len(adds)} format(s); stash {len(stashes)} file(s); "
          f"retag {len(tagups)}; remove {len(drops)} record(s)")
    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    for bid, path in adds:
        run("add_format", str(bid), path)
    for src, dest_dir, from_id in stashes:
        base, e = os.path.splitext(os.path.basename(src))
        dest = os.path.join(dest_dir, f"{base}_alt{from_id}{e}")
        shutil.copy2(src, dest)
        print("stashed", dest)
    for bid, union in tagups:
        run("set_metadata", "--field", "tags:" + ",".join(union), str(bid))
    if drops:
        run("remove", ",".join(str(d) for d in drops))
    print(f"\nDone. Removed {len(drops)} record(s).")


if __name__ == "__main__":
    main()
