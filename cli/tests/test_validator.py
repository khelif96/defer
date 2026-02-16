"""Tests for command validation."""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.validator import validate_commands, capture_environment


class TestValidateCommands(unittest.TestCase):
    def test_valid_commands(self):
        warnings = validate_commands(["ls -la", "echo hello", "pwd"])
        self.assertEqual(warnings, [])

    def test_invalid_binary(self):
        warnings = validate_commands(["nonexistent_binary_xyz"])
        self.assertEqual(len(warnings), 1)
        self.assertIn("not found in PATH", warnings[0])

    def test_comments_skipped(self):
        warnings = validate_commands(["# this is a comment"])
        self.assertEqual(warnings, [])

    def test_empty_lines_skipped(self):
        warnings = validate_commands(["", "  "])
        self.assertEqual(warnings, [])

    def test_shell_builtins(self):
        warnings = validate_commands(["cd /tmp", "export FOO=bar", "echo hello"])
        self.assertEqual(warnings, [])

    def test_pipes(self):
        warnings = validate_commands(["ls | grep foo | wc -l"])
        self.assertEqual(warnings, [])

    def test_variable_assignment(self):
        warnings = validate_commands(["FOO=bar", "FOO=bar echo test"])
        self.assertEqual(warnings, [])

    def test_invalid_path(self):
        warnings = validate_commands(["/nonexistent/path/to/binary"])
        self.assertEqual(len(warnings), 1)
        self.assertIn("file not found", warnings[0])

    def test_mixed_valid_invalid(self):
        warnings = validate_commands(["ls", "nonexistent_xyz", "echo hi"])
        self.assertEqual(len(warnings), 1)
        self.assertIn("nonexistent_xyz", warnings[0])


class TestCaptureEnvironment(unittest.TestCase):
    def test_captures_path(self):
        env = capture_environment()
        self.assertIn("PATH", env)

    def test_captures_home(self):
        env = capture_environment()
        self.assertIn("HOME", env)

    def test_does_not_capture_random_vars(self):
        os.environ["SUPER_SECRET_KEY"] = "should_not_be_captured"
        env = capture_environment()
        self.assertNotIn("SUPER_SECRET_KEY", env)
        del os.environ["SUPER_SECRET_KEY"]


if __name__ == '__main__':
    unittest.main()
