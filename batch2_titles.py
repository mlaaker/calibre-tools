#!/usr/bin/env python3
"""
Title corrections for the second batch (ids 1701-1839).

Covers: filename-derived titles, "Untitled" PDFs, inconsistent punctuation
within a series, and PDF copies of books whose EPUB came in separately (those
are retitled to MATCH so dedupe.py can merge them afterwards).

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/batch2_titles.py
  python3 /config/tools/batch2_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

TITLES = {
    # --- Blue Boy Brown
    1701: "Blue Boy Brown #1",
    1702: "Blue Boy Brown #2",
    1703: "Blue Boy Brown #3",

    # --- Beast magazine
    1704: "Beast #1", 1705: "Beast #2", 1706: "Beast #3", 1707: "Beast #4",
    1708: "Beast #5", 1709: "Beast #6", 1710: "Beast #7", 1711: "Beast #8",
    1712: "Beast #9", 1713: "Beast #10 (Light Edition)", 1714: "Beast #12",

    # --- basement-studios
    1721: "Jake the Evil Hare #6",

    # --- Aspen
    1730: "Executive Assistant: Iris, Vol. 1",
    1734: "Fathom, Vol. 3",

    # --- BOOM: untitled PDFs
    1744: "An Unkindness of Ravens #1",
    1750: "Faithless",
    1766: "Happiness Will Follow",
    1785: "Irredeemable Omnibus",
    1800: "Origins #1",
    1829: "Strange Skies Over East Berlin",
    1834: "We Only Find Them When They\u2019re Dead #2",
    1835: "We Only Find Them When They\u2019re Dead #3",

    # --- BOOM: filename-derived titles
    1742: "Adventure Time, Vol. 3",
    1747: "Coady and the Creepies, Vol. 1",
    1751: "Fence, Vol. 4: Rivals",
    1779: "Ice Age: Iced In",
    1797: "Operation Broken Wings: 1936 #1",
    1798: "Operation Broken Wings: 1936 #2",
    1799: "Operation Broken Wings: 1936 #3",
    1803: "Pigs in Space #14",
    1804: "Pigs in Space #15",
    1813: "SLAM!, Vol. 1",
    1832: "Teen Dog, Vol. 1",

    # --- BOOM: PDFs of books whose EPUB is a separate record.
    #     Titles set to MATCH so dedupe.py merges them.
    1753: "Garfield #1",
    1754: "Garfield #2",
    1758: "Garfield #3",
    1759: "Garfield #4",
    1765: "Goldie Vance, Vol. 1",
    1788: "Jonesy, Vol. 1",
    1794: "Lumberjanes: Beware the Kitten Holy",
    1814: "Snarked! #0",
    1815: "Snarked! #1",
    1819: "Snarked! #2",
    1820: "Snarked! #3",
    1821: "Snarked! #4",
    1822: "Snarked! #5",

    # --- BOOM: punctuation consistency within a series
    1762: "Ghosted in L.A., Vol. 1",
    1795: "Once & Future, Vol. 1",
    1806: "The Red Mother, Vol. 1",
}


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid, new in sorted(TITLES.items()):
        b = rows.get(bid)
        if not b:
            missing.append(bid)
        elif b["title"] != new:
            plan.append((bid, b["title"], new))

    for bid, old, new in plan:
        print(f"  {bid:>4}  {old}\n     -> {new}")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))

    dupes = {}
    for bid, _o, new in plan:
        dupes.setdefault(new, []).append(bid)
    same = {t: i for t, i in dupes.items() if len(i) > 1}
    if same:
        print("\n  note - these end up sharing a title:")
        for t, i in same.items():
            print(f"    {', '.join(str(x) for x in i)}  {t}")

    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Next: volfix, series pass, then dedupe.")


if __name__ == "__main__":
    main()
