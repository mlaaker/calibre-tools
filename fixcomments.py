#!/usr/bin/env python3
"""
Repair descriptions that arrived URL-encoded or over-escaped.

Two problems, both from the same kind of bad export:

  %3Cp%3E...%3C%2Fp%3E     the whole description is percent-encoded
  C%C3%A1ssia              only the accented characters are encoded
  it\\\'s                  quotes escaped several times over

Decodes and unescapes, then reports what changed. Never touches a description
that is already clean.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/fixcomments.py
  python3 /config/tools/fixcomments.py --apply
  python3 /config/tools/fixcomments.py --show 3252
"""
import json
import re
import subprocess
import sys
import urllib.parse

LIBRARY = "/books/Calibre"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def clean(c):
    out = c
    # percent-encoding, applied repeatedly for doubly-encoded text
    for _ in range(3):
        if "%" not in out:
            break
        dec = urllib.parse.unquote(out)
        if dec == out:
            break
        out = dec
    # backslash-escaped quotes, however many layers deep
    out = re.sub(r"\\+'", "'", out)
    out = re.sub(r'\\+"', '"', out)
    out = out.replace("\\\\", "\\")
    return out


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    show = argv[argv.index("--show") + 1] if "--show" in argv else None

    rows = json.loads(run("list", "--fields", "id,title,comments",
                          "--limit", "100000", "--for-machine"))

    if show:
        b = next((x for x in rows if str(x["id"]) == str(show)), None)
        if not b:
            sys.exit(f"no record {show}")
        print(f"--- {b['id']} {b['title']} ---\nBEFORE:\n"
              f"{(b.get('comments') or '')[:600]}\n\nAFTER:\n"
              f"{clean(b.get('comments') or '')[:600]}")
        return

    plan = []
    for b in rows:
        c = b.get("comments") or ""
        if not c:
            continue
        new = clean(c)
        if new != c:
            plan.append((b["id"], b["title"], c, new))

    for bid, title, old, new in plan:
        print(f"  {bid:>5}  {title}")
        print(f"         was: {old[:90]}")
        print(f"         now: {new[:90]}")
    print(f"\n{len(plan)} description(s) to clean.")
    if not apply_:
        print("Dry run. Re-run with --apply to write. "
              "Use --show ID to see one in full.")
        return
    for bid, _t, _o, new in plan:
        run("set_metadata", "--field", f"comments:{new}", str(bid))
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
