"""
Natural language time parser using only Python stdlib.

Supports:
    "in 2 hours"           Relative duration
    "in 30 minutes"        Relative duration
    "in 30m"               Short form
    "5 minutes"            Implicit "in"
    "tomorrow 9am"         Next day + time
    "today 5pm"            Same day + time
    "next monday 10am"     Next weekday + time
    "9pm"                  Bare time (today if future, tomorrow if past)
    "21:00"                24-hour bare time
    "2026-02-16 14:30"     ISO-ish format
    "Feb 16 9am"           Month day + time
"""

import re
from datetime import datetime, timedelta, timezone


RELATIVE_PATTERN = re.compile(
    r'^(?:in\s+)?(\d+)\s*'
    r'(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|w)$',
    re.IGNORECASE,
)

TIME_PATTERN = re.compile(
    r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?',
    re.IGNORECASE,
)

TOMORROW_PATTERN = re.compile(r'^tomorrow\s+(.*)', re.IGNORECASE)
TODAY_PATTERN = re.compile(r'^today\s+(.*)', re.IGNORECASE)

WEEKDAY_PATTERN = re.compile(
    r'^(?:next\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s+(.*)',
    re.IGNORECASE,
)

ISO_PATTERN = re.compile(
    r'^(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?$'
)

MONTH_DAY_PATTERN = re.compile(
    r'^(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|'
    r'jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
    r'\s+(\d{1,2})(?:\s+(\d{4}))?\s+(.*)',
    re.IGNORECASE,
)

UNIT_MAP = {
    's': 'seconds', 'sec': 'seconds', 'secs': 'seconds',
    'second': 'seconds', 'seconds': 'seconds',
    'm': 'minutes', 'min': 'minutes', 'mins': 'minutes',
    'minute': 'minutes', 'minutes': 'minutes',
    'h': 'hours', 'hr': 'hours', 'hrs': 'hours',
    'hour': 'hours', 'hours': 'hours',
    'd': 'days', 'day': 'days', 'days': 'days',
    'w': 'weeks', 'week': 'weeks', 'weeks': 'weeks',
}

MONTH_NAMES = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2,
    'mar': 3, 'march': 3, 'apr': 4, 'april': 4,
    'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
    'aug': 8, 'august': 8, 'sep': 9, 'september': 9,
    'oct': 10, 'october': 10, 'nov': 11, 'november': 11,
    'dec': 12, 'december': 12,
}

WEEKDAY_NAMES = {
    'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
    'friday': 4, 'saturday': 5, 'sunday': 6,
}


def _parse_time_of_day(time_str: str) -> tuple:
    """Parse a time-of-day string. Returns (hour, minute) in 24-hour format."""
    match = TIME_PATTERN.search(time_str.strip())
    if not match:
        raise ValueError(f"Cannot parse time: {time_str}")
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    ampm = (match.group(3) or '').lower()

    if ampm == 'pm' and hour != 12:
        hour += 12
    elif ampm == 'am' and hour == 12:
        hour = 0

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid time: {hour:02d}:{minute:02d}")

    return hour, minute


def parse_natural_time(text: str) -> datetime:
    """
    Parse a natural language time string into a UTC-aware datetime.
    Raises ValueError if parsing fails.
    """
    text = text.strip()
    if not text:
        raise ValueError("Empty time string")

    now_local = datetime.now().astimezone()
    local_tz = now_local.tzinfo

    # 1) ISO format: "2026-02-16 14:30"
    m = ISO_PATTERN.match(text)
    if m:
        dt = datetime(
            int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4)), int(m.group(5)), int(m.group(6) or 0),
            tzinfo=local_tz,
        )
        return dt.astimezone(timezone.utc)

    # 2) Relative: "in 2 hours", "30m", "5 minutes"
    m = RELATIVE_PATTERN.match(text)
    if m:
        amount = int(m.group(1))
        unit_raw = m.group(2).lower()
        unit = UNIT_MAP.get(unit_raw)
        if unit is None:
            raise ValueError(f"Unknown time unit: {unit_raw}")
        delta = timedelta(**{unit: amount})
        return (now_local + delta).astimezone(timezone.utc)

    # 3) "tomorrow 9am"
    m = TOMORROW_PATTERN.match(text)
    if m:
        hour, minute = _parse_time_of_day(m.group(1))
        tomorrow = now_local + timedelta(days=1)
        dt = tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return dt.astimezone(timezone.utc)

    # 4) "today 5pm"
    m = TODAY_PATTERN.match(text)
    if m:
        hour, minute = _parse_time_of_day(m.group(1))
        dt = now_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if dt <= now_local:
            raise ValueError(
                f"Time '{text}' is in the past. Did you mean 'tomorrow {m.group(1)}'?"
            )
        return dt.astimezone(timezone.utc)

    # 5) "next monday 10am" or "monday 10am"
    m = WEEKDAY_PATTERN.match(text)
    if m:
        target_day = WEEKDAY_NAMES[m.group(1).lower()]
        current_day = now_local.weekday()
        days_ahead = (target_day - current_day) % 7
        if days_ahead == 0:
            days_ahead = 7  # "next X" always means at least a day from now
        target_date = now_local + timedelta(days=days_ahead)
        hour, minute = _parse_time_of_day(m.group(2))
        dt = target_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return dt.astimezone(timezone.utc)

    # 6) "Feb 16 9am" / "February 16 2026 9:00"
    m = MONTH_DAY_PATTERN.match(text)
    if m:
        month_name = m.group(1).lower()
        month = MONTH_NAMES.get(month_name)
        if month is None:
            # Try truncated form
            month = MONTH_NAMES.get(month_name[:3])
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else now_local.year
        hour, minute = _parse_time_of_day(m.group(4))
        dt = datetime(year, month, day, hour, minute, 0, tzinfo=local_tz)
        # If the date is in the past and no explicit year, try next year
        if dt <= now_local and not m.group(3):
            dt = dt.replace(year=year + 1)
        return dt.astimezone(timezone.utc)

    # 7) Bare time: "9pm", "21:00" -> today if future, tomorrow if past
    try:
        hour, minute = _parse_time_of_day(text)
        dt = now_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if dt <= now_local:
            dt += timedelta(days=1)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    raise ValueError(
        f"Could not parse '{text}'. Supported formats:\n"
        "  'in 2 hours', 'in 30m', 'tomorrow 9am', 'today 5pm',\n"
        "  'next friday 3pm', '9pm', '2026-02-16 14:30', 'Feb 16 9am'"
    )
