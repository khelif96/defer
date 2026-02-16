import SwiftUI

struct ErrorDetailView: View {
    let task: DeferTask
    @EnvironmentObject var taskStore: TaskStore
    @State private var editedCommand: String = ""
    @State private var isEditing = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            // Full command display
            VStack(alignment: .leading, spacing: 2) {
                Text("Command:")
                    .font(.caption2)
                    .foregroundColor(.secondary)
                Text(task.commandBlock)
                    .font(.system(.caption2, design: .monospaced))
                    .lineLimit(5)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }

            // stderr output
            if let stderr = task.stderrTail, !stderr.isEmpty {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Error output:")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                    ScrollView {
                        Text(stderr)
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundColor(.red.opacity(0.8))
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .textSelection(.enabled)
                    }
                    .frame(maxHeight: 100)
                    .padding(4)
                    .background(Color.black.opacity(0.05))
                    .cornerRadius(4)
                }
            }

            // Edit field
            if isEditing {
                TextEditor(text: $editedCommand)
                    .font(.system(.caption, design: .monospaced))
                    .frame(height: 60)
                    .overlay(
                        RoundedRectangle(cornerRadius: 4)
                            .stroke(Color.accentColor, lineWidth: 1)
                    )
            }

            // Action buttons
            HStack(spacing: 8) {
                Button(isEditing ? "Save & Retry" : "Edit & Retry") {
                    if isEditing {
                        taskStore.retryTask(task.id, editedCommand: editedCommand)
                        isEditing = false
                    } else {
                        editedCommand = task.commandBlock
                        isEditing = true
                    }
                }
                .controlSize(.mini)

                Button("Run Now") {
                    taskStore.retryTask(task.id, editedCommand: nil)
                }
                .controlSize(.mini)

                Button("Dismiss") {
                    taskStore.dismissError(task.id)
                }
                .controlSize(.mini)

                Spacer()
            }
        }
        .padding(8)
        .background(Color.red.opacity(0.05))
        .cornerRadius(6)
    }
}
