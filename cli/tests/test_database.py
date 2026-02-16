"""Tests for the SQLite database layer."""

import sys
import os
import unittest
import tempfile
import pathlib
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.database import DeferDB


class TestDeferDB(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_path = pathlib.Path(self.tmpdir) / 'test.db'
        self.db = DeferDB(db_path=self.db_path)

    def tearDown(self):
        self.db.close()
        # Clean up temp files
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_create_and_retrieve_task(self):
        scheduled = datetime.now(timezone.utc) + timedelta(hours=1)
        task_id = self.db.create_task(
            command_block="echo hello",
            scheduled_at=scheduled,
            working_dir="/tmp",
            env_vars={"PATH": "/usr/bin"},
        )
        self.assertIsInstance(task_id, int)
        self.assertGreater(task_id, 0)

        task = self.db.get_task(task_id)
        self.assertIsNotNone(task)
        self.assertEqual(task['command_block'], "echo hello")
        self.assertEqual(task['status'], "pending")
        self.assertEqual(task['working_dir'], "/tmp")

    def test_get_task_env(self):
        scheduled = datetime.now(timezone.utc) + timedelta(hours=1)
        task_id = self.db.create_task(
            command_block="ls",
            scheduled_at=scheduled,
            working_dir="/tmp",
            env_vars={"PATH": "/usr/bin", "HOME": "/Users/test"},
        )
        env = self.db.get_task_env(task_id)
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertEqual(env["HOME"], "/Users/test")

    def test_get_due_tasks(self):
        # Task in the past (should be due)
        past = datetime.now(timezone.utc) - timedelta(minutes=5)
        self.db.create_task("echo past", past, "/tmp", {})

        # Task in the future (should not be due)
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        self.db.create_task("echo future", future, "/tmp", {})

        due = self.db.get_due_tasks()
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]['command_block'], "echo past")

    def test_mark_running_and_completed(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("echo test", scheduled, "/tmp", {})

        self.db.mark_running(task_id)
        task = self.db.get_task(task_id)
        self.assertEqual(task['status'], "running")
        self.assertIsNotNone(task['started_at'])

        self.db.mark_completed(task_id, exit_code=0)
        task = self.db.get_task(task_id)
        self.assertEqual(task['status'], "completed")
        self.assertEqual(task['exit_code'], 0)

    def test_mark_failed(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("false", scheduled, "/tmp", {})
        self.db.mark_running(task_id)
        self.db.mark_completed(task_id, exit_code=1)

        task = self.db.get_task(task_id)
        self.assertEqual(task['status'], "failed")
        self.assertEqual(task['exit_code'], 1)

    def test_cancel_task(self):
        scheduled = datetime.now(timezone.utc) + timedelta(hours=1)
        task_id = self.db.create_task("echo cancel", scheduled, "/tmp", {})

        result = self.db.cancel_task(task_id)
        self.assertTrue(result)

        task = self.db.get_task(task_id)
        self.assertEqual(task['status'], "cancelled")

    def test_cancel_non_pending_fails(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("echo test", scheduled, "/tmp", {})
        self.db.mark_running(task_id)

        result = self.db.cancel_task(task_id)
        self.assertFalse(result)

    def test_save_and_get_logs(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("echo test", scheduled, "/tmp", {})

        self.db.save_logs(task_id, "/tmp/stdout.log", "/tmp/stderr.log", "output", "error")
        logs = self.db.get_task_logs(task_id)
        self.assertIsNotNone(logs)
        self.assertEqual(logs['stdout_tail'], "output")
        self.assertEqual(logs['stderr_tail'], "error")

    def test_list_tasks(self):
        now = datetime.now(timezone.utc)
        self.db.create_task("echo 1", now + timedelta(hours=1), "/tmp", {})
        self.db.create_task("echo 2", now + timedelta(hours=2), "/tmp", {})

        tasks = self.db.list_tasks()
        self.assertEqual(len(tasks), 2)

    def test_pending_count(self):
        now = datetime.now(timezone.utc)
        self.db.create_task("echo 1", now + timedelta(hours=1), "/tmp", {})
        self.db.create_task("echo 2", now + timedelta(hours=2), "/tmp", {})

        count = self.db.get_pending_count()
        self.assertEqual(count, 2)

    def test_dismiss_notification(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("false", scheduled, "/tmp", {})
        self.db.mark_running(task_id)
        self.db.mark_completed(task_id, exit_code=1)

        failed = self.db.get_failed_undismissed()
        self.assertEqual(len(failed), 1)

        self.db.dismiss_notification(task_id)
        failed = self.db.get_failed_undismissed()
        self.assertEqual(len(failed), 0)

    def test_create_retry(self):
        scheduled = datetime.now(timezone.utc) - timedelta(minutes=1)
        task_id = self.db.create_task("failing_cmd", scheduled, "/tmp", {"PATH": "/usr/bin"})
        self.db.mark_running(task_id)
        self.db.mark_completed(task_id, exit_code=1)

        retry_time = datetime.now(timezone.utc)
        new_id = self.db.create_retry(task_id, "fixed_cmd", retry_time)
        self.assertNotEqual(new_id, task_id)

        new_task = self.db.get_task(new_id)
        self.assertEqual(new_task['command_block'], "fixed_cmd")
        self.assertEqual(new_task['status'], "pending")
        self.assertEqual(new_task['retry_of'], task_id)
        self.assertEqual(new_task['working_dir'], "/tmp")

        # Check env was copied
        env = self.db.get_task_env(new_id)
        self.assertEqual(env["PATH"], "/usr/bin")

    def test_zombie_detection(self):
        scheduled = datetime.now(timezone.utc) - timedelta(hours=3)
        task_id = self.db.create_task("long_running", scheduled, "/tmp", {})
        self.db.mark_running(task_id)
        # Manually set started_at to 3 hours ago
        old_time = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.db.conn.execute(
            "UPDATE tasks SET started_at = ? WHERE id = ?", (old_time, task_id)
        )
        self.db.conn.commit()

        zombies = self.db.get_zombie_tasks(max_age_hours=2)
        self.assertEqual(len(zombies), 1)
        self.assertEqual(zombies[0]['id'], task_id)


if __name__ == '__main__':
    unittest.main()
