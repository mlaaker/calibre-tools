#!/usr/bin/env python3
"""
Find duplicate books across the whole Calibre library.

Groups records whose titles match after normalisation (punctuation, case,
"Vol."/"Volume", leading "The"). Reports each cluster with its formats, tags
and sizes so you can decide what to keep.

With --emit it prints a ready-to-run merge.py command that keeps the record
with the most formats, moves the others' formats onto it, and unions the tags
(so a book you got in three bundles keeps all three bundle tags).

Runs INSIDE the calibre-web container. Read-only unless you run what it emits.

  python3 /config/tools/dupes.py
  python3 /config/tools/dupes.py --tag "Humble Bundle 2017 Image at 25"
  python3 /config/tools/dupes.py --emit

Options:
  --tag T      only consider books carrying tag T (plus their duplicates
               anywhere in the library) - useful right after an import
  --emit       print merge.py + addtag.py commands for the clusters
  --min N      ignore clusters smaller than N (default 2)
"""
import json
import os
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"\(.*?\)", " ", s)              # drop parentheticals
    s = re.sub(r"[^a-z0-9]", "", s)
    for a, b in (("volumeone", "vol1"), ("volume", "vol"), ("issue", ""),
                 ("secondedition", ""), ("deluxeedition", "")):
        s = s.replace(a, b)
    s = re.sub(r"^the", "", s)
    return s


def taglist(b):
    raw = b.get("tags") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    return [t.strip() for t in raw if t.strip()]


def fmts(b):
    return sorted({os.path.splitext(f)[1].lstrip(".").lower()
                   for f in (b.get("formats") or [])})


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    emit = "--emit" in argv
    minsize = int(opt("--min") or 2)
    only_tag = opt("--tag")

    rows = json.loads(run("list", "--fields", "id,title,authors,tags,formats",
                          "--limit", "100000", "--for-machine"))
    clusters = {}
    for b in rows:
        clusters.setdefault(norm(b["title"]), []).append(b)

    dupes = [(k, v) for k, v in clusters.items() if len(v) >= minsize and k]
    if only_tag:
        dupes = [(k, v) for k, v in dupes
                 if any(only_tag in taglist(b) for b in v)]
    dupes.sort(key=lambda kv: kv[1][0]["title"].lower())

    print(f"{len(rows)} book(s) scanned; {len(dupes)} duplicate cluster(s)\n")
    merge_pairs, tag_cmds = [], []
    for _key, group in dupes:
        group.sort(key=lambda b: (-len(fmts(b)), b["id"]))
        keep = group[0]
        others = group[1:]
        print(f"  {keep['title']}")
        for b in group:
            mark = "KEEP " if b is keep else "merge"
            print(f"    {mark} {b['id']:>4}  [{','.join(fmts(b)) or '-'}]"
                  f"  {', '.join(taglist(b)) or '(no tags)'}")
        union = list(dict.fromkeys(
            [t for b in group for t in taglist(b)]))
        missing = [t for t in union if t not in taglist(keep)]
        for b in others:
            merge_pairs.append(f"{keep['id']}:{b['id']}")
        if missing:
            tag_cmds.append((keep["id"], missing))
        print()

    if not emit or not dupes:
        if dupes and not emit:
            print("Re-run with --emit to get the commands.")
        return

    print("=" * 60)
    print("# 1. union the tags onto the record being kept")
    for bid, missing in tag_cmds:
        tags = ",".join(missing)
        print(f'python3 /config/tools/addtag.py --tag "{tags}" '
              f"--range {bid}-{bid} --apply")
    print("\n# 2. move formats across and remove the duplicates")
    print("python3 /config/tools/merge.py --pairs "
          + ",".join(merge_pairs) + " --apply")
    print("=" * 60)
    print("# review both before running; merge.py refuses format clashes")


if __name__ == "__main__":
    main()
