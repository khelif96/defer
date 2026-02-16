import Foundation
import SQLite3

struct DeferTask: Identifiable, Sendable {
    let id: Int64
    let commandBlock: String
    let status: String
    let scheduledAt: Date
    let createdAt: Date?
    let exitCode: Int?
    let workingDir: String
    let stderrTail: String?

    var commandPreview: String {
        let firstLine = commandBlock.components(separatedBy: "\n").first ?? commandBlock
        return firstLine.count > 60 ? String(firstLine.prefix(57)) + "..." : firstLine
    }

    var scheduledAtFormatted: String {
        let formatter = RelativeDateTimeFormatter()
        formatter.unitsStyle = .abbreviated
        return formatter.localizedString(for: scheduledAt, relativeTo: Date())
    }

    var scheduledAtAbsolute: String {
        let formatter = DateFormatter()
        formatter.dateStyle = .short
        formatter.timeStyle = .short
        return formatter.string(from: scheduledAt)
    }

    var isOverdue: Bool {
        status == "pending" && scheduledAt < Date()
    }

    var lineCount: Int {
        commandBlock.components(separatedBy: "\n").count
    }
}

extension DeferTask {
    /// Initialize from a pending/running tasks query result.
    /// Columns: id, command_block, status, scheduled_at, created_at, working_dir
    static func fromPendingRow(_ stmt: OpaquePointer?) -> DeferTask? {
        guard let stmt = stmt else { return nil }

        let id = sqlite3_column_int64(stmt, 0)

        guard let cmdPtr = sqlite3_column_text(stmt, 1) else { return nil }
        let commandBlock = String(cString: cmdPtr)

        guard let statusPtr = sqlite3_column_text(stmt, 2) else { return nil }
        let status = String(cString: statusPtr)

        guard let schedPtr = sqlite3_column_text(stmt, 3) else { return nil }
        let scheduledAt = parseISO8601(String(cString: schedPtr))

        var createdAt: Date? = nil
        if let createdPtr = sqlite3_column_text(stmt, 4) {
            createdAt = parseISO8601(String(cString: createdPtr))
        }

        var workingDir = "~"
        if let dirPtr = sqlite3_column_text(stmt, 5) {
            workingDir = String(cString: dirPtr)
        }

        return DeferTask(
            id: id,
            commandBlock: commandBlock,
            status: status,
            scheduledAt: scheduledAt,
            createdAt: createdAt,
            exitCode: nil,
            workingDir: workingDir,
            stderrTail: nil
        )
    }

    /// Initialize from a failed tasks query result.
    /// Columns: id, command_block, status, scheduled_at, created_at, exit_code, working_dir, stderr_tail
    static func fromFailedRow(_ stmt: OpaquePointer?) -> DeferTask? {
        guard let stmt = stmt else { return nil }

        let id = sqlite3_column_int64(stmt, 0)

        guard let cmdPtr = sqlite3_column_text(stmt, 1) else { return nil }
        let commandBlock = String(cString: cmdPtr)

        guard let statusPtr = sqlite3_column_text(stmt, 2) else { return nil }
        let status = String(cString: statusPtr)

        guard let schedPtr = sqlite3_column_text(stmt, 3) else { return nil }
        let scheduledAt = parseISO8601(String(cString: schedPtr))

        var createdAt: Date? = nil
        if let createdPtr = sqlite3_column_text(stmt, 4) {
            createdAt = parseISO8601(String(cString: createdPtr))
        }

        var exitCode: Int? = nil
        if sqlite3_column_type(stmt, 5) != SQLITE_NULL {
            exitCode = Int(sqlite3_column_int(stmt, 5))
        }

        var workingDir = "~"
        if let dirPtr = sqlite3_column_text(stmt, 6) {
            workingDir = String(cString: dirPtr)
        }

        var stderrTail: String? = nil
        if let stderrPtr = sqlite3_column_text(stmt, 7) {
            stderrTail = String(cString: stderrPtr)
        }

        return DeferTask(
            id: id,
            commandBlock: commandBlock,
            status: status,
            scheduledAt: scheduledAt,
            createdAt: createdAt,
            exitCode: exitCode,
            workingDir: workingDir,
            stderrTail: stderrTail
        )
    }

    private static func parseISO8601(_ str: String) -> Date {
        // Handle both "2026-02-15T19:00:00Z" and "2026-02-15T19:00:00+00:00"
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = formatter.date(from: str) {
            return date
        }
        // Try without fractional seconds
        formatter.formatOptions = [.withInternetDateTime]
        if let date = formatter.date(from: str) {
            return date
        }
        // Fallback: try replacing Z manually
        let cleaned = str.replacingOccurrences(of: "Z", with: "+00:00")
        if let date = formatter.date(from: cleaned) {
            return date
        }
        return Date()
    }
}
