#!/usr/bin/env python3
"""
Title corrections for the Image Comics import (2847-4089).

These are the records the series pass could not place. Most had filename-style
or truncated titles; giving them the normal "Series #N" / "Series, Vol. N: Sub"
shape lets --series-only pick them up on the next run.

Genuine standalones (Pax Romana, Noah, Snapshot, Rock Bottom, ...) are left
alone deliberately - they have no series to belong to.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/image_titles.py
  python3 /config/tools/image_titles.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

TITLES = {
    # --- single issues that lost their number formatting
    2919: "Black Science #15",
    2927: "Black Science #24",
    2928: "Black Science #25",
    2934: "Black Science #31",
    2951: "Cannibal #1",
    3027: "Deadly Class #2",
    3028: "Deadly Class #3",
    3036: "Deadly Class #10",
    3037: "Deadly Class #11",
    3038: "Deadly Class #12",
    3095: "Descender #15",
    3108: "Descender #28",
    3146: "Eclipse #2",
    3184: "Five Ghosts #10",
    3187: "Five Ghosts #7",
    3212: "Girls #1",
    3225: "Green Valley #1",
    3304: "Lake of Fire #1",
    3305: "Lake of Fire #2",
    3428: "Moonshine #1",
    3489: "Outcast #19",
    3490: "Outcast #20",
    3491: "Outcast #21",
    3515: "Paper Girls #10",
    3564: "Postal #13",
    3565: "Postal #14",
    3566: "Postal #15",
    3680: "Rumble #3",
    3732: "Saga #37",
    3733: "Saga #38",
    3817: "Snowfall #4",
    3821: "Southern Bastards #3",
    3846: "Southern Cross #7",
    3895: "The Autumnlands #12",
    3896: "The Autumnlands #13",
    3904: "The Beauty #7",
    3929: "The Few #1",
    3932: "The Fix #3",
    3938: "The Goddamned #4",
    3955: "The Old Guard #5",
    3997: "They\u2019re Not Like Us #6",
    4031: "Tokyo Ghost #10",
    3468: "ODY-C #1",

    # --- collected volumes
    2942: "Blue Estate, Vol. 1: Preserves",
    2943: "Blue Estate, Vol. 2, Part 1",
    2944: "Blue Estate, Vol. 2, Part 2",
    2945: "Blue Estate, Vol. 2, Part 3",
    2946: "Blue Estate, Vol. 2, Part 4",
    2952: "Carbon Grey: Origins #1",
    2953: "Carbon Grey: Origins #2",
    3002: "C.O.W.L., Vol. 1: Principles of Power",
    3003: "C.O.W.L., Vol. 2: The Greater Good",
    3070: "Deadly Class, Vol. 6: This Is Not The End",
    3149: "Elephantmen 2260, Book 1",
    3150: "Emitown, Vol. 1",
    3151: "Emitown, Vol. 2",
    3359: "The Manhattan Projects, Vol. 1: Deluxe Edition",
    3455: "Nowhere Men, Vol. 1: Fates Worse Than Death",
    3533: "The Perhapanauts, Vol. 2: Treasure Obscura",
    3547: "Plutona, Vol. 1",
    3615: "Reed Gunther, Vol. 1: The Bear Riding Cowboy",
    3650: "Revival, Vol. 2: Live Like You Mean It",
    3756: "Lazarus Deluxe Edition, Book 1",
    3765: "Satellite Sam, Vol. 1",
    3990: "The Wicked + The Divine, Vol. 1: The Faust Act",
    4049: "The Walking Dead Compendium, Vol. 1",
    4089: "Zero, Vol. 1: An Emergency",

    # --- filesystem paths as titles
    3221: "God Hates Astronauts #1",
    3281: "Kaptara #1",
    3700: "Runlovekill #1",
    3701: "Runlovekill #2",
    4063: "Velvet, Vol. 2: The Secret Lives of Dead Men",

    # --- filename-style, no series (kept standalone, just tidied)
    3000: "Cover Girls: Illustrations by Guillem March",
    3213: "God Complex",
    3244: "Heaven\u2019s War",
    3282: "Killer of Demons, Vol. 1",
    3770: "Science Dog",
    3771: "Science Dog Special #1",
    3772: "Science Dog Special #2",
    3962: "The Strangle Tales of H.P. Lovecraft",
    4016: "Thought Bubble Anthology 2011",
    4018: "Thought Bubble Anthology 2015",
    3943: "The Idols of Solansehir #1",
}

# Records that need a human eye - not renamed here.
FLAGGED = {
    2990: "title is a Diamond order code (JAN170675)",
    3782: "title is an author name (Rick Remender)",
    3469: "OneDrive GetStarted - not a comic, consider removing",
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
    print("\n  these will now match an existing record (dedupe will merge):")
    for bid, _o, new in plan:
        for other, b in rows.items():
            if other != bid and b["title"] == new:
                print(f"    {bid} -> {new!r} (already on {other})")

    print("\n  needs a human eye, NOT renamed:")
    for bid, why in sorted(FLAGGED.items()):
        cur = rows.get(bid, {}).get("title", "(gone)")
        print(f"    {bid}  {cur}  - {why}")

    print(f"\n{len(plan)} change(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new in plan:
        run("set_metadata", "--field", f"title:{new}", str(bid))
    print("Applied. Next: series pass, then dedupe.")


if __name__ == "__main__":
    main()
