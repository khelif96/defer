import SwiftUI
import Combine

@MainActor
final class TaskStore: ObservableObject {
    @Published var pendingTasks: [DeferTask] = []
    @Published var failedTasks: [DeferTask] = []
    @Published var pendingCount: Int = 0

    private let database = DeferDatabase()
    private var timer: Timer?

    init() {
        startPolling()
    }

    func startPolling() {
        // Poll every 5 seconds for responsive UI
        timer = Timer.scheduledTimer(withTimeInterval: 5.0, repeats: true) { [weak self] _ in
            Task { @MainActor in
                self?.refresh()
            }
        }
        refresh()
    }

    func stopPolling() {
        timer?.invalidate()
        timer = nil
    }

    func refresh() {
        pendingTasks = database.fetchPendingTasks()
        failedTasks = database.fetchFailedUndismissed()
        pendingCount = pendingTasks.count
    }

    func cancelTask(_ taskId: Int64) {
        database.cancelTask(taskId)
        refresh()
    }

    func dismissError(_ taskId: Int64) {
        database.dismissNotification(taskId)
        refresh()
    }

    func retryTask(_ taskId: Int64, editedCommand: String?) {
        let command: String
        if let edited = editedCommand {
            command = edited
        } else if let task = failedTasks.first(where: { $0.id == taskId }) {
            command = task.commandBlock
        } else {
            return
        }
        database.createRetry(originalTaskId: taskId, commandBlock: command)
        refresh()
    }

    func runNow(_ taskId: Int64) {
        database.rescheduleToNow(taskId)
        refresh()
    }

    nonisolated deinit {
    }
}
