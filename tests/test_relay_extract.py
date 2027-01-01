import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "skills" / "window-relay" / "scripts"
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

    def test_classify_health(self):
        self.assertEqual(rext.classify_health(50_000, 10)[0], "GREEN")
        self.assertEqual(rext.classify_health(500_000, 20)[0], "YELLOW")
        self.assertEqual(rext.classify_health(2_000_000, 20)[0], "RED")
        self.assertEqual(rext.classify_health(100_000, 160)[0], "RED")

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


if __name__ == "__main__":
    unittest.main()
