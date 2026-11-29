# Shell wrappers for the Calibre-Web tools on the Blockbluster NAS.
#
# These lived in /root/.bashrc and were lost (a DSM update is the likely
# cause). To restore them, append this file's two functions to /root/.bashrc:
#
#     cat /volume1/docker/calibre-web/tools/bashrc-wrappers.sh >> /root/.bashrc
#     source /root/.bashrc
#
# They only exist for root on the NAS, so a command pasted on a Mac fails fast
# instead of running somewhere unintended.
#
# Note: /root/.bashrc is read by interactive non-login bash. Reaching root via
# `sudo su` (no dash) or dropping into `ash` will not load it; use `sudo -i`.

# cal <script.py> [args]   run a tool from the calibre-web tools folder
cal() {
    docker exec -u abc -e HOME=/config calibre-web python3 /config/tools/"$@"
}

# cdb <calibredb args>     calibredb against the library
cdb() {
    docker exec -u abc -e HOME=/config calibre-web calibredb "$@" \
        --with-library /books/Calibre
}

# ---------------------------------------------------------------------------
# Making the NAS tools folder a clone of mlaaker/calibre-tools
#
# One-time switchover, so `git pull` keeps the NAS current. Run as root on the
# NAS. Requires git on the NAS and credentials for a private repo.
#
#     mv /volume1/docker/calibre-web/tools /volume1/docker/calibre-web/tools.bak
#     git clone https://github.com/mlaaker/calibre-tools.git \
#         /volume1/docker/calibre-web/tools
#
# Verify the container still sees the scripts before removing tools.bak:
#
#     docker exec -u abc -e HOME=/config calibre-web ls /config/tools | head
# ---------------------------------------------------------------------------
