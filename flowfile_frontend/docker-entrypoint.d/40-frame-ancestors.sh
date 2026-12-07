#!/bin/sh
# Write the frame-ancestors allowlist from the environment before nginx starts.
#
# nginx cannot read an environment variable into a `set` directive, so the list
# lives in a file that the stock nginx image's entrypoint sources during boot
# (any *.sh in /docker-entrypoint.d/ runs before nginx). FLOWFILE_FRAME_ANCESTORS
# is a space-separated list of origins; unset keeps the file's built-in default,
# so a plain `docker compose up` behaves as before.
set -eu

TARGET=/etc/nginx/frame-ancestors.conf

if [ -n "${FLOWFILE_FRAME_ANCESTORS:-}" ]; then
    printf 'set $frame_ancestors "%s";\n' "$FLOWFILE_FRAME_ANCESTORS" > "$TARGET"
    echo "frame-ancestors: $FLOWFILE_FRAME_ANCESTORS"
fi
