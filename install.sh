#!/usr/bin/env bash
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DST="${HOME}/.gemini/config/plugins/window-relay"

mkdir -p "$DST"
for item in plugin.json README.md LICENSE assets rules skills; do
  if [ -e "${SRC}/${item}" ]; then
    cp -R "${SRC}/${item}" "${DST}/"
  fi
done

echo "[OK] Window Relay installed to: ${DST}"
echo "You can now use it directly in Antigravity (refresh/restart UI if needed to view it in Plugins)."
