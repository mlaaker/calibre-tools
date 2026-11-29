#!/usr/bin/env python3
"""
Fold individual issues into their collected edition.

Calibre-Web ends up showing ONLY the collected volume (easier to read, and
what reading trackers list), while the individual issue files are copied into
the collection's directory untracked, so nothing is thrown away.

  keeper   the collected edition - stays in the library
  issues   individual issue records - files stashed, records removed
           their tags are unioned onto the keeper first

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/collect.py --keep 534 --issues 530,531,532,533
  python3 /config/tools/collect.py --keep 534 --issues 530-533 --apply

Options:
  --keep ID        the collected edition to retain
  --issues LIST    ids to fold in; accepts 1,2,3 and 1-4 ranges
  --subdir NAME    put stashed files in a subfolder (default: issues)
  --apply          write the changes
"""
import json
import os
import re
import shutil
import subprocess
import sys

LIBRARY = "/books/Calibre"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def taglist(b):
    raw = b.get("tags") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    return [t.strip() for t in raw if t.strip()]


def expand(spec):
    out = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(chunk))
    return out


def safe(name):
    return re.sub(r'[/\\:*?"<>|]', "_", name).strip()


def mb(n):
    return f"{n / 1048576:.1f} MB"


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    subdir = opt("--subdir") or "issues"
    keep_id = opt("--keep")
    issue_spec = opt("--issues")
    if not keep_id or not issue_spec:
        sys.exit(__doc__)
    keep_id = int(keep_id)
    issue_ids = expand(issue_spec)

    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,tags,formats", "--limit", "100000",
            "--for-machine"))}
    keep = rows.get(keep_id)
    if not keep:
        sys.exit(f"keeper id {keep_id} not found")
    kdir = os.path.dirname((keep.get("formats") or [""])[0])
    if not kdir:
        sys.exit(f"keeper {keep_id} has no files; refusing")

    print(f"KEEP  {keep_id}  {keep['title']}")
    print(f"      dir: {kdir}")
    print(f"      stash into: {os.path.join(kdir, subdir)}/\n")

    plan, union, missing = [], list(taglist(keep)), []
    for iid in issue_ids:
        b = rows.get(iid)
        if not b:
            print(f"  !! {iid} not found - skipping")
            continue
        if iid == keep_id:
            print(f"  !! {iid} is the keeper - skipping")
            continue
        print(f"  fold {iid}  {b['title']}")
        for f in b.get("formats") or []:
            dest = os.path.join(kdir, subdir,
                                safe(b["title"]) + os.path.splitext(f)[1])
            n = 1
            while dest in [p[1] for p in plan]:
                stem, e = os.path.splitext(dest)
                dest, n = f"{stem}_{n}{e}", n + 1
            try:
                size = mb(os.path.getsize(f))
            except OSError:
                size = "?"
            plan.append((f, dest, iid))
            print(f"         {os.path.basename(dest)}  ({size})")
        for t in taglist(b):
            if t not in union:
                union.append(t)
                missing.append(t)

    if missing:
        print(f"\n  tags on {keep_id} += {', '.join(missing)}")
    folded = sorted({p[2] for p in plan})
    print(f"\nstash {len(plan)} file(s); remove {len(folded)} record(s)")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return

    os.makedirs(os.path.join(kdir, subdir), exist_ok=True)
    for src, dest, _iid in plan:
        shutil.copy2(src, dest)
    if missing:
        run("set_metadata", "--field", "tags:" + ",".join(union), str(keep_id))
    if folded:
        run("remove", ",".join(str(i) for i in folded))
    print(f"\nDone. {len(plan)} file(s) stashed, "
          f"{len(folded)} record(s) removed.")


if __name__ == "__main__":
    main()
