# Personal Context 接口

写作 Skill 只消费个人上下文，不负责蒸馏 Persona 或登记长期语料。

## 可接受输入

### Expression Spark 资产库

优先通过：

```bash
python3 expression-spark/scripts/library.py context \
  --library "<资产库路径>" \
  --query "<主题>" \
  --limit 8
```

可使用：

- `profile/current.md`
- `signals/` 中 `confirmed`、`recurring`、`contradicted` 信号
- 与主题相关的 `topics/`
- `sessions/` 中经确认的准确原话
- 用户确认生成的 Persona Skill

### 旧语料蒸馏结果

旧语料流程应输出相同能力：

- 能定位的原始证据。
- 明确区分已确认、重复出现、推断和矛盾。
- 表达边界与不可编造规则。
- 证据截止时间。

## 证据优先级

1. 与主题直接相关的准确原话和事实。
2. 用户明确确认的价值观或立场。
3. 跨会话重复出现的表达模式。
4. 暂定信号和 Agent 推断。

发生矛盾时保留两边，不强行统一人设。

## 不足处理

- 不因已有 Persona 就假设用户对新主题的立场。
- 缺少相关个人证据时，每轮只问一个具体问题，最多三轮。
- 用户不愿补充时，生成非本人化证据稿，并在蓝图风险中说明限制。
- 新原话如需保存，交由 `expression-spark` 展示审阅卡并获得确认。

## 回流隔离

| 产生内容 | 去向 |
|---|---|
| 用户在追问中新说出的经历或观点 | 经审阅后进入 `expression-spark` |
| 用户确认的结构、骨架、长度和修改偏好 | 写作偏好文件 |
| AI 初稿、AI 金句、完整成稿 | 不得进入本人语料或 Persona 证据 |
