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

# On macOS/Linux, prefer python3 when available so MCP server & hooks launch cleanly
if command -v python3 >/dev/null 2>&1; then
  python3 -c '
import pathlib
dst = pathlib.Path("'"${DST}"'")
for rel in ("mcp_config.json", "hooks.json"):
    p = dst / rel
    if p.is_file():
        txt = p.read_text(encoding="utf-8")
        txt = txt.replace("\"command\": \"python\"", "\"command\": \"python3\"")
        txt = txt.replace("\"command\": \"python ", "\"command\": \"python3 ")
        p.write_text(txt, encoding="utf-8")
'
fi

echo "[OK] Window Relay v2.0.0 installed to: ${DST}"
echo "Open 'Window Relay' from Antigravity's left sidebar or side-pane '+' menu (refresh/restart UI if needed)."
