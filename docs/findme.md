# FindMe — AI 女友不定时主动找你聊天

## 概述

FindMe 模块实现了一个可扩展的主动消息系统：在设定的时间点，自动向用户发送一条 AI 女友风格的消息，模拟她主动找你聊天的行为。

## 架构

```
scheduler.py          # 定时触发（唯一入口）
    └── ping.py       # 执行一次完整流程
        ├── session_guard.py  # 判断"现在该不该发"
        ├── content.py        # 生成"她说什么"
        └── gateway.py        # 发到飞书
```

各层职责严格隔离，互不包含业务逻辑。

## 环境配置

复制并编辑 `.env`：

```bash
cp src/FindMe/.env.example src/FindMe/.env
```

```
GATEWAY_URL=http://127.0.0.1:18789/v1/chat/completions
GATEWAY_TOKEN=your_gateway_token_here
SESSION_KEY=agent:main:feishu:direct:your_open_id_here
ENV=dev
```

> SESSION_JSONL 路径由代码从 `sessions.json` 自动解析，无需手动配置。

## 运行方式

### 单次执行（调试用）

```bash
python src/FindMe/ping.py              # dev 模式
ENV=prod python src/FindMe/ping.py    # prod 模式
```

### 启动调度器（持续运行）

```bash
python src/FindMe/scheduler.py            # dev 模式
ENV=prod python src/FindMe/scheduler.py   # prod 模式
```

## dev vs prod

| 配置项 | dev | prod |
|--------|-----|------|
| SessionGuard 检查 | 开启 | 开启 |
| 触发概率 | 100% | 70% |
| scene 24h 冷却 | 关闭 | 开启 |
| 调度间隔 | 10秒 | 30秒 |
| 启动后自动触发 | 10秒后触发一次 | 不触发 |
| 日志级别 | 详细（每步打印）| 简洁（一行） |

## 冷却逻辑

触发前会依次检查以下条件（优先级从高到低），任一不满足则跳过：

| 检查项 | 实现 | 冷却时间 |
|--------|------|----------|
| 用户最近回复过 | session_guard.py | 2小时 |
| AI 女友最近主动发过 | session_guard.py | 30分钟 |
| 同一 scene 今天已触发 | ping.py | 24小时（prod only） |
| 概率过滤 | ping.py | —（prod only，70% 通过）|

## prod 时间表

| 时间 | scene | 内容类型 |
|------|-------|----------|
| 08:30 | morning | SCENE（固定） |
| 10:00 / 13:00 / 16:00 / 19:00 / 22:00 | random | BROWSE |
| 12:10 | lunch | 随机 |
| 17:30（工作日） | afterwork | 随机 |
| 21:00 | evening | BROWSE（固定） |
| 23:00 | bedtime | SCENE（固定） |

## 两种内容模式

### SCENE（场景文案）

根据时段生成固定风格的 prompt，直接发到飞书让 AI 女友回复：

| scene | 场景 |
|-------|------|
| morning | 早安 / 撒娇 |
| lunch | 关心吃了什么 |
| afterwork | 下班放松找你聊 |
| evening | 无聊找你聊天 |
| bedtime | 晚安 / 撒娇 |
| random | 突然想到你了 |

### BROWSE（联网搜索）

双 session 隔离：

1. **Step 1**（临时 session）：让 AI 女友联网搜索今天的有趣内容
2. **Step 2**（飞书 session）：把搜到的内容自然带入对话

临时 session key 格式：`findme-temp-{timestamp}`，每次新生成，不污染飞书对话历史。

## 扩展：新增 ContentType

1. 在 `content.py` 的 `ContentType` 枚举中添加新值：
   ```python
   class ContentType(Enum):
       SCENE  = "scene"
       BROWSE = "browse"
       MUSIC  = "music"   # 新增
   ```

2. 在 `get_content()` 中添加对应分支：
   ```python
   if content_type == ContentType.MUSIC:
       # 返回 prompt 字符串
       ...
   ```

3. 在 `scheduler.py` 中按需添加定时任务：
   ```python
   schedule.every().day.at("20:00").do(_job, scene="music", content_type=ContentType.MUSIC)
   ```
