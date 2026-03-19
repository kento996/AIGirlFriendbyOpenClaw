"""
extractor.py — 从 JSONL 读取指定日期的对话，调用 AI 提炼为结构化记忆。
"""

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import List, Optional
import urllib.error
import urllib.request


# ── 数据结构 ──────────────────────────────────────────────────────────────────

class MemoryType(Enum):
    TOPIC   = "topic"
    EMOTION = "emotion"
    PLAN    = "plan"
    INSIGHT = "insight"


@dataclass
class Memory:
    id: str
    type: MemoryType
    content: str
    date: str
    importance: int
    embedding: List[float]
    created_at: str
    raw_context: str = ""


# ── JSONL 读取 ────────────────────────────────────────────────────────────────

def _parse_content(content) -> str:
    """从 content 字段提取纯文本。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text", "")
                if text:
                    parts.append(text)
        return "\n".join(parts)
    return ""


def _parse_timestamp(ts: str) -> datetime:
    """解析 ISO 8601 时间戳，返回本地 naive datetime。"""
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)


def read_messages_by_date(jsonl_path: str, date: str) -> List[dict]:
    """
    从 JSONL 读取指定日期（YYYY-MM-DD）的 user/assistant 消息。
    从文件末尾往前读，高效处理大文件。
    返回：[{"role": str, "content": str, "timestamp": str}]
    """
    path = Path(jsonl_path)
    if not path.exists():
        return []

    chunk_size = 65536
    lines: List[bytes] = []

    with path.open("rb") as f:
        f.seek(0, os.SEEK_END)
        pos = f.tell()
        buf = b""

        while pos > 0:
            read_size = min(chunk_size, pos)
            pos -= read_size
            f.seek(pos)
            chunk = f.read(read_size)
            buf = chunk + buf
            raw = buf.split(b"\n")
            buf = raw[0]
            lines = raw[1:] + lines

        if buf:
            lines = [buf] + lines

    result = []
    target_date = date  # YYYY-MM-DD

    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            entry = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue

        ts_str = entry.get("timestamp", "")
        if not ts_str:
            continue

        try:
            dt = _parse_timestamp(ts_str)
        except (ValueError, KeyError):
            continue

        if dt.strftime("%Y-%m-%d") != target_date:
            continue

        msg = entry.get("message", {})
        role = msg.get("role", "")
        if role not in ("user", "assistant"):
            continue

        content = _parse_content(msg.get("content", ""))
        if not content.strip():
            continue

        result.append({
            "role": role,
            "content": content.strip(),
            "timestamp": ts_str,
        })

    # 按时间正序
    result.sort(key=lambda x: x["timestamp"])
    return result


# ── AI 提炼 ───────────────────────────────────────────────────────────────────

EXTRACT_SYSTEM = "你是一个记忆提炼助手，从对话中提取值得记住的内容，严格按 JSON 格式输出。"

EXTRACT_USER_TMPL = """下面是老公（user）和老婆（assistant）{date} 的对话记录。

请提炼出值得长期记住的内容，按4类输出：
1. topic：今天聊了什么话题、发生了什么事
2. emotion：老婆或老公今天的情绪/心情
3. plan：提到的未来计划、约定、待办事项
4. insight：对老公偏好、习惯、状态的新发现

输出严格 JSON（不加任何解释、不加 markdown 代码块）：
{{
  "memories": [
    {{
      "type": "topic|emotion|plan|insight",
      "content": "一句话，不超过30字",
      "importance": 1,
      "raw_context": "原始对话中最相关的1-2句"
    }}
  ]
}}

规则：
- 没有值得记忆的内容时输出 {{"memories": []}}
- importance 5=非常重要（约定、重大事件），1=一般
- 同类最多输出3条，优先选 importance 高的
- 内容要从条条视角描述（"老公说..."、"我们约好了..."）

对话记录：
{conversation}"""


def _format_conversation(messages: List[dict]) -> str:
    lines = []
    for msg in messages:
        role_label = "老公" if msg["role"] == "user" else "老婆"
        # 截断过长内容（避免超出 token 限制）
        content = msg["content"]
        if len(content) > 300:
            content = content[:300] + "..."
        lines.append(f"{role_label}：{content}")
    return "\n".join(lines)


def extract_memories(
    messages: List[dict],
    date: str,
    api_url: str,
    api_key: str,
    model: str,
) -> List[Memory]:
    """调用 AI API 提炼记忆，返回 Memory 列表（embedding 为空列表）。"""
    if not messages:
        return []

    conversation = _format_conversation(messages)
    user_prompt = EXTRACT_USER_TMPL.format(date=date, conversation=conversation)

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": EXTRACT_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        raw_content = result["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[Memory] AI 调用失败：{e}")
        return []

    try:
        parsed = json.loads(raw_content)
        items = parsed.get("memories", [])
    except json.JSONDecodeError as e:
        print(f"[Memory] JSON 解析失败：{e}\n原始输出：{raw_content[:200]}")
        return []

    memories = []
    now = datetime.now().isoformat()
    for item in items:
        try:
            mem = Memory(
                id=str(uuid.uuid4()),
                type=MemoryType(item["type"]),
                content=str(item["content"])[:60],
                date=date,
                importance=max(1, min(5, int(item.get("importance", 3)))),
                embedding=[],
                created_at=now,
                raw_context=str(item.get("raw_context", ""))[:200],
            )
            memories.append(mem)
        except (KeyError, ValueError) as e:
            print(f"[Memory] 跳过无效记忆条目：{e} | {item}")
            continue

    return memories
