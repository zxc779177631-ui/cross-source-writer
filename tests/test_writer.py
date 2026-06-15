from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "writer.py"


class WriterCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.vault = self.root / "vault"
        self.persona = self.root / "persona"
        self.vault.mkdir()
        self.persona.mkdir()
        self.write_vault(
            "【06.知识库】/structures/S3_观点辩论.md",
            """---
type: structure
structure_id: S3
name: 观点辩论
format_support: [short-video, long-form]
---
# 观点辩论
流行观点、反方证据、本人判断和新定义。
""",
        )
        self.write_vault(
            "【06.知识库】/skeletons/A2_反常识破局.md",
            """---
type: skeleton
skeleton_id: A2
content_type: 短视频口播脚本
---
# 反常识破局
适合认知纠偏和观点输出。
""",
        )
        self.write_vault(
            "【06.知识库】/skeletons/C1_认知降维.md",
            """---
type: skeleton
skeleton_id: C1
content_type: 公众号干货文章
---
# 认知降维
适合长文展开。
""",
        )
        self.write_vault(
            "【06.知识库】/skeletons/C6_旧骨架缺少ID.md",
            """---
type: skeleton
content_type: 置顶人设文案
---
# 旧骨架
文件名符合规范，但旧文件没有 skeleton_id。
""",
        )
        self.write_vault(
            "【06.知识库】/entities/客户_测试.md",
            """---
type: entity
---
# 客户_测试
不使用未经确认的专业术语。
""",
        )
        self.write_vault(
            "【06.知识库】/quotes/金句_AI效率.md",
            """---
type: quotes
summary: AI效率观点
---
# AI 效率
AI 的价值不是让人研究更多工具，而是减少维护成本。
""",
        )
        self.write_persona(
            "sessions/2026/06/session-01.md",
            """---
type: session
---
# 一次真实表达
我之前花了两天半部署 AI，最后发现自己在研究工具，不是在解决问题。
""",
        )
        self.write_persona(
            "signals/tentative.md",
            """---
type: voice
status: tentative
---
# 暂定信号
用户永远反对所有 AI 工具。
""",
        )
        self.write_persona(
            "signals/confirmed.md",
            """---
type: stance
status: confirmed
---
# 已确认信号
用户确认判断 AI 工具时会优先考虑维护成本。
""",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_vault(self, relative: str, text: str) -> Path:
        path = self.vault / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_persona(self, relative: str, text: str) -> Path:
        path = self.persona / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def valid_draft(self, name: str = "draft.md") -> Path:
        return self.write_vault(
            f"【02.成品文案】/{name}",
            """---
type: cross-source-draft
status: draft
topic: AI效率
topic_id: ai-efficiency
project: test
entity_path: "【06.知识库】/entities/客户_测试.md"
format: short-video
structure_id: S3
skeleton_ids: [A2]
source_paths: ["【06.知识库】/quotes/金句_AI效率.md", "persona:sessions/2026/06/session-01.md"]
personal_evidence_paths: ["persona:sessions/2026/06/session-01.md"]
knowledge_boundary_checked: true
---
# AI 为什么让我更累

我之前花了两天半部署 AI，最后发现问题不是工具不够强，而是维护成本太高。

## 来源与使用说明

| source_id | 类型 | 来源 | 使用方式 | 支持内容 |
|---|---|---|---|---|
| src-1 | external-viewpoint | `【06.知识库】/quotes/金句_AI效率.md` | 转述 | 维护成本 |
| src-2 | personal-evidence | `persona:sessions/2026/06/session-01.md` | 个人证据 | 第一人称经历 |
""",
        )

    def test_context_is_read_only_and_includes_personal_evidence(self) -> None:
        before = sorted(path.relative_to(self.vault) for path in self.vault.rglob("*"))
        result = self.run_cli(
            "context",
            "--vault",
            str(self.vault),
            "--topic",
            "AI 效率和维护成本",
            "--entity",
            "测试",
            "--format",
            "short-video",
            "--persona-library",
            str(self.persona),
        )
        after = sorted(path.relative_to(self.vault) for path in self.vault.rglob("*"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, after)
        self.assertIn("personal-evidence", result.stdout)
        self.assertIn("优先考虑维护成本", result.stdout)
        self.assertNotIn("永远反对所有 AI 工具", result.stdout)
        self.assertIn("Network accessed: no", result.stdout)
        self.assertIn("structure", result.stdout)
        self.assertIn("skeleton", result.stdout)

    def test_context_without_persona_requests_specific_followup_or_downgrade(self) -> None:
        result = self.run_cli(
            "context",
            "--vault",
            str(self.vault),
            "--topic",
            "AI 效率",
            "--format",
            "long-form",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No relevant personal evidence found", result.stdout)

    def test_validate_accepts_traceable_draft(self) -> None:
        draft = self.valid_draft()
        result = self.run_cli(
            "validate",
            "--vault",
            str(self.vault),
            "--file",
            str(draft),
            "--persona-library",
            str(self.persona),
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(result.stdout)["ok"])

    def test_validate_rejects_first_person_without_personal_evidence(self) -> None:
        draft = self.valid_draft()
        text = draft.read_text(encoding="utf-8")
        text = text.replace(
            'source_paths: ["【06.知识库】/quotes/金句_AI效率.md", "persona:sessions/2026/06/session-01.md"]',
            'source_paths: ["【06.知识库】/quotes/金句_AI效率.md"]',
        ).replace(
            'personal_evidence_paths: ["persona:sessions/2026/06/session-01.md"]',
            "personal_evidence_paths: []",
        )
        draft.write_text(text, encoding="utf-8")
        result = self.run_cli(
            "validate", "--vault", str(self.vault), "--file", str(draft), "--json"
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("first-person", result.stdout)

    def test_validate_rejects_unknown_structure_and_skeleton(self) -> None:
        draft = self.valid_draft()
        text = draft.read_text(encoding="utf-8").replace("structure_id: S3", "structure_id: S99")
        text = text.replace("skeleton_ids: [A2]", "skeleton_ids: [A99]")
        draft.write_text(text, encoding="utf-8")
        result = self.run_cli(
            "validate",
            "--vault",
            str(self.vault),
            "--file",
            str(draft),
            "--persona-library",
            str(self.persona),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown structure_id", result.stdout)
        self.assertIn("unknown skeleton_id", result.stdout)

    def test_validate_accepts_filename_derived_skeleton_id(self) -> None:
        draft = self.valid_draft()
        text = draft.read_text(encoding="utf-8").replace("skeleton_ids: [A2]", "skeleton_ids: [C6]")
        draft.write_text(text, encoding="utf-8")
        result = self.run_cli(
            "validate",
            "--vault",
            str(self.vault),
            "--file",
            str(draft),
            "--persona-library",
            str(self.persona),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_validate_requires_knowledge_boundary_check(self) -> None:
        draft = self.valid_draft()
        text = draft.read_text(encoding="utf-8").replace(
            "knowledge_boundary_checked: true", "knowledge_boundary_checked: false"
        )
        draft.write_text(text, encoding="utf-8")
        result = self.run_cli(
            "validate",
            "--vault",
            str(self.vault),
            "--file",
            str(draft),
            "--persona-library",
            str(self.persona),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("knowledge_boundary_checked", result.stdout)

    def test_validate_rejects_large_exact_copy(self) -> None:
        copied = (
            "很多人以为只要增加更多工具就能提高效率，但真正拖慢工作的往往是维护、"
            "迁移、解释和反复配置的成本，这些成本不断累积，最后让人没有时间处理真正的问题。"
        )
        source = self.write_vault("【06.知识库】/sources/长段落.md", f"# 来源\n\n{copied}\n")
        draft = self.valid_draft()
        text = draft.read_text(encoding="utf-8")
        text = text.replace(
            'source_paths: ["【06.知识库】/quotes/金句_AI效率.md",',
            f'source_paths: ["{source.relative_to(self.vault).as_posix()}", "【06.知识库】/quotes/金句_AI效率.md",',
        ).replace(
            "# AI 为什么让我更累\n\n",
            f"# AI 为什么让我更累\n\n{copied}\n\n",
        )
        draft.write_text(text, encoding="utf-8")
        result = self.run_cli(
            "validate",
            "--vault",
            str(self.vault),
            "--file",
            str(draft),
            "--persona-library",
            str(self.persona),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("large exact copy", result.stdout)

    def test_feedback_dry_run_then_apply_and_skip_duplicate(self) -> None:
        artifact = self.valid_draft()
        payload = self.root / "feedback.json"
        payload.write_text(
            json.dumps(
                {
                    "confirmed": True,
                    "vault": str(self.vault),
                    "user_slug": "test-user",
                    "preferences": [
                        {
                            "id": "pref-structure-debate",
                            "type": "structure",
                            "value": "观点内容优先使用观点辩论结构",
                            "context": "短视频",
                            "source_artifact": artifact.relative_to(self.vault).as_posix(),
                            "user_confirmed": True,
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        target = self.vault / "【05.我的上下文】/写作偏好/test-user.md"
        dry_run = self.run_cli("feedback", "--payload", str(payload), "--dry-run")
        self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
        self.assertFalse(target.exists())
        apply = self.run_cli("feedback", "--payload", str(payload), "--apply")
        self.assertEqual(apply.returncode, 0, apply.stderr)
        self.assertTrue(target.exists())
        self.assertIn("观点辩论", target.read_text(encoding="utf-8"))
        duplicate = self.run_cli("feedback", "--payload", str(payload), "--apply")
        self.assertEqual(json.loads(duplicate.stdout)["duplicates_skipped"], 1)
        self.assertEqual(target.read_text(encoding="utf-8").count("## pref-structure-debate"), 1)

    def test_feedback_rejects_ai_draft_and_unconfirmed_preference(self) -> None:
        artifact = self.valid_draft()
        payload = self.root / "bad-feedback.json"
        payload.write_text(
            json.dumps(
                {
                    "confirmed": True,
                    "vault": str(self.vault),
                    "user_slug": "test-user",
                    "ai_draft": "不能进入写作偏好",
                    "preferences": [
                        {
                            "id": "pref-bad",
                            "type": "tone",
                            "value": "直接",
                            "source_artifact": artifact.relative_to(self.vault).as_posix(),
                            "user_confirmed": False,
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        result = self.run_cli("feedback", "--payload", str(payload), "--dry-run")
        self.assertEqual(result.returncode, 2)
        self.assertIn("forbidden content fields", result.stderr)

    def test_version(self) -> None:
        result = self.run_cli("version")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "2026.06.15.1")


if __name__ == "__main__":
    unittest.main()
