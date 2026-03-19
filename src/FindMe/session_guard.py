"""
session_guard.py — 读取飞书 session 的 JSONL 文件，判断当前是否应该触发主动消息。

冷却规则：
1. 老公 reply_cooldown_minutes 内回复过 → 正在聊天，跳过
2. 女友 30 分钟内刚主动发过 → 防止重复触发，跳过
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Union


class SessionGuard:
    # 条条主动发送后的静默窗口
    ASSISTANT_COOLDOWN_MINUTES = 30

    def __init__(self, jsonl_path: Union[str, Path], reply_cooldown_minutes: int = 120):
        """
        jsonl_path: 飞书 session 的 JSONL 文件路径
        reply_cooldown_minutes: 老公回复后的冷却时间（分钟），默认 2 小时
        """
        self.jsonl_path = Path(jsonl_path)
        self.reply_cooldown_minutes = reply_cooldown_minutes

    def _read_last_messages(self, max_lines: int = 200) -> list[dict]:
        """从文件末尾读取最多 max_lines 行，解析为消息列表（时间正序）。"""
        if not self.jsonl_path.exists():
            return []

        # 用 seek 从末尾往前读，避免加载整个大文件
        chunk_size = 8192
        lines: list[str] = []
        with self.jsonl_path.open("rb") as f:
            f.seek(0, os.SEEK_END)
            file_size = f.tell()
            pos = file_size
            buf = b""

            while pos > 0 and len(lines) < max_lines:
                read_size = min(chunk_size, pos)
                pos -= read_size
                f.seek(pos)
                chunk = f.read(read_size)
                buf = chunk + buf
                raw_lines = buf.split(b"\n")
                # 保留首行（可能不完整），后续行是完整的
                buf = raw_lines[0]
                lines = raw_lines[1:] + lines

            if buf:
                lines = [buf] + lines

        # 只取最后 max_lines 行，解析 JSON
        result = []
        for raw in lines[-max_lines:]:
            line = raw.strip()
            if not line:
                continue
            try:
                result.append(json.loads(line))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        return result

    @staticmethod
    def _parse_timestamp(ts_str: str) -> datetime:
        """解析 ISO 8601 时间戳为带时区的 datetime，统一转为本地时间。"""
        # Python 3.7+ 支持 fromisoformat，但不支持末尾的 Z
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        # 转为本地时间（naive）
        return dt.astimezone().replace(tzinfo=None)

    def get_last_user_message_time(self) -> Optional[datetime]:
        """返回最后一条 role=user 消息的本地时间，没有则返回 None。"""
        messages = self._read_last_messages()
        for entry in reversed(messages):
            role = entry.get("message", {}).get("role")
            if role == "user":
                try:
                    return self._parse_timestamp(entry["timestamp"])
                except (KeyError, ValueError):
                    continue
        return None

    def get_last_assistant_message_time(self) -> Optional[datetime]:
        """返回最后一条 role=assistant 消息的本地时间，没有则返回 None。"""
        messages = self._read_last_messages()
        for entry in reversed(messages):
            role = entry.get("message", {}).get("role")
            if role == "assistant":
                try:
                    return self._parse_timestamp(entry["timestamp"])
                except (KeyError, ValueError):
                    continue
        return None

    def should_send(self) -> tuple[bool, str]:
        """
        判断当前是否应该触发主动消息。
        返回 (是否发送, 原因描述)。
        """
        now = datetime.now()

        # 检查老公最近是否回复过
        last_user = self.get_last_user_message_time()
        if last_user is not None:
            elapsed_minutes = int((now - last_user).total_seconds() / 60)
            if elapsed_minutes < self.reply_cooldown_minutes:
                return False, f"老公 {elapsed_minutes} 分钟前刚回复过，跳过"

        # 检查条条最近是否主动发过
        last_assistant = self.get_last_assistant_message_time()
        if last_assistant is not None:
            elapsed_minutes = int((now - last_assistant).total_seconds() / 60)
            if elapsed_minutes < self.ASSISTANT_COOLDOWN_MINUTES:
                return False, f"女友 {elapsed_minutes} 分钟前刚发过，跳过"

        return True, "ok"
