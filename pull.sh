#!/bin/sh
# Update the Calibre-Web tools on the Blockbluster NAS from GitHub.
#
# The NAS has no git, so this fetches a tarball instead of cloning.
# Idempotent and safe to re-run. Run as root on the NAS:
#
#     sh /volume1/docker/calibre-web/tools/pull.sh
#
# Files in the repo overwrite their counterparts here. Files that exist only
# on the NAS are left alone, so nothing local is destroyed.

set -e

REPO=mlaaker/calibre-tools
BRANCH=main
DEST=/volume1/docker/calibre-web/tools
TMP=$(mktemp -d)

cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

echo "fetching $REPO@$BRANCH ..."
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" \
    -o "$TMP/repo.tgz"

echo "extracting into $DEST ..."
tar xzf "$TMP/repo.tgz" -C "$TMP"
SRC=$(find "$TMP" -maxdepth 1 -type d -name "*calibre-tools-*" | head -1)
[ -n "$SRC" ] || { echo "could not find extracted directory"; exit 1; }

cp -f "$SRC"/*.py "$DEST"/ 2>/dev/null || true
cp -f "$SRC"/*.json "$DEST"/ 2>/dev/null || true
cp -f "$SRC"/*.sh "$DEST"/ 2>/dev/null || true
cp -f "$SRC"/*.md "$DEST"/ 2>/dev/null || true

echo
echo "verifying the container still sees the tools ..."
docker exec -u abc -e HOME=/config calibre-web ls /config/tools |
    wc -l |
    sed 's/^/  files visible to calibre-web: /'

echo "done."
