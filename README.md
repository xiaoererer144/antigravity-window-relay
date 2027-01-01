# Window Relay · 跨窗记忆接力与会话管家

![Antigravity Plugin](https://img.shields.io/badge/Antigravity-Plugin-6366F1?style=flat-square)
![Version](https://img.shields.io/badge/version-1.1.0-10B981?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B%20stdlib%20only-3B82F6?style=flat-square)
![Zero Daemon](https://img.shields.io/badge/Background%20RAM-0%20MB-F59E0B?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-slate?style=flat-square)

> **Zero-daemon session & memory toolkit for Google Antigravity.**  
> **零后台常驻、零数据库的 Antigravity 跨窗记忆接力与会话管家——一键拉记忆、换新窗续命、全机搜历史、体检臃肿窗口、导出 `HANDOFF.md` 与安全归档。**

---

## Why Window Relay? / 为什么做这个插件？

Long Antigravity conversations accumulate massive tool logs and context until even a simple reply feels sluggish or hangs. Meanwhile, heavy third-party "memory bank" servers require Docker, SQLite/vector databases, and eat RAM in the background.

**Window Relay** gives you a complete **4-in-1 session toolkit** using **only Python 3 standard library** and **Antigravity's official local `ConversationService` + `transcript.jsonl`**:

| Feature / 功能 | Command | What It Solves / 解决什么痛点 |
| :--- | :--- | :--- |
| **1. Cross-Window Memory Relay**<br>跨窗记忆接力 | `extract` / `spawn` | Condense a 300-turn slow/stuck window in <1s and inject high-signal memory into the current window or spawn a fresh preloaded window. |
| **2. Full-Text Memory Search**<br>跨窗全文搜记忆 | `search <keywords>` | Instantly search across all local conversation transcripts ("where did I configure X last week?") with direct `conversation://` jump links. |
| **3. Session Health Check**<br>窗口健康度体检 | `health` / `list` | Rank conversations by transcript size & turn count with 🟢 / 🟡 / 🔴 bloat indicators so you know when to `/compact` or relay. |
| **4. Export & Safe Archive**<br>导出快照 & 安全归档 | `export` / `archive` | Export a clean `HANDOFF.md` milestone snapshot for any repo, and safely archive old windows without deleting logs. |

---

## How It Works / 工作原理

```mermaid
flowchart LR
    A["Old Slow / Stuck Window<br/>transcript.jsonl"] --> B["relay_extract.py<br/>(Python 3 stdlib · < 1s)"]
    B --> C["Strip Tool Noise &<br/>Redact API Keys"]
    C --> D["High-Signal Digest<br/>Goals · Decisions · Paths"]
    D --> E["Current Window<br/>Instant Takeover"]
    D --> F["CreateConversation API<br/>Fresh Relay Window"]
    D --> G["HANDOFF.md<br/>Milestone Snapshot"]
    F -. "optional --archive-source" .-> H["Safe Archive Old Window"]
```

---

## Installation / 安装方式

### Windows (PowerShell)
```powershell
git clone https://github.com/xiaoererer144/antigravity-window-relay.git
cd antigravity-window-relay
.\install.ps1
```

### macOS / Linux
```bash
git clone https://github.com/xiaoererer144/antigravity-window-relay.git
cd antigravity-window-relay
chmod +x install.sh && ./install.sh
```

### Manual Install / 手动安装
Copy `plugin.json`, `assets/`, `rules/`, `skills/`, `README.md`, and `LICENSE` into:
- **Windows**: `%USERPROFILE%\.gemini\config\plugins\window-relay\`
- **macOS / Linux**: `~/.gemini/config/plugins/window-relay/`

Antigravity auto-discovers the plugin immediately (refresh/restart UI only if you want the card to appear right away in Plugins Manager).

---

## Natural Language Usage / 自然语言触发示例

Just talk to Antigravity in any window:

- **拉取旧窗口记忆**：`帮我接力上一个窗口的记忆` / `把正在运行中的旧窗口进度拉过来`
- **一键换新窗续命**：`当前窗口太卡了，帮我浓缩记忆并直接新开一个干净窗口接着干，顺便归档旧窗口`
- **全机跨窗搜记忆**：`跨窗口搜一下我之前在哪个对话里配过 ComfyUI`
- **对话健康度体检**：`给我的对话窗口做一次健康体检，看看哪些太臃肿了`
- **导出交接文档**：`把当前窗口导出成一份 HANDOFF.md`

---

## Standalone CLI Examples / 命令行直接用法

`skills/window-relay/scripts/relay_extract.py` runs standalone with **zero third-party packages**:

```bash
# 1. List recent windows with size, turns, and health icon
python skills/window-relay/scripts/relay_extract.py list --limit 15

# 2. Health report (heaviest windows first)
python skills/window-relay/scripts/relay_extract.py health --limit 10

# 3. Full-text search across all local windows (space-separated AND match)
python skills/window-relay/scripts/relay_extract.py search "ComfyUI LoRA"

# 4. Extract high-signal digest ('running', 'latest', 'current', UUID/prefix, or title keyword)
python skills/window-relay/scripts/relay_extract.py extract latest --max-turns 30

# 5. Export a structured Markdown snapshot
python skills/window-relay/scripts/relay_extract.py export latest --out HANDOFF.md

# 6. Spawn a fresh preloaded window (and optionally archive the old one)
python skills/window-relay/scripts/relay_extract.py spawn --title "Relay Session" --prompt-file handoff.txt --archive-source latest

# 7. Safely archive / unarchive any window
python skills/window-relay/scripts/relay_extract.py archive <conversation_id>
python skills/window-relay/scripts/relay_extract.py archive <conversation_id> --unarchive
```

---

## Running Tests / 运行单元测试

```bash
python -m unittest discover -s tests -v
```

---

## Privacy & Safety / 隐私与安全
- **100% Local**: Reads only your local Antigravity `transcript.jsonl` and calls the official local `ConversationService` endpoint.
- **Zero Background Footprint**: No daemons, no background RAM usage, no external databases.
- **Secret Redaction**: Automatically masks `Bearer` tokens and common API key prefixes (`sk-`, `AIza`, `ghp_`) during extraction and search snippets.
- **Non-Destructive**: Archiving hides old windows cleanly via `UpdateConversation(archived=true)` without deleting history.

## License
MIT License — see [LICENSE](./LICENSE).
