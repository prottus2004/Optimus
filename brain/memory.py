"""
brain/memory.py
===============
SQLite-backed memory module for Optimus.

Stores
------
1. task_log        : Every tool execution (task, args, outcome, error, duration_ms).
2. conversation    : Rolling conversation history (role, content, timestamp).
3. preferences     : Key-value user preference store (favourite apps, music, etc.).

The module exposes a Memory class and a module-level singleton accessed via
get_memory().

Database location: brain/memory.db  (configurable via OPTIMUS_MEMORY_DB env var)
Max conversation history kept in RAM: MEMORY_HISTORY_LIMIT (default 50 turns)
"""

import datetime
import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger(__name__)

_DB_PATH = os.getenv(
    "OPTIMUS_MEMORY_DB",
    os.path.join(os.path.dirname(__file__), "memory.db"),
)
_HISTORY_LIMIT = int(os.getenv("MEMORY_HISTORY_LIMIT", "50"))

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS task_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT    NOT NULL,
    tool        TEXT    NOT NULL,
    args        TEXT,
    outcome     TEXT,
    error       TEXT,
    duration_ms INTEGER,
    retries     INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conversation (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT    NOT NULL,
    role    TEXT    NOT NULL,
    content TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS preferences (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL,
    updated TEXT NOT NULL
);
"""


# ---------------------------------------------------------------------------
# Memory class
# ---------------------------------------------------------------------------

class Memory:
    """Thread-safe SQLite memory store."""

    def __init__(self, db_path: str = _DB_PATH):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._init_db()
        # In-memory cache of recent conversation turns
        self._history: List[Dict] = self._load_recent_history()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(_SCHEMA)
                conn.commit()
            finally:
                conn.close()

    @contextmanager
    def _db(self) -> Generator[sqlite3.Connection, None, None]:
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    # ------------------------------------------------------------------
    # Task log
    # ------------------------------------------------------------------

    def log_task(
        self,
        tool: str,
        args: Dict,
        outcome: str = "",
        error: str = "",
        duration_ms: int = 0,
        retries: int = 0,
    ) -> None:
        """Record a tool execution in the task_log table."""
        ts = datetime.datetime.now().isoformat()
        args_json = json.dumps(args, default=str)
        with self._db() as conn:
            conn.execute(
                """INSERT INTO task_log
                   (ts, tool, args, outcome, error, duration_ms, retries)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (ts, tool, args_json, outcome, error, duration_ms, retries),
            )
        logger.debug(
            "Logged task: tool=%s outcome=%s", tool, (outcome or "")[:60]
        )

    def get_recent_tasks(self, limit: int = 10) -> List[Dict]:
        """Return the most recent *limit* task log entries."""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT * FROM task_log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def get_failed_tasks(self, limit: int = 20) -> List[Dict]:
        """Return recent failed task entries."""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT * FROM task_log WHERE error != '' ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Conversation history
    # ------------------------------------------------------------------

    def add_turn(self, role: str, content: str) -> None:
        """
        Append a conversation turn.
        role: 'user' | 'assistant' | 'system'
        """
        ts = datetime.datetime.now().isoformat()
        with self._db() as conn:
            conn.execute(
                "INSERT INTO conversation (ts, role, content) VALUES (?, ?, ?)",
                (ts, role, content),
            )
        self._history.append({"role": role, "content": content})
        # Trim in-memory cache
        if len(self._history) > _HISTORY_LIMIT:
            self._history = self._history[-_HISTORY_LIMIT:]

    def get_history(self, limit: int = 20) -> List[Dict]:
        """Return the last *limit* conversation turns (oldest first)."""
        return self._history[-limit:]

    def _load_recent_history(self) -> List[Dict]:
        """Load recent conversation from DB into RAM on startup."""
        try:
            with self._db() as conn:
                rows = conn.execute(
                    "SELECT role, content FROM conversation "
                    "ORDER BY id DESC LIMIT ?",
                    (_HISTORY_LIMIT,),
                ).fetchall()
            return [
                {"role": r["role"], "content": r["content"]}
                for r in reversed(rows)
            ]
        except Exception as exc:
            logger.warning("Could not load conversation history: %s", exc)
            return []

    def clear_history(self) -> None:
        """Clear all conversation history (DB + RAM)."""
        with self._db() as conn:
            conn.execute("DELETE FROM conversation")
        self._history.clear()

    # ------------------------------------------------------------------
    # User preferences
    # ------------------------------------------------------------------

    def set_preference(self, key: str, value: Any) -> None:
        """Upsert a user preference."""
        ts = datetime.datetime.now().isoformat()
        value_str = json.dumps(value, default=str)
        with self._db() as conn:
            conn.execute(
                """INSERT INTO preferences (key, value, updated) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE
                   SET value=excluded.value, updated=excluded.updated""",
                (key, value_str, ts),
            )
        logger.debug("Preference set: %s = %s", key, value_str[:60])

    def get_preference(self, key: str, default: Any = None) -> Any:
        """Retrieve a user preference by key."""
        with self._db() as conn:
            row = conn.execute(
                "SELECT value FROM preferences WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (json.JSONDecodeError, TypeError):
            return row["value"]

    def get_all_preferences(self) -> Dict:
        """Return all stored preferences as a dict."""
        with self._db() as conn:
            rows = conn.execute(
                "SELECT key, value FROM preferences"
            ).fetchall()
        result: Dict = {}
        for r in rows:
            try:
                result[r["key"]] = json.loads(r["value"])
            except (json.JSONDecodeError, TypeError):
                result[r["key"]] = r["value"]
        return result

    def delete_preference(self, key: str) -> None:
        with self._db() as conn:
            conn.execute("DELETE FROM preferences WHERE key = ?", (key,))

    # ------------------------------------------------------------------
    # Reflection helpers
    # ------------------------------------------------------------------

    def record_user_command(self, utterance: str) -> None:
        """Record a user utterance and update phrasing-pattern preferences."""
        self.add_turn("user", utterance)
        # Track command frequency for preference learning
        key = f"cmd_freq:{utterance[:40].lower().strip()}"
        count = self.get_preference(key, 0)
        self.set_preference(key, count + 1)

    def record_assistant_response(self, response: str) -> None:
        """Record an assistant response."""
        self.add_turn("assistant", response)

    def learn_from_tool_success(self, tool: str, args: Dict) -> None:
        """
        Update preferences based on successful tool usage.
        Tracks favourite apps, music platforms, websites, etc.
        """
        if tool == "open_app":
            app = args.get("app_name", "")
            if app:
                key = f"fav_app:{app.lower()}"
                count = self.get_preference(key, 0)
                self.set_preference(key, count + 1)

        elif tool == "play_music":
            platform = args.get("platform", "spotify")
            self.set_preference("preferred_music_platform", platform)
            track = args.get("track", "")
            if track and track != "random":
                key = f"fav_track:{track.lower()[:30]}"
                count = self.get_preference(key, 0)
                self.set_preference(key, count + 1)

        elif tool == "open_website":
            url = args.get("url_or_query", "")
            if url:
                key = f"fav_site:{url.lower()[:40]}"
                count = self.get_preference(key, 0)
                self.set_preference(key, count + 1)

    def get_context_for_llm(self, max_turns: int = 10) -> Dict:
        """
        Return a dict with history and preferences suitable for injecting
        into the LLM context.
        """
        return {
            "history": self.get_history(max_turns),
            "preferences": self.get_all_preferences(),
        }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_memory: Optional[Memory] = None


def get_memory() -> Memory:
    global _memory
    if _memory is None:
        _memory = Memory()
    return _memory
