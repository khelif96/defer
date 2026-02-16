// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "DeferMenuBar",
    platforms: [
        .macOS(.v14)
    ],
    targets: [
        .executableTarget(
            name: "DeferMenuBar",
            path: "Sources/DeferMenuBar",
            linkerSettings: [
                .linkedLibrary("sqlite3")
            ]
        )
    ]
)
