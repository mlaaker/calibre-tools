#!/usr/bin/env python3
"""
Title corrections for the Papercutz / Scholastic / Google batch (1954-2142).

Runs INSIDE the calibre-web container. Dry-run by default.
  python3 /config/tools/batch3_titles.py
  python3 /config/tools/batch3_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

TITLES = {
    # --- Codey Anderson: both PDFs reported "PowerPoint Presentation"
    1954: "Codey\u2019s Art Comic Strips",
    1955: "Hard Struck",

    # --- Papercutz: Benny Breakiron #1 lost its number
    1964: "Benny Breakiron #1: The Red Taxis",

    # --- Papercutz: Ninjago 7-9 inconsistent with LEGO Ninjago 1-6, 10
    2016: "LEGO Ninjago #7: Stone Cold",
    2017: "LEGO Ninjago #8: Destiny of Doom",
    2018: "LEGO Ninjago #9: Night of the Nindroids",
    2047: "LEGO Ninjago #8: Destiny of Doom",
    2048: "LEGO Ninjago #9: Night of the Nindroids",

    # --- Papercutz: Nancy Drew #21 carried #20's title
    2039: "Nancy Drew #21: High School Musical Mystery, Part 2",

    # --- Scholastic: LEGO Chima trademark noise, and no volume numbers
    2114: "LEGO Legends of Chima #1: The Legend Begins",
    2115: "LEGO Legends of Chima #2: Cragger\u2019s Revenge",
    2116: "LEGO Legends of Chima #3: Eris to the Rescue",
    2117: "LEGO Legends of Chima #4: Wolf-Pack Attack",

    # --- Scholastic: filename / InDesign leftovers
    2136: "The Lost Boy",

    # --- Google + Giving USA: InDesign and Word leftovers
    2139: "Google Data Collection",
    2142: "GUSA 2018 Highlights",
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
    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied.")


if __name__ == "__main__":
    main()
