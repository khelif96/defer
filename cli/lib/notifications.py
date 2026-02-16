"""
macOS notifications via osascript (no external dependencies).
"""

import subprocess


def send_notification(title: str, message: str, subtitle: str = "") -> None:
    """
    Send a macOS notification using osascript.
    Best-effort: errors are silently ignored.
    """
    script_parts = [f'display notification "{_escape(message)}"']
    script_parts.append(f'with title "{_escape(title)}"')
    if subtitle:
        script_parts.append(f'subtitle "{_escape(subtitle)}"')

    script = ' '.join(script_parts)
    try:
        subprocess.run(
            ['/usr/bin/osascript', '-e', script],
            capture_output=True,
            timeout=5,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass


def _escape(text: str) -> str:
    """Escape double quotes and backslashes for AppleScript strings."""
    return text.replace('\\', '\\\\').replace('"', '\\"')
