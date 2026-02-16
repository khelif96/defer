"""Tests for the natural language time parser."""

import sys
import os
import unittest
from datetime import datetime, timedelta, timezone

# Add cli directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from lib.time_parser import parse_natural_time


class TestRelativeTimes(unittest.TestCase):
    def test_in_2_hours(self):
        result = parse_natural_time("in 2 hours")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 7200)
        self.assertLess(diff, 5)  # Within 5 seconds

    def test_in_30_minutes(self):
        result = parse_natural_time("in 30 minutes")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 1800)
        self.assertLess(diff, 5)

    def test_in_30m_short(self):
        result = parse_natural_time("in 30m")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 1800)
        self.assertLess(diff, 5)

    def test_5_minutes_implicit_in(self):
        result = parse_natural_time("5 minutes")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 300)
        self.assertLess(diff, 5)

    def test_1_day(self):
        result = parse_natural_time("in 1 day")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 86400)
        self.assertLess(diff, 5)

    def test_2_weeks(self):
        result = parse_natural_time("in 2 weeks")
        now = datetime.now(timezone.utc)
        diff = abs((result - now).total_seconds() - 14 * 86400)
        self.assertLess(diff, 5)


class TestTomorrow(unittest.TestCase):
    def test_tomorrow_9am(self):
        result = parse_natural_time("tomorrow 9am")
        tomorrow = datetime.now().astimezone() + timedelta(days=1)
        expected = tomorrow.replace(hour=9, minute=0, second=0, microsecond=0)
        expected_utc = expected.astimezone(timezone.utc)
        diff = abs((result - expected_utc).total_seconds())
        self.assertLess(diff, 2)

    def test_tomorrow_1430(self):
        result = parse_natural_time("tomorrow 14:30")
        tomorrow = datetime.now().astimezone() + timedelta(days=1)
        expected = tomorrow.replace(hour=14, minute=30, second=0, microsecond=0)
        expected_utc = expected.astimezone(timezone.utc)
        diff = abs((result - expected_utc).total_seconds())
        self.assertLess(diff, 2)


class TestWeekday(unittest.TestCase):
    def test_next_monday(self):
        result = parse_natural_time("next monday 10am")
        now = datetime.now().astimezone()
        # Result should be in the future
        self.assertGreater(result, now.astimezone(timezone.utc))
        # Result should be a Monday (weekday 0)
        result_local = result.astimezone()
        self.assertEqual(result_local.weekday(), 0)
        self.assertEqual(result_local.hour, 10)
        self.assertEqual(result_local.minute, 0)


class TestISO(unittest.TestCase):
    def test_iso_format(self):
        result = parse_natural_time("2026-12-25 14:30")
        self.assertIsInstance(result, datetime)
        self.assertEqual(result.tzinfo, timezone.utc)
        result_local = result.astimezone()
        self.assertEqual(result_local.month, 12)
        self.assertEqual(result_local.day, 25)
        self.assertEqual(result_local.hour, 14)
        self.assertEqual(result_local.minute, 30)


class TestBareTime(unittest.TestCase):
    def test_bare_time(self):
        # Bare time should always be in the future
        result = parse_natural_time("11:59pm")
        now = datetime.now(timezone.utc)
        self.assertGreater(result, now)


class TestErrors(unittest.TestCase):
    def test_empty_string(self):
        with self.assertRaises(ValueError):
            parse_natural_time("")

    def test_gibberish(self):
        with self.assertRaises(ValueError):
            parse_natural_time("not a time at all")

    def test_returns_utc(self):
        result = parse_natural_time("in 1 hour")
        self.assertEqual(result.tzinfo, timezone.utc)


class TestMonthDay(unittest.TestCase):
    def test_feb_16_9am(self):
        result = parse_natural_time("Feb 16 9am")
        self.assertIsInstance(result, datetime)
        result_local = result.astimezone()
        self.assertEqual(result_local.month, 2)
        self.assertEqual(result_local.day, 16)
        self.assertEqual(result_local.hour, 9)

    def test_december_25_noon(self):
        result = parse_natural_time("December 25 12pm")
        self.assertIsInstance(result, datetime)
        result_local = result.astimezone()
        self.assertEqual(result_local.month, 12)
        self.assertEqual(result_local.day, 25)
        self.assertEqual(result_local.hour, 12)


if __name__ == '__main__':
    unittest.main()
