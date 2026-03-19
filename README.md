# GirlFriendAI Assistant

> 让 AI 女友活起来 — 基于 OpenClaw + 飞书

## 这是什么？

一个将女友聊天风格从微信记录中克隆出来，并在飞书上持续运行的系统。四个模块协同工作：

- **PersonalityAnalysis** — 分析微信聊天记录，提炼说话风格，生成 system prompt
- **FindMe** — 在自然的时间点主动代她发送消息
- **Memory** — 将每日对话提炼为长期记忆，让她记住发生过的事
- **VoicePlay** — 实时用 TTS 朗读她的回复（仅支持 macOS）

## 工作原理

```
微信导出 → PersonalityAnalysis → system prompt → OpenClaw（她的人格）
                                                        ↕ 飞书消息
                 FindMe ──────────────────────────────→ 主动发消息
                 Memory ←────── 读取对话历史 ──────── 提炼记忆
                 VoicePlay ←─── 检测新回复 ─────────── 播放语音
```

## 环境要求

- Python >= 3.9
- [OpenClaw](https://openclaw.io) 已安装并运行（Gateway 监听 18789 端口）
- 飞书机器人已配置（见 [docs/setup.md](docs/setup.md)）
- macOS（VoicePlay 使用 `afplay`；其他模块跨平台）

## 快速开始

**1. 分析聊天记录，生成人格**

```bash
python src/PersonalityAnalysis/analysis_chat.py your_export.json
# 输出到 src/PersonalityAnalysis/output/system_prompt.txt
```

将生成的 `system_prompt.txt` 粘贴到 OpenClaw 的 SOUL.md — 这是赋予她风格的关键。

**2. 配置 FindMe（主动发消息）**

```bash
cp src/FindMe/.env.example src/FindMe/.env
# 填写 GATEWAY_TOKEN 和 SESSION_KEY

python src/FindMe/ping.py                    # 测试单次发送（dev 模式）
ENV=prod python src/FindMe/scheduler.py      # 启动调度器
```

**3. 配置 Memory（长期记忆）**

```bash
cp src/Memory/.env.example src/Memory/.env
# 填写 AI_API_KEY 和 EMBEDDING_API_KEY

python src/Memory/scheduler.py --run-now  # 立即提炼昨天的记忆
python src/Memory/scheduler.py            # 启动每日调度（04:00 执行）
```

**4. 配置 VoicePlay（语音播放）**

```bash
cp src/VoicePlay/.env.example src/VoicePlay/.env
# 填写 GATEWAY_TOKEN 和 TTS_API_KEY

python src/VoicePlay/watcher.py  # 开始监听新消息
```

## 模块说明

| 模块 | 功能 | 入口 |
|------|------|------|
| PersonalityAnalysis | 解析微信导出 → 生成 system prompt | `analysis_chat.py <json>` |
| FindMe | 按计划主动发送消息 | `scheduler.py` / `ping.py` |
| Memory | 提炼并注入长期记忆 | `Memory/scheduler.py` |
| VoicePlay | 实时将回复转为语音播放 | `watcher.py` |

完整文档见 [`docs/`](docs/)。

## 项目结构

```
GirlFriendAIAsstitant/
├── src/
│   ├── FindMe/
│   │   ├── .env.example         # 配置模板
│   │   ├── gateway.py           # OpenClaw HTTP 客户端
│   │   ├── content.py           # 消息内容（场景文案 + 联网搜索）
│   │   ├── session_guard.py     # 冷却逻辑（读取 JSONL）
│   │   ├── ping.py              # 单次完整发送流程
│   │   └── scheduler.py         # 定时调度器
│   ├── Memory/
│   │   ├── .env.example         # 配置模板
│   │   ├── extractor.py         # JSONL 读取 + AI 提炼
│   │   ├── embedder.py          # 批量 embedding API
│   │   ├── store.py             # SQLite + float32 BLOB 存储
│   │   ├── retriever.py         # 余弦相似度语义检索
│   │   ├── injector.py          # 写入 memory.md 到 OpenClaw workspace
│   │   └── scheduler.py         # 每日调度 + CLI
│   ├── VoicePlay/
│   │   ├── .env.example         # 配置模板
│   │   ├── watcher.py           # JSONL 轮询（0.5s 间隔）
│   │   ├── rewriter.py          # 将回复改写为口语风格
│   │   ├── tts.py               # TTS API → mp3
│   │   └── player.py            # afplay 播放
│   └── PersonalityAnalysis/
│       ├── analysis_chat.py     # 分析脚本
│       └── output/              # 生成文件（已 gitignore）
│           ├── system_prompt.txt
│           ├── chat_analysis_report.txt
│           └── her_messages_sample.txt
├── docs/
│   ├── setup.md                 # 环境配置指南
│   ├── findme.md                # FindMe 模块文档
│   ├── memory.md                # Memory 模块文档
│   └── personality.md           # PersonalityAnalysis 文档
├── LICENSE
├── pyproject.toml
└── README.md
```

## 技术栈

- **OpenClaw Gateway** — 本地 HTTP 代理，转发请求到飞书，维护对话上下文
- **飞书** — 即时通讯平台，以 JSONL 格式存储对话历史
- **SQLite + numpy** — 向量存储（embedding 序列化为 float32 BLOB）
- **schedule** — 轻量级定时调度库
- **stdlib only** — 除 `schedule` 和 `numpy` 外无第三方依赖

## License

MIT
