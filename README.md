# Defer

A macOS utility for staging terminal commands and scheduling them for future execution. Consists of a Python CLI, a `launchd`-based background execution engine, and a Swift/SwiftUI menu bar app.

## Components

### CLI (`defer`)

Interactive capture mode for staging commands:

```
$ defer
defer: Entering capture mode. Type commands, then press Ctrl+D to finish.

> brew update
> brew upgrade
> brew cleanup

--- Captured Commands ---
  1  brew update
  2  brew upgrade
  3  brew cleanup
--- End (3 commands) ---

When should this run? (e.g. 'in 2 hours', 'tomorrow 9am'): tomorrow 9am

Scheduled for: 2026-02-16 09:00 AM PST
Task #1 saved. Use 'defer list' to see pending tasks.
```

#### Subcommands

| Command | Description |
|---|---|
| `defer` | Enter capture mode |
| `defer list` | Show pending, running, and failed tasks |
| `defer list --all` | Show all tasks including completed |
| `defer list --failed` | Show only failed tasks |
| `defer cancel <id>` | Cancel a pending task |
| `defer logs <id>` | Show stdout/stderr for a task |
| `defer install` | Set up the launchd agent and `~/.defer/` directory |
| `defer uninstall` | Remove the launchd agent |
| `defer status` | Check if the execution engine is running |

#### Supported Time Formats

| Format | Example |
|---|---|
| Relative | `in 2 hours`, `in 30m`, `5 minutes` |
| Tomorrow | `tomorrow 9am`, `tomorrow 14:30` |
| Today | `today 5pm` |
| Weekday | `next monday 10am`, `friday 3pm` |
| Bare time | `9pm`, `21:00` |
| ISO | `2026-02-16 14:30` |
| Month day | `Feb 16 9am`, `December 25 12pm` |

### Execution Engine (`launchd`)

A background agent that runs every 60 seconds, checks the SQLite database for due tasks, and executes them. On failure (non-zero exit code), it sends a macOS system notification.

- Captures stdout/stderr to `~/.defer/logs/`
- 1-hour timeout per task
- Detects and cleans up zombie tasks (stuck running for >2 hours)

### Menu Bar App (Swift/SwiftUI)

A status bar app showing pending task count. The dropdown displays:

- **Failed tasks** with expandable error details, "Edit & Retry", "Run Now", and "Dismiss" buttons
- **Pending tasks** with scheduled times and "Cancel" buttons

Polls the shared database every 5 seconds.

## Installation

```bash
# Full install: CLI + Menu Bar app + launchd agent
make install

# Or install components individually:
make cli-install      # Symlink CLI to /usr/local/bin/defer
make app-install      # Build and install the menu bar app
make agent-install    # Set up the launchd background agent
```

After installation, start the menu bar app:

```bash
open ~/Applications/DeferMenuBar.app
```

To auto-start the menu bar app on login, add it via **System Settings > General > Login Items**.

## Uninstall

```bash
make uninstall
```

This removes the CLI symlink, the menu bar app bundle, and the launchd agent. The database at `~/.defer/` is preserved.

## Project Structure

```
shell-cron-automater/
├── Makefile
├── cli/
│   ├── defer                  # CLI entry point
│   ├── defer_engine.py        # Execution engine (invoked by launchd)
│   ├── lib/
│   │   ├── database.py        # SQLite access layer (WAL mode)
│   │   ├── time_parser.py     # Natural language time parser
│   │   ├── capture.py         # Interactive capture mode
│   │   ├── validator.py       # Binary PATH validation
│   │   ├── notifications.py   # macOS notifications via osascript
│   │   ├── plist.py           # launchd plist generation
│   │   └── formatting.py      # Terminal output formatting
│   └── tests/
│       ├── test_time_parser.py
│       ├── test_database.py
│       └── test_validator.py
└── app/
    ├── Package.swift
    └── Sources/DeferMenuBar/
        ├── DeferApp.swift
        ├── TaskStore.swift
        ├── DeferDatabase.swift
        ├── TaskModel.swift
        ├── MenuBarContentView.swift
        ├── ErrorDetailView.swift
        └── NotificationManager.swift
```

## Data Storage

All runtime data lives in `~/.defer/`:

| Path | Purpose |
|---|---|
| `~/.defer/queue.db` | SQLite database (WAL mode) |
| `~/.defer/logs/<id>_stdout.log` | Task stdout capture |
| `~/.defer/logs/<id>_stderr.log` | Task stderr capture |
| `~/.defer/engine.log` | Execution engine log |

The CLI, execution engine, and menu bar app all share the same SQLite database using WAL mode for safe concurrent access.

## Requirements

- macOS 14+
- Python 3.9+
- Swift 6.0+

## Running Tests

```bash
make test
```
