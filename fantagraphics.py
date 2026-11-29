#!/usr/bin/env python3
"""
Titles, creators and language for the
"Humble Bundle 50 Essential Fantagraphics Titles" import (ids 7630-7680).

Titles come from the bundle's own product list; creators are the credited
author/artist for each volume.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/fantagraphics.py
  python3 /config/tools/fantagraphics.py --apply
"""
import json
import subprocess
import sys

LIBRARY = "/books/Calibre"

# id: (title, author)
PLAN = {
    7630: ("21: The Story of Roberto Clemente", "Wilfred Santiago"),
    7631: ("50 Things I Love About Fantagraphics", "Various"),
    7632: ("Bottomless Belly Button", "Dash Shaw"),
    7633: ("Boy\u2019s Club", "Matt Furie"),
    7634: ("BTTM FDRS", "Ezra Claytan Daniels & Ben Passmore"),
    7635: ("Cannon", "Wally Wood"),
    7636: ("Castle Waiting, Vol. 1", "Linda Medley"),
    7637: ("Castle Waiting, Vol. 2", "Linda Medley"),
    7638: ("The End of the Fucking World", "Charles Forsman"),
    7639: ("Ephemera: A Memoir", "Briana Loewinsohn"),
    7640: ("Four Color Fear: Forgotten Horror Comics of the 1950s",
           "Greg Sadowski & John Benson"),
    7641: ("The George Herriman Library: Krazy & Ignatz 1916-1918",
           "George Herriman"),
    7642: ("The George Herriman Library: Krazy & Ignatz 1919-1921",
           "George Herriman"),
    7643: ("Heartbreak Soup", "Gilbert Hernandez"),
    7644: ("Hip Hop Family Tree: The Omnibus", "Ed Piskor"),
    7645: ("How to Be Happy", "Eleanor Davis"),
    7646: ("How to Read Nancy: The Elements of Comics in Three Easy Panels",
           "Paul Karasik & Mark Newgarden"),
    7647: ("Humbug", "Harvey Kurtzman"),
    7648: ("I Am Not Okay With This", "Charles Forsman"),
    7649: ("I Killed Adolf Hitler", "Jason"),
    7650: ("Maggie the Mechanic", "Jaime Hernandez"),
    7651: ("Megahex", "Simon Hanselmann"),
    7652: ("Megg & Mogg in Amsterdam (And Other Stories)",
           "Simon Hanselmann"),
    7653: ("Mort Cinder",
           "H\u00e9ctor Germ\u00e1n Oesterheld & Alberto Breccia"),
    7654: ("My Favorite Thing Is Monsters, Book One", "Emil Ferris"),
    7655: ("My Favorite Thing Is Monsters, Book Two", "Emil Ferris"),
    7656: ("Night Fisher", "R. Kikuo Johnson"),
    7657: ("No One Else", "R. Kikuo Johnson"),
    7658: ("One Beautiful Spring Day", "Simon Hanselmann"),
    7659: ("Palestine", "Joe Sacco"),
    7660: ("Pogo: The Complete Syndicated Comic Strips, Vol. 1: "
           "Through the Wild Blue Wonder", "Walt Kelly"),
    7661: ("Pogo: The Complete Syndicated Comic Strips, Vol. 2: "
           "Bona Fide Balderdash", "Walt Kelly"),
    7662: ("Popeye, Vol. 1: Olive Oyl & Her Sweety", "E. C. Segar"),
    7663: ("Popeye, Vol. 2: Wimpy & His Hamburgers", "E. C. Segar"),
    7664: ("Post-Apocalypto", "Tenacious D"),
    7665: ("Prince Valiant, Vol. 1: 1937-1938", "Hal Foster"),
    7666: ("Prince Valiant, Vol. 2: 1939-1940", "Hal Foster"),
    7667: ("Raised by Ghosts", "Briana Loewinsohn"),
    7668: ("Rock Steady: Brilliant Advice From My Bipolar Life",
           "Ellen Forney"),
    7669: ("Safe Area Gora\u017ede: The War in Eastern Bosnia 1992-1995",
           "Joe Sacco"),
    7670: ("Stone Fruit", "Lee Lai"),
    7671: ("Sunday", "Olivier Schrauwen"),
    7672: ("Sun Ra: Art on Saturn: The Album Cover Art of Sun Ra\u2019s "
           "Saturn Label", "Irwin Chusid & Chris Reisman"),
    7673: ("The Eternaut",
           "H\u00e9ctor Germ\u00e1n Oesterheld & Francisco Solano L\u00f3pez"),
    7674: ("The Frank Book", "Jim Woodring"),
    7675: ("Turn Loose Our Death Rays and Kill Them All! "
           "The Complete Works of Fletcher Hanks", "Fletcher Hanks"),
    7676: ("Usagi Yojimbo: The Special Edition", "Stan Sakai"),
    7677: ("Why Art?", "Eleanor Davis"),
    7678: ("Willie & Joe: The WWII Years", "Bill Mauldin"),
    7679: ("The Complete Wimmen\u2019s Comix", "Various"),
    7680: ("The Wolverton Bible", "Basil Wolverton"),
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

    for bid, old, new, author in plan:
        print(f"  {bid:>5}  {old}\n         -> {new}\n            by {author}")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))
    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, (bid, _o, new, author) in enumerate(plan, 1):
        run("set_metadata",
            "--field", f"title:{new}",
            "--field", f"authors:{author}",
            "--field", f"author_sort:{sort_form(author)}",
            "--field", "languages:eng", str(bid))
        if i % 25 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
