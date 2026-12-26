import AppKit
import Combine

/// Whether one task may still post events. Once it is stopped it stays stopped: the next task gets a
/// switch of its own, so events of the last one that still wait never run.
private final class Switch {
    private let lock = NSLock()
    private var off = false

    var isOff: Bool {
        lock.lock()
        defer { lock.unlock() }
        return off
    }

    func turnOff() {
        lock.lock()
        off = true
        lock.unlock()
    }
}

/// One task, from its start to the automation that it may become. It carries out what the brain
/// says, asks the user, and stops at once when told to.
final class Runner: ObservableObject {
    enum Phase {
        case idle
        case working(String)
        /// The brain waits for a yes or a no.
        case asking(BrainMessage)
        case ended(BrainMessage)
        case saving
        case saved(BrainMessage)
    }

    struct Entry: Identifiable {
        enum Kind { case done, said, refused, declined }
        let id = UUID()
        let kind: Kind
        let text: String
    }

    struct Task {
        var text = ""
        var automation = ""
        var provider: String
        var baseURL = ""
        var secrets: [String: String] = [:]
        /// Clicks and typing run without a question. Risky shortcuts and texts that gate/ knows still ask.
        var allowRoutine = false
    }

    @Published private(set) var phase: Phase = .idle
    @Published private(set) var log: [Entry] = []
    private(set) var task: Task?

    /// The app's windows follow the task.
    var onStart: () -> Void = {}
    var onEnd: () -> Void = {}
    /// Around the events that are posted, so that they never land on Deskmarshal's own panel.
    var onPosting: (Bool) -> Void = { _ in }
    /// For the self-test, which has only its own window to look at.
    var showsDeskmarshal = false

    private var brain: BrainProcess?
    private let poster: InputPoster
    private let brainProgram: URL
    private let posting = DispatchQueue(label: "deskmarshal.post", qos: .userInteractive)
    private var power = Switch()

    var isBusy: Bool {
        switch phase {
        case .working, .asking, .saving: return true
        default: return false
        }
    }

    /// The self-test gives its own poster and brain.
    init(poster: InputPoster = InputPoster(), brainProgram: URL = Brain.executable) {
        self.poster = poster
        self.brainProgram = brainProgram
    }

    /// A runner that only shows something, for pictures of the app.
    convenience init(showing phase: Phase) {
        self.init()
        self.phase = phase
        log = [Entry(kind: .done, text: "press cmd+space"), Entry(kind: .done, text: "type \"notes\"")]
    }

    // MARK: From the user

    func start(_ task: Task) {
        if isBusy { return }
        dismiss()
        self.task = task
        log = []
        power = Switch()
        let b = BrainProcess()
        do {
            try b.start(brainProgram, secrets: task.secrets, onMessage: { [weak self, weak b] m in
                // A brain that was stopped has nothing more to say.
                if let self, let b, self.brain === b { self.hear(m) }
            }, onEnd: { [weak self, weak b] in
                if let self, let b, self.brain === b { self.brainLeft() }
            })
        } catch {
            return finish(how: "error", text: t("the brain does not start: \(error.localizedDescription)", "le cerveau ne démarre pas : \(error.localizedDescription)"))
        }
        brain = b
        phase = .working(t("Starting", "Démarrage"))
        onStart()
        b.send(["type": "start", "text": task.text, "automation": task.automation, "provider": task.provider, "base_url": task.baseURL, "max_turns": 30])
    }

    func answer(yes: Bool, always: Bool = false) {
        guard case .asking(let m) = phase else { return }
        if !yes {
            log.append(Entry(kind: .declined, text: m.line ?? ""))
            phase = .working(t("Thinking", "Réflexion"))
            brain?.send(["type": "did", "how": "declined"])
            return
        }
        // Never for a line that must always ask.
        if always && m.outcome == "score" { task?.allowRoutine = true }
        carryOut(m, how: "late")
    }

    /// Stop now: no more events, no more brain, and nothing left down.
    func stop() {
        guard isBusy else { return }
        if case .saving = phase { return dismiss() }
        letGo()
        brain?.kill()
        brain = nil
        finish(how: "stopped", text: "")
    }

    /// The app quits: like `stop`, but nothing is down any more when this returns.
    func shutDown() {
        power.turnOff()
        brain?.kill()
        brain = nil
        posting.sync { [poster] in
            poster.releaseAll()
            // The events leave this app after they are posted.
            usleep(30_000)
        }
    }

    /// However a task ends, its events stop and nothing stays down. The brain also releases what it
    /// holds, but it may be gone.
    private func letGo() {
        power.turnOff()
        posting.async { [poster] in poster.releaseAll() }
        onPosting(false)
    }

    func save(kind: String, name: String) {
        guard case .ended(let m) = phase, m.can_save == true else { return }
        phase = .saving
        brain?.send(["type": "save", "kind": kind, "name": name])
    }

    /// Close the result.
    func dismiss() {
        brain?.finish()
        brain = nil
        phase = .idle
    }

    // MARK: From the brain

    private func hear(_ m: BrainMessage) {
        switch m.type {
        case "thinking":
            phase = .working(t("Thinking", "Réflexion"))
        case "look":
            look(first: m.turn == 1)
        case "act":
            if m.outcome == "run" || (m.outcome == "score" && task?.allowRoutine == true) { carryOut(m, how: "ran") } else { phase = .asking(m) }
        case "refused":
            log.append(Entry(kind: .refused, text: "\(m.line ?? "") (\(m.reason ?? ""))"))
        case "end":
            letGo()
            phase = .ended(m)
            if m.can_save != true {
                brain?.finish()
                brain = nil
            }
            onEnd()
        case "saved":
            phase = .saved(m)
            brain?.finish()
            brain = nil
        case "not_saved":
            finish(how: "error", text: m.text ?? "")
        default:
            break
        }
    }

    private func brainLeft() {
        brain = nil
        if isBusy { finish(how: "error", text: t("the brain stopped", "le cerveau s'est arrêté")) }
    }

    private func finish(how: String, text: String) {
        letGo()
        brain?.finish()
        brain = nil
        phase = .ended(BrainMessage(type: "end", text: text, how: how))
        onEnd()
    }

    private func look(first: Bool) {
        phase = .working(t("Looking at the screen", "Regarde l'écran"))
        let asked = brain
        _Concurrency.Task { @MainActor in
            // Let the last action show: a window that opens, a page that scrolls.
            try? await _Concurrency.Task.sleep(for: .milliseconds(first ? 400 : 800))
            guard self.brain === asked, asked != nil else { return }
            do {
                let shot = try await Screen.shoot(withDeskmarshal: self.showsDeskmarshal)
                guard self.brain === asked else { return }
                self.brain?.send([
                    "type": "frame", "image": shot.jpeg.base64EncodedString(),
                    "x": shot.bounds.minX, "y": shot.bounds.minY, "width": shot.bounds.width, "height": shot.bounds.height,
                ])
            } catch {
                guard self.brain === asked else { return }
                self.finish(how: "error", text: (error as? Screen.Failure)?.why ?? error.localizedDescription)
            }
        }
    }

    private func carryOut(_ m: BrainMessage, how: String) {
        let events = m.events ?? []
        let asked = brain
        let power = self.power
        if m.verb == "say" || m.verb == "done" {
            log.append(Entry(kind: .said, text: m.text ?? ""))
        } else if m.verb != "note" {
            phase = .working(m.line ?? "")
        }
        if events.isEmpty {
            asked?.send(["type": "did", "how": how])
            return
        }
        onPosting(true)
        posting.async { [self] in
            // After a click on Allow, let the panel give the keyboard back.
            if how == "late" { usleep(150_000) }
            var failure: String?
            for e in events {
                if power.isOff { break }
                if e.kind == "sleep" { Self.nap(e.ms ?? 0, power) } else {
                    do { try poster.post(e) } catch {
                        failure = (error as? InputPoster.Failure)?.why ?? "\(error)"
                        break
                    }
                }
            }
            if failure != nil || power.isOff { poster.releaseAll() }
            // The events reach their app after this returns.
            usleep(30_000)
            DispatchQueue.main.async { [self] in
                // After a stop, the panel may belong to the next task already.
                guard brain === asked, let asked, !power.isOff else { return }
                onPosting(false)
                if let failure {
                    asked.send(["type": "did", "how": "failed", "why": failure])
                } else {
                    if m.line != "release all" { log.append(Entry(kind: .done, text: m.line ?? "")) }
                    asked.send(["type": "did", "how": how])
                }
            }
        }
    }

    /// Sleep, and wake up early when the user stops the task.
    private static func nap(_ ms: UInt32, _ power: Switch) {
        var left = ms
        while left > 0 && !power.isOff {
            let step = min(left, 50)
            usleep(step * 1000)
            left -= step
        }
    }
}
