#!/usr/bin/env python3
"""
verify_sources.py — confirm every source file in a backup folder has a
counterpart inside the Calibre library, so the backup can be retired on
evidence rather than elapsed time.

Runs READ-ONLY. Deletes nothing, moves nothing, touches no metadata.

Method
  1. Index every ebook/comic file under the library (size -> paths).
  2. For each source file, look for a library file of the same size.
  3. If one or more match by size, confirm with a fingerprint
     (md5 of first 1 MiB + last 1 MiB + exact size) so an accidental
     size collision can't be reported as "present".
  4. Anything with no fingerprint match is an ORPHAN — it exists only in
     the backup, and is exactly what you'd lose by deleting the folder.

Usage (inside the calibre-web container):
  python3 /config/tools/verify_sources.py
  python3 /config/tools/verify_sources.py "/books/--Already imported"
  python3 /config/tools/verify_sources.py "/books/--Already imported" --fast

  --fast   skip fingerprinting; treat a size match as present.
           Much quicker, slightly less certain. Use for a first look.
"""

import hashlib
import os
import sys
import time

LIBRARY = "/books/Calibre"
DEFAULT_SOURCE = "/books/--Already imported"
REPORT = "/books/orphan-report.txt"

# Formats Calibre would have taken in. Anything else in the source tree is
# reported separately as "not a book" rather than counted as a loss.
BOOK_EXT = {
    "epub", "epub3", "pdf", "cbz", "cbr", "cb7", "mobi", "azw", "azw3",
    "lit", "pdb", "prc", "fb2", "djvu", "rtf", "txt", "htmlz", "docx",
    "doc", "odt", "lrf", "snb", "tcr", "rb", "chm",
}

SKIP_DIRS = {"@eaDir", "#recycle", ".caltrash", ".DS_Store"}
SKIP_NAMES = {"metadata.opf", "cover.jpg", "metadata.db", ".DS_Store"}

CHUNK = 1024 * 1024  # 1 MiB from each end


def walk(root):
    """Yield (path, size) for candidate files, skipping system clutter."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name in SKIP_NAMES or name.startswith("._"):
                continue
            path = os.path.join(dirpath, name)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            if size == 0:
                continue
            yield path, size


def ext_of(path):
    return path.rsplit(".", 1)[-1].lower() if "." in path else ""


def fingerprint(path, size, cache={}):
    """md5 of head + tail + size. Cached per path."""
    if path in cache:
        return cache[path]
    h = hashlib.md5()
    h.update(str(size).encode())
    try:
        with open(path, "rb") as f:
            h.update(f.read(CHUNK))
            if size > CHUNK * 2:
                f.seek(-CHUNK, os.SEEK_END)
                h.update(f.read(CHUNK))
    except OSError as e:
        cache[path] = None
        return None
    fp = h.hexdigest()
    cache[path] = fp
    return fp


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fast = "--fast" in sys.argv
    source = args[0] if args else DEFAULT_SOURCE

    if not os.path.isdir(source):
        sys.exit(f"source folder not found: {source}\n"
                 f"pass the exact path as the first argument")
    if not os.path.isdir(LIBRARY):
        sys.exit(f"library not found: {LIBRARY}")

    print(f"source  : {source}")
    print(f"library : {LIBRARY}")
    print(f"mode    : {'size only (--fast)' if fast else 'size + fingerprint'}")
    print()

    # ---- 1. index the library by size -------------------------------------
    print("indexing library ...", flush=True)
    by_size = {}
    lib_n = 0
    for path, size in walk(LIBRARY):
        if ext_of(path) not in BOOK_EXT:
            continue
        by_size.setdefault(size, []).append(path)
        lib_n += 1
        if lib_n % 2000 == 0:
            print(f"  {lib_n} library files", flush=True)
    print(f"  {lib_n} library files indexed "
          f"({len(by_size)} distinct sizes)\n", flush=True)

    # ---- 2. check each source file ----------------------------------------
    print("checking source files ...", flush=True)
    matched = 0
    orphans = []       # (path, size)
    nonbook = []       # (path, size)
    scanned = 0
    started = time.time()

    for path, size in walk(source):
        if ext_of(path) not in BOOK_EXT:
            nonbook.append((path, size))
            continue

        scanned += 1
        if scanned % 500 == 0:
            mins = (time.time() - started) / 60
            print(f"  {scanned} checked, {len(orphans)} orphans so far "
                  f"({mins:.1f} min)", flush=True)

        candidates = by_size.get(size)
        if not candidates:
            orphans.append((path, size))
            continue

        if fast:
            matched += 1
            continue

        src_fp = fingerprint(path, size)
        if src_fp is None:
            orphans.append((path, size))      # unreadable: treat as at risk
            continue

        if any(fingerprint(c, size) == src_fp for c in candidates):
            matched += 1
        else:
            orphans.append((path, size))

    # ---- 3. report ---------------------------------------------------------
    orphan_bytes = sum(s for _, s in orphans)
    nonbook_bytes = sum(s for _, s in nonbook)
    mins = (time.time() - started) / 60

    lines = []
    lines.append(f"source  : {source}")
    lines.append(f"library : {LIBRARY}")
    lines.append(f"mode    : {'size only (--fast)' if fast else 'size + fingerprint'}")
    lines.append("")
    lines.append(f"book files in source : {scanned}")
    lines.append(f"found in library     : {matched}")
    lines.append(f"ORPHANS              : {len(orphans)}  "
                 f"({orphan_bytes / 2**30:.1f} GB)")
    lines.append(f"non-book files       : {len(nonbook)}  "
                 f"({nonbook_bytes / 2**30:.1f} GB)  [zips, art, extras]")
    lines.append("")

    if orphans:
        lines.append("=== ORPHANS — in the backup, NOT in the library ===")
        for path, size in sorted(orphans, key=lambda x: -x[1]):
            lines.append(f"{size / 2**20:10.1f} MB  {path}")
        lines.append("")

    if nonbook:
        lines.append("=== non-book files (never imported by design) ===")
        for path, size in sorted(nonbook, key=lambda x: -x[1])[:200]:
            lines.append(f"{size / 2**20:10.1f} MB  {path}")
        if len(nonbook) > 200:
            lines.append(f"... and {len(nonbook) - 200} more")
        lines.append("")

    text = "\n".join(lines)
    try:
        with open(REPORT, "w") as f:
            f.write(text)
        wrote = REPORT
    except OSError:
        wrote = None

    print()
    print(text if len(orphans) <= 40 else "\n".join(lines[:12]))
    print(f"finished in {mins:.1f} min")
    if wrote:
        print(f"full report: {wrote}")

    if not orphans:
        print("\nCLEAN — every book file in the backup exists in the library.")
    else:
        print(f"\n{len(orphans)} orphan(s) — review before deleting the backup.")


if __name__ == "__main__":
    main()
