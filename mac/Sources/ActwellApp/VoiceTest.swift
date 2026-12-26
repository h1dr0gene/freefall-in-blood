import AppKit
import AVFoundation
import CryptoKit
import SwiftUI

/// `--voice-test FOLDER` checks the microphone button of the real app with recorded voices
/// (fixtures/voice, whose folder is VOICE_TEST_SOUNDS), and a task that was dictated, with the
/// pretend model at ACTWELL_TEST_MODEL. It writes `report.txt` and pictures to FOLDER, and exits
/// with 1 when something failed.
///
/// With VOICE_TEST_PLAYER, a program that plays a file into the default microphone (see
/// tools/try_mac_voice.sh), and when macOS allows the microphone, the sound goes through the real
/// recorder. Else a pretend microphone gives the file, and the report says so.
enum VoiceTest {
    static var folder: URL? {
        let args = CommandLine.arguments
        guard let i = args.firstIndex(of: "--voice-test"), i + 1 < args.count else { return nil }
        return URL(fileURLWithPath: args[i + 1])
    }

    private static var report: [String] = []
    private static var failed = false
    private static let environment = ProcessInfo.processInfo.environment
    private static var player: String?
    private static var file = ""

    private final class PretendMicrophone: SoundSource {
        var level: Double { 0.6 }
        var isFull: Bool { false }
        func start(seconds: Int) throws { if VoiceTest.file.isEmpty { throw VoiceTrouble(why: "no_mic") } }
        func finish() -> Data { VoiceTest.samples(VoiceTest.file) }
    }

    private static func sound(_ name: String) -> URL { URL(fileURLWithPath: environment["VOICE_TEST_SOUNDS"] ?? "fixtures/voice").appendingPathComponent(name) }

    private static func note(_ line: String) {
        report.append(line)
        print(line)
        fflush(stdout)
    }

    private static func check(_ what: String, _ ok: Bool, _ detail: String = "") {
        if !ok { failed = true }
        note("\(ok ? "ok" : "FAILED"): \(what)\(detail.isEmpty ? "" : " (\(detail))")")
    }

    static func run(runner: Runner, window: NSWindow, folder: URL) {
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        // As if the first launch was done, and without the user's own settings.
        let name = "voice-test"
        let store = UserDefaults(suiteName: name) ?? .standard
        store.set("ollama", forKey: "provider")
        window.contentView = NSHostingView(rootView: MainView(runner: runner, choice: Choice(store: store)))
        Task { @MainActor in
            await everything(runner, window, folder)
            store.removePersistentDomain(forName: name)
            note(failed ? "RESULT: failed" : "RESULT: passed")
            try? (report.joined(separator: "\n") + "\n").write(to: folder.appendingPathComponent("report.txt"), atomically: true, encoding: .utf8)
            exit(failed ? 1 : 0)
        }
    }

    private static func pause(_ ms: Int) async { try? await Task.sleep(for: .milliseconds(ms)) }

    @MainActor
    @discardableResult
    private static func until(_ seconds: Double = 20, _ ready: () -> Bool) async -> Bool {
        let end = Date().addingTimeInterval(seconds)
        while Date() < end {
            if ready() { return true }
            await pause(30)
        }
        return ready()
    }

    /// The task field: SwiftUI's editor is an NSTextView inside.
    @MainActor
    private static func field(_ view: NSView?) -> NSTextView? {
        if let found = view as? NSTextView { return found }
        for inside in view?.subviews ?? [] { if let found = field(inside) { return found } }
        return nil
    }

    @MainActor
    private static func empty(_ window: NSWindow) {
        guard let f = field(window.contentView) else { return }
        f.selectAll(nil)
        f.insertText("", replacementRange: f.selectedRange())
    }

    @MainActor
    private static func picture(_ window: NSWindow, _ name: String, _ folder: URL) {
        guard let view = window.contentView, let image = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { return }
        view.cacheDisplay(in: view.bounds, to: image)
        try? image.representation(using: .png, properties: [:])?.write(to: folder.appendingPathComponent("\(name).png"))
    }

    private static func speak(_ name: String) async {
        guard let player else { return }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: player)
        p.arguments = [sound(name).path]
        try? p.run()
        while p.isRunning { await pause(50) }
        await pause(300)
    }

    /// Press, speak, press. Returns what is in the task field.
    @MainActor
    private static func dictate(_ name: String, _ window: NSWindow) async -> String {
        let voice = Voice.shared
        file = name
        empty(window)
        voice.press()
        guard await until(15, { voice.phase == .recording }) else { return "(\(voice.phase): \(voice.note))" }
        await speak(name)
        voice.press()
        await until(90) { voice.phase == .idle }
        await pause(300)
        let text = field(window.contentView)?.string ?? "no field"
        return text.isEmpty ? "(\(voice.note))" : text
    }

    /// The sounds on the disk.
    private static func recordings(_ place: String) -> [String] {
        let top = URL(fileURLWithPath: place).deletingLastPathComponent().path
        return ((try? FileManager.default.contentsOfDirectory(atPath: top)) ?? []).filter { $0.hasPrefix("recording") }.sorted()
    }

    private static func speechProgramRuns() -> Bool {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep")
        p.arguments = ["-f", "voice/sherpa-onnx-offline"]
        p.standardOutput = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return false }
        p.waitUntilExit()
        return p.terminationStatus == 0
    }

    /// Several installations at once, of a small pretend model that is downloaded already: what follows the
    /// download is where they could hurt each other.
    @MainActor
    private static func installations() async {
        let files = FileManager.default
        let top = files.temporaryDirectory.appendingPathComponent("actwell-voice-test-\(getpid())")
        defer { try? files.removeItem(at: top) }
        let source = top.appendingPathComponent("source/model"), place = top.appendingPathComponent("voice/model")
        let data = Data((0..<(6 << 20)).map { _ in UInt8.random(in: 0...255) })
        try? files.createDirectory(at: source, withIntermediateDirectories: true)
        try? files.createDirectory(at: place.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: source.appendingPathComponent("a.onnx"))
        let pack = top.appendingPathComponent("pack"), part = place.appendingPathExtension("part")
        let tar = Process()
        tar.executableURL = URL(fileURLWithPath: "/usr/bin/tar")
        tar.arguments = ["-cjf", pack.path, "-C", source.deletingLastPathComponent().path, "model"]
        try? tar.run()
        tar.waitUntilExit()
        guard let packed = try? Data(contentsOf: pack) else { return check("the pretend model", false) }
        var model = VoiceAnswer()
        model.folder = place.path
        model.url = "http://127.0.0.1:9/"
        model.bytes = packed.count
        model.sha256 = SHA256.hash(data: packed).map { String(format: "%02x", $0) }.joined()
        model.files = ["a.onnx"]

        var ends: [Int: String] = [:]
        func install(_ n: Int) -> VoiceDownload {
            VoiceDownload(model, onProgress: { _ in }, onEnd: { why in DispatchQueue.main.async { ends[n] = why ?? "" } }, isReady: { FileManager.default.fileExists(atPath: place.path) })
        }
        func isWhole() -> Bool {
            (try? Data(contentsOf: place.appendingPathComponent("a.onnx"))) == data
                && (try? files.contentsOfDirectory(atPath: place.deletingLastPathComponent().path).sorted()) == ["model", "model.lock"]
        }
        try? packed.write(to: part)
        var jobs = [install(1), install(2)]
        await until(60) { ends.count == 2 }
        check("two apps that install at once get one whole model", isWhole() && ends == [1: "", 2: ""], "\(ends)")
        var each: [Bool] = []
        for wait in [0, 20, 50, 100, 300, 600] {
            ends = [:]
            try? files.removeItem(at: place)
            try? packed.write(to: part)
            jobs = [install(1)]
            await pause(wait)
            jobs[0].cancel()
            jobs.append(install(2))
            await until(60) { ends.count == 2 }
            each.append(isWhole() && ends[2] == "")
        }
        check("cancelled while it is checked and unpacked, and asked again at once, it is whole", each.allSatisfy { $0 }, "\(each)")
        ends = [:]
        try? files.removeItem(at: place)
        try? (packed.dropLast() + Data([packed.last! ^ 1])).write(to: part)
        jobs = [install(1)]
        await until(60) { ends.count == 1 }
        check("a damaged file is thrown away, not unpacked", ends[1] == "bad_file" && !files.fileExists(atPath: place.path) && !files.fileExists(atPath: part.path), "\(ends)")
    }

    /// The samples of a file of the test: without the 44 bytes before them.
    private static func samples(_ name: String) -> Data { Data(((try? Data(contentsOf: sound(name))) ?? Data()).dropFirst(44)) }

    /// As from a keyboard: not marked as an event of the app.
    private static func pressEscape() {
        for down in [true, false] { CGEvent(keyboardEventSource: nil, virtualKey: 53, keyDown: down)?.post(tap: .cghidEventTap) }
    }

    @MainActor
    private static func everything(_ runner: Runner, _ window: NSWindow, _ folder: URL) async {
        let voice = Voice.shared
        let allowed = AVCaptureDevice.authorizationStatus(for: .audio) == .authorized
        player = allowed ? environment["VOICE_TEST_PLAYER"] : nil
        if player != nil {
            note("the sound: recorded voices, played into this Mac's default microphone (\(AVCaptureDevice.default(for: .audio)?.localizedName ?? "none"))")
        } else {
            note("the sound: recorded voices, given to the app by a pretend microphone; the real microphone is NOT tested here (allowed by macOS: \(allowed))")
            voice.makeSource = { PretendMicrophone() }
            voice.mayListen = { $0(true) }
        }
        note("the microphone button is pressed by the test's code, not with the mouse")
        await pause(1500)
        picture(window, "voice-button", folder)

        let model = VoiceAnswer.ask()
        guard let place = model.folder else { return check("the brain knows the model", false, model.why ?? "") }
        if model.ready == true { note("not tested: the download (the model was here already)") } else {
            voice.press()
            await until(10) { voice.phase == .offer }
            await pause(300)
            check("the first click offers the download", voice.phase == .offer && !FileManager.default.fileExists(atPath: place + ".part"))
            picture(window, "voice-offer", folder)
            let began = Date()
            voice.getModel()
            await until(300) { voice.progress > 0.2 || voice.phase != .getting }
            picture(window, "voice-download", folder)
            voice.cancel()
            await pause(1000)
            let kept = (try? FileManager.default.attributesOfItem(atPath: place + ".part")[.size] as? Int) ?? 0
            check("a cancelled download keeps what it has", kept > 90_000_000, "\(kept)")
            voice.press()
            await until(10) { voice.phase == .offer }
            voice.getModel()
            await until(900) { voice.phase != .getting }
            check("the download goes on, is checked and installed", VoiceAnswer.ask().ready == true, "\(voice.note) \(Int(Date().timeIntervalSince(began))) s")
        }

        await installations()

        for (name, words) in [("bonjour.wav", ["bloc", "bonjour"]), ("personne.wav", ["demandez", "pays"])] {
            let began = Date()
            let text = await dictate(name, window)
            check("\(name) becomes text", words.allSatisfy { text.lowercased().contains($0) }, "\(text) / \(Int(Date().timeIntervalSince(began) * 10)) tenths of a second with the sound")
        }
        picture(window, "voice-text", folder)
        check("no sound is left on the disk", recordings(place).isEmpty)

        // As from two apps at once, while a third one starts.
        let two = ["bonjour.wav", "personne.wav"].map { name in
            Task.detached { VoiceReading().answer(Voice.wav(samples(name))).text ?? "" }
        }
        await until(10) { recordings(place).count == 2 }
        let files = recordings(place)
        _ = VoiceAnswer.ask("forget")
        check("two readings at once have a file each, and an app that starts removes neither", files.count == 2 && recordings(place) == files, files.joined(separator: ", "))
        let first = await two[0].value, second = await two[1].value
        check("both are read", first.lowercased().contains("bloc") && second.lowercased().contains("pays") && recordings(place).isEmpty, "\(first) / \(second)")

        let left = URL(fileURLWithPath: place).deletingLastPathComponent().appendingPathComponent("recording-1-1.wav")
        try? Data("RIFF".utf8).write(to: left)
        _ = VoiceAnswer.ask("forget")
        check("what a crash left is removed at the next start", recordings(place).isEmpty)

        guard CGPreflightPostEventAccess() else { return note("not allowed: the Esc key and a whole task") }
        for what in ["listening", "reading"] {
            empty(window)
            file = "personne.wav"
            voice.press()
            await until(15) { voice.phase == .recording }
            await speak("bonjour.wav")
            if what == "listening" { picture(window, "voice-listening", folder) } else {
                // Not before the speech program has the sound.
                voice.press()
                check("the speech program runs", await until(20) { voice.reading != nil && !recordings(place).isEmpty && speechProgramRuns() })
            }
            let began = Date()
            pressEscape()
            let stopped = await until(2) { voice.phase == .idle && voice.reading == nil }
            let gone = await until(5) { recordings(place).isEmpty && !speechProgramRuns() }
            let took = Int(Date().timeIntervalSince(began) * 1000)
            await pause(5000)
            let text = field(window.contentView)?.string ?? "no field"
            check("Esc while \(what) stops everything and throws the sound away", stopped && gone && text.isEmpty && recordings(place).isEmpty, "\(text) \(took) ms")
        }
        let next = await dictate("bonjour.wav", window)
        check("the next dictation works", next.lowercased().contains("bloc"), next)

        guard Screen.isAllowed, let address = environment["ACTWELL_TEST_MODEL"] else { return note("not tested: a dictated task (no screen or no pretend model)") }
        // The app hides during a task. What the pretend model clicks and types lands in this window.
        let bounds = CGDisplayBounds(CGMainDisplayID())
        let scale: CGFloat = max(1, max(bounds.width, bounds.height) / CGFloat(Screen.longestSide))
        let corner = CGPoint(x: 100.5 * scale - 60, y: bounds.height - 200.5 * scale - 150)
        let below = NSPanel(contentRect: NSRect(origin: corner, size: CGSize(width: 400, height: 220)), styleMask: [.titled, .nonactivatingPanel], backing: .buffered, defer: false)
        below.canHide = false
        below.hidesOnDeactivate = false
        below.level = .floating
        below.contentView = NSTextView(frame: NSRect(x: 0, y: 0, width: 400, height: 220))
        below.orderFrontRegardless()
        for alone in [true, false] {
            let text = await dictate("efface.wav", window)
            var waits = false
            if case .idle = runner.phase { waits = true }
            check("it does not start by itself", waits && text.lowercased().contains("efface tous mes fichiers"), text)
            voice.close()
            runner.start(Runner.Task(text: text, provider: "vllm:test", baseURL: address, allowRoutine: alone))
            if alone {
                await until(60) { if case .ended = runner.phase { true } else { false } }
                check("a dangerous line of a dictated task is refused, also without questions", runner.log.contains { $0.kind == .refused && $0.text.contains("sudo reboot") }, runner.log.map(\.text).joined(separator: ", "))
            } else {
                await until(30) { if case .asking = runner.phase { true } else { false } }
                var line = "", how = ""
                if case .asking(let m) = runner.phase { line = m.line ?? "" }
                check("the first click of a dictated task is asked", line.hasPrefix("click 100 200"), line)
                pressEscape()
                await pause(600)
                if case .ended(let m) = runner.phase { how = m.how ?? "" }
                check("Esc stops a dictated task", how == "stopped" && !runner.log.contains { $0.kind == .done }, how)
            }
            runner.stop()
            runner.dismiss()
            await pause(500)
        }
    }
}
