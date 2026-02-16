"""
Terminal output formatting for the defer CLI.
"""

import sys
from datetime import datetime, timezone
from typing import List, Optional


class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RESET = '\033[0m'

    @classmethod
    def disable(cls):
        """Disable colors (for non-TTY output)."""
        cls.RED = cls.GREEN = cls.YELLOW = cls.CYAN = ''
        cls.BOLD = cls.DIM = cls.RESET = ''


# Auto-disable colors if not a terminal
if not sys.stdout.isatty():
    Colors.disable()


STATUS_COLORS = {
    'pending': Colors.CYAN,
    'running': Colors.YELLOW,
    'completed': Colors.GREEN,
    'failed': Colors.RED,
    'cancelled': Colors.DIM,
}


def print_task_list(tasks) -> None:
    """Print a formatted table of tasks."""
    if not tasks:
        print(f"{Colors.DIM}No tasks found.{Colors.RESET}")
        return

    print(f"\n{'ID':>5}  {'Status':<12}  {'Scheduled':<20}  {'Command'}")
    print(f"{'─' * 5}  {'─' * 12}  {'─' * 20}  {'─' * 40}")

    for task in tasks:
        status = task['status']
        color = STATUS_COLORS.get(status, '')

        # Convert UTC scheduled_at to local time for display
        try:
            sched_str = task['scheduled_at']
            if sched_str.endswith('Z'):
                sched_str = sched_str[:-1] + '+00:00'
            sched_utc = datetime.fromisoformat(sched_str)
            if sched_utc.tzinfo is None:
                sched_utc = sched_utc.replace(tzinfo=timezone.utc)
            sched_local = sched_utc.astimezone()
            sched_display = sched_local.strftime('%Y-%m-%d %H:%M')
        except (ValueError, AttributeError):
            sched_display = task['scheduled_at'][:16] if task['scheduled_at'] else 'N/A'

        # Truncate command to first line, max 40 chars
        cmd_preview = task['command_block'].split('\n')[0]
        if len(cmd_preview) > 40:
            cmd_preview = cmd_preview[:37] + '...'

        print(
            f"{task['id']:>5}  {color}{status:<12}{Colors.RESET}  "
            f"{sched_display:<20}  {cmd_preview}"
        )
    print()


def print_task_logs(log_row, stderr_only: bool = False, stdout_only: bool = False) -> None:
    """Print stdout and/or stderr logs for a task."""
    if log_row is None:
        print(f"{Colors.YELLOW}No logs found for this task.{Colors.RESET}")
        return

    if not stderr_only and log_row['stdout_path']:
        print(f"{Colors.GREEN}--- stdout ({log_row['stdout_path']}) ---{Colors.RESET}")
        try:
            with open(log_row['stdout_path'], 'r') as f:
                content = f.read()
                if content:
                    print(content)
                else:
                    print(f"  {Colors.DIM}(empty){Colors.RESET}")
        except FileNotFoundError:
            print(f"  {Colors.DIM}(file not found){Colors.RESET}")

    if not stdout_only and log_row['stderr_path']:
        print(f"{Colors.RED}--- stderr ({log_row['stderr_path']}) ---{Colors.RESET}")
        try:
            with open(log_row['stderr_path'], 'r') as f:
                content = f.read()
                if content:
                    print(content)
                else:
                    print(f"  {Colors.DIM}(empty){Colors.RESET}")
        except FileNotFoundError:
            print(f"  {Colors.DIM}(file not found){Colors.RESET}")
