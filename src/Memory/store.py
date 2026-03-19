"""
store.py — SQLite 向量数据库，存取 Memory 对象。
"""

import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import List

import numpy as np

from extractor import Memory, MemoryType

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS memories (
    id          TEXT PRIMARY KEY,
    type        TEXT NOT NULL,
    content     TEXT NOT NULL,
    date        TEXT NOT NULL,
    importance  INTEGER NOT NULL DEFAULT 3,
    embedding   BLOB NOT NULL,
    created_at  TEXT NOT NULL,
    raw_context TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_date       ON memories(date);
CREATE INDEX IF NOT EXISTS idx_type       ON memories(type);
CREATE INDEX IF NOT EXISTS idx_importance ON memories(importance);
"""


class MemoryStore:
    def __init__(self, db_path: str):
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db_path = str(path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(_CREATE_TABLE)

    @staticmethod
    def _serialize(embedding: List[float]) -> bytes:
        return np.array(embedding, dtype=np.float32).tobytes()

    @staticmethod
    def _deserialize(blob: bytes) -> List[float]:
        return np.frombuffer(blob, dtype=np.float32).tolist()

    def save_batch(self, memories: List[Memory]) -> None:
        """批量保存，事务提交。embedding 必须非空。"""
        rows = []
        for m in memories:
            if not m.embedding:
                print(f"[Memory] 跳过无向量记忆：{m.content}")
                continue
            rows.append((
                m.id,
                m.type.value,
                m.content,
                m.date,
                m.importance,
                self._serialize(m.embedding),
                m.created_at,
                m.raw_context,
            ))
        if not rows:
            return
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO memories "
                "(id, type, content, date, importance, embedding, created_at, raw_context) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )

    def _row_to_memory(self, row: tuple) -> Memory:
        id_, type_, content, date, importance, embedding_blob, created_at, raw_context = row
        return Memory(
            id=id_,
            type=MemoryType(type_),
            content=content,
            date=date,
            importance=importance,
            embedding=self._deserialize(embedding_blob),
            created_at=created_at,
            raw_context=raw_context or "",
        )

    def get_all(self) -> List[Memory]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, type, content, date, importance, embedding, created_at, raw_context "
                "FROM memories ORDER BY date DESC"
            ).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def get_recent(self, days: int = 7, min_importance: int = 1) -> List[Memory]:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, type, content, date, importance, embedding, created_at, raw_context "
                "FROM memories WHERE date >= ? AND importance >= ? "
                "ORDER BY importance DESC, date DESC",
                (cutoff, min_importance),
            ).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def exists_for_date(self, date: str) -> bool:
        with self._connect() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM memories WHERE date = ?", (date,)
            ).fetchone()[0]
        return count > 0

    def delete_before(self, date: str) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM memories WHERE date < ?", (date,)
            )
        return cursor.rowcount
