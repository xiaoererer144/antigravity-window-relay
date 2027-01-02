#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Window Relay MCP App Server (v2.0.0) — 100% Python 3 stdlib stdio JSON-RPC 2.0 server.
Provides:
  - UI Resource: ui://window-relay/dashboard.html (text/html;profile=mcp-app)
  - Entrypoint Tool: open_dashboard (aux_pane + global sidebar + inline)
  - App-only Tools: app_get_dashboard, app_search, app_archive, app_sync_badges,
                    app_extract_brief, app_spawn_relay, app_export_handoff
"""
import json
import os
import sys
from pathlib import Path

if hasattr(sys.stdin, "reconfigure"):
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PLUGIN_ROOT / "skills" / "window-relay" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import relay_extract as rext  # noqa: E402

APP_URI = "ui://window-relay/dashboard.html"
APP_HTML_PATH = Path(os.environ.get("WINDOW_RELAY_APP_HTML") or (PLUGIN_ROOT / "mcp" / "app.html"))

TOOLS = [
    {
        "name": "open_dashboard",
        "title": "Window Relay",
        "description": "Open the interactive Window Relay dashboard showing conversation health (🟢/🟡/🔴), cross-window search, one-click relay to a fresh window, HANDOFF.md export, and safe archiving.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max conversations to display (default 30)"}
            },
        },
        "_meta": {
            "ui": {"resourceUri": APP_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "Window Relay"},
                    {"type": "global", "title": "Window Relay"},
                ]
            },
        },
    },
    {
        "name": "app_get_dashboard",
        "title": "Refresh dashboard data",
        "description": "Return live conversation list with size, turn counts, and health indicators.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"},
                "includeArchived": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_search",
        "title": "Search all conversations",
        "description": "Full-text search across all local Antigravity conversation transcripts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_archive",
        "title": "Archive or unarchive conversation",
        "description": "Safely archive or unarchive a conversation via ConversationService.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversationId": {"type": "string"},
                "archived": {"type": "boolean"},
            },
            "required": ["conversationId"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_sync_badges",
        "title": "Sync sidebar health badges",
        "description": "Apply or clear 🟢/🟡/🔴 health badges on left-sidebar conversation titles.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "clear": {"type": "boolean"},
                "limit": {"type": "integer"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_extract_brief",
        "title": "Extract handoff digest",
        "description": "Extract a high-signal Markdown handoff digest (or rescue brief) from a conversation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversationId": {"type": "string"},
                "maxTurns": {"type": "integer"},
                "rescue": {"type": "boolean"},
            },
            "required": ["conversationId"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_spawn_relay",
        "title": "Spawn fresh relay window",
        "description": "Extract high-signal memory from a conversation and spawn a fresh preloaded window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversationId": {"type": "string"},
                "archiveSource": {"type": "boolean"},
            },
            "required": ["conversationId"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_export_handoff",
        "title": "Export HANDOFF.md",
        "description": "Export a conversation snapshot to HANDOFF.md on disk.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversationId": {"type": "string"},
            },
            "required": ["conversationId"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]


def build_dashboard_payload(limit: int = 30, include_archived: bool = False) -> dict:
    rows = rext.list_conversations(limit=limit, include_archived=include_archived)
    current_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
    items = []
    counts = {"RED": 0, "YELLOW": 0, "GREEN": 0, "STALLED": 0}
    for r in rows:
        m = rext.transcript_metrics(r["id"])
        is_cur = r["id"] == current_id
        stalled = rext.is_window_stalled(r.get("runState", ""), m, is_current=is_cur)
        code, label = rext.classify_health(
            m["sizeBytes"],
            m["turns"],
            m["lastCtxTokens"],
            m["recentLatencySec"],
            m["baseLatencySec"],
            m["maxCtxTokens"],
        )
        counts[code] = counts.get(code, 0) + 1
        if stalled:
            counts["STALLED"] += 1
        ctx_human = rext.format_tokens(m["lastCtxTokens"]) if m["lastCtxTokens"] else rext.format_bytes(m["sizeBytes"])
        lat_human = (
            f"{m['baseLatencySec']:.1f}s → {m['recentLatencySec']:.1f}s"
            if m["latencySamples"]
            else ""
        )
        bloat_pct = min(
            100,
            int(
                max(
                    m["lastCtxTokens"] / 400_000 if m["lastCtxTokens"] else m["sizeBytes"] / 1_500_000,
                    m["maxCtxTokens"] / 500_000 if m["maxCtxTokens"] else 0,
                    m["recentLatencySec"] / 1.5,
                )
                * 100
            ),
        )
        items.append({
            "id": r["id"],
            "title": r.get("title") or "(untitled)",
            "cleanTitle": rext.strip_health_badge(r.get("title") or "(untitled)"),
            "runState": r.get("runState", ""),
            "projectId": r.get("projectId", ""),
            "updateTime": (r.get("updateTime") or "")[:19].replace("T", " "),
            "archived": bool(r.get("archived", False)),
            "isCurrent": is_cur,
            "isStalled": stalled,
            "stalledMinutes": m["lastLogAgeMin"] if stalled else 0.0,
            "sizeBytes": m["sizeBytes"],
            "sizeHuman": rext.format_bytes(m["sizeBytes"]),
            "lastCtxTokens": m["lastCtxTokens"],
            "ctxHuman": ctx_human,
            "baseLatencySec": m["baseLatencySec"],
            "recentLatencySec": m["recentLatencySec"],
            "latencyHuman": lat_human,
            "turns": m["turns"],
            "healthCode": code,
            "healthIcon": label.split(" ")[0],
            "healthLabel": label,
            "bloatPct": bloat_pct,
        })
    items.sort(key=lambda x: (1 if x["isStalled"] else 0, x["recentLatencySec"], x["lastCtxTokens"], x["sizeBytes"]), reverse=True)
    return {
        "hasServiceApi": bool(os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()),
        "summary": {
            "total": len(items),
            "stalled": counts["STALLED"],
            "red": counts["RED"],
            "yellow": counts["YELLOW"],
            "green": counts["GREEN"],
        },
        "conversations": items,
    }


def handle_tool_call(name: str, args: dict) -> dict:
    args = args or {}
    if name in ("open_dashboard", "app_get_dashboard"):
        limit = int(args.get("limit") or 30)
        include_archived = bool(args.get("includeArchived", False))
        payload = build_dashboard_payload(limit=limit, include_archived=include_archived)
        s = payload["summary"]
        text = (
            f"Window Relay Dashboard: {s['total']} conversations "
            f"(🔴 {s['red']} bloated, 🟡 {s['yellow']} growing, 🟢 {s['green']} healthy)."
        )
        return {"content": [{"type": "text", "text": text}], "structuredContent": payload}

    if name == "app_search":
        query = str(args.get("query") or "").strip()
        limit = int(args.get("limit") or 12)
        hits = rext.search_conversations(query, limit=limit) if query else []
        return {
            "content": [{"type": "text", "text": f"Found {len(hits)} matching conversations."}],
            "structuredContent": {"query": query, "hits": hits},
        }

    if name == "app_archive":
        cid = str(args.get("conversationId") or "").strip()
        archived = bool(args.get("archived", True))
        rext.call_conversation_service(
            "UpdateConversation",
            {"conversationId": cid, "annotations": {"archived": archived}},
        )
        return {
            "content": [{"type": "text", "text": f"Conversation {cid} archived={archived}."}],
            "structuredContent": {"ok": True, "id": cid, "archived": archived},
        }

    if name == "app_sync_badges":
        clear = bool(args.get("clear", False))
        limit = int(args.get("limit") or 30)
        rows = rext.list_conversations(limit=limit, include_archived=False)
        changed = 0
        for r in rows:
            try:
                res = rext.update_conversation_badge(r["id"], clear=clear, title_hint=r.get("title", ""))
                if res.get("changed"):
                    changed += 1
            except Exception:
                pass
        return {
            "content": [{"type": "text", "text": f"Updated {changed} conversation titles (clear={clear})."}],
            "structuredContent": {"ok": True, "changed": changed, "clear": clear},
        }

    if name == "app_extract_brief":
        cid = str(args.get("conversationId") or "").strip()
        max_turns = int(args.get("maxTurns") or 24)
        rescue = bool(args.get("rescue", False))
        data = rext.extract_conversation(cid, max_turns=max_turns)
        md = rext.render_handoff_markdown(data, rescue_mode=rescue)
        return {
            "content": [{"type": "text", "text": f"Extracted brief for {cid}."}],
            "structuredContent": {"id": cid, "title": data["title"], "markdown": md},
        }

    if name == "app_spawn_relay":
        cid = str(args.get("conversationId") or "").strip()
        archive_source = bool(args.get("archiveSource", False))
        data = rext.extract_conversation(cid, max_turns=24)
        md = rext.render_handoff_markdown(data)
        clean_title = rext.strip_health_badge(data["title"] or "Relay Session")
        prompt_text = (
            "以下是通过 Window Relay 插件从旧对话窗口自动交接的项目记忆，请基于这些上下文直接继续当前工作：\n\n"
            + md
        )
        payload = {"title": f"🟢 {clean_title} (Relay)", "prompt": [{"text": prompt_text}]}
        if data.get("projectId") and data["projectId"] != "outside-of-project":
            payload["projectId"] = data["projectId"]
        resp = rext.call_conversation_service("CreateConversation", payload)
        new_conv = resp.get("conversation") or {}
        if archive_source:
            rext.call_conversation_service(
                "UpdateConversation",
                {"conversationId": cid, "annotations": {"archived": True}},
            )
        return {
            "content": [{"type": "text", "text": f"Spawned relay window {new_conv.get('id', '')}."}],
            "structuredContent": {
                "ok": True,
                "newId": new_conv.get("id", ""),
                "title": payload["title"],
                "archivedSource": archive_source,
            },
        }

    if name == "app_export_handoff":
        cid = str(args.get("conversationId") or "").strip()
        data = rext.extract_conversation(cid, max_turns=30)
        md = rext.render_handoff_markdown(data)
        out_dir = Path.home() / ".gemini" / "antigravity" / "scratch" / "window-relay-exports"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"HANDOFF_{cid[:8]}.md"
        out_path.write_text(md, encoding="utf-8")
        return {
            "content": [{"type": "text", "text": f"Exported to {out_path}"}],
            "structuredContent": {"ok": True, "path": str(out_path)},
        }

    raise ValueError(f"Unknown tool: {name}")


def send(msg: dict):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_request(req: dict):
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {"name": "window-relay-ui", "version": "2.0.0"},
            },
        })
        return

    if method == "notifications/initialized":
        return

    if method == "ping":
        send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        return

    if method == "tools/list":
        send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        return

    if method == "resources/list":
        send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": APP_URI,
                        "name": "Window Relay Dashboard",
                        "description": "Interactive session health, cross-window search, and relay dashboard",
                        "mimeType": "text/html;profile=mcp-app",
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            },
        })
        return

    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_URI:
            send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}})
            return
        html = APP_HTML_PATH.read_text(encoding="utf-8")
        send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {
                        "uri": APP_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            },
        })
        return

    if method == "tools/call":
        try:
            res = handle_tool_call(params.get("name", ""), params.get("arguments") or {})
            send({"jsonrpc": "2.0", "id": req_id, "result": res})
        except Exception as exc:
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                },
            })
        return

    if req_id is not None:
        send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        handle_request(req)


if __name__ == "__main__":
    main()
