#!/usr/bin/env bash
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DST="${HOME}/.gemini/config/plugins/window-relay"

mkdir -p "$DST"
for item in plugin.json hooks.json mcp_config.json README.md LICENSE assets mcp rules skills; do
  if [ -e "${SRC}/${item}" ]; then
    cp -R "${SRC}/${item}" "${DST}/"
  fi
done

echo "[OK] Window Relay v2.0.0 installed to: ${DST}"
echo "Open 'Window Relay' from Antigravity's left sidebar or side-pane '+' menu (refresh/restart UI if needed)."
