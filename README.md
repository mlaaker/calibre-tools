# calibre-tools

Helper scripts for the Calibre-Web comic and ebook library on the **Blockbluster**
NAS. They live on the NAS at `/volume1/docker/calibre-web/tools/`, which the
calibre-web container sees as `/config/tools/`.

This repo exists so the scripts are readable and backed up somewhere other than
one directory on one NAS.

## Running them

Everything runs *inside* the container, against the library at `/books/Calibre`:

```
docker exec -u abc -e HOME=/config calibre-web python3 /config/tools/<script>.py [args]
```

There were two shell wrappers in `/root/.bashrc` that shortened this — `cal` for
the above and `cdb` for `calibredb --with-library /books/Calibre`. That file was
lost (a DSM update is the likely cause); see `bashrc-wrappers.sh` in this repo to
restore them.

**Almost every script is dry-run by default and needs `--apply` to write.**

## Core pipeline

The usual order for a new bundle: import → post-process → fix what the
automation could not infer.

| Script | What it does |
|---|---|
| `import_bundle.py` | Import a bundle folder, keeping multiple formats of one book on a single record. The workhorse. |
| `batch.py` | Import several folders in one run with per-folder tag, publisher, author and type, then post-process each. Wraps `import_bundle.py`. |
| `post.py` | The whole post-import sequence in the right order: volfix → smartquotes → series → dedupe. |
| `volfix.py` | Normalise volume numbering — `Elfquest Volume 1` → `Elfquest, Vol. 1`. |
| `smartquotes.py` | Straight quotes become real apostrophes and curly quotation marks. |
| `dedupe.py` | Resolve duplicate records while preserving every distinct *file* — picks a keeper, attaches formats it lacks, stashes differing ones alongside, merges tags. |
| `collect.py` | Fold individual issues into their collected edition so only the collected volume shows. |

### `import_bundle.py` flags

`--apply`, `--tag`, `--publisher`, `--type`, `--limit`, `--strip`, `--expand`,
`--skip-dirs`, `--range`, `--ids`, `--allow-dupes`, `--top-only`,
`--prefer-smaller`, `--stash`, `--series-only`, `--no-companions`,
`--keep-dupe-titles`, `--no-edition`.

`--prefer-smaller --stash` is the pair that keeps the high-resolution file on disk
while linking the smaller one for reading.

### `batch.py --job` spec

Pipe-separated, empty fields allowed:

```
folder | tag | publisher | author | type | extra,tags | flags
```

`flags` understands `top_only` and `title=...`. Note `batch.py` does **not**
expose `--prefer-smaller` or `--stash`; call `import_bundle.py` directly when you
need those.

## Repair and maintenance

| Script | What it does |
|---|---|
| `retitle.py` | Replace junk Calibre titles with real ones from a Humble library dump. |
| `slugfix.py` | Filename-style titles into real ones — `amazing-spider-man-01` → `Amazing Spider-Man #1`. |
| `setseries.py` | Set series and index by hand where automatic derivation got it wrong. |
| `addtag.py` | Add tags *without* clobbering existing ones (`calibredb set_metadata --field tags:` replaces the whole list). |
| `authorfix.py` | Recover real authors from the book files where the import landed junk — `Book`, `Unknown`, `Calibre`. |
| `authorsplit.py` | Convert comma-separated author lists to ampersand-separated, so each creator is a separate author. |
| `sort_authors.py` | Replace the placeholder author `Comic` on the `-- SORT --` import. |
| `enrich.py` | Enrich books with real metadata from saved Humble Bundle pages (the `humble-*.json` files here). |
| `dupes.py` | Find duplicate books across the whole library by normalised title. |
| `merge.py` | Move formats from one record onto another, then remove the empty duplicate. |
| `fixcomments.py` | Repair descriptions that arrived URL-encoded or over-escaped. |
| `verify_sources.py` | Confirm every source file in a backup folder has a counterpart in the library, so the backup can be retired on evidence rather than faith. |
| `btc_types.py` | Set `#media_type:Book` on the prose titles in the Be the Change bundle. |
| `books_fix.py` | Set `#media_type:Book` plus tags/series/author on a list of records. |

## One-off bundle scripts

Each was written for a specific import and hard-codes that import's id range.
Kept as precedent for how a given bundle was handled, not for reuse.

| Script | Import |
|---|---|
| `dstlry_meta.py` | DSTLRY "Amazing Creator-Owned Comics" (7722–7755) |
| `image_before_absolute_meta.py` | Image "Before Absolute" (7761–7838) |
| `image20s.py` | Image in the 20s (7559–7628) |
| `image_titles.py` | Image Comics (2847–4089) |
| `imageseries.py` | Four Image runs — authors, tags, language |
| `fantagraphics.py` | 50 Essential Fantagraphics Titles (7630–7680) |
| `idw_titles.py` | IDW Creators Showcase (678–758) |
| `bprd_titles.py` | BPRD — restoring subtitles the PDFs lost |
| `campfire_titles.py` | Campfire adaptations (1629–1636) |
| `batch2_titles.py` | Second batch (1701–1839) |
| `batch3_titles.py` | Papercutz / Scholastic / Google (1954–2142) |
| `batchfix.py` | Run-on title repair (Jim Henson and friends) |
| `brubaker.py` | Criminal, Fatale, The Fade Out, Kill or Be Killed |
| `kirkman.py` | Outcast and other Kirkman series carrying creator credits in the title |
| `straybullets.py` | Stray Bullets — two series that had been mixed together |
| `panelsyndicate.py` | Panel Syndicate — one series per subfolder, Spanish editions kept alongside |

## Data

`humble-library-all.json` plus three per-bundle dumps
(`humble-dark-horse-40th-anniversary-bundle-presented-ign-books.json`,
`humble-disney-masters-collection-and-originals-fantagraphics-books.json`,
`humble-oneshots-fast-reads-image-comics-books.json`), scraped from Humble Bundle
pages and read by `enrich.py` and `retitle.py`.

## Keeping the NAS copy in sync

Pull updates onto the NAS:

```
cd /volume1/docker/calibre-web/tools && git pull
```

(That needs the directory to be a clone of this repo — see the note in
`bashrc-wrappers.sh` for the one-time switchover.)
