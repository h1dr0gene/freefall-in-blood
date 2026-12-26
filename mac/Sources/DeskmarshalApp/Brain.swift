import Foundation

/// One line from the brain (see agent/app.blood for the whole conversation).
struct BrainMessage: Decodable {
    struct Automation: Decodable, Identifiable, Hashable {
        let slug, name, kind, task, provider, folder, file: String
        var id: String { slug }
        var isCode: Bool { kind == "code" }
        var fileURL: URL { URL(fileURLWithPath: folder).appendingPathComponent(file) }
    }

    let type: String
    var outcome, line, reason, verb, text, how, body, suggest: String?
    var turn: Int?
    var events: [InputEvent]?
    var can_save, can_code: Bool?
    var automation: Automation?
    // From `setup`.
    var url, provider, model, local: String?
    var models: [String]?
    var done, all: Int?
    var chatgpt: Bool?
}

/// The Blood program, inside the app.
enum Brain {
    static var executable: URL {
        if let path = ProcessInfo.processInfo.environment["DESKMARSHAL_BRAIN"] { return URL(fileURLWithPath: path) }
        return Bundle.main.bundleURL.appendingPathComponent("Contents/MacOS/deskmarshal-brain")
    }

    /// What the brain gets of the environment, and the key of the chosen provider.
    static func environment(_ secrets: [String: String]) -> [String: String] {
        let kept = ["HOME", "USER", "LOGNAME", "SHELL", "TMPDIR", "LANG", "CODEX_HOME", "DESKMARSHAL_CODEX_BIN", "__CF_USER_TEXT_ENCODING"]
        var env = ProcessInfo.processInfo.environment.filter { kept.contains($0.key) }
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
        return env.merging(secrets) { $1 }
    }

    /// The stored automations.
    static func automations() -> [BrainMessage.Automation] {
        let p = Process()
        p.executableURL = executable
        p.arguments = ["automations", "--json"]
        p.environment = environment([:])
        let out = Pipe()
        p.standardOutput = out
        p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return [] }
        let data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return data.split(separator: 10).compactMap { try? JSONDecoder().decode(BrainMessage.Automation.self, from: Data($0)) }
    }
}

/// A running `deskmarshal session` or `deskmarshal setup`. Messages come on the main queue.
final class BrainProcess {
    private let process = Process()
    private let input = Pipe()
    private let output = Pipe()
    private let writing = DispatchQueue(label: "deskmarshal.brain.write")

    /// `onEnd` runs once, after the last message.
    func start(_ program: URL, arguments: [String] = ["session"], secrets: [String: String], onMessage: @escaping (BrainMessage) -> Void, onEnd: @escaping () -> Void) throws {
        process.executableURL = program
        process.arguments = arguments
        process.environment = Brain.environment(secrets)
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice
        // A brain that ends while the app writes to it must not end the app.
        signal(SIGPIPE, SIG_IGN)
        try process.run()
        let reading = output.fileHandleForReading
        Thread.detachNewThread {
            var buffer = Data()
            while true {
                let more = reading.availableData
                if more.isEmpty { break }
                buffer.append(more)
                while let end = buffer.firstIndex(of: 10) {
                    let line = buffer[buffer.startIndex..<end]
                    buffer = Data(buffer[buffer.index(after: end)...])
                    if let m = try? JSONDecoder().decode(BrainMessage.self, from: Data(line)) {
                        DispatchQueue.main.async { onMessage(m) }
                    }
                }
            }
            DispatchQueue.main.async(execute: onEnd)
        }
    }

    func send(_ message: [String: Any]) {
        guard var data = try? JSONSerialization.data(withJSONObject: message) else { return }
        data.append(10)
        let handle = input.fileHandleForWriting
        writing.async { try? handle.write(contentsOf: data) }
    }

    /// Nothing more to say: the brain ends by itself.
    func finish() {
        let handle = input.fileHandleForWriting
        writing.async { try? handle.close() }
    }

    func kill() {
        if process.isRunning { process.terminate() }
    }
}
