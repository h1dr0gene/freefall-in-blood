// swift-tools-version: 6.0
import PackageDescription

// The Mac app: it shows the screen to the brain, posts the events that the brain plans, and asks
// the user. The brain is the Blood program of this repository. Build both with ./bundle.sh.
let package = Package(
    name: "Deskmarshal",
    platforms: [.macOS(.v15)],
    targets: [
        .executableTarget(name: "DeskmarshalApp", swiftSettings: [.swiftLanguageMode(.v5)])
    ]
)
