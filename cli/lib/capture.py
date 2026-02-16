"""
Interactive capture mode for the defer CLI.
"""

import sys
import os

from lib.database import DeferDB
from lib.time_parser import parse_natural_time
from lib.validator import validate_commands, capture_environment
from lib.formatting import Colors


def run_capture_mode() -> None:
    """
    Enter interactive capture mode.
    - Read lines until EOF (Ctrl+D)
    - Display captured commands
    - Validate binaries
    - Ask for execution time
    - Save to database
    """
    print(
        f"{Colors.CYAN}defer:{Colors.RESET} Entering capture mode. "
        f"Type commands, then press {Colors.BOLD}Ctrl+D{Colors.RESET} to finish.\n"
    )

    lines = []
    try:
        while True:
            try:
                line = input(f"{Colors.DIM}>{Colors.RESET} ")
                lines.append(line)
            except EOFError:
                break
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Cancelled.{Colors.RESET}")
        sys.exit(0)

    if not lines:
        print(f"\n{Colors.YELLOW}No commands captured. Exiting.{Colors.RESET}")
        sys.exit(0)

    command_block = '\n'.join(lines)

    # Display captured commands
    print(f"\n{Colors.GREEN}--- Captured Commands ---{Colors.RESET}")
    for i, line in enumerate(lines, 1):
        print(f"  {Colors.DIM}{i:3d}{Colors.RESET}  {line}")
    print(f"{Colors.GREEN}--- End ({len(lines)} command{'s' if len(lines) != 1 else ''}) ---{Colors.RESET}\n")

    # Validate binaries
    warnings = validate_commands(lines)
    if warnings:
        print(f"{Colors.YELLOW}Warnings:{Colors.RESET}")
        for w in warnings:
            print(f"  {Colors.YELLOW}!{Colors.RESET} {w}")
        print()
        try:
            confirm = input("Continue anyway? [Y/n] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Colors.YELLOW}Cancelled.{Colors.RESET}")
            sys.exit(0)
        if confirm == 'n':
            print("Aborted.")
            sys.exit(0)

    # Ask for execution time
    scheduled_dt = None
    while scheduled_dt is None:
        try:
            time_input = input(
                f"{Colors.CYAN}When should this run?{Colors.RESET} "
                f"(e.g. 'in 2 hours', 'tomorrow 9am'): "
            ).strip()
            if not time_input:
                continue
            scheduled_dt = parse_natural_time(time_input)
        except ValueError as e:
            print(f"{Colors.RED}Error:{Colors.RESET} {e}")
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Colors.YELLOW}Cancelled.{Colors.RESET}")
            sys.exit(0)

    # Display confirmation
    local_time = scheduled_dt.astimezone()
    print(
        f"\n{Colors.GREEN}Scheduled for:{Colors.RESET} "
        f"{local_time.strftime('%Y-%m-%d %I:%M %p %Z')}"
    )

    # Capture environment and save
    env_vars = capture_environment()
    working_dir = os.getcwd()

    db = DeferDB()
    task_id = db.create_task(
        command_block=command_block,
        scheduled_at=scheduled_dt,
        working_dir=working_dir,
        env_vars=env_vars,
        shell=os.environ.get('SHELL', '/bin/zsh'),
    )
    db.close()

    print(
        f"{Colors.GREEN}Task #{task_id} saved.{Colors.RESET} "
        f"Use 'defer list' to see pending tasks."
    )
