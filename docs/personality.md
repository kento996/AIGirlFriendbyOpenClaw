# PersonalityAnalysis — 生成 AI 女友的人格画像

## 概述

`analysis_chat.py` 读取微信聊天记录的 JSON 导出文件，统计分析说话风格，输出：

1. `chat_analysis_report.txt` — 人类可读的分析报告
2. `system_prompt.txt` — 可直接用于 LLM 的 system prompt
3. `her_messages_sample.txt` — 随机抽样的 50 条真实消息

所有输出文件保存在 `src/PersonalityAnalysis/output/` 目录下。

## 运行方式

```bash
python src/PersonalityAnalysis/analysis_chat.py <chat.json>
```

示例：

```bash
python src/PersonalityAnalysis/analysis_chat.py wechat_export.json
# ✅ 分析报告已保存：src/PersonalityAnalysis/output/chat_analysis_report.txt
# ✅ System Prompt 已保存：src/PersonalityAnalysis/output/system_prompt.txt
# ✅ 消息样本已保存：src/PersonalityAnalysis/output/her_messages_sample.txt
```

## 输入格式

微信聊天记录导出的 JSON 格式（通过第三方工具导出）：

```json
{
  "session": {
    "displayName": "她的微信名",
    "nickname": "你给她起的备注"
  },
  "messages": [
    {
      "type": "文本消息",
      "content": "你最近在忙什么呀",
      "isSend": 0,
      "formattedTime": "2025-01-01 22:30:00"
    }
  ]
}
```

字段说明：
- `isSend: 0` — 她发的消息（分析对象）
- `isSend: 1` — 你发的消息（用于构建对话对）
- `type: "文本消息"` — 只分析文本，跳过图片/语音等

## 分析内容

| 分析项 | 说明 |
|--------|------|
| 消息长度 | 平均字数、短/中/长消息分布 |
| 表情使用 | 微信表情（`[嘿哈]` 格式）和 Unicode emoji Top15 |
| 高频短语 | 2-4字 n-gram，提取口头禅 |
| 句式特征 | 疑问句比例、感叹句比例、哈哈/啊的使用频率 |
| 活跃时间 | 发消息最多的小时段 Top5 |
| 称呼方式 | 她叫你什么（宝/老公/笨蛋等）的频次 |

## 输出文件说明

### `system_prompt.txt`

包含完整的 LLM system prompt，格式：

```
你是{name}，用户的女朋友。你需要完全以她的身份和说话方式与用户聊天。

## 身份背景
## 说话风格
## 真实消息样本（模仿这种语气）
## 重要规则
```

### `chat_analysis_report.txt`

人类可读的统计报告，用于核对分析结果是否准确，不直接输入 LLM。

### `her_messages_sample.txt`

随机抽取的 50 条真实消息，可用于：
- 补充 system prompt 中的样本
- 交给更强的 LLM（如 Claude Opus）做更深度的风格分析

## 配置到 OpenClaw

生成 `system_prompt.txt` 后，将其内容复制到 OpenClaw 的 SOUL 配置：

1. 打开 OpenClaw 控制台
2. 进入「Agents → main → SOUL.md」
3. 将 `system_prompt.txt` 全文粘贴进去
4. 保存，立即生效

此后飞书中的 AI 就会以她的风格说话。建议在 system_prompt 末尾加上 Memory 模块的记忆注入路径说明，让 AI 知道去读取 `memory.md`。
