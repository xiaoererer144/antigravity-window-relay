import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = REPO_ROOT / "skills" / "window-relay" / "scripts"
MCP_SERVER = REPO_ROOT / "mcp" / "server.py"
sys.path.insert(0, str(SCRIPT_DIR))

import relay_extract as rext  # noqa: E402


class TestWindowRelay(unittest.TestCase):
    def test_clean_user_text_strips_tags(self):
        raw = (
            "<USER_REQUEST>\n帮我整理交接摘要\n</USER_REQUEST>\n"
            "<ADDITIONAL_METADATA>\nTime: 2027\n</ADDITIONAL_METADATA>"
        )
        self.assertEqual(rext.clean_user_text(raw), "帮我整理交接摘要")

    def test_redact_secrets(self):
        sample = "Use Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abcdef and sk-1234567890abcdefghij"
        redacted = rext.redact_secrets(sample)
        self.assertNotIn("eyJhbGci", redacted)
        self.assertNotIn("sk-1234567890", redacted)
        self.assertIn("[REDACTED]", redacted)
        self.assertIn("[REDACTED_KEY]", redacted)

    def test_classify_health_and_strip_badge(self):
        self.assertEqual(rext.classify_health(300_000, 80, last_ctx=150_000, recent_latency=0.3, base_latency=0.2)[0], "GREEN")
        self.assertEqual(rext.classify_health(500_000, 120, last_ctx=300_000, recent_latency=0.4, base_latency=0.2)[0], "YELLOW")
        self.assertEqual(rext.classify_health(500_000, 120, last_ctx=420_000, recent_latency=0.4, base_latency=0.2)[0], "RED")
        self.assertEqual(rext.classify_health(500_000, 120, last_ctx=120_000, recent_latency=1.5, base_latency=0.2)[0], "RED")
        self.assertEqual(rext.strip_health_badge("🔴 🟡 豆包语音输入"), "豆包语音输入")
        self.assertTrue(rext.is_window_stalled("RUN_STATE_RUNNING", {"lastLogAgeMin": 5.0}, is_current=False))
        self.assertTrue(rext.is_window_stalled("LOCAL", {"lastLogAgeMin": 4.0, "awaitingReply": True}, is_current=False))
        self.assertFalse(rext.is_window_stalled("RUN_STATE_RUNNING", {"lastLogAgeMin": 5.0}, is_current=True))

    def test_extract_and_search_on_temp_brain(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_env = os.environ.get("ANTIGRAVITY_BRAIN_DIR")
            old_ls = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
            os.environ["ANTIGRAVITY_BRAIN_DIR"] = tmp
            os.environ["ANTIGRAVITY_LS_ADDRESS"] = ""
            try:
                conv_id = "11111111-2222-3333-4444-555555555555"
                log_dir = Path(tmp) / conv_id / ".system_generated" / "logs"
                log_dir.mkdir(parents=True)
                tpath = log_dir / "transcript.jsonl"
                records = [
                    {
                        "step_index": 0,
                        "type": "USER_INPUT",
                        "source": "USER",
                        "content": "<USER_REQUEST>\n帮我配置 ComfyUI 路径在 D:\\AI-Draw\\ComfyUI\\）然后测试\n</USER_REQUEST>",
                    },
                    {
                        "step_index": 1,
                        "type": "PLANNER_RESPONSE",
                        "source": "MODEL",
                        "content": "已确认 ComfyUI 路径并生成 LoRA 配置。",
                    },
                ]
                tpath.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")

                digest = rext.extract_conversation(conv_id)
                self.assertEqual(digest["totalTurns"], 2)
                self.assertIn("D:\\AI-Draw\\ComfyUI\\", digest["referencedPaths"])

                hits = rext.search_conversations("ComfyUI LoRA")
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0]["conversationId"], conv_id)

                md = rext.render_handoff_markdown(digest)
                self.assertIn("# Window Relay Snapshot", md)
                self.assertIn("ComfyUI", md)
            finally:
                if old_env is None:
                    os.environ.pop("ANTIGRAVITY_BRAIN_DIR", None)
                else:
                    os.environ["ANTIGRAVITY_BRAIN_DIR"] = old_env
                if old_ls is None:
                    os.environ.pop("ANTIGRAVITY_LS_ADDRESS", None)
                else:
                    os.environ["ANTIGRAVITY_LS_ADDRESS"] = old_ls

    def test_mcp_stdio_server_protocol(self):
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "ui://window-relay/dashboard.html"}},
        ]
        proc = subprocess.run(
            [sys.executable, str(MCP_SERVER)],
            input="\n".join(json.dumps(r) for r in reqs) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [json.loads(l) for l in proc.stdout.strip().splitlines() if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "window-relay-ui")
        tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
        self.assertIn("open_dashboard", tool_names)
        self.assertIn("app_sync_badges", tool_names)
        res_content = lines[2]["result"]["contents"][0]
        self.assertEqual(res_content["mimeType"], "text/html;profile=mcp-app")
        self.assertIn("<!doctype html>", res_content["text"].lower())


if __name__ == "__main__":
    unittest.main()
