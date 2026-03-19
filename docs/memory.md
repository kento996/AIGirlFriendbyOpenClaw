# Memory — AI 女友的长期记忆系统

## 概述

Memory 模块每天凌晨 4 点自动读取昨天的飞书对话，调用 AI 提炼为结构化记忆，存入 SQLite，并生成 `memory.md` 注入到 OpenClaw workspace。

OpenClaw 会自动将 `~/.openclaw/workspace/` 下的 `.md` 文件加入每次对话的 context，因此 AI 女友每次回复时都能看到过去的记忆。

## 架构（5层）

```
scheduler.py          # 定时入口 + CLI
    ├── extractor.py  # 读取 JSONL + 调用 AI 提炼
    ├── embedder.py   # 向量化（OpenAI embedding API）
    ├── store.py      # SQLite 存储（embedding 序列化为 BLOB）
    ├── retriever.py  # 语义检索（余弦相似度）
    └── injector.py   # 生成 memory.md 写入 workspace
```

## 环境配置

```bash
cp src/Memory/.env.example src/Memory/.env
# 编辑填入 API Key 和路径
```

## 运行方式

```bash
# 启动定时调度（每天 04:00 自动执行）
python src/Memory/scheduler.py

# 立即执行一次（提炼昨天）
python src/Memory/scheduler.py --run-now

# 提炼指定日期
python src/Memory/scheduler.py --date 2026-03-05

# 测试语义检索
python src/Memory/scheduler.py --query "昆明旅游"

# 查看当前 memory.md 内容
python src/Memory/scheduler.py --show
```

## 4 类记忆类型

| 类型 | 说明 | 示例 |
|------|------|------|
| topic | 今天聊了什么话题 | 聊到要去昆明旅游，说好一起查机票 |
| emotion | 双方的情绪状态 | 今天加班很晚，感觉有点累 |
| plan | 约定 / 未来计划 | 说好这周末一起去吃火锅 |
| insight | 对用户的新发现 | 发现最近睡得很晚，可能压力比较大 |

AI 提炼时每类最多 3 条，优先选 importance 高的。importance 1-5（5=非常重要）。

## 每日提炼流程

```
1. 检查 store.exists_for_date(昨天) → 已提炼则跳过
2. read_messages_by_date → 消息 < 5 条则跳过
3. extract_memories（AI 提炼，返回 Memory 列表）
4. embed_batch（批量向量化，填充 memory.embedding）
5. store.save_batch（存库）
6. store.delete_before（清理 90 天前数据）
7. retrieve_for_injection → write_memory_md（更新注入文件）
```

## 记忆注入策略

`retrieve_for_injection` 综合三个来源，最多注入 10 条：

| 来源 | 规则 |
|------|------|
| 语义相关 | query 向量化后 top3（score >= 0.55） |
| 重要约定 | 最近 14 天 importance >= 4 的 plan |
| 重要洞察 | 最近 7 天 importance >= 4 的 insight |
| 近期记忆 | 最近 3 天所有记忆 |

合并去重，按 date DESC 排序。

## memory.md 格式示例

```markdown
## 我们的记忆

> 更新时间：2026-03-06 04:00

### 最近发生的事
- **2026-xx-xx**：聊到要去旅游，一起查了机票 ⭐⭐⭐⭐

### 我们的约定
- **2026-xx-xx**：说好这周末一起去吃火锅 ⭐⭐⭐⭐⭐

### 关于你
- **2026-xx-xx**：发现最近睡得很晚，可能工作压力比较大 ⭐⭐⭐⭐

### 心情记录
- **2026-xx-xx**：今天心情很好，工作顺利完成了 ⭐⭐⭐

---
*这些是我们之间的记忆，聊天时可以自然地提起。*
```

## 注入路径

```
~/.openclaw/workspace/memory.md
```

OpenClaw 读取该文件的时机：每次对话开始时，将 workspace 下所有 `.md` 注入 system context。
