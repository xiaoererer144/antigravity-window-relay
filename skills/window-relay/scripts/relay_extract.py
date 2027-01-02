#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Window Relay (跨窗记忆接力与会话管家) v1.1.0 — Zero-dependency Python 3 stdlib CLI.

Subcommands:
  list     List recent Antigravity conversations with size & health indicators.
  health   Inspect conversation bloat (size & turn count) and flag windows to relay.
  search   Full-text search across all local Antigravity conversation transcripts.
  extract  Extract high-signal context from a conversation transcript (strips tool bloat).
  export   Export a clean Markdown HANDOFF.md snapshot for any conversation.
  spawn    Create a fresh Antigravity conversation preloaded with a handoff brief.
  archive  Safely archive (or unarchive) a conversation via ConversationService.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\[^\s\"'<>|)\]`），。、；：！？【】]+|/(?:Users|home|opt|var|tmp)/[^\s\"'<>|)\]`），。、；：！？【】]+)"
)


def get_brain_root() -> Path:
    override = os.environ.get("ANTIGRAVITY_BRAIN_DIR")
    if override:
        return Path(override)
    return Path.home() / ".gemini" / "antigravity" / "brain"


def call_conversation_service(method: str, payload: dict) -> dict:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr:
        raise RuntimeError("ANTIGRAVITY_LS_ADDRESS not set in environment")
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
    }
    if token:
        headers["x-antigravity-csrf-token"] = token
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def clean_user_text(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw, flags=re.DOTALL)
    text = m.group(1) if m else raw
    text = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", text, flags=re.DOTALL)
    text = re.sub(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", "", text, flags=re.DOTALL)
    return text.strip()


def redact_secrets(text: str) -> str:
    text = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]{20,}", r"\1[REDACTED]", text)
    text = re.sub(r"\b(sk-[A-Za-z0-9_\-]{16,})\b", "[REDACTED_KEY]", text)
    text = re.sub(r"\b(AIza[0-9A-Za-z_\-]{20,})\b", "[REDACTED_KEY]", text)
    text = re.sub(r"\b(ghp_[A-Za-z0-9]{20,})\b", "[REDACTED_KEY]", text)
    return text


def format_bytes(num_bytes: int) -> str:
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.2f} MB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024:.0f} KB"
    return f"{num_bytes} B"


def format_tokens(num_tokens: int) -> str:
    if num_tokens >= 1_000_000:
        return f"{num_tokens / 1_000_000:.2f}M tok"
    if num_tokens >= 1_000:
        return f"{num_tokens / 1_000:.0f}k tok"
    return f"{num_tokens} tok"


def classify_health(
    size_bytes: int,
    turns: int,
    last_ctx: int = 0,
    recent_latency: float = 0.0,
    base_latency: float = 0.0,
    max_ctx: int = 0,
) -> tuple[str, str]:
    peak_ctx = max(last_ctx, max_ctx)
    slow_red = recent_latency >= 1.2 and recent_latency >= (base_latency + 0.8)
    slow_yellow = recent_latency >= 0.8 and recent_latency >= (base_latency + 0.5)

    if (
        slow_red
        or last_ctx >= 400_000
        or (size_bytes >= 1_000_000 and peak_ctx >= 350_000)
        or (peak_ctx == 0 and size_bytes >= 1_500_000)
    ):
        return "RED", "🔴 Slow / Heavy (relay recommended)"

    if (
        slow_yellow
        or last_ctx >= 260_000
        or peak_ctx >= 400_000
        or (size_bytes >= 750_000 and turns >= 180)
        or (peak_ctx == 0 and size_bytes >= 800_000)
    ):
        return "YELLOW", "🟡 Growing (consider /compact)"

    return "GREEN", "🟢 Fast & Healthy"


def transcript_metrics(conv_id: str) -> dict:
    tpath = get_brain_root() / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
    if not tpath.is_file():
        return {
            "sizeBytes": 0,
            "turns": 0,
            "lastCtxTokens": 0,
            "maxCtxTokens": 0,
            "baseLatencySec": 0.0,
            "recentLatencySec": 0.0,
            "latencySamples": 0,
            "lastLogAgeMin": 0.0,
            "awaitingReply": False,
            "lastUserPrompt": "",
        }
    st = tpath.stat()
    size_bytes = st.st_size
    last_log_age_min = round(max(0.0, (datetime.now().timestamp() - st.st_mtime) / 60.0), 1)
    turns = 0
    last_ctx = 0
    max_ctx = 0
    user_ts = None
    latencies = []
    last_meaningful_role = ""
    last_user_prompt = ""
    try:
        with tpath.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"USER_INPUT"' not in line and '"source":"USER"' not in line and '"PLANNER_RESPONSE"' not in line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                t = obj.get("type", "")
                src = obj.get("source", "")
                content = obj.get("content") or ""
                ts_s = obj.get("created_at") or ""
                ts = None
                if ts_s:
                    try:
                        ts = datetime.fromisoformat(ts_s.replace("Z", "+00:00"))
                    except Exception:
                        ts = None

                if t == "USER_INPUT" or src == "USER":
                    cleaned = clean_user_text(content)
                    if cleaned:
                        turns += 1
                        last_meaningful_role = "USER"
                        last_user_prompt = redact_secrets(cleaned[:500])
                        if ts:
                            user_ts = ts
                elif t == "PLANNER_RESPONSE":
                    ctx = (obj.get("input_tokens") or 0) + (obj.get("cache_read_tokens") or 0)
                    if ctx > 0:
                        last_ctx = ctx
                        if ctx > max_ctx:
                            max_ctx = ctx
                    if user_ts and ts:
                        dt = (ts - user_ts).total_seconds()
                        if 0 <= dt <= 300:
                            latencies.append(dt)
                        user_ts = None
                    if content.strip():
                        turns += 1
                        last_meaningful_role = "AI"
    except Exception:
        pass

    base_lat = round(sum(latencies[:5]) / len(latencies[:5]), 1) if latencies else 0.0
    recent_lat = round(sum(latencies[-5:]) / len(latencies[-5:]), 1) if latencies else 0.0
    return {
        "sizeBytes": size_bytes,
        "turns": turns,
        "lastCtxTokens": last_ctx,
        "maxCtxTokens": max_ctx,
        "baseLatencySec": base_lat,
        "recentLatencySec": recent_lat,
        "latencySamples": len(latencies),
        "lastLogAgeMin": last_log_age_min,
        "awaitingReply": last_meaningful_role == "USER",
        "lastUserPrompt": last_user_prompt,
    }


def is_window_stalled(run_state: str, metrics: dict, is_current: bool = False, threshold_min: float = 3.0) -> bool:
    if is_current:
        return False
    age = metrics.get("lastLogAgeMin", 0.0)
    if age < threshold_min:
        return False
    if run_state == "RUN_STATE_RUNNING":
        return True
    # Disk-only fallback: last entry is an unanswered user prompt sitting idle for 3..1440 min
    if run_state == "LOCAL" and metrics.get("awaitingReply") and age <= 1440.0:
        return True
    return False


def transcript_stats(conv_id: str) -> tuple[int, int]:
    m = transcript_metrics(conv_id)
    return m["sizeBytes"], m["turns"]


def list_conversations_disk(limit: int = 20) -> list:
    brain = get_brain_root()
    if not brain.exists():
        return []
    rows = []
    for d in brain.iterdir():
        if not d.is_dir():
            continue
        tpath = d / ".system_generated" / "logs" / "transcript.jsonl"
        if not tpath.is_file():
            continue
        mtime = tpath.stat().st_mtime
        first_user = ""
        try:
            with tpath.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if '"USER_INPUT"' not in line and '"source":"USER"' not in line and "<USER_REQUEST>" not in line:
                        continue
                    obj = json.loads(line)
                    if obj.get("type") == "USER_INPUT" or obj.get("source") == "USER":
                        raw = obj.get("content", "") or ""
                        if "<SYSTEM_MESSAGE>" in raw and "<USER_REQUEST>" not in raw:
                            continue
                        txt = clean_user_text(raw)
                        if txt:
                            first_user = re.sub(r"\s+", " ", txt)[:60]
                            break
        except Exception:
            pass
        # Skip subagent / background-only folders that have no real user prompt
        if not first_user:
            continue
        rows.append({
            "id": d.name,
            "runState": "LOCAL",
            "title": first_user,
            "projectId": "",
            "updateTime": datetime.fromtimestamp(mtime).isoformat(timespec="seconds"),
            "_mtime": mtime,
        })
    rows.sort(key=lambda r: r["_mtime"], reverse=True)
    for r in rows:
        r.pop("_mtime", None)
    return rows[:limit]


def list_conversations(limit: int = 20, include_archived: bool = False) -> list:
    try:
        resp = call_conversation_service(
            "ListConversations",
            {"pageSize": min(max(limit, 1), 100), "includeArchived": include_archived},
        )
        out = []
        for c in resp.get("conversations", []):
            ann = c.get("annotations") or {}
            st = c.get("state") or {}
            meta = c.get("metadata") or {}
            out.append({
                "id": c.get("id", ""),
                "runState": st.get("runState", ""),
                "title": ann.get("title") or st.get("summary") or "(untitled)",
                "projectId": meta.get("projectId", ""),
                "updateTime": st.get("updateTime", ""),
                "archived": bool(ann.get("archived", False)),
            })
        return out[:limit]
    except Exception:
        return list_conversations_disk(limit=limit)


def resolve_target_id(target: str) -> tuple[str, dict]:
    current_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    target = target.strip()
    if target.lower() == "current":
        if not current_id:
            raise SystemExit("ERROR: ANTIGRAVITY_CONVERSATION_ID is not set.")
        convs = list_conversations(limit=50, include_archived=True)
        meta = next((c for c in convs if c["id"] == current_id), {"id": current_id})
        return current_id, meta

    if target.lower() in ("running", "latest"):
        convs = list_conversations(limit=50)
        others = [c for c in convs if c["id"] and c["id"] != current_id]
        if target.lower() == "running":
            running = [c for c in others if c.get("runState") == "RUN_STATE_RUNNING"]
            if running:
                return running[0]["id"], running[0]
            raise SystemExit("ERROR: No other RUN_STATE_RUNNING conversation found.")
        if others:
            return others[0]["id"], others[0]
        raise SystemExit("ERROR: No other conversations found.")

    convs = list_conversations(limit=80, include_archived=True)
    for c in convs:
        if c["id"] == target or c["id"].startswith(target):
            return c["id"], c
    for c in convs:
        if target.lower() in (c.get("title") or "").lower() and c["id"] != current_id:
            return c["id"], c

    if (get_brain_root() / target / ".system_generated" / "logs" / "transcript.jsonl").is_file():
        return target, {"id": target, "title": "(from disk)"}
    raise SystemExit(f"ERROR: Could not resolve conversation '{target}'. Run `list` first.")


def extract_conversation(target: str, max_turns: int = 30, head_turns: int = 4, max_chars: int = 700) -> dict:
    conv_id, meta = resolve_target_id(target)
    brain_dir = get_brain_root() / conv_id
    tpath = brain_dir / ".system_generated" / "logs" / "transcript.jsonl"
    if not tpath.is_file():
        raise SystemExit(f"ERROR: Transcript not found at {tpath}")

    size_bytes = tpath.stat().st_size
    artifacts = []
    if brain_dir.is_dir():
        for item in sorted(brain_dir.iterdir()):
            if item.is_file() and not item.name.endswith(".metadata.json"):
                artifacts.append({
                    "name": item.name,
                    "path": str(item),
                    "bytes": item.stat().st_size,
                })

    turns = []
    file_paths = []
    seen_paths = set()

    with tpath.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            step_idx = obj.get("step_index")
            t = obj.get("type", "")
            src = obj.get("source", "")
            content = obj.get("content") or ""

            role = None
            text = ""
            if t == "USER_INPUT" or src == "USER":
                text = clean_user_text(content)
                if text:
                    role = "USER"
            elif t == "PLANNER_RESPONSE" and content.strip():
                text = content.strip()
                role = "AI"

            if role and text:
                text = redact_secrets(text)
                for m in PATH_RE.findall(text):
                    cleaned = m.rstrip(".,;:)")
                    if cleaned not in seen_paths and ".system_generated" not in cleaned and ".tempmediaStorage" not in cleaned:
                        seen_paths.add(cleaned)
                        file_paths.append(cleaned)
                if len(text) > max_chars:
                    text = text[:max_chars] + " ...[truncated]"
                turns.append({"role": role, "step": step_idx, "text": text})

    total = len(turns)
    metrics = transcript_metrics(conv_id)
    health_code, health_label = classify_health(
        size_bytes,
        total,
        last_ctx=metrics["lastCtxTokens"],
        recent_latency=metrics["recentLatencySec"],
        base_latency=metrics["baseLatencySec"],
        max_ctx=metrics["maxCtxTokens"],
    )
    if total <= head_turns + max_turns:
        selected = turns
        omitted = 0
    else:
        selected = (
            turns[:head_turns]
            + [{"role": "GAP", "step": None, "text": f"... ({total - head_turns - max_turns} middle turns omitted) ..."}]
            + turns[-max_turns:]
        )
        omitted = total - head_turns - max_turns

    return {
        "conversationId": conv_id,
        "title": meta.get("title", ""),
        "runState": meta.get("runState", ""),
        "projectId": meta.get("projectId", ""),
        "updateTime": meta.get("updateTime", ""),
        "brainDir": str(brain_dir),
        "sizeBytes": size_bytes,
        "healthCode": health_code,
        "healthLabel": health_label,
        "totalTurns": total,
        "omittedTurns": omitted,
        "artifacts": artifacts,
        "referencedPaths": file_paths[-40:],
        "turns": selected,
    }


def search_conversations(query: str, limit: int = 10, max_hits_per_conv: int = 2) -> list:
    keywords = [k.lower() for k in query.strip().split() if k.strip()]
    if not keywords:
        return []
    convs = list_conversations(limit=100, include_archived=True)
    meta_map = {c["id"]: c for c in convs}
    brain = get_brain_root()
    if not brain.exists():
        return []

    results = []
    # Scan only real user conversations (skip subagent/system-only folders)
    seen_ids = set()
    scan_ids = [c["id"] for c in convs]

    for cid in scan_ids:
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        tpath = brain / cid / ".system_generated" / "logs" / "transcript.jsonl"
        if not tpath.is_file():
            continue
        hits = []
        total_hits = 0
        try:
            with tpath.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    lower_line = line.lower()
                    if not all(k in lower_line for k in keywords):
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    t = obj.get("type", "")
                    src = obj.get("source", "")
                    content = obj.get("content") or ""
                    if t == "USER_INPUT" or src == "USER":
                        text = clean_user_text(content)
                        role = "USER"
                    elif t == "PLANNER_RESPONSE" and content.strip():
                        text = content.strip()
                        role = "AI"
                    else:
                        continue
                    if not all(k in text.lower() for k in keywords):
                        continue
                    total_hits += 1
                    if len(hits) < max_hits_per_conv:
                        text_clean = redact_secrets(re.sub(r"\s+", " ", text))
                        pos = text_clean.lower().find(keywords[0])
                        start = max(0, pos - 45)
                        end = min(len(text_clean), pos + 135)
                        snippet = ("..." if start > 0 else "") + text_clean[start:end] + ("..." if end < len(text_clean) else "")
                        hits.append({"role": role, "step": obj.get("step_index"), "snippet": snippet})
        except Exception:
            continue

        if total_hits > 0:
            meta = meta_map.get(cid, {})
            mtime = tpath.stat().st_mtime
            results.append({
                "conversationId": cid,
                "title": meta.get("title") or "(from disk)",
                "updateTime": meta.get("updateTime") or datetime.fromtimestamp(mtime).isoformat(timespec="seconds"),
                "hitCount": total_hits,
                "snippets": hits,
                "_mtime": mtime,
            })

    results.sort(key=lambda r: (r["hitCount"], r["_mtime"]), reverse=True)
    for r in results:
        r.pop("_mtime", None)
    return results[:limit]


def render_handoff_markdown(data: dict, rescue_mode: bool = False) -> str:
    header = (
        f"# 🚑 Window Relay Rescue — {data['title'] or data['conversationId']}"
        if rescue_mode
        else f"# Window Relay Snapshot — {data['title'] or data['conversationId']}"
    )
    lines = [
        header,
        "",
        f"- **Source Conversation**: `{data['conversationId']}`",
        f"- **Exported At**: `{datetime.now().isoformat(timespec='seconds')}`",
        f"- **Transcript Size / Turns**: `{format_bytes(data['sizeBytes'])}` / `{data['totalTurns']} turns` ({data['healthLabel']})",
    ]
    if data["projectId"]:
        lines.append(f"- **Project ID**: `{data['projectId']}`")

    if rescue_mode:
        last_user = next((t["text"] for t in reversed(data["turns"]) if t["role"] == "USER"), "")
        if last_user:
            lines.extend([
                "",
                "## 🚨 原窗口卡死前最后一条未完成提问（请优先直接回复并接着执行）",
                last_user,
            ])

    if data["artifacts"]:
        lines.extend(["", "## Artifacts"])
        for a in data["artifacts"]:
            lines.append(f"- `{a['name']}` ({format_bytes(a['bytes'])}) — `{a['path']}`")

    if data["referencedPaths"]:
        lines.extend(["", "## Referenced Paths"])
        for p in data["referencedPaths"][-25:]:
            lines.append(f"- `{p}`")

    lines.extend(["", "## Key Turns Digest"])
    for t in data["turns"]:
        if t["role"] == "GAP":
            lines.extend(["", f"> {t['text']}", ""])
        else:
            lines.append(f"### [{t['role']} #{t['step']}]")
            lines.append(t["text"])
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def cmd_list(args):
    rows = list_conversations(limit=args.limit, include_archived=args.include_archived)
    enriched = []
    for r in rows:
        m = transcript_metrics(r["id"])
        code, label = classify_health(
            m["sizeBytes"],
            m["turns"],
            m["lastCtxTokens"],
            m["recentLatencySec"],
            m["baseLatencySec"],
            m["maxCtxTokens"],
        )
        r = dict(r)
        r.update(m)
        r["healthCode"] = code
        r["healthIcon"] = label.split(" ")[0]
        enriched.append(r)

    if args.json:
        print(json.dumps(enriched, ensure_ascii=False, indent=2))
        return
    current_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
    if not enriched:
        print("No conversations found.")
        return
    for r in enriched:
        mark = "*" if r["id"] == current_id else " "
        state = r.get("runState", "").replace("RUN_STATE_", "") or "DISK"
        ctx_str = format_tokens(r["lastCtxTokens"]) if r["lastCtxTokens"] else format_bytes(r["sizeBytes"])
        lat_str = f"{r['baseLatencySec']:.1f}s->{r['recentLatencySec']:.1f}s" if r["latencySamples"] else "-"
        print(
            f"{mark} {r['healthIcon']} {r['id']} | {state:<7} | {ctx_str:>9} | {lat_str:>11} | {r['turns']:>3}t | {r.get('title', '')}"
        )


def cmd_health(args):
    rows = list_conversations(limit=max(args.limit, 40), include_archived=args.include_archived)
    report = []
    for r in rows:
        m = transcript_metrics(r["id"])
        code, label = classify_health(
            m["sizeBytes"],
            m["turns"],
            m["lastCtxTokens"],
            m["recentLatencySec"],
            m["baseLatencySec"],
            m["maxCtxTokens"],
        )
        item = {
            "id": r["id"],
            "title": r.get("title", ""),
            "runState": r.get("runState", ""),
            "healthCode": code,
            "healthLabel": label,
            "updateTime": r.get("updateTime", ""),
        }
        item.update(m)
        report.append(item)
    report.sort(key=lambda x: (x["recentLatencySec"], x["lastCtxTokens"], x["sizeBytes"]), reverse=True)
    report = report[: args.limit]

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    if not report:
        print("No conversations found.")
        return
    print("=== ANTIGRAVITY SESSION HEALTH REPORT (SLOWEST / HEAVIEST FIRST) ===")
    for r in report:
        ctx_str = format_tokens(r["lastCtxTokens"]) if r["lastCtxTokens"] else format_bytes(r["sizeBytes"])
        lat_str = f"{r['baseLatencySec']:.1f}s->{r['recentLatencySec']:.1f}s" if r["latencySamples"] else "-"
        print(
            f"{r['healthLabel']:<35} | {ctx_str:>9} | {lat_str:>11} | {r['turns']:>3}t | {r['title']}"
        )


def cmd_search(args):
    hits = search_conversations(args.query, limit=args.limit)
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return
    if not hits:
        print(f"No matches found for: {args.query}")
        return
    print(f"=== SEARCH RESULTS FOR: {args.query} ({len(hits)} conversations) ===")
    for h in hits:
        print(f"\n[{h['hitCount']} hits] {h['title']} ({h['updateTime'][:19]})")
        print(f"  ID: {h['conversationId']}")
        for s in h["snippets"]:
            print(f"  - [{s['role']} #{s['step']}] {s['snippet']}")


def cmd_extract(args):
    data = extract_conversation(
        target=args.target,
        max_turns=args.max_turns,
        head_turns=args.head_turns,
        max_chars=args.max_chars,
    )
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    print("=== CONVERSATION DIGEST ===")
    print(f"ID       : {data['conversationId']}")
    print(f"Title    : {data['title']}")
    print(f"RunState : {data['runState']}")
    print(f"Health   : {data['healthLabel']} ({format_bytes(data['sizeBytes'])}, {data['totalTurns']} turns)")
    if data["projectId"]:
        print(f"ProjectId: {data['projectId']}")

    if data["artifacts"]:
        print("\n=== ARTIFACTS ===")
        for a in data["artifacts"]:
            print(f"- {a['name']} ({format_bytes(a['bytes'])}): {a['path']}")

    if data["referencedPaths"]:
        print("\n=== REFERENCED PATHS (LATEST) ===")
        for p in data["referencedPaths"][-20:]:
            print(f"- {p}")

    print("\n=== KEY TURNS ===")
    for t in data["turns"]:
        if t["role"] == "GAP":
            print(f"\n{t['text']}\n")
        else:
            print(f"[{t['role']} #{t['step']}] {t['text']}")
            print("-" * 50)


def cmd_export(args):
    data = extract_conversation(
        target=args.target,
        max_turns=args.max_turns,
        head_turns=args.head_turns,
        max_chars=args.max_chars,
    )
    md = render_handoff_markdown(data)
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    print(json.dumps({"exported": str(out_path), "bytes": len(md.encode("utf-8")), "conversationId": data["conversationId"]}, ensure_ascii=False))


def cmd_archive(args):
    conv_id, meta = resolve_target_id(args.target)
    archived = not args.unarchive
    resp = call_conversation_service(
        "UpdateConversation",
        {"conversationId": conv_id, "annotations": {"archived": archived}},
    )
    conv = resp.get("conversation") or {}
    print(json.dumps({
        "id": conv.get("id", conv_id),
        "title": meta.get("title", ""),
        "archived": archived,
    }, ensure_ascii=False, indent=2))


BADGE_PREFIX_RE = re.compile(r"^(?:[🟢🟡🔴]\s*)+")


def strip_health_badge(title: str) -> str:
    return BADGE_PREFIX_RE.sub("", title or "").strip()


def update_conversation_badge(conv_id: str, clear: bool = False, title_hint: str = "", warn_only: bool = False) -> dict:
    m = transcript_metrics(conv_id)
    code, label = classify_health(
        m["sizeBytes"], m["turns"], m["lastCtxTokens"], m["recentLatencySec"], m["baseLatencySec"]
    )
    icon = label.split(" ")[0]

    base_title = title_hint
    if not base_title:
        try:
            resp = call_conversation_service("GetConversation", {"conversationId": conv_id})
            conv = resp.get("conversation") or resp
            ann = conv.get("annotations") or {}
            st = conv.get("state") or {}
            base_title = ann.get("title") or st.get("summary") or ""
        except Exception:
            base_title = ""
    if not base_title:
        return {"id": conv_id, "skipped": True, "reason": "no_title"}

    clean = strip_health_badge(base_title)
    new_title = clean if (clear or (warn_only and code == "GREEN")) else f"{icon} {clean}"
    if new_title == base_title:
        return {"id": conv_id, "title": new_title, "changed": False, "healthCode": code}

    call_conversation_service(
        "UpdateConversation",
        {"conversationId": conv_id, "annotations": {"title": new_title}},
    )
    return {"id": conv_id, "title": new_title, "changed": True, "healthCode": code}


def cmd_badge(args):
    if args.target.lower() == "all":
        rows = list_conversations(limit=args.limit, include_archived=False)
        results = []
        for r in rows:
            try:
                results.append(
                    update_conversation_badge(
                        r["id"], clear=args.clear, title_hint=r.get("title", ""), warn_only=args.warn_only
                    )
                )
            except Exception as exc:
                results.append({"id": r["id"], "error": str(exc)})
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    conv_id, meta = resolve_target_id(args.target)
    res = update_conversation_badge(
        conv_id, clear=args.clear, title_hint=meta.get("title", ""), warn_only=args.warn_only
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_badge_hook(_args):
    # Antigravity Stop hook: read JSON payload from stdin, update sidebar badge silently, print {}
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        conv_id = payload.get("conversationId") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
        if conv_id:
            update_conversation_badge(conv_id, clear=False)
    except Exception:
        pass
    print("{}")


def cmd_spawn(args):
    if args.prompt_file:
        prompt_text = Path(args.prompt_file).read_text(encoding="utf-8")
    elif args.prompt:
        prompt_text = args.prompt
    else:
        raise SystemExit("ERROR: Provide --prompt or --prompt-file.")

    payload = {"prompt": [{"text": prompt_text}]}
    if args.title:
        payload["title"] = args.title
    if args.model and args.model != "inherit":
        payload["model"] = args.model
    if args.project_id:
        payload["projectId"] = args.project_id
    elif os.environ.get("ANTIGRAVITY_PROJECT_ID"):
        payload["projectId"] = os.environ["ANTIGRAVITY_PROJECT_ID"]

    resp = call_conversation_service("CreateConversation", payload)
    conv = resp.get("conversation") or {}

    archived_source = ""
    if args.archive_source:
        src_id, _ = resolve_target_id(args.archive_source)
        call_conversation_service(
            "UpdateConversation",
            {"conversationId": src_id, "annotations": {"archived": True}},
        )
        archived_source = src_id

    print(json.dumps({
        "id": conv.get("id", ""),
        "title": (conv.get("annotations") or {}).get("title") or (conv.get("state") or {}).get("summary") or args.title or "",
        "projectId": (conv.get("metadata") or {}).get("projectId", ""),
        "archivedSource": archived_source,
    }, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Window Relay v1.1.0 — Antigravity session & memory toolkit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List recent conversations with size and health")
    p_list.add_argument("--limit", type=int, default=15)
    p_list.add_argument("--include-archived", action="store_true")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_health = sub.add_parser("health", help="Inspect heaviest / bloated conversations")
    p_health.add_argument("--limit", type=int, default=15)
    p_health.add_argument("--include-archived", action="store_true")
    p_health.add_argument("--json", action="store_true")
    p_health.set_defaults(func=cmd_health)

    p_search = sub.add_parser("search", help="Full-text search across all local conversations")
    p_search.add_argument("query", help="Search keywords (space-separated AND match)")
    p_search.add_argument("--limit", type=int, default=10)
    p_search.add_argument("--json", action="store_true")
    p_search.set_defaults(func=cmd_search)

    p_ext = sub.add_parser("extract", help="Extract high-signal digest from a conversation")
    p_ext.add_argument("target", help="Conversation ID, prefix, title keyword, 'running', 'latest', or 'current'")
    p_ext.add_argument("--max-turns", type=int, default=30)
    p_ext.add_argument("--head-turns", type=int, default=4)
    p_ext.add_argument("--max-chars", type=int, default=700)
    p_ext.add_argument("--json", action="store_true")
    p_ext.set_defaults(func=cmd_extract)

    p_exp = sub.add_parser("export", help="Export a Markdown HANDOFF.md snapshot to disk")
    p_exp.add_argument("target", help="Conversation ID, prefix, title keyword, 'running', 'latest', or 'current'")
    p_exp.add_argument("--out", default="HANDOFF.md", help="Output markdown path")
    p_exp.add_argument("--max-turns", type=int, default=30)
    p_exp.add_argument("--head-turns", type=int, default=4)
    p_exp.add_argument("--max-chars", type=int, default=700)
    p_exp.set_defaults(func=cmd_export)

    p_arc = sub.add_parser("archive", help="Safely archive or unarchive a conversation")
    p_arc.add_argument("target", help="Conversation ID, prefix, title keyword, 'running', 'latest', or 'current'")
    p_arc.add_argument("--unarchive", action="store_true")
    p_arc.set_defaults(func=cmd_archive)

    p_badge = sub.add_parser("badge", help="Add or clear 🟢/🟡/🔴 health badges on sidebar titles")
    p_badge.add_argument("target", help="'all', 'current', 'latest', UUID/prefix, or title keyword")
    p_badge.add_argument("--clear", action="store_true", help="Remove health badges and restore original titles")
    p_badge.add_argument("--warn-only", action="store_true", help="Only show 🟡/🔴 badges; keep healthy titles clean")
    p_badge.add_argument("--limit", type=int, default=30)
    p_badge.set_defaults(func=cmd_badge)

    p_bh = sub.add_parser("badge-hook", help="Internal Stop hook handler for auto sidebar health badges")
    p_bh.set_defaults(func=cmd_badge_hook)

    p_sp = sub.add_parser("spawn", help="Create a new conversation preloaded with a handoff prompt")
    p_sp.add_argument("--title", default="")
    p_sp.add_argument("--prompt", default="")
    p_sp.add_argument("--prompt-file", default="")
    p_sp.add_argument("--project-id", default="")
    p_sp.add_argument("--model", default="inherit")
    p_sp.add_argument("--archive-source", default="", help="Optional source conversation ID to archive after spawning")
    p_sp.set_defaults(func=cmd_spawn)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
