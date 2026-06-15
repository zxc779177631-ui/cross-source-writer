---
name: cross-source-writer
description: |
  跨素材个人化写作：围绕一个明确选题，从 Obsidian 知识库、本人原话与经历、业务事实、书籍、文章、视频观点中取证，先生成三套可追溯创作蓝图，用户选定后再写短视频口播或长文。适用于“围绕这个选题找素材并写稿”“用我的语料和知识库交叉创作”“先选结构和骨架再写”“把同一主题改成口播和长文”。不用于日常语料采集、旧语料 Persona 蒸馏、系列规划、发布，或用户只要求机械改字。
---

# Cross-Source Writer

把写作分成“取证、蓝图、成稿、审校”，不要从选题直接跳到完整文案。

## 核心边界

- 把 `expression-spark` 或 Persona 当作个人证据来源，不把它们当作万能代写风格。
- 把结构用于组织整篇逻辑，把骨架用于控制开口、推进、转折和收尾。
- 默认只检索本地 Obsidian。只有用户明确要求联网时才补充网络材料。
- 不编造本人经历、客户案例、数字或立场。
- AI 初稿、AI 金句和用户确认的完整成稿都不得自动回流为本人语料。
- 候选蓝图只在对话中展示；用户选定后才保存蓝图和 `status: draft` 成稿。

## 开始前读取

按任务需要读取：

- 设计蓝图与成稿时：[references/creation-model.md](references/creation-model.md)
- 判断来源归属和引用方式时：[references/source-policy.md](references/source-policy.md)
- 接入 `expression-spark`、Persona 或旧语料蒸馏结果时：[references/personal-context-interface.md](references/personal-context-interface.md)
- 新增或检查结构资产时：[references/structure-schema.md](references/structure-schema.md)

使用 [assets/blueprint-template.md](assets/blueprint-template.md)、[assets/draft-template.md](assets/draft-template.md) 和 [assets/feedback-template.md](assets/feedback-template.md)。

首次使用时检查 vault 是否存在 `【06.知识库】/structures/`。缺失时，先告知用户，再把 `assets/structures/` 中的种子结构复制到该目录；不要覆盖已有同名结构。

## 工作流

### 1. 收集写作任务

确认选题、目标受众、内容目标、人物身份和目标格式。每次缺少关键信息时只问一个主要问题。

目标格式固定为：

- `short-video`：短视频口播。
- `long-form`：公众号、专栏或其他长文。

### 2. 生成只读素材上下文

```bash
python3 scripts/writer.py context \
  --vault "<vault路径>" \
  --topic "<选题>" \
  --entity "<人物或客户名>" \
  --format short-video \
  --persona-library "<expression-spark资产库>" \
  --output "<临时目录>/cross-source-context.md"
```

`context` 只做检索、分类和证据整理。不要把脚本排序结果直接当作最终创作判断。

### 3. 判断个人证据是否够用

个人证据至少要支持本稿需要使用的第一人称经历、判断或立场。

证据不足时：

1. 每轮只问一个具体问题，最多追问三轮。
2. 优先询问可填入结构节点的经历、选择、反对意见或判断。
3. 用户不想补充时，降级为“非本人化证据稿”，不得使用未经支持的第一人称经历。
4. 用户新说出的原话需要长期保存时，转交 `expression-spark` 审阅，不在本 Skill 内直接登记。

### 4. 展示三套创作蓝图

使用蓝图模板展示：

- 推荐方案 1 套，备选方案 2 套。
- 每套包含核心主张、观点张力、结构、1–2 个骨架、来源地图、本人注入点、内容气质和风险。
- 明确区分“本人说过”“外部来源观点”“Agent 综合推断”。

等待用户选择或修改。候选蓝图不得写入 Obsidian。

### 5. 保存选定蓝图并写稿

用户选定后：

- 优先使用 `obsidian ... silent` 写入 `【02.成品文案】/<项目>/创作蓝图/<topic-id>.md`。
- 按选定蓝图生成 `status: draft` 的短视频或长文。
- 同一核心蓝图改编为另一格式时，保持主张和证据一致，重新选择格式适配的骨架。
- 正文保持干净，在末尾附独立的“来源与使用说明”。

### 6. 校验与审校

```bash
python3 scripts/writer.py validate \
  --vault "<vault路径>" \
  --file "<蓝图或成稿路径>" \
  --persona-library "<expression-spark资产库>"
```

修复所有错误。警告需要人工判断。用户确认后把状态改为 `approved`，再调用 `content-auditor`。

### 7. 分层回流写作偏好

只记录用户明确确认的写作偏好：

```bash
python3 scripts/writer.py feedback --payload feedback.json --dry-run
python3 scripts/writer.py feedback --payload feedback.json --apply
```

禁止把 AI 初稿、完整成稿或 Persona 信号放入 feedback payload。

## 保存规则

- 结构资产：`【06.知识库】/structures/`
- 选定蓝图：`【02.成品文案】/<项目>/创作蓝图/`
- 初稿与成稿：`【02.成品文案】/<项目>/`
- 写作偏好：`【05.我的上下文】/写作偏好/<user-slug>.md`

优先使用 Obsidian CLI 的 `silent` 模式。不要修改 `【04.原始资料】/`。

## 不应触发

- 用户不知道说什么、需要聊天激发表达：使用 `expression-spark`。
- 用户要导入旧语料并蒸馏 Persona：使用独立的 Persona 蒸馏流程。
- 用户要规划一整套连载：使用 `series-planner`。
- 用户已有固定连载大纲并要求按旧模板写单集：可使用 `episode-scripter`。
- 用户只要求审稿：使用 `content-auditor`。
