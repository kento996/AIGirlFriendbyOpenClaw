"""
injector.py — 将记忆格式化并写入 memory.md。
"""

from datetime import datetime
from pathlib import Path
from typing import List

from extractor import Memory, MemoryType

_IMPORTANCE_STARS = {1: "⭐", 2: "⭐⭐", 3: "⭐⭐⭐", 4: "⭐⭐⭐⭐", 5: "⭐⭐⭐⭐⭐"}

_TYPE_SECTION = {
    MemoryType.TOPIC:   "最近发生的事",
    MemoryType.PLAN:    "我们的约定",
    MemoryType.INSIGHT: "关于老公",
    MemoryType.EMOTION: "心情记录",
}

# 固定展示顺序
_TYPE_ORDER = [MemoryType.TOPIC, MemoryType.PLAN, MemoryType.INSIGHT, MemoryType.EMOTION]


def format_memories(memories: List[Memory]) -> str:
    if not memories:
        return ""

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "## 我们的记忆",
        "",
        f"> 更新时间：{now_str}",
        "",
    ]

    # 按类型分组
    by_type: dict = {t: [] for t in _TYPE_ORDER}
    for mem in memories:
        if mem.type in by_type:
            by_type[mem.type].append(mem)

    for mem_type in _TYPE_ORDER:
        items = by_type[mem_type]
        if not items:
            continue
        lines.append(f"### {_TYPE_SECTION[mem_type]}")
        for mem in items:
            stars = _IMPORTANCE_STARS.get(mem.importance, "⭐⭐⭐")
            lines.append(f"- **{mem.date}**：{mem.content} {stars}")
        lines.append("")

    lines += [
        "---",
        "*这些是我们之间的记忆，聊天时可以自然地提起。*",
    ]

    return "\n".join(lines)


def write_memory_md(memories: List[Memory], md_path: str) -> None:
    """将格式化后的记忆写入 memory.md，全量覆盖。"""
    path = Path(md_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = format_memories(memories)
    path.write_text(content, encoding="utf-8")
