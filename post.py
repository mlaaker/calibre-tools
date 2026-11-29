#!/usr/bin/env python3
"""
Run the whole post-import sequence over a range, in the right order, in one go.

    volfix  ->  smartquotes  ->  series  ->  dedupe

Every step takes the same range syntax as the other tools:

  python3 /config/tools/post.py 4148 4182
  python3 /config/tools/post.py --range 4148-4182 --apply
  python3 /config/tools/post.py --range 4148-4182 --tag tech --apply

dedupe is ALWAYS a dry run - it removes records, so it stays a decision you
make after reading it. Everything else honours --apply.

Options:
  --range A-B   ids to process (positional "A B" and --ids also work)
  --tag NAME    scope the dedupe pass to one tag (default: whole library)
  --publisher P pass through to the series step
  --skip LIST   comma list of steps to skip: volfix,quotes,series,dedupe
  --apply       write changes (dedupe still only reports)
"""
import subprocess
import sys

TOOLS = "/config/tools"


def parse_range(argv):
    if "--all" in argv:
        return None
    spec = ""
    for flag in ("--range", "--ids"):
        if flag in argv:
            spec = argv[argv.index(flag) + 1]
            break
    if not spec:
        pos, skip = [], False
        VALUE = {"--range", "--ids", "--tag", "--publisher", "--skip"}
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
    lo = hi = None
    for chunk in spec.split(","):
        if "-" in chunk:
            a, b = chunk.split("-", 1)
            a, b = int(a), int(b)
        else:
            a = b = int(chunk)
        lo = a if lo is None else min(lo, a)
        hi = b if hi is None else max(hi, b)
    return lo, hi


def run(name, *args):
    print(f"\n{'-' * 66}\n{name} {' '.join(args)}\n{'-' * 66}")
    r = subprocess.run(["python3", f"{TOOLS}/{name}", *args],
                       capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    print(out.rstrip())
    if r.returncode:
        print(f"  !! {name} exited {r.returncode}")
    return out


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv else ""
    apply_ = "--apply" in argv
    rng = parse_range(argv)
    if not rng:
        sys.exit(__doc__)
    lo, hi = rng
    span = f"{lo}-{hi}"
    skip = {s.strip() for s in opt("--skip").split(",") if s.strip()}
    tag = opt("--tag")
    pub = opt("--publisher")
    w = ["--apply"] if apply_ else []

    if "volfix" not in skip:
        run("volfix.py", "--range", span, *w)
    if "quotes" not in skip:
        run("smartquotes.py", "--range", span, *w)
    if "series" not in skip:
        args = ["--series-only", "--range", span]
        if pub:
            args += ["--publisher", pub]
        run("import_bundle.py", *args, *w)
    if "dedupe" not in skip:
        args = ["--tag", tag] if tag else []
        out = run("dedupe.py", *args)          # never --apply from here
        if "0 cluster(s)" not in out:
            print("\n>>> dedupe found clusters - read the output above, then:")
            print(f"    python3 {TOOLS}/dedupe.py "
                  + (f"--tag {tag} " if tag else "") + "--apply")

    print(f"\n{'=' * 66}\ndone: ids {span}"
          + ("" if apply_ else "   (DRY RUN - add --apply)"))


if __name__ == "__main__":
    main()
