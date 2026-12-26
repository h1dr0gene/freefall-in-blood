import AppKit
import SwiftUI

/// `Deskmarshal --self-test FOLDER` checks the real thing on this Mac, in a window of its own: typing,
/// keys, clicks, screenshots, and a whole session with the pretend model (tools/fake_model.py, at
/// DESKMARSHAL_TEST_MODEL). It writes `report.txt` and pictures to FOLDER, and exits with 1 when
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
            await firstLaunch(folder)
            await stops(folder)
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
        window.title = "Deskmarshal self-test"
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
            let shot = try await Screen.shoot(withDeskmarshal: true)
            try shot.jpeg.write(to: folder.appendingPathComponent("screen.jpg"))
            check("a screenshot", shot.jpeg.count > 5000, "\(shot.jpeg.count) bytes")
        } catch { check("a screenshot", false, "\(error)") }

        guard canPost, let model = ProcessInfo.processInfo.environment["DESKMARSHAL_TEST_MODEL"] else { return }
        window.makeKeyAndOrderFront(nil)
        await pause(300)
        runner.showsDeskmarshal = true
        runner.start(session ?? Runner.Task(text: "say hello", provider: "vllm:friendly", baseURL: model))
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
        try? (try? await Screen.shoot(withDeskmarshal: true))?.jpeg.write(to: folder.appendingPathComponent("after-session.jpg"))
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

    // MARK: Nothing stays down, and stop means stop

    /// Events that were written down instead of posted.
    private final class Notebook {
        private let lock = NSLock()
        private var lines: [String] = []

        var all: [String] {
            lock.lock()
            defer { lock.unlock() }
            return lines
        }

        func add(_ e: CGEvent) {
            let names: [CGEventType: String] = [.keyDown: "key down", .keyUp: "key up", .flagsChanged: "modifier", .leftMouseDown: "mouse down", .leftMouseUp: "mouse up"]
            lock.lock()
            lines.append(names[e.type] ?? "event \(e.type.rawValue)")
            lock.unlock()
        }
    }

    /// A runner whose brain is a shell script, and whose events only go to the notebook.
    private static func rehearsal(_ folder: URL, _ name: String, _ script: String) -> (Runner, Notebook)? {
        let file = folder.appendingPathComponent("brain-\(name).sh")
        guard (try? "#!/bin/sh\nread start\n\(script)\n".write(to: file, atomically: true, encoding: .utf8)) != nil else { return nil }
        try? FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: file.path)
        let book = Notebook()
        return (Runner(poster: InputPoster(deliver: book.add), brainProgram: file), book)
    }

    private static func act(_ outcome: String, _ event: String) -> String {
        "echo '{\"type\":\"act\",\"outcome\":\"\(outcome)\",\"line\":\"test\",\"events\":[\(event)]}'"
    }

    @MainActor
    private static func stops(_ folder: URL) async {
        let task = Runner.Task(text: "test", provider: "none")
        let text = #"{"kind":"unicode","text":"A"}"#
        let holds = [("a key", #"{"kind":"key_down","key":"cmd","code":55}"#), ("the mouse", #"{"kind":"mouse_down","x":5,"y":5,"button":"left","clicks":1}"#)]

        // Allowed, then stopped before the first event leaves, then another task at once.
        if let (runner, book) = rehearsal(folder, "restart", act("score", text) + "\ncat > /dev/null") {
            runner.start(task)
            await until { if case .asking = runner.phase { true } else { false } }
            runner.answer(yes: true)
            await pause(30)
            runner.stop()
            runner.start(task)
            await until { if case .asking = runner.phase { true } else { false } }
            await pause(500)
            check("a stopped task posts nothing after a quick restart", book.all.isEmpty, book.all.joined(separator: ", "))
            var second = false
            if case .asking = runner.phase { second = true }
            runner.answer(yes: true)
            await pause(500)
            check("the next task still works", second && book.all.count == 2, book.all.joined(separator: ", "))
            runner.stop()
        } else { check("a pretend brain", false) }

        // What a yes to everything covers.
        for (name, alone) in [("on its own, a dangerous step still asks", true), ("a yes for the whole task never covers a dangerous step", false)] {
            guard let (runner, book) = rehearsal(folder, "ask", act("ask", text) + "\ncat > /dev/null") else { return check("a pretend brain", false) }
            runner.start(Runner.Task(text: "test", provider: "none", allowRoutine: alone))
            await until { if case .asking = runner.phase { true } else { false } }
            await pause(200)
            var asks = false
            if case .asking = runner.phase { asks = book.all.isEmpty }
            if !alone {
                runner.answer(yes: true, always: true)
                await pause(400)
                asks = asks && book.all.count == 2 && runner.task?.allowRoutine == false
            }
            check(name, asks, book.all.joined(separator: ", "))
            runner.stop()
        }

        for (what, down) in holds {
            let ends = [("leaves", "exit 0"), ("fails", #"echo '{"type":"end","how":"error","text":"test"}'"# + "\ncat > /dev/null")]
            for (how, last) in ends {
                guard let (runner, book) = rehearsal(folder, "hold", act("run", down) + "\nread did\n" + last) else { return check("a pretend brain", false) }
                runner.start(task)
                await until { if case .ended = runner.phase { true } else { false } }
                await pause(200)
                check("\(what) is released when the brain \(how)", book.all.count == 2, book.all.joined(separator: ", "))
            }
            guard let (runner, book) = rehearsal(folder, "quit", act("run", down) + "\ncat > /dev/null") else { return check("a pretend brain", false) }
            runner.start(task)
            await until { !book.all.isEmpty }
            runner.shutDown()
            check("\(what) is released before the app quits", book.all.count == 2, book.all.joined(separator: ", "))
        }
        for name in ["restart", "ask", "hold", "quit"] { try? FileManager.default.removeItem(at: folder.appendingPathComponent("brain-\(name).sh")) }
    }

    @MainActor
    private static func until(_ ready: () -> Bool) async {
        for _ in 0..<100 where !ready() { await pause(50) }
    }

    final class Counter: NSObject {
        var n = 0
        @objc func count() { n += 1 }
    }

    // MARK: The first launch

    /// Settings of its own, with nothing chosen.
    private static let store = UserDefaults(suiteName: "io.github.h1dr0gene.deskmarshal.self-test")!
    private static let keys = Keychain(service: "io.github.h1dr0gene.deskmarshal.self-test")

    private static func forget() {
        store.removePersistentDomain(forName: "io.github.h1dr0gene.deskmarshal.self-test")
        for s in Service.all { _ = keys.write(s.id, "") }
    }

    /// One question, then a key that is refused, one that works, a free model and the sign-in page.
    /// The same as in desktop/deskmarshal_app/selftest.py.
    @MainActor
    private static func firstLaunch(_ folder: URL) async {
        forget()
        defer { forget() }
        let size = CGSize(width: 640, height: 600)
        let choice = Choice(store: store, keys: keys)
        check("the first launch asks which AI to use", !choice.isReady && Connector(choice).phase == .choose)
        let phases: [(Connector.Phase, String)] = [
            (.choose, "first-choose"), (.key, "first-key"), (.whose, "first-whose-key"), (.noOllama, "first-ollama"),
            (.busy(done: 57, all: 121), "first-download"), (.browser(URL(string: "https://auth.openai.com/")!), "first-browser"),
        ]
        for (phase, name) in phases { await picture(MainView(runner: Runner(), choice: choice, connector: Connector(choice, showing: phase)), size, name, folder) }
        guard let model = ProcessInfo.processInfo.environment["DESKMARSHAL_TEST_MODEL"] else { return note("the rest of the first launch is not checked: DESKMARSHAL_TEST_MODEL is not set") }

        let c = Connector(choice)
        c.openPage = { _ in }
        c.run("anthropic", key: "wrong", address: model)
        await until { !c.trouble.isEmpty }
        check("a wrong key is refused in plain words", c.phase == .key && !c.trouble.contains("HTTP") && c.detail.contains("401") && !choice.isReady, c.detail)
        await picture(MainView(runner: Runner(), choice: choice, connector: c), size, "first-wrong-key", folder)
        c.run("key", key: "sk-nobody-knows", address: model)
        await until { c.phase == .whose }
        check("an unknown key: it asks whose it is", c.phase == .whose)
        var steps = Set<Int>()
        c.run("local", address: model)
        for _ in 0..<400 where !choice.isReady {
            if case .busy(let done, _) = c.phase { steps.insert(done) }
            await pause(10)
        }
        check("a free model is downloaded, with a bar", steps.count > 2 && choice.provider == "ollama", "\(steps.count) steps")
        c.run("key", key: "sk-ant-test", address: model)
        await until { c.phase == .ready }
        check("a key is enough: the service and the model are found", choice.provider == "anthropic" && choice.model == "claude-haiku-5-5", "\(choice.provider) \(choice.model)")
        let again = Choice(store: store, keys: keys)
        check("the next launch asks nothing", again.isReady && again.task(allowRoutine: false).secrets == ["DESKMARSHAL_KEY": "sk-ant-test"])
        check("the key is not in the settings", !"\(store.dictionaryRepresentation())".contains("sk-ant-test"))
        await picture(MainView(runner: Runner(), choice: choice, tab: 0), size, "app-task", folder)
        await picture(MainView(runner: Runner(), choice: choice, tab: 2), size, "app-settings", folder)
        choice.model = "friendly"
        session = choice.task(text: "say hello", allowRoutine: false)
    }

    /// The task of the whole session, with the AI chosen above.
    private static var session: Runner.Task?

    // MARK: Pictures of the app

    @MainActor
    private static func pictures(_ folder: URL) async {
        let act = BrainMessage(type: "act", outcome: "score", line: "click 412 230", events: [InputEvent(kind: "mouse_down", x: 1, y: 1)])
        let danger = BrainMessage(type: "act", outcome: "ask", line: "press cmd+q", reason: "quits or closes: cmd+q")
        let end = BrainMessage(type: "end", text: "", how: "done", suggest: "code", can_save: true, can_code: true)
        forget()
        let choice = Choice(store: store, keys: keys)
        _ = choice.connected("chatgpt", model: "default", models: ["default"], key: "", address: "")
        await picture(MainView(runner: Runner(), choice: choice, tab: 1), CGSize(width: 640, height: 600), "app-automations", folder)
        await picture(MainView(runner: Runner(showing: .ended(end)), choice: choice), CGSize(width: 620, height: 620), "app-automate", folder)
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
