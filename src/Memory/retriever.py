"""
retriever.py — 语义检索，返回与 query 最相关的记忆。
"""

from datetime import datetime, timedelta
from typing import Callable, List, Tuple

import numpy as np

from extractor import Memory, MemoryType
from store import MemoryStore


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """numpy 实现余弦相似度。"""
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    return float(np.dot(va, vb) / denom) if denom > 0 else 0.0


def retrieve(
    query_embedding: List[float],
    memories: List[Memory],
    top_k: int = 5,
    min_score: float = 0.55,
) -> List[Tuple[Memory, float]]:
    """
    计算 query 与所有记忆的余弦相似度。
    返回 score >= min_score 的前 top_k 条，按 score DESC。
    """
    scored = []
    for mem in memories:
        if not mem.embedding:
            continue
        score = cosine_similarity(query_embedding, mem.embedding)
        if score >= min_score:
            scored.append((mem, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]


def retrieve_for_injection(
    store: MemoryStore,
    embed_fn: Callable[[str], List[float]],
    query: str = "",
) -> List[Memory]:
    """
    为 memory.md 注入组装记忆，综合两个来源，最多返回10条。

    来源1（语义相关，query 非空时）：top 3，score >= 0.55
    来源2（重要记忆）：
      - 最近14天 importance >= 4 的全部 plan
      - 最近7天 importance >= 4 的 insight
      - 最近3天所有记忆
    """
    seen_ids = set()
    result: List[Memory] = []

    def _add(memories: List[Memory]):
        for m in memories:
            if m.id not in seen_ids:
                seen_ids.add(m.id)
                result.append(m)

    # 来源1：语义检索
    if query.strip():
        try:
            q_emb = embed_fn(query)
            all_memories = store.get_all()
            top = retrieve(q_emb, all_memories, top_k=3, min_score=0.55)
            _add([m for m, _ in top])
        except Exception as e:
            print(f"[Memory] 语义检索失败：{e}")

    # 来源2a：最近14天 importance >= 4 的 plan
    recent_14 = store.get_recent(days=14, min_importance=4)
    _add([m for m in recent_14 if m.type == MemoryType.PLAN])

    # 来源2b：最近7天 importance >= 4 的 insight
    recent_7 = store.get_recent(days=7, min_importance=4)
    _add([m for m in recent_7 if m.type == MemoryType.INSIGHT])

    # 来源2c：最近3天所有记忆
    recent_3 = store.get_recent(days=3, min_importance=1)
    _add(recent_3)

    # 按 date DESC 排序，最多10条
    result.sort(key=lambda m: m.date, reverse=True)
    return result[:10]
