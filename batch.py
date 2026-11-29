#!/usr/bin/env python3
"""
Import several folders in one run, with per-folder tags, publisher and author,
then apply the usual post-processing (volfix, smartquotes, series) to each.

The folder table lives in JOBS below. Each job is:
    folder     path inside the container
    tag        first tag (import_bundle takes one)
    tags       optional extra tags added afterwards
    publisher  optional
    author     optional - set on every book from that folder
    title      optional - only applied when the folder yields exactly ONE book
    top_only   True to ignore subdirectories
    type       Comic (default) or Book

Runs INSIDE the calibre-web container. Dry-run by default: it shows each
folder's import plan and stops. With --apply it imports and post-processes.

  python3 /config/tools/batch.py
  python3 /config/tools/batch.py --apply
  python3 /config/tools/batch.py --only "Kid Beowulf" --apply

Options:
  --only NAME   run just the job whose folder ends with NAME
  --job SPEC    define a job on the COMMAND LINE instead of editing JOBS.
                Repeatable. Fields are separated by | and may be left empty:

                  folder | tag | publisher | author | type | extra,tags | flags

                e.g.
                  --job "/books/Oni Press|uncategorized|Oni Press"
                  --job "/books/Nenetl|kids|Greentea|Vera Greentea||hispanic,mexico"
                  --job "/books/Ted Rall|real|Ted Rall|Ted Rall|||top_only"

                When any --job is given, the built-in JOBS table is ignored.
  --apply       do the work
"""
import re
import subprocess
import sys

TOOLS = "/config/tools"
LIBRARY = "/books/Calibre"
STRIP = "optimized,issue,complete,hq,supplement,ebook"

JOBS = [
    {"folder": "/books/AoPS Python 2565", "tag": "tech",
     "publisher": "Art of Programming", "type": "Manual"},

    {"folder": "/books/Apple Inc_", "tag": "tech",
     "publisher": "Apple", "type": "Manual"},

    {"folder": "/books/Archaia", "tag": "uncategorized",
     "publisher": "Archaia", "type": "Comic"},
]


def sh(args, check=True):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"failed: {' '.join(args)}")
    return r.stdout


def tool(name, *args):
    return sh(["python3", f"{TOOLS}/{name}", *args])


def calibredb(*args):
    return sh(["calibredb", *args, "--with-library", LIBRARY])


def author_sort(a):
    """Calibre sort form, per author, joined with & for multiple authors."""
    def one(n):
        p = n.strip().split()
        return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else n.strip()
    return " & ".join(one(x) for x in a.split("&"))


def import_folder(job, apply_):
    """Import one folder; fall back to Book if an exotic --type is rejected."""
    args = [job["folder"], "--tag", job["tag"],
            "--type", job.get("type", "Comic"), "--strip", STRIP]
    if job.get("top_only"):
        args.append("--top-only")
    if job.get("publisher"):
        args += ["--publisher", job["publisher"]]
    if apply_:
        args += ["--allow-dupes", "--apply"]
    return tool("import_bundle.py", *args)


def parse_job(spec):
    """folder|tag|publisher|author|type|extra,tags|flags -> job dict"""
    f = [x.strip() for x in spec.split("|")]
    f += [""] * (7 - len(f))
    job = {"folder": f[0], "tag": f[1] or "uncategorized"}
    if f[2]:
        job["publisher"] = f[2]
    if f[3]:
        job["author"] = f[3]
    if f[4]:
        job["type"] = f[4]
    if f[5]:
        job["tags"] = [t.strip() for t in f[5].split(",") if t.strip()]
    for flag in (x.strip() for x in f[6].split(",")):
        if flag == "top_only":
            job["top_only"] = True
        elif flag.startswith("title="):
            job["title"] = flag[6:]
    if not job["folder"]:
        raise SystemExit(f"--job needs a folder: {spec!r}")
    return job


def main():
    argv = sys.argv[1:]
    apply_ = "--apply" in argv
    cli_jobs = [parse_job(argv[i + 1]) for i, a in enumerate(argv)
                if a == "--job"]
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    source = cli_jobs or JOBS
    jobs = [j for j in source
            if not only or j["folder"].endswith(only)]
    if not jobs:
        raise SystemExit(f"no job matching {only!r}")

    summary = []
    import os
    skipped = []
    for job in jobs:
        parts = job["folder"].rstrip("/").split("/")
        name = parts[-1] if len(parts[-1]) > 4 else "/".join(parts[-2:])
        print(f"\n{'=' * 66}\n{name}\n{'=' * 66}")
        if not os.path.isdir(job["folder"]):
            print(f"  !! not a directory: {job['folder']} - SKIPPED")
            skipped.append(job["folder"])
            continue
        out = import_folder(job, apply_)
        print(out.rstrip())
        if not apply_:
            continue

        ids = [int(m) for m in re.findall(r"^\s*\[\d+/\d+\]\s+id\s+(\d+)",
                                          out, re.M)]
        if not ids:
            print("  (no books imported)")
            continue
        lo, hi = min(ids), max(ids)
        summary.append((name, lo, hi, len(ids)))
        print(f"\n  ids {lo}-{hi} ({len(ids)} book(s))")

        if job.get("title"):
            if len(ids) == 1:
                calibredb("set_metadata", "--field", f"title:{job['title']}",
                          str(ids[0]))
                print(f"  title set to {job['title']}")
            else:
                print(f"  !! title {job['title']!r} NOT applied "
                      f"({len(ids)} books - set them by hand)")

        if job.get("author"):
            a = job["author"]
            for bid in ids:
                calibredb("set_metadata", "--field", f"authors:{a}",
                          "--field", f"author_sort:{author_sort(a)}", str(bid))
            print(f"  author set to {a}")

        for extra in job.get("tags", []):
            tool("addtag.py", "--tag", extra,
                 "--range", f"{lo}-{hi}", "--apply")
            print(f"  tag += {extra}")

        tool("volfix.py", str(lo), str(hi), "--apply")
        tool("smartquotes.py", "--range", f"{lo}-{hi}", "--apply")
        print(tool("import_bundle.py", "--series-only",
                   "--range", f"{lo}-{hi}", "--apply").rstrip())

    if not apply_:
        print("\nDry run. Re-run with --apply to import and post-process.")
        return
    if skipped:
        print("\nskipped (no such directory):")
        for f in skipped:
            print(f"  {f}")
    print(f"\n{'=' * 66}\nsummary")
    for name, lo, hi, n in summary:
        print(f"  {name:<32} ids {lo}-{hi}  ({n})")


if __name__ == "__main__":
    main()
