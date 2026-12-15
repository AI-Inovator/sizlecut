#!/bin/bash
# Optional agent mirrors only. Finder installation of the Mac app never runs this.
set -euo pipefail
umask 077
[ "$(uname -s)" = Darwin ] || { echo 'The optional agent installation requires a Mac.' >&2; exit 1; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
for app in "/Applications/Sizlecut.app" "$HOME/Applications/Sizlecut.app" "$ROOT/Sizlecut.app" "$ROOT/dist/Sizlecut.app"; do
  res="$app/Contents/Resources"
  if [ -x "$res/python/bin/python3.12" ]; then
    exec "$res/python/bin/python3.12" -I -B "$ROOT/tools/mirror.py" "$res"
  fi
done
echo "No matching Sizlecut app runtime was found. Both existing agent copies were left unchanged." >&2
exit 1
