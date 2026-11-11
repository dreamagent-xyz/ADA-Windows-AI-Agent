"""Persistent task and conversation memory (SQLite, single WAL connection)."""

import json
import logging
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import DB_PATH

logger = logging.getLogger("antigravity.memory")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, title TEXT, created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, content TEXT,
    tool_calls TEXT, created_at REAL, FOREIGN KEY(session_id) REFERENCES sessions(id));
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, session_id TEXT, goal TEXT, status TEXT, plan_steps TEXT,
    result TEXT, created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT, updated_at REAL);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);
"""


class MemoryEngine:
    """Manages persistent task state and dialogue history."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=5)
        self._conn.row_factory = sqlite3.Row
        try:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.DatabaseError:
            pass
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql: str, params: tuple = ()) -> List[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def create_session(self, title: str = "New Task") -> str:
        s_id = str(uuid.uuid4())
        now = time.time()
        self._exec("INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)", (s_id, title, now, now))
        return s_id

    def add_message(self, session_id: str, role: str, content: Optional[str] = None,
                    tool_calls: Optional[List[Dict[str, Any]]] = None) -> None:
        now = time.time()
        tc_json = json.dumps(tool_calls) if tool_calls else None
        self._exec("INSERT INTO messages (session_id, role, content, tool_calls, created_at) VALUES (?, ?, ?, ?, ?)",
                   (session_id, role, content or "", tc_json, now))
        self._exec("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))

    def get_history(self, session_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        """Returns the most recent `limit` messages in chronological order."""
        rows = self._query(
            "SELECT role, content, tool_calls FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit))
        messages = []
        for r in reversed(rows):
            msg = {"role": r["role"], "content": r["content"]}
            if r["tool_calls"]:
                try:
                    msg["tool_calls"] = json.loads(r["tool_calls"])
                except Exception:
                    pass
            messages.append(msg)
        return messages

    def create_task(self, goal: str, session_id: Optional[str] = None, plan_steps: Optional[List[str]] = None) -> str:
        t_id = str(uuid.uuid4())
        now = time.time()
        self._exec("INSERT INTO tasks (id, session_id, goal, status, plan_steps, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (t_id, session_id or "", goal, "running", json.dumps(plan_steps or []), now, now))
        return t_id

    def update_task(self, task_id: str, status: str, result: Optional[str] = None,
                    plan_steps: Optional[List[Dict[str, Any]]] = None) -> None:
        now = time.time()
        if plan_steps is not None:
            self._exec("UPDATE tasks SET status = ?, result = ?, plan_steps = ?, updated_at = ? WHERE id = ?",
                       (status, result or "", json.dumps(plan_steps), now, task_id))
        else:
            self._exec("UPDATE tasks SET status = ?, result = ?, updated_at = ? WHERE id = ?",
                       (status, result or "", now, task_id))

    def list_recent_tasks(self, limit: int = 15) -> List[Dict[str, Any]]:
        rows = self._query("SELECT id, goal, status, plan_steps, result, created_at FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,))
        tasks = []
        for r in rows:
            try:
                steps = json.loads(r["plan_steps"]) if r["plan_steps"] else []
            except Exception:
                steps = []
            tasks.append({"id": r["id"], "goal": r["goal"], "status": r["status"], "plan_steps": steps,
                          "result": r["result"], "created_at": r["created_at"]})
        return tasks

    def get_preference(self, key: str, default: Any = None) -> Any:
        rows = self._query("SELECT value FROM preferences WHERE key = ?", (key,))
        if not rows:
            return default
        try:
            return json.loads(rows[0]["value"])
        except Exception:
            return rows[0]["value"]

    def set_preference(self, key: str, value: Any) -> None:
        self._exec("INSERT INTO preferences (key, value, updated_at) VALUES (?, ?, ?) "
                   "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                   (key, json.dumps(value), time.time()))
