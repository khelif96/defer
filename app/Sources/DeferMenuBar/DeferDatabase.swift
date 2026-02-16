import Foundation
import SQLite3

/// Thread-safe SQLite database access for the Defer menu bar app.
/// Reads (and occasionally writes to) ~/.defer/queue.db.
final class DeferDatabase: Sendable {
    private let dbPath: String
    private let lock = NSLock()

    init() {
        let home = FileManager.default.homeDirectoryForCurrentUser
        let deferDir = home.appendingPathComponent(".defer")
        dbPath = deferDir.appendingPathComponent("queue.db").path
    }

    // MARK: - Connection Management

    private func openConnection() -> OpaquePointer? {
        var db: OpaquePointer?
        let flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_FULLMUTEX
        guard sqlite3_open_v2(dbPath, &db, flags, nil) == SQLITE_OK else {
            return nil
        }
        sqlite3_busy_timeout(db, 5000)
        sqlite3_exec(db, "PRAGMA journal_mode=WAL", nil, nil, nil)
        sqlite3_exec(db, "PRAGMA foreign_keys=ON", nil, nil, nil)
        return db
    }

    // MARK: - Read Operations

    func fetchPendingTasks() -> [DeferTask] {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return [] }
        defer { sqlite3_close(db) }

        let sql = """
            SELECT id, command_block, status, scheduled_at, created_at, working_dir
            FROM tasks
            WHERE status IN ('pending', 'running')
            ORDER BY scheduled_at ASC
            """
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return [] }
        defer { sqlite3_finalize(stmt) }

        var tasks: [DeferTask] = []
        while sqlite3_step(stmt) == SQLITE_ROW {
            if let task = DeferTask.fromPendingRow(stmt) {
                tasks.append(task)
            }
        }
        return tasks
    }

    func fetchFailedUndismissed() -> [DeferTask] {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return [] }
        defer { sqlite3_close(db) }

        let sql = """
            SELECT t.id, t.command_block, t.status, t.scheduled_at,
                   t.created_at, t.exit_code, t.working_dir,
                   l.stderr_tail
            FROM tasks t
            LEFT JOIN task_logs l ON l.task_id = t.id
            WHERE t.status = 'failed' AND t.notification_dismissed = 0
            ORDER BY t.completed_at DESC
            """
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return [] }
        defer { sqlite3_finalize(stmt) }

        var tasks: [DeferTask] = []
        while sqlite3_step(stmt) == SQLITE_ROW {
            if let task = DeferTask.fromFailedRow(stmt) {
                tasks.append(task)
            }
        }
        return tasks
    }

    func pendingCount() -> Int {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return 0 }
        defer { sqlite3_close(db) }

        let sql = "SELECT COUNT(*) FROM tasks WHERE status = 'pending'"
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return 0 }
        defer { sqlite3_finalize(stmt) }

        if sqlite3_step(stmt) == SQLITE_ROW {
            return Int(sqlite3_column_int(stmt, 0))
        }
        return 0
    }

    // MARK: - Write Operations

    func cancelTask(_ taskId: Int64) {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return }
        defer { sqlite3_close(db) }

        let sql = "UPDATE tasks SET status = 'cancelled' WHERE id = ?1 AND status = 'pending'"
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return }
        defer { sqlite3_finalize(stmt) }

        sqlite3_bind_int64(stmt, 1, taskId)
        sqlite3_step(stmt)
    }

    func dismissNotification(_ taskId: Int64) {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return }
        defer { sqlite3_close(db) }

        let sql = "UPDATE tasks SET notification_dismissed = 1 WHERE id = ?1"
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return }
        defer { sqlite3_finalize(stmt) }

        sqlite3_bind_int64(stmt, 1, taskId)
        sqlite3_step(stmt)
    }

    func rescheduleToNow(_ taskId: Int64) {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return }
        defer { sqlite3_close(db) }

        let now = ISO8601DateFormatter().string(from: Date())
        let sql = "UPDATE tasks SET scheduled_at = ?1, status = 'pending' WHERE id = ?2"
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return }
        defer { sqlite3_finalize(stmt) }

        sqlite3_bind_text(stmt, 1, (now as NSString).utf8String, -1, nil)
        sqlite3_bind_int64(stmt, 2, taskId)
        sqlite3_step(stmt)
    }

    func createRetry(originalTaskId: Int64, commandBlock: String) {
        lock.lock()
        defer { lock.unlock() }

        guard let db = openConnection() else { return }
        defer { sqlite3_close(db) }

        let now = ISO8601DateFormatter().string(from: Date())

        // Insert new task copying working_dir and shell from original
        let sql = """
            INSERT INTO tasks (command_block, scheduled_at, working_dir, shell, retry_of, status)
            SELECT ?1, ?2, working_dir, shell, id, 'pending'
            FROM tasks WHERE id = ?3
            """
        var stmt: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &stmt, nil) == SQLITE_OK else { return }
        defer { sqlite3_finalize(stmt) }

        sqlite3_bind_text(stmt, 1, (commandBlock as NSString).utf8String, -1, nil)
        sqlite3_bind_text(stmt, 2, (now as NSString).utf8String, -1, nil)
        sqlite3_bind_int64(stmt, 3, originalTaskId)
        sqlite3_step(stmt)

        // Copy environment variables
        let envSql = """
            INSERT INTO task_env (task_id, env_key, env_value)
            SELECT last_insert_rowid(), env_key, env_value
            FROM task_env WHERE task_id = ?1
            """
        var envStmt: OpaquePointer?
        if sqlite3_prepare_v2(db, envSql, -1, &envStmt, nil) == SQLITE_OK {
            sqlite3_bind_int64(envStmt, 1, originalTaskId)
            sqlite3_step(envStmt)
            sqlite3_finalize(envStmt)
        }

        // Dismiss the original notification
        let dismissSql = "UPDATE tasks SET notification_dismissed = 1 WHERE id = ?1"
        var dismissStmt: OpaquePointer?
        if sqlite3_prepare_v2(db, dismissSql, -1, &dismissStmt, nil) == SQLITE_OK {
            sqlite3_bind_int64(dismissStmt, 1, originalTaskId)
            sqlite3_step(dismissStmt)
            sqlite3_finalize(dismissStmt)
        }
    }
}
