#!/usr/bin/env python3
"""
Import Panel Syndicate: one series per subfolder, English as the book, Spanish
kept alongside untracked, earlier printings stashed.

Panel Syndicate filenames encode everything:

    friday_09en2pr00.pdf
    ^^^^^^ ^^ ^^ ^      series, issue 09, English, printing 2

For each (series, issue):
  * the HIGHEST English printing supplies the linked formats (pdf/cbr/cbz)
  * earlier English printings are copied in untracked  (_prN suffix)
  * every Spanish file is copied in untracked          (_es suffix)

Title becomes "<Series> #<issue>", series is the folder name, series_index the
issue number. Author comes from whatever the file itself carries.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/panelsyndicate.py
  python3 /config/tools/panelsyndicate.py --only Friday
  python3 /config/tools/panelsyndicate.py --apply

Options:
  --root PATH   default /books/Panel Syndicate
  --only NAME   just one subfolder
  --tag a,b     tags to set (default: drmfree,direct)
  --apply       do the work
"""
import json
import os
import re
import shutil
import subprocess
import sys

LIBRARY = "/books/Calibre"
PUBLISHER = "Panel Syndicate"
FORMATS = ["pdf", "cbz", "cbr"]          # preference order for linking

# handles every Panel Syndicate variant seen:
#   friday_09en2pr00          issue, lang, printing 2, revision 00
#   martinemoon_01enr00       issue, lang, revision only
#   theprivateeye_vol01enr00  "vol" prefix
#   umami_TPBenr00            collected edition instead of an issue number
#   barrier_TPBen-esr01       bilingual file
NAME_RE = re.compile(
    r"^(?P<stem>.+?)_(?:vol)?(?P<issue>\d+|TPB)"
    r"(?P<lang>en-es|en|es)(?:(?P<pr>\d+)pr)?r?(?P<rev>\d+)$", re.I)

DUP_RE = re.compile(r"\s*\(\d+\)$")          # browser re-download "foo (1)"


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def scan(folder):
    """
    -> {issue: {"en": {ext: [(ver, path), ...]}, "es": [paths]}}, odd, dupes

    issue is an int, or None for a collected edition (TPB). Versions are
    (printing, revision) so the newest of EACH format can be linked.
    """
    issues, odd, dupes = {}, [], []
    for fn in sorted(os.listdir(folder)):
        path = os.path.join(folder, fn)
        if not os.path.isfile(path) or fn.startswith("."):
            continue
        stem, _, ext = fn.rpartition(".")
        ext = ext.lower()
        if ext not in FORMATS:
            odd.append(path)
            continue
        if DUP_RE.search(stem):               # "... (1)" re-download
            dupes.append(path)
            continue
        m = NAME_RE.match(stem)
        if not m:
            odd.append(path)
            continue
        raw = m.group("issue")
        issue = None if raw.upper() == "TPB" else int(raw)
        ver = (int(m.group("pr") or 1), int(m.group("rev")))
        rec = issues.setdefault(issue, {"en": {}, "es": []})
        if m.group("lang").lower() == "es":   # en and en-es both count as en
            rec["es"].append(path)
        else:
            rec["en"].setdefault(ext, []).append((ver, path))
    return issues, odd, dupes


def pick(rec):
    """Newest version of each format; everything older is an extra."""
    link, older = {}, []
    for ext, versions in rec["en"].items():
        versions.sort()
        link[ext] = versions[-1][1]
        older += [p for _v, p in versions[:-1]]
    return link, older


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    root = opt("--root") or "/books/Panel Syndicate"
    only = opt("--only")
    tags = opt("--tag") or "drmfree,direct"

    subs = sorted(d for d in os.listdir(root)
                  if os.path.isdir(os.path.join(root, d))
                  and not d.startswith((".", "@")))
    if only:
        subs = [d for d in subs if d.lower() == only.lower()]
        if not subs:
            sys.exit(f"no subfolder named {only!r}")

    total = 0
    for sub in subs:
        folder = os.path.join(root, sub)
        issues, odd, dupes = scan(folder)
        print(f"\n{'=' * 66}\n{sub}\n{'=' * 66}")
        if dupes:
            print(f"  {len(dupes)} re-download duplicate(s) ignored")
        if odd:
            print(f"  {len(odd)} file(s) not matching the naming pattern:")
            for p in odd[:6]:
                print(f"    {os.path.basename(p)}")
            if len(odd) > 6:
                print(f"    ... and {len(odd) - 6} more")

        collected_only = list(issues) == [None]
        for issue in sorted(issues, key=lambda i: (i is None, i)):
            rec = issues[issue]
            if not rec["en"]:
                print(f"  {issue}: no English files - skipped")
                continue
            link, older = pick(rec)
            exts = [e for e in FORMATS if e in link]
            if issue is None:
                title = sub if collected_only else f"{sub} (Collected)"
                label = "TPB"
            else:
                title = f"{sub} #{issue}"
                label = f"#{issue}"
            print(f"  {label:<5} link {'+'.join(exts):<12}"
                  + (f"  stash {len(older)} older" if older else "")
                  + (f"  + {len(rec['es'])} Spanish" if rec["es"] else ""))
            total += 1

            if not apply_:
                continue
            first = link[exts[0]]
            out = run("add", "--duplicates", "-t", title, first).strip()
            bid = re.search(r"\b(\d+)\b", out.split("\n")[-1]).group(1)
            for e in exts[1:]:
                run("add_format", bid, link[e])
            fields = ["--field", f"title:{title}",
                      "--field", f"series:{sub}"]
            if issue is not None:
                fields += ["--field", f"series_index:{issue}"]
            run("set_metadata", *fields,
                "--field", f"tags:{tags}",
                "--field", f"publisher:{PUBLISHER}",
                "--field", "#media_type:Comic", bid)
            rows = json.loads(run("list", "--fields", "id,formats",
                                  "--search", f"id:{bid}", "--for-machine"))
            bookdir = os.path.dirname(rows[0]["formats"][0])
            extras = os.path.join(bookdir, "extras")
            if older or rec["es"]:
                os.makedirs(extras, exist_ok=True)
            for p in older + rec["es"]:
                shutil.copy2(p, os.path.join(extras, os.path.basename(p)))
            print(f"        id {bid}"
                  + (f"  ({len(older) + len(rec['es'])} extras)"
                     if older or rec["es"] else ""))

    print(f"\n{total} book(s) across {len(subs)} series.")
    if not apply_:
        print("Dry run. Re-run with --apply to import.")


if __name__ == "__main__":
    main()
