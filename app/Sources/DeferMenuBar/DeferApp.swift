import SwiftUI

@main
struct DeferApp: App {
    @StateObject private var taskStore = TaskStore()

    var body: some Scene {
        MenuBarExtra {
            MenuBarContentView()
                .environmentObject(taskStore)
        } label: {
            HStack(spacing: 2) {
                Image(systemName: "clock.badge")
                if taskStore.pendingCount > 0 {
                    Text("\(taskStore.pendingCount)")
                        .font(.caption2)
                }
            }
        }
        .menuBarExtraStyle(.window)
    }

    init() {
        NotificationManager.shared.setup()
    }
}
