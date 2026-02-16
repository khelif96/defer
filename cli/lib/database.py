"""
SQLite database access layer for Defer.

Handles connection management, WAL mode, busy timeout, and all CRUD operations.
Both the CLI and the execution engine import this module. The Swift menu bar app
reads (and occasionally writes to) the same database file.
"""

import sqlite3
import os
import pathlib
from datetime import datetime, timezone
from typing import Optional, List, Dict

DEFER_DIR = pathlib.Path.home() / '.defer'
DB_PATH = DEFER_DIR / 'queue.db'
LOGS_DIR = DEFER_DIR / 'logs'

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    command_block   TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    scheduled_at    TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    started_at      TEXT,
    completed_at    TEXT,
    exit_code       INTEGER,
    working_dir     TEXT    NOT NULL,
    shell           TEXT    NOT NULL DEFAULT '/bin/zsh',
    retry_of        INTEGER REFERENCES tasks(id),
    notification_dismissed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS task_env (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    env_key         TEXT    NOT NULL,
    env_value       TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_task_env_task_id ON task_env(task_id);

CREATE TABLE IF NOT EXISTS task_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         INTEGER NOT NULL UNIQUE REFERENCES tasks(id) ON DELETE CASCADE,
    stdout_path     TEXT,
    stderr_path     TEXT,
    stdout_tail     TEXT,
    stderr_tail     TEXT
);

CREATE VIEW IF NOT EXISTS task_summary AS
SELECT
    t.id,
    t.command_block,
    t.status,
    t.scheduled_at,
    t.created_at,
    t.completed_at,
    t.exit_code,
    t.working_dir,
    t.notification_dismissed,
    l.stderr_tail
FROM tasks t
LEFT JOIN task_logs l ON l.task_id = t.id;
"""


class DeferDB:
    def __init__(self, db_path: Optional[pathlib.Path] = None):
        self.db_path = db_path or DB_PATH
        self._ensure_directory()
        self.conn = self._connect()
        self._ensure_schema()

    def _ensure_directory(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        LOGS_DIR.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
        )
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        cursor = self.conn.cursor()
        cursor.executescript(SCHEMA_SQL)
        self.conn.commit()

    def create_task(
        self,
        command_block: str,
        scheduled_at: datetime,
        working_dir: str,
        env_vars: Dict[str, str],
        shell: str = '/bin/zsh',
    ) -> int:
        """Insert a new task. scheduled_at must be UTC-aware datetime. Returns task ID."""
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """INSERT INTO tasks (command_block, scheduled_at, working_dir, shell)
                   VALUES (?, ?, ?, ?)""",
                (command_block, scheduled_at.isoformat(), working_dir, shell),
            )
            task_id = cursor.lastrowid

            for key, value in env_vars.items():
                cursor.execute(
                    "INSERT INTO task_env (task_id, env_key, env_value) VALUES (?, ?, ?)",
                    (task_id, key, value),
                )
            self.conn.commit()
            return task_id
        except Exception:
            self.conn.rollback()
            raise

    def get_due_tasks(self) -> List[sqlite3.Row]:
        """Return tasks that are pending and whose scheduled_at <= now (UTC)."""
        now_utc = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        return self.conn.execute(
            """SELECT * FROM tasks
               WHERE status = 'pending' AND scheduled_at <= ?
               ORDER BY scheduled_at ASC""",
            (now_utc,),
        ).fetchall()

    def get_zombie_tasks(self, max_age_hours: int = 2) -> List[sqlite3.Row]:
        """Return tasks stuck in 'running' for longer than max_age_hours."""
        from datetime import timedelta
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=max_age_hours)).strftime(
            '%Y-%m-%dT%H:%M:%SZ'
        )
        return self.conn.execute(
            """SELECT * FROM tasks
               WHERE status = 'running' AND started_at <= ?
               ORDER BY started_at ASC""",
            (cutoff,),
        ).fetchall()

    def mark_running(self, task_id: int) -> None:
        now_utc = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.conn.execute(
            "UPDATE tasks SET status = 'running', started_at = ? WHERE id = ?",
            (now_utc, task_id),
        )
        self.conn.commit()

    def mark_completed(self, task_id: int, exit_code: int) -> None:
        now_utc = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        status = 'completed' if exit_code == 0 else 'failed'
        self.conn.execute(
            """UPDATE tasks SET status = ?, completed_at = ?, exit_code = ?
               WHERE id = ?""",
            (status, now_utc, exit_code, task_id),
        )
        self.conn.commit()

    def save_logs(
        self,
        task_id: int,
        stdout_path: str,
        stderr_path: str,
        stdout_tail: str,
        stderr_tail: str,
    ) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO task_logs
               (task_id, stdout_path, stderr_path, stdout_tail, stderr_tail)
               VALUES (?, ?, ?, ?, ?)""",
            (task_id, stdout_path, stderr_path, stdout_tail, stderr_tail),
        )
        self.conn.commit()

    def cancel_task(self, task_id: int) -> bool:
        """Cancel a pending task. Returns True if the task was pending and got cancelled."""
        cursor = self.conn.execute(
            "UPDATE tasks SET status = 'cancelled' WHERE id = ? AND status = 'pending'",
            (task_id,),
        )
        self.conn.commit()
        if cursor.rowcount > 0:
            print(f"Task #{task_id} cancelled.")
            return True
        else:
            print(f"Task #{task_id} is not pending (may be running, completed, or already cancelled).")
            return False

    def list_tasks(
        self, show_all: bool = False, failed_only: bool = False
    ) -> List[sqlite3.Row]:
        if failed_only:
            return self.conn.execute(
                """SELECT * FROM tasks WHERE status = 'failed'
                   ORDER BY completed_at DESC"""
            ).fetchall()
        elif show_all:
            return self.conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC"
            ).fetchall()
        else:
            return self.conn.execute(
                """SELECT * FROM tasks
                   WHERE status IN ('pending', 'running', 'failed')
                   ORDER BY scheduled_at ASC"""
            ).fetchall()

    def get_task_logs(self, task_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM task_logs WHERE task_id = ?", (task_id,)
        ).fetchone()

    def get_task(self, task_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()

    def get_task_env(self, task_id: int) -> Dict[str, str]:
        rows = self.conn.execute(
            "SELECT env_key, env_value FROM task_env WHERE task_id = ?",
            (task_id,),
        ).fetchall()
        return {r['env_key']: r['env_value'] for r in rows}

    def get_pending_count(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) as cnt FROM tasks WHERE status = 'pending'"
        ).fetchone()
        return row['cnt']

    def get_failed_undismissed(self) -> List[sqlite3.Row]:
        return self.conn.execute(
            """SELECT * FROM task_summary
               WHERE status = 'failed' AND notification_dismissed = 0
               ORDER BY completed_at DESC"""
        ).fetchall()

    def dismiss_notification(self, task_id: int) -> None:
        self.conn.execute(
            "UPDATE tasks SET notification_dismissed = 1 WHERE id = ?",
            (task_id,),
        )
        self.conn.commit()

    def create_retry(
        self, original_task_id: int, command_block: str, scheduled_at: datetime
    ) -> int:
        """Create a retry task from a failed task. Returns new task ID."""
        original = self.conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (original_task_id,)
        ).fetchone()
        if not original:
            raise ValueError(f"Task {original_task_id} not found")

        env_vars = self.get_task_env(original_task_id)
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                """INSERT INTO tasks
                   (command_block, scheduled_at, working_dir, shell, retry_of)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    command_block,
                    scheduled_at.isoformat(),
                    original['working_dir'],
                    original['shell'],
                    original_task_id,
                ),
            )
            new_id = cursor.lastrowid
            for key, value in env_vars.items():
                cursor.execute(
                    "INSERT INTO task_env (task_id, env_key, env_value) VALUES (?, ?, ?)",
                    (new_id, key, value),
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

        self.dismiss_notification(original_task_id)
        return new_id

    def close(self) -> None:
        self.conn.close()
