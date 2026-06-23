# Cross-Source Writer

Cross-Source Writer 是一个跨素材个人化写作 Skill。

它不负责收集个人语料，而是围绕一个明确选题，从 Obsidian 知识库、本人原话与经历、业务事实、书籍、文章、视频观点中取证，先生成可追溯的创作蓝图，再写短视频口播或长文。

```text
旧语料蒸馏 ─┐
             ├→ Personal Context → Cross-Source Writer → Content Auditor
Expression Spark ─┘                    ↑
                            Obsidian 素材知识库
```

## 核心原则

- 先做创作蓝图，再写完整文案。
- 默认只使用本地 Obsidian 和用户明确提供的材料。
- 不编造本人经历、客户案例、数字或立场。
- 明确区分本人证据、业务事实、外部观点和 Agent 综合推断。
- AI 初稿、AI 金句和确认成稿都不能自动回流为本人语料。
- 同一核心蓝图可分别改编为短视频和长文。

## 安装

### 从 GitHub 克隆

将整个仓库放入 Agent 的 Skills 目录：

```bash
git clone https://github.com/zxc779177631-ui/cross-source-writer.git \
  ~/.agents/skills/cross-source-writer
```

常见路径：

| Runtime | 安装路径 |
|---|---|
| Codex / 通用 Agent | `~/.agents/skills/cross-source-writer/` |
| Hermes | `~/.hermes/skills/cross-source-writer/` |
| Claude Code | `~/.claude/skills/cross-source-writer/` |
| 项目级 Skill | `<project>/.agents/skills/cross-source-writer/` |

安装后重新启动 Agent，或开启一个新会话，让运行时重新扫描 Skills。

### 使用安装包

也可以下载：

- [`packages/cross-source-writer.skill`](packages/cross-source-writer.skill)
- [`packages/cross-source-writer-2026.06.15.1.zip`](packages/cross-source-writer-2026.06.15.1.zip)

## 如何触发

直接说真实写作需求即可：

```text
围绕“用了 AI 反而更累”，结合我的语料和 Obsidian 知识库，先给我三套创作蓝图，不要直接写稿。
```

```text
用同一套核心观点，分别规划一条短视频口播和一篇公众号长文。
```

```text
这个选题帮我先选结构和骨架，再串联本人观点、书里观点和业务案例。
```

如果只是“脑子空白，想聊聊有什么可说”，应先使用 `expression-spark`；如果已有固定连载大纲并要求按模板写单集，可继续使用 `episode-scripter`。

## Obsidian 配合方式

Cross-Source Writer 默认读取当前 Obsidian vault 中的素材：

```text
【06.知识库】/structures/
【06.知识库】/skeletons/
【06.知识库】/knowledge/
【06.知识库】/quotes/
【06.知识库】/sources/
【06.知识库】/concepts/
【06.知识库】/entities/
【03.参考资料】/文案参考/
【01.客户工作】/
```

首次使用时，如果 vault 没有 `【06.知识库】/structures/`，可以把本 Skill 内的 `assets/structures/` 复制过去作为种子结构库。

## 个人语料路径

如果配合 Expression Spark，建议把完整资产库放入 Obsidian：

```text
表达资产/<user-slug>/
├── config.md
├── state.json
├── sessions/
├── topics/
├── signals/
├── profile/current.md
└── generated/
```

写稿时传整个资产库路径，而不是只传 Persona 文件：

```bash
python3 scripts/writer.py context \
  --vault "<Obsidian vault 路径>" \
  --topic "用了 AI 反而更累" \
  --entity "嘉润" \
  --format short-video \
  --persona-library "<Obsidian vault 路径>/表达资产/嘉润" \
  --output context.md
```

## CLI

`scripts/writer.py` 使用 Python 标准库，无额外 Python 依赖。

```bash
python3 scripts/writer.py --help
```

主要命令：

```bash
# 生成只读素材上下文包
python3 scripts/writer.py context \
  --vault "<Obsidian vault 路径>" \
  --topic "<选题>" \
  --entity "<人物或客户名>" \
  --format short-video \
  --persona-library "<Expression Spark 资产库路径>" \
  --output context.md

# 校验选定蓝图或成稿
python3 scripts/writer.py validate \
  --vault "<Obsidian vault 路径>" \
  --file "<蓝图或成稿路径>" \
  --persona-library "<Expression Spark 资产库路径>"

# 预览写作偏好回流
python3 scripts/writer.py feedback \
  --payload feedback.json \
  --dry-run

# 用户确认后写入写作偏好
python3 scripts/writer.py feedback \
  --payload feedback.json \
  --apply
```

## 输出位置建议

```text
【02.成品文案】/<项目>/创作蓝图/<topic-id>.md
【02.成品文案】/<项目>/<draft-id>.md
【05.我的上下文】/写作偏好/<user-slug>.md
```

候选蓝图只在对话中展示；用户选定后再保存。

## 测试

```bash
python3 -m unittest discover -s tests -v
python3 -m json.tool evals/evals.json > /dev/null
```

当前测试覆盖：

- `context` 只读生成素材包。
- 缺少个人证据时提示追问或降级。
- 第一人称经历必须有个人证据。
- 结构和骨架 ID 必须可解析。
- 人设知识边界必须检查。
- 大段照搬外部来源会被拒绝。
- 写作偏好回流不能污染 Persona 或 Expression Spark。

## 项目结构

```text
cross-source-writer/
├── SKILL.md
├── README.md
├── assets/
├── evals/
├── references/
├── scripts/writer.py
└── tests/test_writer.py
```
