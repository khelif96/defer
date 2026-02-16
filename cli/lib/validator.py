"""
Command validation and environment capture.
"""

import shutil
import shlex
import os
import re
from typing import List, Dict


ENV_ALLOWLIST = {
    'PATH', 'HOME', 'USER', 'SHELL', 'LANG', 'LC_ALL', 'LC_CTYPE',
    'TERM', 'EDITOR', 'VISUAL',
    'GOPATH', 'GOROOT', 'JAVA_HOME', 'NODE_PATH',
    'VIRTUAL_ENV', 'CONDA_DEFAULT_ENV',
    'AWS_PROFILE', 'AWS_DEFAULT_REGION',
    'DOCKER_HOST',
}

SHELL_BUILTINS = {
    'cd', 'echo', 'export', 'source', 'alias', 'unalias',
    'set', 'unset', 'eval', 'exec', 'exit', 'return',
    'if', 'then', 'else', 'elif', 'fi', 'for', 'while',
    'do', 'done', 'case', 'esac', 'function', 'select',
    'until', 'in', 'true', 'false', 'test', '[', '[[',
    'read', 'printf', 'local', 'declare', 'typeset',
    'shift', 'break', 'continue', 'trap', 'wait',
    'pushd', 'popd', 'dirs', 'bg', 'fg', 'jobs',
}


def validate_commands(lines: List[str]) -> List[str]:
    """
    Validate that binaries referenced in commands exist on PATH.
    Returns a list of warning strings (empty if all valid).
    """
    warnings = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        # Handle pipes: validate first command in each pipe segment
        segments = re.split(r'\s*\|\s*', line)
        for segment in segments:
            segment = segment.strip()
            if not segment:
                continue

            # Skip lines that are just variable assignments (VAR=val)
            if re.match(r'^[A-Za-z_]\w*=', segment):
                parts = segment.split(None, 1)
                if len(parts) == 1:
                    continue
                if '=' in parts[0]:
                    segment = parts[1]

            try:
                tokens = shlex.split(segment)
            except ValueError:
                warnings.append(f"Line {i}: Could not parse: {segment}")
                continue

            if not tokens:
                continue

            cmd = tokens[0]

            if cmd in SHELL_BUILTINS:
                continue

            # If it looks like a file path
            if '/' in cmd:
                if not os.path.isfile(cmd):
                    warnings.append(f"Line {i}: '{cmd}' - file not found")
                elif not os.access(cmd, os.X_OK):
                    warnings.append(f"Line {i}: '{cmd}' - not executable")
                continue

            if shutil.which(cmd) is None:
                warnings.append(f"Line {i}: '{cmd}' - not found in PATH")

    return warnings


def capture_environment() -> Dict[str, str]:
    """Capture a curated subset of the current environment variables."""
    env = {}
    for key in ENV_ALLOWLIST:
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    return env
