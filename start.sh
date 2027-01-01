#!/bin/sh
# Starts the page of CROSSROADS on this computer, and opens the browser. This window must stay open.
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1; then exec "$p" "$here/crossroads.py" page "$@"; fi
done
echo 'Python was not found. Install Python 3.11 or newer.' >&2
exit 3
