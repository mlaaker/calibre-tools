#!/usr/bin/env python3
"""
Add tags to books WITHOUT clobbering the tags they already have.

calibredb's `set_metadata --field tags:` replaces the whole list, so adding a
tag by hand risks wiping the bundle tag. This reads each book's current tags
and appends.

Runs INSIDE the calibre-web container. Dry-run by default.

  # by id range
  python3 /config/tools/addtag.py --tag kids --range 474-496

  # by calibre search (quote carefully; = means exact tag match)
  python3 /config/tools/addtag.py --tag kids --search 'tags:"=Humble Bundle Peanuts"'

  # several tags at once
  python3 /config/tools/addtag.py --tag kids,all-ages --range 306-338 --apply

Options:
  --tag a,b      tag(s) to add (required)
  --range A-B    ids to act on: 474-496, 474, or 1,2,5-9\n                 (positional "474 496" and --ids also work)
  --search Q     calibre search expression to act on
  --remove       remove the named tag(s) instead of adding them
  --apply        write the changes
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def parse_range(argv):
    """
    Accept any of these, so the tools all take the same thing:
        1200 1300          positional
        --range 1200-1300
        --range 1200
        --ids 1200-1300,1400
        --all
    Returns a set of ids, or None for "everything".
    """
    if "--all" in argv:
        return None
    spec = ""
    for flag in ("--range", "--ids"):
        if flag in argv:
            spec = argv[argv.index(flag) + 1]
            break
    if not spec:
        pos = []
        skip = False
        VALUE = {"--range", "--ids", "--tag", "--source", "--strip", "--expand",
                 "--series", "--start", "--keep", "--subdir", "--min",
                 "--publisher", "--type", "--limit", "--skip-dirs"}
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


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    remove = "--remove" in argv
    tags = [t.strip() for t in opt("--tag").split(",") if t.strip()]
    search = opt("--search")
    ids = parse_range(argv)
    if not tags or (ids is None and not search):
        sys.exit(__doc__)

    args = ["list", "--fields", "id,title,tags", "--limit", "100000",
            "--for-machine"]
    if search:
        args += ["--search", search]
    rows = json.loads(run(*args))
    if ids is not None:
        rows = [b for b in rows if b["id"] in ids]

    lower = {t.lower() for t in tags}
    plan = []
    for b in rows:
        raw = b.get("tags") or []
        if isinstance(raw, str):                 # older calibredb returns a string
            raw = raw.split(",")
        cur = [t.strip() for t in raw if t.strip()]
        have = {t.lower() for t in cur}
        if remove:
            new = [t for t in cur if t.lower() not in lower]
        else:
            new = cur + [t for t in tags if t.lower() not in have]
        if new != cur:
            plan.append((b["id"], b["title"], cur, new))

    verb = "remove from" if remove else "add to"
    print(f"{len(rows)} book(s) matched; {verb} {len(plan)}\n")
    for bid, title, cur, new in plan:
        print(f"  {bid:>4}  {title}")
        print(f"        {', '.join(cur) or '(none)'}")
        print(f"     -> {', '.join(new) or '(none)'}")

    if not apply_:
        print("\nDry run. Re-run with --apply to write.")
        return
    for bid, _t, _c, new in plan:
        run("set_metadata", "--field", "tags:" + ",".join(new), str(bid))
    print(f"\nUpdated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
