import SwiftUI

struct MenuBarContentView: View {
    @EnvironmentObject var taskStore: TaskStore

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            // Header
            HStack {
                Image(systemName: "clock.badge")
                    .foregroundColor(.accentColor)
                Text("Defer")
                    .font(.headline)
                Spacer()
                Button(action: { taskStore.refresh() }) {
                    Image(systemName: "arrow.clockwise")
                        .font(.caption)
                }
                .buttonStyle(.borderless)
                .help("Refresh")
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)

            Divider()

            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    // Failed tasks section
                    if !taskStore.failedTasks.isEmpty {
                        sectionHeader(
                            title: "Failed (\(taskStore.failedTasks.count))",
                            icon: "exclamationmark.triangle.fill",
                            color: .red
                        )
                        ForEach(taskStore.failedTasks) { task in
                            FailedTaskRow(task: task)
                                .environmentObject(taskStore)
                        }
                        Divider()
                            .padding(.vertical, 4)
                    }

                    // Pending tasks section
                    if taskStore.pendingTasks.isEmpty && taskStore.failedTasks.isEmpty {
                        VStack(spacing: 8) {
                            Image(systemName: "checkmark.circle")
                                .font(.title2)
                                .foregroundColor(.secondary)
                            Text("No pending tasks")
                                .foregroundColor(.secondary)
                                .font(.caption)
                            Text("Use 'defer' in your terminal to schedule commands")
                                .foregroundColor(.secondary)
                                .font(.caption2)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(20)
                    } else if !taskStore.pendingTasks.isEmpty {
                        sectionHeader(
                            title: "Pending (\(taskStore.pendingTasks.count))",
                            icon: "clock",
                            color: .blue
                        )
                        ForEach(taskStore.pendingTasks) { task in
                            PendingTaskRow(task: task)
                                .environmentObject(taskStore)
                        }
                    }
                }
            }
            .frame(maxHeight: 400)

            Divider()

            // Footer
            Button(action: { NSApplication.shared.terminate(nil) }) {
                HStack {
                    Image(systemName: "power")
                    Text("Quit Defer")
                }
                .frame(maxWidth: .infinity)
                .font(.caption)
                .foregroundColor(.secondary)
            }
            .buttonStyle(.borderless)
            .padding(8)
        }
        .frame(width: 340)
    }

    private func sectionHeader(title: String, icon: String, color: Color) -> some View {
        Label(title, systemImage: icon)
            .foregroundColor(color)
            .font(.caption.bold())
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
    }
}


// MARK: - Pending Task Row

struct PendingTaskRow: View {
    let task: DeferTask
    @EnvironmentObject var taskStore: TaskStore

    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                Text(task.commandPreview)
                    .font(.system(.caption, design: .monospaced))
                    .lineLimit(1)
                HStack(spacing: 4) {
                    if task.isOverdue {
                        Image(systemName: "exclamationmark.circle.fill")
                            .foregroundColor(.orange)
                            .font(.caption2)
                    }
                    Text(task.scheduledAtAbsolute)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    Text("(\(task.scheduledAtFormatted))")
                        .font(.caption2)
                        .foregroundColor(task.isOverdue ? .orange : .secondary)
                }
                if task.status == "running" {
                    HStack(spacing: 4) {
                        ProgressView()
                            .controlSize(.mini)
                        Text("Running...")
                            .font(.caption2)
                            .foregroundColor(.yellow)
                    }
                }
            }
            Spacer()
            if task.status == "pending" {
                Button("Cancel") {
                    taskStore.cancelTask(task.id)
                }
                .buttonStyle(.bordered)
                .controlSize(.mini)
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 4)
    }
}


// MARK: - Failed Task Row

struct FailedTaskRow: View {
    let task: DeferTask
    @EnvironmentObject var taskStore: TaskStore
    @State private var showDetail = false

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .top, spacing: 6) {
                Image(systemName: "xmark.circle.fill")
                    .foregroundColor(.red)
                    .font(.caption)
                VStack(alignment: .leading, spacing: 2) {
                    Text(task.commandPreview)
                        .font(.system(.caption, design: .monospaced))
                        .lineLimit(1)
                    Text("Exit code: \(task.exitCode ?? -1)")
                        .font(.caption2)
                        .foregroundColor(.red)
                }
                Spacer()
                Button(action: { showDetail.toggle() }) {
                    Image(systemName: showDetail ? "chevron.up" : "chevron.down")
                        .font(.caption2)
                }
                .buttonStyle(.borderless)
            }

            if showDetail {
                ErrorDetailView(task: task)
                    .environmentObject(taskStore)
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 4)
    }
}
