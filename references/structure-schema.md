# 结构资产协议

结构回答“整篇内容用什么逻辑完成论证”，骨架回答“具体怎么开口、推进和收尾”。

结构文件放在 `【06.知识库】/structures/`，使用 [../assets/structure-template.md](../assets/structure-template.md)。

## 必需 frontmatter

```yaml
type: structure
structure_id: S1
name: 问题诊断
goals: [诊断问题, 提供解法]
format_support: [short-video, long-form]
tags: [结构, 论证]
```

## 必需正文

- `## 逻辑节点`：按顺序说明每个节点的任务。
- `## 所需证据`：说明完成该结构需要哪些证据。
- `## 不适用场景`：说明何时不应使用。
- `## 格式适配`：分别说明短视频和长文如何使用。

## 设计要求

- 结构必须跨主题复用，不能绑定某一个具体行业。
- 节点描述逻辑功能，不写固定话术。
- 不与骨架重复描述注意力节奏。
- 新结构 ID 使用 `S<number>`，不得复用已有 ID。
