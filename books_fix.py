#!/usr/bin/env python3
"""
Set #media_type:Book on a list of records, plus the tags / series / author
that go with each.

Tags are APPENDED to whatever is already there, never replacing.
Series indexes marked "from title" are read out of the title itself
("Book Three", "#2", "Vol. 2"), and reported so you can check them.

Runs INSIDE the calibre-web container. Dry-run by default.

  python3 /config/tools/books_fix.py
  python3 /config/tools/books_fix.py --apply
"""
import json
import re
import subprocess
import sys

LIBRARY = "/books/Calibre"

# by title, because no id was given
BY_TITLE = ["Vacationland", "Ushers: A Short Story"]

# id: {tags: [...], series: name, index: n or "title", author: name}
SPEC = {
    6718: {},
    6704: {"series": "Cradle", "index": "title"},
    6705: {"series": "Cradle", "index": "title"},
    5513: {"series": "Cradle", "index": "title"},
    6301: {"series": "Cradle", "index": "title"},
    6295: {"series": "Cradle", "index": "title"},
    6665: {}, 6634: {},
    6597: {"series": "The Order of the Seven Stars"},
    6595: {},
    6584: {"tags": ["garden"]},
    5630: {"tags": ["garden"]},
    6581: {"tags": ["business"]},
    6554: {}, 6552: {}, 6547: {},
    6546: {"tags": ["mystery", "kids"]},
    6545: {"tags": ["mystery"], "series": "Angela Marchmont Mystery",
           "index": 1},
    6531: {"tags": ["horror"]},
    6530: {"tags": ["kids"]},
    6527: {"tags": ["thriller", "halloween"]},
    6526: {"tags": ["thriller"], "series": "The Wayward Pines Trilogy",
           "index": "title"},
    6109: {"tags": ["thriller"], "series": "The Wayward Pines Trilogy",
           "index": "title"},
    6522: {"tags": ["science", "history"]},
    6520: {"tags": ["thriller"]},
    6519: {},
    6518: {"tags": ["mystery"], "series": "Investigator Yashim", "index": 1},
    6514: {"tags": ["art"]},
    6513: {"tags": ["horror"], "author": "H.P. Lovecraft"},
    6512: {"tags": ["tolkienverse"]},
    6445: {"tags": ["tolkienverse"]},
    6511: {},
    6503: {"tags": ["religion"]},
    6498: {}, 6497: {}, 6490: {}, 6489: {},
    6487: {"tags": ["design", "software", "components"]},
    6478: {"tags": ["business"]},
    6459: {},
    6458: {"tags": ["religion", "history", "biography"]},
    6457: {}, 6455: {},
    6446: {"tags": ["social media"]},
    6440: {"tags": ["health"]},
    6439: {"tags": ["novel"]},
    6437: {"tags": ["horror"]},
    6436: {"tags": ["family"]},
    6435: {"series": "A Hangman’s Daughter Tale", "index": 3},
    6422: {"tags": ["racism", "america", "history"]},
    6426: {},
    6424: {"tags": ["mystery"]},
    6423: {"tags": ["americana"]},
    6415: {"tags": ["novel"]},
    6406: {"tags": ["novel"]},
    6398: {"tags": ["japan", "war", "theory"]},
    6360: {}, 6297: {},
    6285: {"tags": ["business", "leadership"]},
    6264: {"tags": ["mystery"]},
    6237: {},
    6227: {"tags": ["omaha"]},
    6202: {},
    6179: {"tags": ["tolkienverse"]},
    6178: {"tags": ["novel"], "series": "The Wormwood Trilogy",
           "index": "title"},
    6146: {"tags": ["religion", "christianity"]},
    6145: {}, 6144: {}, 6143: {},
    6124: {"tags": ["tech"]},
    6123: {"tags": ["tech"]},
    6029: {"tags": ["tech"]},
    6119: {"tags": ["lifestyle"]},
    6117: {"tags": ["psych pop"]},
    6114: {"tags": ["racism", "poverty", "america"]},
    6107: {"tags": ["fantasy"]},
    6087: {"tags": ["graveyards", "burial"]},
    6066: {"tags": ["religion"]},
    6061: {"tags": ["history", "omaha", "racism"]},
    6027: {},
    6023: {"tags": ["climate", "environment"]},
    6019: {},
    6011: {"tags": ["society", "ai"]},
    5992: {}, 5911: {}, 5803: {},
    5776: {"tags": ["finance", "money"]},
    5767: {"tags": ["mystery"]},
    5766: {}, 5765: {}, 5751: {},
    5740: {"tags": ["business"]},
    5723: {"tags": ["religion", "christianity"]},
    5721: {"tags": ["religion", "christianity"]},
    5722: {"tags": ["religion", "christianity"]},
    5686: {}, 5678: {}, 5677: {}, 5660: {}, 5652: {}, 5636: {},
    5631: {"tags": ["culture", "society", "religion", "ai"]},
    5638: {"tags": ["horror"]},
    5639: {"tags": ["horror"]},
    5637: {"tags": ["thinking"]},
    5632: {"tags": ["sports"]},
    5576: {"tags": ["vietnam", "war"]},
    5564: {"tags": ["psych pop"]},
    5563: {"tags": ["adventure"]},
    5545: {}, 5536: {}, 5506: {},
    5505: {"tags": ["business", "process", "tech"]},
}

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
           "twelve": 12}


def run(*a):
    return subprocess.run(["calibredb", *a, "--with-library", LIBRARY],
                          check=True, capture_output=True, text=True).stdout


def index_from_title(t):
    """Pull a book number out of a title: 'Book Three', '#2', 'Vol. 4'."""
    m = re.search(r"\b(?:book|vol\.?|volume|part)\s*#?\s*(\d+)", t, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(?:book|vol\.?|volume|part)\s+([a-z]+)", t, re.I)
    if m and m.group(1).lower() in WORDNUM:
        return WORDNUM[m.group(1).lower()]
    m = re.search(r"#(\d+)", t)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(\d+)\b", t)
    return int(m.group(1)) if m else None


def main():
    apply_ = "--apply" in sys.argv[1:]
    rows = {b["id"]: b for b in json.loads(
        run("list", "--fields", "id,title,tags,series", "--limit", "100000",
            "--for-machine"))}

    spec = dict(SPEC)
    for want in BY_TITLE:                     # resolve the by-title entries
        hit = [b for b in rows.values() if b["title"].strip() == want]
        if len(hit) == 1:
            spec.setdefault(hit[0]["id"], {})
            print(f"  matched {want!r} -> id {hit[0]['id']}")
        else:
            print(f"  !! {want!r} matched {len(hit)} records - set it by hand")

    plan, missing, noidx = [], [], []
    for bid, opts in sorted(spec.items()):
        b = rows.get(bid)
        if not b:
            missing.append(bid)
            continue
        fields = ["--field", "#media_type:Book"]
        desc = ["type=Book"]

        if opts.get("tags"):
            cur = b.get("tags") or []
            if isinstance(cur, str):
                cur = [t.strip() for t in cur.split(",") if t.strip()]
            new = [t for t in opts["tags"] if t not in cur]
            if new:
                fields += ["--field", "tags:" + ",".join(cur + new)]
                desc.append("tags+=" + ",".join(new))

        if opts.get("author"):
            a = opts["author"]
            p = a.split()
            fields += ["--field", f"authors:{a}",
                       "--field", f"author_sort:{p[-1]}, {' '.join(p[:-1])}"]
            desc.append(f"author={a}")

        if opts.get("series"):
            fields += ["--field", f"series:{opts['series']}"]
            desc.append(f"series={opts['series']}")
            idx = opts.get("index")
            if idx == "title":
                idx = index_from_title(b["title"])
                if idx is None:
                    noidx.append((bid, b["title"]))
            if idx is not None:
                fields += ["--field", f"series_index:{idx}"]
                desc.append(f"#{idx}")

        plan.append((bid, b["title"], fields, "  ".join(desc)))

    for bid, title, _f, desc in plan:
        print(f"  {bid:>5}  {title}\n         {desc}")
    if missing:
        print("\n  !! not found: " + ", ".join(str(m) for m in missing))
    if noidx:
        print("\n  !! no book number found in the title (series set, index "
              "left alone):")
        for bid, t in noidx:
            print(f"     {bid}  {t}")

    print(f"\n{len(plan)} record(s).")
    if not apply_:
        print("Dry run. Re-run with --apply to write.")
        return
    for i, (bid, _t, fields, _d) in enumerate(plan, 1):
        run("set_metadata", *fields, str(bid))
        if i % 25 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    print(f"Updated {len(plan)} book(s).")


if __name__ == "__main__":
    main()
