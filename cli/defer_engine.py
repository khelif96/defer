#!/usr/bin/env python3
"""
Defer Execution Engine.

Called by launchd every 60 seconds. Checks the SQLite database for due tasks
and executes them. This script is short-lived (not a daemon).

Responsibilities:
    1. Query for pending tasks whose scheduled_at <= now
    2. Execute each due task as a subprocess
    3. Capture stdout/stderr to log files
    4. Update task status in the database
    5. Send macOS notifications on failure
    6. Clean up zombie tasks (stuck in 'running' too long)
"""

import sys
import os
import subprocess

# Add cli directory to path
CLI_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CLI_DIR)

from lib.database import DeferDB, LOGS_DIR
from lib.notifications import send_notification

MAX_CONCURRENT = 5   # Max tasks to execute per cycle
TAIL_BYTES = 2048    # Bytes of output tail stored in DB
TASK_TIMEOUT = 3600  # 1 hour timeout per task


def execute_task(db: DeferDB, task) -> None:
    """Execute a single task, capture output, update status."""
    task_id = task['id']

    db.mark_running(task_id)

    stdout_path = str(LOGS_DIR / f"{task_id}_stdout.log")
    stderr_path = str(LOGS_DIR / f"{task_id}_stderr.log")

    # Reconstruct environment
    env = os.environ.copy()
    task_env = db.get_task_env(task_id)
    env.update(task_env)

    shell = task['shell'] or '/bin/zsh'
    working_dir = task['working_dir']

    # Fall back to home if working dir no longer exists
    if not os.path.isdir(working_dir):
        working_dir = os.path.expanduser('~')

    try:
        with open(stdout_path, 'w') as stdout_f, \
             open(stderr_path, 'w') as stderr_f:
            result = subprocess.run(
                [shell, '-c', task['command_block']],
                stdout=stdout_f,
                stderr=stderr_f,
                env=env,
                cwd=working_dir,
                timeout=TASK_TIMEOUT,
            )
            exit_code = result.returncode
    except subprocess.TimeoutExpired:
        exit_code = -1
        with open(stderr_path, 'a') as f:
            f.write(f"\n[defer] Task timed out after {TASK_TIMEOUT} seconds.\n")
    except Exception as e:
        exit_code = -2
        with open(stderr_path, 'a') as f:
            f.write(f"\n[defer] Execution error: {e}\n")

    stdout_tail = _read_tail(stdout_path, TAIL_BYTES)
    stderr_tail = _read_tail(stderr_path, TAIL_BYTES)

    db.mark_completed(task_id, exit_code)
    db.save_logs(task_id, stdout_path, stderr_path, stdout_tail, stderr_tail)

    cmd_preview = task['command_block'].split('\n')[0][:50]
    if exit_code == 0:
        send_notification(
            title="Defer: Task Completed",
            message=cmd_preview,
            subtitle=f"Task #{task_id}",
        )
    else:
        send_notification(
            title="Defer: Task Failed",
            message=f"Exit code {exit_code}: {cmd_preview}",
            subtitle=f"Task #{task_id}",
        )


def _read_tail(filepath: str, max_bytes: int) -> str:
    """Read the last max_bytes of a file as a string."""
    try:
        size = os.path.getsize(filepath)
        with open(filepath, 'r') as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
                f.readline()  # Skip partial first line
            return f.read()
    except (FileNotFoundError, OSError):
        return ""


def cleanup_zombies(db: DeferDB) -> None:
    """Mark tasks stuck in 'running' for >2 hours as failed."""
    zombies = db.get_zombie_tasks(max_age_hours=2)
    for task in zombies:
        db.mark_completed(task['id'], exit_code=-3)
        stderr_path = str(LOGS_DIR / f"{task['id']}_stderr.log")
        with open(stderr_path, 'a') as f:
            f.write("\n[defer] Task marked as failed: exceeded 2-hour running limit.\n")
        stderr_tail = _read_tail(stderr_path, TAIL_BYTES)
        stdout_path = str(LOGS_DIR / f"{task['id']}_stdout.log")
        stdout_tail = _read_tail(stdout_path, TAIL_BYTES)
        db.save_logs(task['id'], stdout_path, stderr_path, stdout_tail, stderr_tail)
        send_notification(
            title="Defer: Zombie Task",
            message=f"Task #{task['id']} was stuck and marked failed.",
        )


def main():
    try:
        db = DeferDB()
    except Exception as e:
        print(f"[defer-engine] Database error: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        # Clean up zombies first
        cleanup_zombies(db)

        # Execute due tasks
        due_tasks = db.get_due_tasks()
        if not due_tasks:
            return

        for task in due_tasks[:MAX_CONCURRENT]:
            execute_task(db, task)
    except Exception as e:
        print(f"[defer-engine] Error: {e}", file=sys.stderr)
    finally:
        db.close()


if __name__ == '__main__':
    main()
