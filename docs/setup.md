# 环境配置指南

## 1. 安装 Python 依赖

```bash
pip install -e .
# 或者单独安装
pip install schedule numpy
```

## 2. OpenClaw 配置

OpenClaw 是本地运行的 AI Gateway，负责转发请求到飞书并维护对话上下文。

### 检查 Gateway 状态

```bash
openclaw gateway status
# 应输出：Gateway running on port 18789
```

### 获取 GATEWAY_TOKEN

打开 OpenClaw 控制台，在「设置 → API Token」中复制 Bearer Token，填入各模块的 `.env`：

```
GATEWAY_TOKEN=your_gateway_token_here
```

## 3. 飞书机器人配置

### 获取 SESSION_KEY

SESSION_KEY 是 OpenClaw 用于路由消息到特定飞书会话的标识符，格式：

```
agent:main:feishu:direct:<open_id>
```

在 OpenClaw 日志中，每次飞书消息到达时会打印 session key。也可以在 OpenClaw 控制台的「Sessions」列表中找到。

将其填入 `src/FindMe/.env`：

```
SESSION_KEY=agent:main:feishu:direct:your_open_id_here
```

## 4. 找到 SESSION_JSONL 路径

SESSION_JSONL 是 OpenClaw 保存飞书对话历史的 JSONL 文件，用于：
- FindMe 的 `session_guard.py`（判断是否正在聊天）
- Memory 的 `extractor.py`（提炼对话记忆）

文件路径格式：

```
~/.openclaw/agents/main/sessions/<session_id>.jsonl
```

**找到 session_id 的方法**：

```bash
ls ~/.openclaw/agents/main/sessions/
# 列出所有 session 文件，找到对应飞书私信的那个
# 可以用 tail 查看最新一行确认
tail -1 ~/.openclaw/agents/main/sessions/<uuid>.jsonl | python3 -m json.tool
```

在 `.env` 中填入相对 `$HOME` 的路径：

```
SESSION_KEY=agent:main:feishu:direct:your_open_id_here
```

> 注意：SESSION_JSONL 路径现已由代码从 `sessions.json` 自动解析，无需手动配置。

## 5. Memory 模块的 API Key

Memory 模块需要一个支持 OpenAI 兼容 API 的服务，用于：
- 对话提炼（chat completions）
- 文本向量化（embeddings）

推荐使用 `gpt-4o-mini` + `text-embedding-3-small`，成本极低（每天几分钱）。

将 API Key 填入 `src/Memory/.env`：

```
AI_API_KEY=sk-...
EMBEDDING_API_KEY=sk-...
```

## 6. 配置 system_prompt 到 OpenClaw

运行 PersonalityAnalysis 生成 `system_prompt.txt` 后，将其内容配置为 OpenClaw 的 SOUL（角色设定）：

1. 打开 OpenClaw 控制台 → 「Agents → main → SOUL.md」
2. 将 `src/PersonalityAnalysis/output/system_prompt.txt` 的内容粘贴进去
3. 保存后立即生效

此后AI女友（飞书中的 AI）就会以对应的说话风格回复。
