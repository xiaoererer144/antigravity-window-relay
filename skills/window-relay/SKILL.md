---
name: window-relay
description: >-
  Zero-daemon Antigravity session and memory toolkit: extract high-signal
  project memory from any local conversation, spawn a fresh relay window,
  full-text search across all past conversations, inspect context-bloat health,
  export HANDOFF.md snapshots, and safely archive old windows via
  ConversationService.
---

# Window Relay · 跨窗记忆接力与会话管家 (v1.1.0)

A lightweight, zero-daemon toolkit for managing Antigravity conversation memory and session lifecycle without dragging raw tool noise into fresh context windows.

## Bundled Script

`scripts/relay_extract.py` (Python 3 stdlib only — cross-platform Windows/macOS/Linux, zero external dependencies).

Locate the script relative to this `SKILL.md` directory (`<plugin_dir>/skills/window-relay/scripts/relay_extract.py`).

## Workflows

### 1. Pull Memory / Handoff Summary (`list` + `extract`)
1. Discover conversations (with live size, turn count, and health status):
   ```powershell
   python "<script_path>" list --limit 15
   ```
2. Extract a high-signal digest (`running`, `latest`, `current`, UUID/prefix, or title keyword):
   ```powershell
   python "<script_path>" extract <target> --max-turns 30
   ```
   - Automatically strips raw tool outputs, base64 payloads, and secrets.
   - If a key artifact (e.g., spec/plan/gallery `.md`) is listed in `ARTIFACTS`, read only that file when needed.
3. Synthesize into 5 clean sections (**项目目标 / 已完成进度与决策 / 偏好与避雷 / 关键路径与产物 / 下一步待办**) and either continue seamlessly in the current window or present the copy-ready handoff block.

### 2. One-Click Relay to a Fresh Window (`spawn` + optional `--archive-source`)
1. Extract the source window and write a concise handoff brief to a UTF-8 file (e.g., `scratch/handoff_prompt.txt`).
2. Spawn a fresh preloaded conversation via official `ConversationService/CreateConversation`:
   ```powershell
   python "<script_path>" spawn --title "<short title>" --prompt-file "<handoff_prompt.txt>" [--project-id "<project_id>"] [--archive-source "<old_conv_id>"]
   ```
   - Only pass `--archive-source` when the user asks to archive/clean up the old window after relaying.
3. Return the new conversation as a clickable link `[<title>](conversation://<new_id>)`.

### 3. Cross-Window Full-Text Memory Search (`search`)
When the user wants to find where a topic, command, error, or prompt was discussed previously:
```powershell
python "<script_path>" search "<keywords>" --limit 10
```
- Supports space-separated multi-keyword AND search across all local transcripts.
- Present matches cleanly with clickable `[<title>](conversation://<id>)` links, dates, and matched snippets.

### 4. Session Health Check (`health`)
When the user wants to see which conversations are getting bloated/slow:
```powershell
python "<script_path>" health --limit 15
```
- Reports transcript size, turn count, and health tier (`🟢 Healthy`, `🟡 Growing`, `🔴 Bloated — relay recommended`).

### 5. Export `HANDOFF.md` & Safe Archive (`export` / `archive`)
- Export a structured Markdown snapshot to disk:
  ```powershell
  python "<script_path>" export <target> --out "<path/to/HANDOFF.md>"
  ```
- Safely archive (hide without deleting logs) or unarchive a conversation:
  ```powershell
  python "<script_path>" archive <target>
  python "<script_path>" archive <target> --unarchive
  ```

## Guardrails
- **Never dump raw `transcript.jsonl` into context**: always use `relay_extract.py`.
- **Never fabricate details**: only include verified decisions, paths, and preferences from the extracted digest or artifacts.
- **Never leak secrets**: keep API keys, passwords, and tokens redacted.
- **Never delete conversations**: use `archive` (reversible) instead of `DeleteConversation`.
