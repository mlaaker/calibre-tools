#!/usr/bin/env python3
"""
Human-readable titles and creator credits for the
"Humble Bundle 2025 Image in the 20s" import (ids 7559-7628).

Credits are the writer(s) and lead artist, matching how the rest of the
library is credited. Anything I could not identify with confidence is listed
in UNSURE at the bottom and left alone - fill those in and re-run.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/image20s.py
  python3 /config/tools/image20s.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

# id: (title, author)
PLAN = {
    7559: ("Adventureman, Vol. 1", "Matt Fraction & Terry Dodson"),
    7560: ("Adventureman, Vol. 2", "Matt Fraction & Terry Dodson"),
    7561: ("Adventureman, Vol. 3: Ghostlights",
           "Matt Fraction & Terry Dodson"),
    7562: ("Adventureman, Vol. 4", "Matt Fraction & Terry Dodson"),
    7563: ("Anzuelo", "David Rub\u00edn"),
    7564: ("Assorted Crisis Events, Vol. 1", "Deniz Camp & Eric Zawadzki"),
    7565: ("Assorted Crisis Events, Vol. 2", "Deniz Camp & Eric Zawadzki"),
    7566: ("Blood Squad Seven, Vol. 1", "Joe Casey & Paul Fry"),
    7567: ("Blood Squad Seven, Vol. 2: Con Season",
           "Joe Casey & Paul Fry"),
    7568: ("Blood Squad Seven, Vol. 3: Wartime Ratings",
           "Joe Casey & Paul Fry"),
    7571: ("Cosmic Detective", "Jeff Lemire & Matt Kindt & David Rub\u00edn"),
    7572: ("The Dead Lucky, Vol. 1", "Melissa Flores & French Carlomagno"),
    7573: ("The Dead Lucky, Vol. 2", "Melissa Flores & French Carlomagno"),
    7574: ("Decorum", "Jonathan Hickman & Mike Huddleston"),
    7575: ("Do a Powerbomb", "Daniel Warren Johnson"),
    7578: ("Echolands, Vol. 1", "J.H. Williams III & W. Haden Blackman"),
    7579: ("Eight Billion Genies", "Charles Soule & Ryan Browne"),
    7585: ("Fishflies", "Jeff Lemire"),
    7586: ("Forged, Vol. 1", "Greg Rucka & Eric Trautmann & Mike Henderson"),
    7587: ("Forged, Vol. 2", "Greg Rucka & Eric Trautmann & Mike Henderson"),
    7588: ("Forged, Vol. 3", "Greg Rucka & Eric Trautmann & Mike Henderson"),
    7589: ("Forged, Vol. 4", "Greg Rucka & Eric Trautmann & Mike Henderson"),
    7591: ("Free Planet, Vol. 1", "Aubrey Sitterson & Jed Dougherty"),
    7592: ("Free Planet, Vol. 2", "Aubrey Sitterson & Jed Dougherty"),
    7593: ("Geiger, Vol. 1", "Geoff Johns & Gary Frank"),
    7594: ("Geiger, Vol. 2", "Geoff Johns & Gary Frank"),
    7595: ("Geiger, Vol. 3", "Geoff Johns & Gary Frank"),
    7596: ("Geiger, Vol. 4", "Geoff Johns & Gary Frank"),
    7597: ("Golden Rage, Vol. 1", "Chrissy Williams & Lauren Knight"),
    7598: ("Golden Rage, Vol. 2", "Chrissy Williams & Lauren Knight"),
    7599: ("Haha: Sad Clown Stories", "W. Maxwell Prince"),
    7600: ("Image! 30th Anniversary Compilation", "Various"),
    7601: ("Little Monsters, Vol. 1", "Jeff Lemire & Dustin Nguyen"),
    7602: ("Little Monsters, Vol. 2", "Jeff Lemire & Dustin Nguyen"),
    7603: ("Napalm Lullaby", "Rick Remender & Bengal"),
    7604: ("Ordinary Gods, Vol. 1: God Spark",
           "Kyle Higgins & Felipe Watanabe"),
    7605: ("Ordinary Gods, Vol. 2: God Machine",
           "Kyle Higgins & Felipe Watanabe"),
    7607: ("Plastic: Death & Dolls", "Doug Wagner & Daniel Hillyard"),
    7608: ("Precious Metal", "Darcy Van Poelgeest & Ian Bertram"),
    7609: ("The Sacrificers, Vol. 1", "Rick Remender & Max Fiumara"),
    7610: ("The Sacrificers, Vol. 2", "Rick Remender & Max Fiumara"),
    7611: ("The Sacrificers, Vol. 3",
           "Rick Remender & Max Fiumara & Andr\u00e9 Lima Ara\u00fajo"),
    7612: ("The Sacrificers, Vol. 4",
           "Rick Remender & Max Fiumara & Andr\u00e9 Lima Ara\u00fajo"),
    7613: ("The Singularity", "Bear McCreary & Mat Groom"),
    7614: ("Something Epic, Vol. 1", "Szymon Kudranski"),
    7615: ("Something Epic, Vol. 2", "Szymon Kudranski"),
    7616: ("Sunburn", "Andi Watson & Simon Gane"),
    7617: ("Supper Club", "Jackie Morrow"),
    7618: ("Swan Songs", "W. Maxwell Prince"),
    7619: ("That Texas Blood, Vol. 1", "Chris Condon & Jacob Phillips"),
    7620: ("That Texas Blood, Vol. 2", "Chris Condon & Jacob Phillips"),
    7621: ("That Texas Blood, Vol. 3", "Chris Condon & Jacob Phillips"),
    7622: ("The Tin Can Society", "Peter Warren & Francesco Mobili"),
    7623: ("Under York", "Sylvain Runberg & Mirka Andolfo"),
    7624: ("W0rldtr33, Vol. 1", "James Tynion IV & Fernando Blanco"),
    7625: ("W0rldtr33, Vol. 2", "James Tynion IV & Fernando Blanco"),
    7626: ("W0rldtr33, Vol. 3", "James Tynion IV & Fernando Blanco"),
    7627: ("We're Taking Everyone Down With Us",
           "Matthew Rosenberg & Stefano Landini"),
    7628: ("You'll Do Bad Things", "Tyler Boss"),
}

# Titles cleaned up but the creators need confirming from the bundle page.
TITLE_ONLY = {
    7569: "Bug Wars, Vol. 1",
    7570: "Convert",
    7576: "D Orc, Vol. 1",
    7577: "Dust to Dust",
    7580: "Escape, Vol. 1",
    7581: "Exquisite Corpses, Vol. 1",
    7582: "Exquisite Corpses, Vol. 2",
    7583: "Final Boss, Vol. 1",
    7584: "First Knife",
    7590: "Free Agents, Vol. 1",
}


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def sort_form(a):
    def one(n):
        p = n.strip().split()
        return p[-1] + ", " + " ".join(p[:-1]) if len(p) > 1 else n.strip()
    return " & ".join(one(x) for x in a.split("&"))


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title", "--limit", "100000",
            "--for-machine"))}

    plan, missing = [], []
    for bid, (title, author) in sorted(PLAN.items()):
        if bid not in rows:
            missing.append(bid)
            continue
        plan.append((bid, rows[bid]["title"], title, author))
    for bid, title in sorted(TITLE_ONLY.items()):
        if bid not in rows:
            missing.append(bid)
            continue
        plan.append((bid, rows[bid]["title"], title, None))

    for bid, old, new, author in sorted(plan):
        print(f"  {bid:>5}  {old}\n         -> {new}"
              + (f"   by {author}" if author else "   (author TBD)"))
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))

    print(f"\n{len(plan)} record(s); {len(TITLE_ONLY)} still need creators.")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for bid, _o, new, author in plan:
        f = ["--field", f"title:{new}"]
        if author:
            f += ["--field", f"authors:{author}",
                  "--field", f"author_sort:{sort_form(author)}"]
        run("set_metadata", *f, str(bid))
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
