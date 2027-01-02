# Window Relay · 跨窗记忆接力与会话管家

![Antigravity Plugin](https://img.shields.io/badge/Antigravity-Plugin-6366F1?style=flat-square)
![Version](https://img.shields.io/badge/version-2.1.0-10B981?style=flat-square)
![MCP App](https://img.shields.io/badge/MCP%20App-Sidebar%20%2B%20Side%20Pane-8B5CF6?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.9%2B%20stdlib%20only-3B82F6?style=flat-square)
![Zero Deps](https://img.shields.io/badge/pip%20%2F%20npm-Zero%20Install-F59E0B?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-slate?style=flat-square)

> **Zero-dependency Antigravity session & memory suite: auto left-sidebar health badges (`🟢/🟡/🔴`), interactive MCP App dashboard, cross-window memory handoff, full-text history search, `HANDOFF.md` export, and safe archiving.**  
> **零依赖的 Antigravity 跨窗记忆接力与可视化会话管家——左侧对话列表自动亮 `🟢/🟡/🔴` 健康灯 + 官方 MCP App 可视化仪表盘（无需问 AI，鼠标一点即查即换窗）！**

---

## What's New in v2.1.0 / 2.1 重大升级

1. **🧠 3-Signal Adaptive Fluency Health Engine / 真实体感三信号健康检测**
   - No longer judges naively by turn count alone: combines **real response latency drift (`base5 → recent5`)**, **real live/peak context tokens (`input_tokens + cache_read_tokens`)**, and **transcript weight** so snappy windows stay `🟢` while genuinely lagging windows accurately trigger `🟡` or `🔴`.
2. **🚨 Stalled-Window Detection & 🚑 One-Click Rescue / 假死窗口检测与一键无损抢救**
   - Automatically spots windows stuck in `RUNNING` or left unanswered for `>= 3 min`, pins them to the top with a `🚨 疑似假死` badge, and provides **🚑 一键抢救** to carry your full context + the exact last unanswered prompt into a brand-new window.
3. **🚦 Auto Left-Sidebar Health Badges (`hooks.json`) & 🖥️ Interactive MCP App Dashboard**
   - Lightweight `< 30ms` `Stop` hook updates only the active window's sidebar badge (`🟢/🟡/🔴`, plus optional `--warn-only` mode).
   - Full interactive MCP App in Left Sidebar (`global`) & Right Side Pane (`aux_pane`) with real token & latency displays, instant cross-window search, digest preview + one-click copy, `HANDOFF.md` export, and safe archiving.
4. **⚡ Zero `pip install` / Zero `npm install` for End Users**
   - Pure Python 3 standard library stdio MCP server + pre-bundled single-file HTML (`mcp/app.html`). Mac/Linux `install.sh` auto-configures `python3`.

---

## Feature Matrix / 核心功能矩阵

| Feature / 功能 | Surface / 入口 | What It Solves / 解决什么痛点 |
| :--- | :--- | :--- |
| **Auto Sidebar Health Badges**<br>左侧列表红黄绿健康灯 | Left Sidebar (`Stop` Hook + `badge`) | See at a glance which windows are getting bloated (`🟢` / `🟡` / `🔴`) without asking the AI. |
| **Interactive MCP App Dashboard**<br>可视化会话仪表盘 | Sidebar (`Window Relay`) + Side Pane (`+`) | Point-and-click health bars, search box, digest preview, export, archive, and relay buttons. |
| **Cross-Window Memory Relay**<br>跨窗记忆接力 | Dashboard / Chat (`extract` + `spawn`) | Condense a 300-turn slow/stuck window in <1s and spawn a fresh preloaded window via `CreateConversation`. |
| **Full-Text Memory Search**<br>跨窗全文搜记忆 | Dashboard / Chat (`search`) | Search across all local `transcript.jsonl` logs in milliseconds with ranked context snippets. |
| **Export & Safe Archive**<br>导出快照 & 安全归档 | Dashboard / Chat (`export` / `archive`) | Export `HANDOFF.md` snapshots and safely archive finished bloated windows without deleting logs. |

---

## Architecture / 架构流程

```mermaid
flowchart LR
    H["Antigravity Stop Hook<br/>(hooks.json · <0.1s)"] --> B["Auto Update Sidebar Title<br/>🟢 / 🟡 / 🔴"]
    UI["Official MCP App UI<br/>Sidebar & Side Pane<br/>(mcp/app.html)"] <--> S["Zero-Dep Stdio MCP Server<br/>(mcp/server.py · stdlib)"]
    S <--> E["relay_extract.py"]
    E <--> T["Local transcript.jsonl<br/>(Read-Only + Secret Redaction)"]
    E <--> API["Official ConversationService<br/>List · Update · Create"]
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
Copy `plugin.json`, `hooks.json`, `mcp_config.json`, `mcp/`, `assets/`, `rules/`, `skills/`, `README.md`, and `LICENSE` into:
- **Windows**: `%USERPROFILE%\.gemini\config\plugins\window-relay\`
- **macOS / Linux**: `~/.gemini/config/plugins/window-relay/`

> **Tip**: After installing, open **Window Relay** directly from Antigravity's left sidebar or right side-pane `+` menu (refresh/restart the desktop UI once if the new sidebar icon hasn't appeared yet).

---

## Usage / 使用方式

### 1. Visual Dashboard (Zero Typing!)
- Click **Window Relay** in the left sidebar or the right side pane `+` menu.
- Click **🚦 点亮左侧灯** to badge all existing sidebar titles at once, type in the search bar to search all past conversations, or click **🚀 换新窗** / **📦 归档** on any card.

### 2. Natural Language in Any Chat Window
- `打开 Window Relay 仪表盘`
- `把左侧对话列表全部亮起健康灯` / `清除左侧健康灯`
- `跨窗口搜一下我之前在哪个对话里聊过 ComfyUI`
- `把正在运行/卡住的旧窗口整理成交接摘要，并一键新开干净窗口接着干`

### 3. Standalone CLI
```bash
python skills/window-relay/scripts/relay_extract.py list --limit 15
python skills/window-relay/scripts/relay_extract.py health --limit 10
python skills/window-relay/scripts/relay_extract.py badge all          # Add 🟢/🟡/🔴 to sidebar titles
python skills/window-relay/scripts/relay_extract.py badge all --clear  # Restore original titles
python skills/window-relay/scripts/relay_extract.py search "ComfyUI LoRA"
python skills/window-relay/scripts/relay_extract.py extract latest --max-turns 30
python skills/window-relay/scripts/relay_extract.py export latest --out HANDOFF.md
python skills/window-relay/scripts/relay_extract.py archive <conversation_id>
```

---

## Running Tests / 运行单元测试

```bash
python -m unittest discover -s tests -v
```

---

## Privacy & Safety / 隐私与安全
- **100% Local**: Reads only your local `transcript.jsonl` and calls the official local `ConversationService` endpoint.
- **Secret Redaction**: Automatically masks `Bearer` tokens and common API key prefixes (`sk-`, `AIza`, `ghp_`).
- **Non-Destructive**: Archiving hides old windows via `UpdateConversation(archived=true)` without deleting logs; sidebar badges can be cleared cleanly at any time.

## License
MIT License — see [LICENSE](./LICENSE).
