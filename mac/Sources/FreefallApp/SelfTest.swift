import AppKit
import SwiftUI

/// `Freefall --self-test FOLDER` checks the real thing on this Mac, in a window of its own: typing,
/// keys, clicks, screenshots, and a whole session with the pretend model (tools/fake_model.py, at
/// FREEFALL_TEST_MODEL). It writes `report.txt` and pictures to FOLDER, and exits with 1 when
/// something failed. A check that macOS does not allow here is written as "not allowed".
enum SelfTest {
    static var folder: URL? {
        let args = CommandLine.arguments
        guard let i = args.firstIndex(of: "--self-test"), i + 1 < args.count else { return nil }
        return URL(fileURLWithPath: args[i + 1])
    }

    private static var report: [String] = []
    private static var failed = false

    private static func note(_ line: String) {
        report.append(line)
        print(line)
        fflush(stdout)
    }

    private static func check(_ what: String, _ ok: Bool, _ detail: String = "") {
        if !ok { failed = true }
        note("\(ok ? "ok" : "FAILED"): \(what)\(detail.isEmpty ? "" : " (\(detail))")")
    }

    static func run(runner: Runner, folder: URL) {
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        Task { @MainActor in
            await pictures(folder)
            await everything(runner, folder)
            note(failed ? "RESULT: failed" : "RESULT: passed")
            try? report.joined(separator: "\n").write(to: folder.appendingPathComponent("report.txt"), atomically: true, encoding: .utf8)
            exit(failed ? 1 : 0)
        }
    }

    private static func pause(_ ms: Int) async { try? await Task.sleep(for: .milliseconds(ms)) }

    private static func post(_ events: [InputEvent], with poster: InputPoster) async -> String {
        await withCheckedContinuation { done in
            DispatchQueue.global().async {
                do {
                    for e in events { try poster.post(e) }
                    done.resume(returning: "")
                } catch { done.resume(returning: "\(error)") }
            }
        }
    }

    @MainActor
    private static func everything(_ runner: Runner, _ folder: URL) async {
        let system = ProcessInfo.processInfo.operatingSystemVersionString
        let canPost = CGPreflightPostEventAccess()
        note("macOS \(system); screen recording: \(Screen.isAllowed ? "allowed" : "not allowed"); input: \(canPost ? "allowed" : "not allowed")")

        // The pretend model clicks at 100 200 of the screenshot, then types: put the text there.
        let bounds = CGDisplayBounds(CGMainDisplayID())
        let scale = max(1, max(bounds.width, bounds.height) / Screen.longestSide)
        let click = CGPoint(x: 100.5 * scale, y: 200.5 * scale)
        let window = NSWindow(contentRect: NSRect(x: 20, y: bounds.height - click.y - 200, width: 520, height: 300), styleMask: [.titled], backing: .buffered, defer: false)
        window.title = "Freefall self-test"
        window.level = .floating
        let text = NSTextView(frame: NSRect(x: 0, y: 60, width: 520, height: 240))
        text.font = .systemFont(ofSize: 22)
        text.isAutomaticSpellingCorrectionEnabled = false
        text.isAutomaticTextCompletionEnabled = false
        text.isAutomaticTextReplacementEnabled = false
        let counter = Counter()
        let button = NSButton(title: "Count", target: counter, action: #selector(Counter.count))
        button.frame = NSRect(x: 180, y: 12, width: 160, height: 36)
        window.contentView?.addSubview(text)
        window.contentView?.addSubview(button)
        NSApp.activate()
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(text)
        await pause(1500)

        if canPost {
            let poster = InputPoster()
            let typed = "Bonjour é 漢 👍🏽"
            // The click also brings the window to the front, as in a real task.
            var problem = await post([
                InputEvent(kind: "mouse_move", x: click.x, y: click.y), InputEvent(kind: "mouse_down", x: click.x, y: click.y, button: "left", clicks: 1),
                InputEvent(kind: "mouse_up", x: click.x, y: click.y, button: "left", clicks: 1),
            ], with: poster)
            await pause(500)
            check("a click brings the window to the front", NSApp.isActive && window.isKeyWindow, problem)
            problem = await post([InputEvent(kind: "unicode", text: typed)], with: poster)
            await pause(500)
            check("typed text arrives", text.string == typed, "\(problem)\(text.string)")
            text.string = "something to erase"
            // The letter follows the keyboard layout.
            problem = await post([
                InputEvent(kind: "key_down", key: "cmd", code: 55, flags: 0x100000),
                InputEvent(kind: "key_down", key: "a", code: 0, flags: 0x100000), InputEvent(kind: "key_up", key: "a", code: 0, flags: 0x100000),
                InputEvent(kind: "key_up", key: "cmd", code: 55),
                InputEvent(kind: "key_down", key: "backspace", code: 51), InputEvent(kind: "key_up", key: "backspace", code: 51),
            ], with: poster)
            await pause(500)
            check("cmd+a then backspace empties the text", text.string.isEmpty, "\(problem)\(text.string)")
            let middle = window.convertPoint(toScreen: button.convert(NSPoint(x: 80, y: 18), to: nil))
            let x = middle.x, y = bounds.height - middle.y
            problem = await post([
                InputEvent(kind: "mouse_move", x: x, y: y), InputEvent(kind: "mouse_down", x: x, y: y, button: "left", clicks: 1),
                InputEvent(kind: "mouse_up", x: x, y: y, button: "left", clicks: 1),
            ], with: poster)
            await pause(500)
            check("a click presses the button", counter.n == 1, "\(problem)\(counter.n)")
        } else { note("not allowed: typing, keys and clicks") }

        guard Screen.isAllowed else { return note("not allowed: screenshots and the whole session") }
        do {
            let shot = try await Screen.shoot(withFreefall: true)
            try shot.jpeg.write(to: folder.appendingPathComponent("screen.jpg"))
            check("a screenshot", shot.jpeg.count > 5000, "\(shot.jpeg.count) bytes")
        } catch { check("a screenshot", false, "\(error)") }

        guard canPost, let model = ProcessInfo.processInfo.environment["FREEFALL_TEST_MODEL"] else { return }
        window.makeKeyAndOrderFront(nil)
        await pause(300)
        runner.showsFreefall = true
        runner.start(Runner.Task(text: "say hello", provider: "vllm:friendly", baseURL: model))
        var asked: [String] = []
        for _ in 0..<300 {
            await pause(100)
            if case .asking(let m) = runner.phase {
                asked.append(m.line ?? "")
                runner.answer(yes: true, always: m.outcome == "score")
            }
            if case .ended = runner.phase { break }
        }
        guard case .ended(let end) = runner.phase else { return check("a session ends", false) }
        check("a session with the pretend model ends well", end.how == "done", "\(end.how ?? "") \(end.text ?? "")")
        check("the first click was asked", asked.first?.hasPrefix("click 100 200") == true, asked.joined(separator: ", "))
        check("what the model typed is in the window", text.string == "bonjour", text.string)
        try? (try? await Screen.shoot(withFreefall: true))?.jpeg.write(to: folder.appendingPathComponent("after-session.jpg"))
        check("the session can be automated", end.can_save == true)
        runner.save(kind: "code", name: "Self test \(UUID().uuidString.prefix(8))")
        for _ in 0..<100 {
            await pause(100)
            if case .saving = runner.phase { continue }
            break
        }
        guard case .saved(let m) = runner.phase, let a = m.automation else { return check("a script is saved", false) }
        check("a script is saved", FileManager.default.fileExists(atPath: a.fileURL.path), a.slug)
        check("the automation is listed", Brain.automations().contains(a))
        text.string = ""
        window.makeKeyAndOrderFront(nil)
        await pause(300)
        runner.start(Runner.Task(automation: a.slug, provider: "", allowRoutine: true))
        for _ in 0..<600 {
            await pause(100)
            if case .ended = runner.phase { break }
        }
        if case .ended(let again) = runner.phase {
            check("the script runs again without a question", again.how == "done", again.text ?? "")
            check("it types the same text", text.string == "bonjour", text.string)
        } else { check("the script ends", false) }
        try? FileManager.default.removeItem(atPath: a.folder)
    }

    final class Counter: NSObject {
        var n = 0
        @objc func count() { n += 1 }
    }

    // MARK: Pictures of the app

    @MainActor
    private static func pictures(_ folder: URL) async {
        let act = BrainMessage(type: "act", outcome: "score", line: "click 412 230", events: [InputEvent(kind: "mouse_down", x: 1, y: 1)])
        let danger = BrainMessage(type: "act", outcome: "ask", line: "press cmd+q", reason: "quits or closes: cmd+q")
        let end = BrainMessage(type: "end", text: "", how: "done", suggest: "code", can_save: true, can_code: true)
        await picture(MainView(runner: Runner()), CGSize(width: 620, height: 560), "app-task", folder)
        await picture(MainView(runner: Runner(), tab: 1), CGSize(width: 620, height: 560), "app-automations", folder)
        await picture(MainView(runner: Runner(), tab: 2), CGSize(width: 620, height: 560), "app-settings", folder)
        await picture(MainView(runner: Runner(showing: .ended(end))), CGSize(width: 620, height: 620), "app-automate", folder)
        await picture(PanelView(runner: Runner(showing: .asking(act))), CGSize(width: 340, height: 170), "panel-click", folder)
        await picture(PanelView(runner: Runner(showing: .asking(danger))), CGSize(width: 340, height: 150), "panel-danger", folder)
    }

    @MainActor
    private static func picture(_ view: some View, _ size: CGSize, _ name: String, _ folder: URL) async {
        let window = NSWindow(contentRect: NSRect(origin: NSPoint(x: 60, y: 60), size: size), styleMask: [.titled], backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        let host = NSHostingView(rootView: view)
        window.contentView = host
        window.makeKeyAndOrderFront(nil)
        await pause(700)
        guard let image = host.bitmapImageRepForCachingDisplay(in: host.bounds) else { return }
        host.cacheDisplay(in: host.bounds, to: image)
        try? image.representation(using: .png, properties: [:])?.write(to: folder.appendingPathComponent("\(name).png"))
        window.close()
    }
}
