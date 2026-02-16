"""
launchd plist generation and agent lifecycle management.
"""

import os
import pathlib
import subprocess
import plistlib

from lib.formatting import Colors

PLIST_LABEL = 'com.defer.engine'
PLIST_PATH = pathlib.Path.home() / 'Library' / 'LaunchAgents' / f'{PLIST_LABEL}.plist'
ENGINE_SCRIPT = pathlib.Path(__file__).parent.parent / 'defer_engine.py'
DEFER_DIR = pathlib.Path.home() / '.defer'
LOG_PATH = DEFER_DIR / 'engine.log'

# /usr/bin/python3 (CommandLineTools) is blocked by macOS TCC when launched by
# launchd.  Prefer a Homebrew or pyenv Python that isn't subject to those
# restrictions.
_PYTHON_SEARCH_PATHS = [
    '/opt/homebrew/bin/python3',
    '/opt/homebrew/bin/python3.13',
    '/usr/local/bin/python3',
]


def _find_python() -> str:
    """Return the first usable Python 3 path, avoiding the TCC-restricted system one."""
    for candidate in _PYTHON_SEARCH_PATHS:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    # Last resort: system python (may fail under launchd TCC)
    return '/usr/bin/python3'


def generate_plist() -> dict:
    """Generate the launchd plist dictionary."""
    python_path = _find_python()
    return {
        'Label': PLIST_LABEL,
        'ProgramArguments': [python_path, str(ENGINE_SCRIPT.resolve())],
        'StartInterval': 60,
        'RunAtLoad': True,
        'StandardOutPath': str(LOG_PATH),
        'StandardErrorPath': str(LOG_PATH),
        'WorkingDirectory': str(DEFER_DIR),
        'EnvironmentVariables': {
            'PATH': os.environ.get('PATH', '/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'),
        },
        'KeepAlive': {
            'SuccessfulExit': False,
        },
        'ProcessType': 'Background',
        'LowPriorityBackgroundIO': True,
    }


def install_agent() -> None:
    """Set up ~/.defer directory, write plist, and load the launchd agent."""
    # Create directories
    DEFER_DIR.mkdir(parents=True, exist_ok=True)
    (DEFER_DIR / 'logs').mkdir(exist_ok=True)

    # Ensure LaunchAgents directory exists
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Unload existing agent if present
    if PLIST_PATH.exists():
        subprocess.run(
            ['launchctl', 'unload', str(PLIST_PATH)],
            capture_output=True,
        )

    # Write plist
    plist_data = generate_plist()
    with open(PLIST_PATH, 'wb') as f:
        plistlib.dump(plist_data, f)

    # Load agent
    result = subprocess.run(
        ['launchctl', 'load', str(PLIST_PATH)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"{Colors.RED}Error loading agent:{Colors.RESET} {result.stderr}")
        return

    print(f"{Colors.GREEN}Defer installed successfully!{Colors.RESET}")
    print(f"  Database: {DEFER_DIR / 'queue.db'}")
    print(f"  Plist:    {PLIST_PATH}")
    print(f"  Logs:     {LOG_PATH}")
    print(f"  Engine checks for due tasks every 60 seconds.")


def uninstall_agent() -> None:
    """Unload and remove the launchd agent."""
    if PLIST_PATH.exists():
        subprocess.run(
            ['launchctl', 'unload', str(PLIST_PATH)],
            capture_output=True,
        )
        PLIST_PATH.unlink()
        print(f"{Colors.GREEN}Defer agent unloaded and plist removed.{Colors.RESET}")
    else:
        print("No defer agent plist found.")


def check_agent_status() -> None:
    """Check if the defer execution engine is running."""
    result = subprocess.run(
        ['launchctl', 'list', PLIST_LABEL],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print(f"{Colors.GREEN}Defer engine is running.{Colors.RESET}")
        for line in result.stdout.strip().split('\n'):
            print(f"  {line}")
    else:
        print(f"{Colors.YELLOW}Defer engine is NOT running.{Colors.RESET}")
        print("Run 'defer install' to set it up.")
