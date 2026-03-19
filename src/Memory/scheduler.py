"""
scheduler.py — 定时任务入口，每天凌晨4点执行记忆提炼。

用法：
    python src/Memory/scheduler.py              # 启动定时调度
    python src/Memory/scheduler.py --run-now    # 立即执行（提炼昨天）
    python src/Memory/scheduler.py --date 2026-03-05  # 提炼指定日期
    python src/Memory/scheduler.py --query "昆明旅游"  # 测试语义检索
    python src/Memory/scheduler.py --show       # 查看当前 memory.md
"""

import os
import sys
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))


# ── .env 加载 ─────────────────────────────────────────────────────────────────

def _load_env() -> None:
    env_file = _HERE / ".env"
    if not env_file.exists():
        return
    with env_file.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


_load_env()


def _resolve_session_jsonl(session_key: str) -> str:
    """从 sessions.json 按 session key 动态解析当前 JSONL 文件路径。"""
    sessions_json = Path.home() / ".openclaw/agents/main/sessions/sessions.json"
    try:
        import json as _json
        data = _json.loads(sessions_json.read_text(encoding="utf-8"))
        session_id = data[session_key]["sessionId"]
        return str(Path.home() / f".openclaw/agents/main/sessions/{session_id}.jsonl")
    except Exception as e:
        print(f"[Memory] 无法解析 session JSONL：{e}")
        return ""


def _get_config() -> dict:
    def _resolve(val: str) -> str:
        """将以 ~ 或 . 开头的路径解析为绝对路径（相对 HOME）。"""
        if val.startswith("~/") or val.startswith("~\\"):
            return str(Path.home() / val[2:])
        if not val.startswith("/"):
            return str(Path.home() / val)
        return val

    session_key = os.environ.get("SESSION_KEY", "")
    return {
        "session_jsonl":    _resolve_session_jsonl(session_key) if session_key else "",
        "ai_api_url":       os.environ.get("AI_API_URL", ""),
        "ai_api_key":       os.environ.get("AI_API_KEY", ""),
        "ai_model":         os.environ.get("AI_MODEL", "gpt-4o-mini"),
        "embedding_api_url": os.environ.get("EMBEDDING_API_URL", ""),
        "embedding_api_key": os.environ.get("EMBEDDING_API_KEY", ""),
        "embedding_model":  os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small"),
        "db_path":          _resolve(os.environ.get("MEMORY_DB_PATH", "")),
        "md_path":          _resolve(os.environ.get("MEMORY_MD_PATH", "")),
    }


# ── 核心流程 ──────────────────────────────────────────────────────────────────

from embedder import embed_batch, embed_text
from extractor import extract_memories, read_messages_by_date
from injector import write_memory_md
from retriever import retrieve, retrieve_for_injection
from store import MemoryStore


def run_extraction(date: str = None) -> dict:
    """
    完整提炼流程，date 默认为昨天（YYYY-MM-DD）。
    返回结果统计 dict。
    """
    cfg = _get_config()
    if date is None:
        date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    print(f"[Memory] 开始提炼 {date}")

    store = MemoryStore(cfg["db_path"])

    # 防止重复运行
    if store.exists_for_date(date):
        print(f"[Memory] {date} 已提炼过，跳过")
        return {"skipped": True, "date": date}

    # 读取对话
    messages = read_messages_by_date(cfg["session_jsonl"], date)
    print(f"[Memory] 读取 {date} 的对话：{len(messages)} 条消息")

    if len(messages) < 5:
        print(f"[Memory] 消息数量不足（{len(messages)} < 5），跳过")
        return {"skipped": True, "date": date, "reason": "messages_too_few"}

    # AI 提炼
    memories = extract_memories(
        messages, date,
        cfg["ai_api_url"], cfg["ai_api_key"], cfg["ai_model"],
    )
    print(f"[Memory] AI 提炼完成：{len(memories)} 条记忆")

    if not memories:
        return {"skipped": False, "date": date, "count": 0}

    # 批量向量化
    texts = [m.content for m in memories]
    try:
        embeddings = embed_batch(
            texts,
            cfg["embedding_api_url"], cfg["embedding_api_key"], cfg["embedding_model"],
        )
        for mem, emb in zip(memories, embeddings):
            mem.embedding = emb
        print("[Memory] 向量化完成")
    except Exception as e:
        print(f"[Memory] 向量化失败：{e}，记忆将不含向量")

    # 存库
    store.save_batch(memories)

    # 清理90天前数据
    cutoff = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
    deleted = store.delete_before(cutoff)
    if deleted:
        print(f"[Memory] 清理旧记忆：{deleted} 条")

    # 更新 memory.md
    embed_fn = partial(
        embed_text,
        api_url=cfg["embedding_api_url"],
        api_key=cfg["embedding_api_key"],
        model=cfg["embedding_model"],
    )
    inject_memories = retrieve_for_injection(store, embed_fn)
    write_memory_md(inject_memories, cfg["md_path"])
    print(f"[Memory] 已写入 memory.md（{len(inject_memories)} 条）")

    # 统计
    from collections import Counter
    type_count = Counter(m.type.value for m in memories)
    stats_str = " ".join(f"{k}:{v}" for k, v in sorted(type_count.items()))
    print(f"[Memory] 统计：{stats_str}")

    return {
        "skipped": False,
        "date": date,
        "count": len(memories),
        "types": dict(type_count),
    }


def cmd_query(query: str) -> None:
    """测试语义检索。"""
    cfg = _get_config()
    store = MemoryStore(cfg["db_path"])
    all_memories = store.get_all()
    if not all_memories:
        print("[Memory] 数据库为空")
        return

    print(f"[Memory] 正在向量化查询：「{query}」")
    try:
        q_emb = embed_text(
            query,
            cfg["embedding_api_url"], cfg["embedding_api_key"], cfg["embedding_model"],
        )
    except Exception as e:
        print(f"[Memory] 向量化失败：{e}")
        return

    results = retrieve(q_emb, all_memories, top_k=5, min_score=0.4)
    if not results:
        print("[Memory] 未找到相关记忆（score < 0.4）")
        return

    print(f"[Memory] Top {len(results)} 相关记忆：")
    for mem, score in results:
        print(f"  [{score:.3f}] {mem.date} [{mem.type.value}] {mem.content}")


def cmd_show() -> None:
    """查看当前 memory.md 内容。"""
    cfg = _get_config()
    md_path = Path(cfg["md_path"])
    if not md_path.exists():
        print(f"[Memory] {md_path} 不存在")
        return
    print(md_path.read_text(encoding="utf-8"))


# ── CLI 入口 ──────────────────────────────────────────────────────────────────

def main() -> None:
    args = sys.argv[1:]

    if "--run-now" in args:
        run_extraction()
        return

    if "--date" in args:
        idx = args.index("--date")
        date_str = args[idx + 1] if idx + 1 < len(args) else None
        if not date_str:
            print("用法：--date YYYY-MM-DD")
            sys.exit(1)
        run_extraction(date_str)
        return

    if "--query" in args:
        idx = args.index("--query")
        query = args[idx + 1] if idx + 1 < len(args) else ""
        if not query:
            print("用法：--query <关键词>")
            sys.exit(1)
        cmd_query(query)
        return

    if "--show" in args:
        cmd_show()
        return

    # 默认：启动定时调度
    import schedule
    import time

    print("[Memory] 调度器已启动，每天 04:00 自动提炼")
    schedule.every().day.at("04:00").do(run_extraction)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
