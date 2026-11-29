#!/usr/bin/env python3
"""
Restore the subtitles the BPRD PDFs lost.

Their embedded titles read "BPRD, Vol. 01" while the filenames carried the
full "BPRD, Vol. 01 - Hollow Earth and Other Stories". The subtitles below come
from those filenames, punctuated to match the EPUB records already in the
library ("B.P.R.D., Vol. 4: The Dead").

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/bprd_titles.py
  python3 /config/tools/bprd_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

TITLES = {
    # --- BPRD main series (2538-2551); 4-6 already merged into their EPUBs
    2538: "B.P.R.D., Vol. 1: Hollow Earth and Other Stories",
    2539: "B.P.R.D., Vol. 2: The Soul of Venice and Other Stories",
    2540: "B.P.R.D., Vol. 3: Plague of Frogs",
    2542: "B.P.R.D., Vol. 5: The Black Flame",
    2543: "B.P.R.D., Vol. 6: The Universal Machine",
    2544: "B.P.R.D., Vol. 7: Garden of Souls",
    2545: "B.P.R.D., Vol. 8: Killing Ground",
    2546: "B.P.R.D., Vol. 9: 1946",
    2547: "B.P.R.D., Vol. 10: The Warning",
    2548: "B.P.R.D., Vol. 11: The Black Goddess",
    2549: "B.P.R.D., Vol. 12: War on Frogs",
    2550: "B.P.R.D., Vol. 13: 1947",
    2551: "B.P.R.D., Vol. 14: King of Fear",

    # --- BPRD Hell on Earth (2515-2529)
    2515: "B.P.R.D. Hell on Earth, Vol. 1: New World",
    2516: "B.P.R.D. Hell on Earth, Vol. 2: Gods and Monsters",
    2517: "B.P.R.D. Hell on Earth, Vol. 3: Russia",
    2518: "B.P.R.D. Hell on Earth, Vol. 4: The Devil\u2019s Engine and "
          "The Long Death",
    2519: "B.P.R.D. Hell on Earth, Vol. 5: The Pickens County Horror",
    2520: "B.P.R.D. Hell on Earth, Vol. 6: The Return of the Master",
    2521: "B.P.R.D. Hell on Earth, Vol. 7: A Cold Day in Hell",
    2522: "B.P.R.D. Hell on Earth, Vol. 8: Lake of Fire",
    2523: "B.P.R.D. Hell on Earth, Vol. 9: The Reign of the Black Flame",
    2524: "B.P.R.D. Hell on Earth, Vol. 10: The Devil\u2019s Wings",
    2525: "B.P.R.D. Hell on Earth, Vol. 11: Flesh and Stone",
    2526: "B.P.R.D. Hell on Earth, Vol. 12: Metamorphosis",
    2527: "B.P.R.D. Hell on Earth, Vol. 13: End of Days",
    2528: "B.P.R.D. Hell on Earth, Vol. 14: The Exorcist",
    2529: "B.P.R.D. Hell on Earth, Vol. 15: Cometh the Hour",

    # --- BPRD The Devil You Know (2530-2532)
    2530: "B.P.R.D. The Devil You Know, Vol. 1: Messiah",
    2531: "B.P.R.D. The Devil You Know, Vol. 2: Pandemonium",
    2532: "B.P.R.D. The Devil You Know, Vol. 3: Ragna Rok",

    # --- Hellboy PDFs with no EPUB counterpart
    2579: "Hellboy, Vol. 1: Seed of Destruction",
    2580: "Hellboy, Vol. 2: Wake the Devil",
    2581: "Hellboy, Vol. 3: The Chained Coffin and Others",
    2582: "Hellboy, Vol. 4: The Right Hand of Doom",
    2565: "Hellboy in Hell, Vol. 2: The Death Card",

    # --- other Hellboy-folder records that kept filename-ish titles
    2511: "B.P.R.D.: Being Human",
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
        print("\n  !! not found (already merged?): "
              + ", ".join(str(m) for m in missing))
    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Next: series pass, volfix, then dedupe.")


if __name__ == "__main__":
    main()
