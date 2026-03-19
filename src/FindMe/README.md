# FindMe — AI 女友不定时主动找你聊天

## 环境配置

编辑 `src/FindMe/.env`：

```
GATEWAY_URL=http://127.0.0.1:18789/v1/chat/completions
GATEWAY_TOKEN=<你的 token>
SESSION_KEY=<飞书 session key>
ENV=dev   # 改为 prod 开启生产模式
```

> SESSION_JSONL 路径由代码从 `sessions.json` 自动解析，无需手动配置。

安装唯一外部依赖：

```bash
pip install schedule
```

---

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

---

## dev vs prod

| 配置项 | dev | prod |
|--------|-----|------|
| SessionGuard 检查 | 开启 | 开启 |
| 触发概率 | 100% | 70% |
| 冷却时间 | 关闭 | 同一 scene 24小时最多1次 |
| 调度间隔 | 10秒 | 30秒 |
| 启动测试 | 10秒后触发一次 | 不触发 |
| 日志级别 | 详细 | 简洁 |

## 冷却逻辑

| 检查项 | 实现位置 | 冷却时间 | 优先级 |
|--------|----------|----------|--------|
| 用户最近回复过 | session_guard.py | 2小时 | 最高 |
| AI 女友最近主动发过 | session_guard.py | 30分钟 | 高 |
| 同一 scene 今天已触发 | ping.py | 24小时 | 中 |
| 概率过滤 | ping.py | — | 低（prod only）|

---

## 文件结构

```
src/FindMe/
├── .env                # 环境变量
├── gateway.py          # Gateway 通信层（HTTP，仅标准库）
├── content.py          # 内容生成层（场景文案 + 联网搜索）
├── session_guard.py    # 会话保护层（检测近期对话活跃度）
├── ping.py             # 核心调度逻辑，执行一次完整流程
├── scheduler.py        # 定时任务入口
├── last_ping.json      # 运行状态（自动维护，记录上次发送时间）
└── README.md
```

---

## prod 时间表

| 时间 | scene | 类型 |
|------|-------|------|
| 08:30 | morning | SCENE（固定） |
| 10:00 / 13:00 / 16:00 / 19:00 / 22:00 | random | BROWSE |
| 12:10 | lunch | 随机 |
| 17:30（工作日） | afterwork | 随机 |
| 21:00 | evening | BROWSE（固定） |
| 23:00 | bedtime | SCENE（固定） |

---

## 扩展指引：新增 ContentType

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
       # 实现逻辑，返回 prompt 字符串
       ...
   ```

3. 在 `scheduler.py` 中按需添加定时任务：
   ```python
   schedule.every().day.at("20:00").do(_job, scene="music", content_type=ContentType.MUSIC)
   ```
