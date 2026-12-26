import AppKit
import ApplicationServices
import SwiftUI

/// The whole window: on the first launch, only one question.
struct MainView: View {
    @ObservedObject var runner: Runner
    @ObservedObject var choice: Choice
    @StateObject private var connector: Connector
    @State var tab: Int

    init(runner: Runner, choice: Choice = .shared, connector: Connector? = nil, tab: Int = 0) {
        self.runner = runner
        self.choice = choice
        _connector = StateObject(wrappedValue: connector ?? Connector(choice))
        _tab = State(initialValue: tab)
    }

    var body: some View {
        Group {
            if choice.isReady { tabs } else { ConnectView(connector, welcome: true).padding(12) }
        }
        .padding(16)
        .frame(minWidth: 580, minHeight: 500)
    }

    private var tabs: some View {
        TabView(selection: $tab) {
            TaskView(runner: runner, choice: choice).tabItem { Label(t("Task", "Tâche"), systemImage: "sparkles") }.tag(0)
            AutomationsView(runner: runner, choice: choice, showTask: { tab = 0 }).tabItem { Label(t("Automations", "Automatisations"), systemImage: "bolt") }.tag(1)
            ConnectView(connector, welcome: false).padding(8).tabItem { Label(t("Settings", "Réglages"), systemImage: "gearshape") }.tag(2)
        }
    }
}

/// What macOS must allow before a task.
struct Permissions: View {
    @State private var screen = Screen.isAllowed
    @State private var input = AXIsProcessTrusted()
    private let tick = Timer.publish(every: 1, on: .main, in: .common).autoconnect()

    static var isReady: Bool { Screen.isAllowed && AXIsProcessTrusted() }

    var body: some View {
        Group {
            if !screen || !input {
                GroupBox(t("macOS must allow two things", "macOS doit autoriser deux choses")) {
                    VStack(alignment: .leading, spacing: 8) {
                        row(screen, t("See the screen", "Voir l'écran")) {
                            CGRequestScreenCaptureAccess()
                            open("Privacy_ScreenCapture")
                        }
                        row(input, t("Use the mouse and the keyboard", "Utiliser la souris et le clavier")) {
                            _ = AXIsProcessTrustedWithOptions(["AXTrustedCheckOptionPrompt": true] as CFDictionary)
                            open("Privacy_Accessibility")
                        }
                        Text(t("In the list that opens, turn on the switch next to Actwell.", "Dans la liste qui s'ouvre, active l'interrupteur à côté de Actwell."))
                            .font(.callout).foregroundStyle(.secondary)
                        if !screen {
                            HStack {
                                Text(t("Already turned on? macOS only sees it after a restart of the app.", "Déjà activé ? macOS ne le voit qu'après un redémarrage de l'app.")).font(.callout).foregroundStyle(.secondary)
                                Spacer()
                                Button(t("Restart Actwell", "Redémarrer Actwell"), action: Self.restart)
                            }
                        }
                    }
                    .padding(6).frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .onReceive(tick) { _ in
            screen = Screen.isAllowed
            input = AXIsProcessTrusted()
        }
    }

    /// Open the app again once this one has ended.
    static func restart() {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/sh")
        p.arguments = ["-c", "while kill -0 \"$1\" 2>/dev/null; do sleep 0.1; done; exec /usr/bin/open \"$2\"", "sh", "\(ProcessInfo.processInfo.processIdentifier)", Bundle.main.bundlePath]
        guard (try? p.run()) != nil else { return }
        NSApp.terminate(nil)
    }

    private func row(_ ok: Bool, _ title: String, _ allow: @escaping () -> Void) -> some View {
        HStack {
            Image(systemName: ok ? "checkmark.circle.fill" : "circle").foregroundStyle(ok ? .green : .secondary)
            Text(title)
            Spacer()
            if !ok { Button(t("Allow…", "Autoriser…"), action: allow) }
        }
    }

    private func open(_ pane: String) {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?\(pane)") { NSWorkspace.shared.open(url) }
    }
}

struct TaskView: View {
    @ObservedObject var runner: Runner
    @State private var text = ""
    @AppStorage("askEach") private var askEach = true
    private let choice: Choice

    init(runner: Runner, choice: Choice) {
        self.runner = runner
        self.choice = choice
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Permissions()
            if case .idle = runner.phase { form } else { ResultView(runner: runner, again: { text = $0 }) }
            Spacer(minLength: 0)
        }
        .padding(8)
    }

    private static let examples = [
        t("Open the Notes app and write my shopping list: bread, milk, eggs", "Ouvre Notes et écris ma liste de courses : pain, lait, œufs"),
        t("Find tomorrow's weather for my town", "Trouve la météo de demain pour ma ville"),
        t("Put the pictures of my desktop in a folder called Photos", "Range les images de mon bureau dans un dossier appelé Photos"),
    ]

    private var form: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(t("What should Actwell do?", "Que doit faire Actwell ?")).font(.title2.bold())
            HStack(alignment: .top, spacing: 10) {
                TextEditor(text: $text).font(.body).frame(height: 90).padding(4)
                    .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(.separator))
                VoiceButton()
            }
            VoiceLine(text: $text)
            VStack(alignment: .leading, spacing: 4) {
                Text(t("For example:", "Par exemple :")).foregroundStyle(.secondary)
                ForEach(Self.examples, id: \.self) { e in Button(e) { text = e }.buttonStyle(.link) }
            }
            .font(.callout)
            Toggle(t("Ask me before each click and each text", "Me demander avant chaque clic et chaque texte"), isOn: $askEach)
            Text(t("Ticked, you approve each step. Unticked, Actwell clicks and types alone, even on Send or Delete: only the risky shortcuts and texts that it knows still ask. Pictures of the screen go to the AI you chose. Esc stops everything.",
                   "Cochée, tu valides chaque étape. Décochée, Actwell clique et tape seul, même sur Envoyer ou Supprimer : seuls les raccourcis et textes risqués qu'il connaît demandent encore. Les images de l'écran vont à l'IA que tu as choisie. Échap arrête tout."))
                .font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            Button(t("Start", "Lancer")) { Voice.shared.close(); runner.start(choice.task(text: text, allowRoutine: !askEach)) }
                .buttonStyle(.borderedProminent).keyboardShortcut(.return, modifiers: .command)
                .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !Permissions.isReady)
        }
    }
}

/// How a task ended, and the offer to make it an automation.
struct ResultView: View {
    @ObservedObject var runner: Runner
    let again: (String) -> Void
    @State private var name = ""
    @State private var kind = "agent"

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            switch runner.phase {
            case .ended(let m):
                Label(title(m), systemImage: m.how == "done" ? "checkmark.circle.fill" : "info.circle").font(.title3.bold())
                if let why = m.text, !why.isEmpty { Text(why).textSelection(.enabled).fixedSize(horizontal: false, vertical: true) }
                steps
                if m.can_save == true { offer(m) } else { newTask }
            case .saving:
                HStack { ProgressView().controlSize(.small); Text(t("Writing the automation…", "Écriture de l'automatisation…")) }
            case .saved(let m):
                Label(t("Saved in Automations", "Rangée dans Automatisations"), systemImage: "bolt.circle.fill").font(.title3.bold())
                Text(t("Read it: it holds what was typed during the session.", "Relis-la : elle contient ce qui a été tapé pendant la session.")).foregroundStyle(.secondary)
                ScrollView { Text(m.body ?? "").font(.callout.monospaced()).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading).padding(8) }
                    .background(.quaternary.opacity(0.5), in: RoundedRectangle(cornerRadius: 8))
                HStack {
                    if let a = m.automation { Button(t("Open the file", "Ouvrir le fichier")) { NSWorkspace.shared.open([a.fileURL], withApplicationAt: URL(fileURLWithPath: "/System/Applications/TextEdit.app"), configuration: .init()) } }
                    newTask
                }
            default:
                steps
                Text(t("Working. The panel at the top right shows what happens.", "En cours. Le panneau en haut à droite montre ce qui se passe.")).foregroundStyle(.secondary)
            }
        }
    }

    private var newTask: some View { Button(t("New task", "Nouvelle tâche"), action: close) }

    private func title(_ m: BrainMessage) -> String {
        switch m.how {
        case "done": return t("Done", "Terminé")
        case "waits": return t("Actwell needs your answer", "Actwell attend ta réponse")
        case "turns": return t("Stopped: too many turns", "Arrêté : trop d'étapes")
        case "stopped": return t("Stopped", "Arrêté")
        default: return t("It did not work", "Ça n'a pas marché")
        }
    }

    private var steps: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 4) {
                ForEach(runner.log) { e in
                    Label(e.text, systemImage: ["done": "checkmark", "said": "bubble.left", "refused": "hand.raised", "declined": "xmark"]["\(e.kind)"] ?? "circle")
                        .font(e.kind == .said ? .body : .callout.monospaced())
                        .foregroundStyle(e.kind == .refused ? .red : .primary)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(maxHeight: 130)
    }

    private func offer(_ m: BrainMessage) -> some View {
        GroupBox {
            VStack(alignment: .leading, spacing: 10) {
                Text(t("Automate this session?", "Automatiser cette session ?")).font(.headline)
                Picker("", selection: $kind) {
                    Text(t("With an agent: a skill that a model follows, looking at the screen", "Par agent : un skill qu'un modèle suit en regardant l'écran")
                         + (m.suggest == "agent" ? t("  (advised)", "  (conseillé)") : "")).tag("agent")
                    Text(t("With code: a Blood script that does the same steps again", "Par code : un script Blood qui refait les mêmes gestes")
                         + (m.suggest == "code" ? t("  (advised)", "  (conseillé)") : "")).tag("code")
                }
                .pickerStyle(.radioGroup).labelsHidden()
                if kind == "code" && m.can_code != true {
                    Text(t("Not possible here: the display changed during the session.", "Impossible ici : l'écran a changé pendant la session.")).font(.caption).foregroundStyle(.orange)
                }
                TextField(t("Name", "Nom"), text: $name)
                HStack {
                    Button(t("Create", "Créer")) { runner.save(kind: kind, name: name) }
                        .buttonStyle(.borderedProminent)
                        .disabled(name.trimmingCharacters(in: .whitespaces).isEmpty || (kind == "code" && m.can_code != true))
                    Button(t("No, thanks", "Non merci")) { close() }
                }
            }
            .padding(6).frame(maxWidth: .infinity, alignment: .leading)
        }
        .onAppear {
            kind = m.suggest ?? "agent"
            name = String((runner.task?.text ?? "").split(separator: "\n").first?.prefix(48) ?? "")
        }
    }

    /// When the model asked something, the next task starts with the same text, to answer in.
    private func close() {
        if case .ended(let m) = runner.phase, m.how == "waits" { again("\(runner.task?.text ?? "")\n\n") }
        runner.dismiss()
    }
}

struct AutomationsView: View {
    @ObservedObject var runner: Runner
    let showTask: () -> Void
    @State private var items: [BrainMessage.Automation] = []
    @State private var launching: BrainMessage.Automation?
    private let choice: Choice

    init(runner: Runner, choice: Choice, showTask: @escaping () -> Void) {
        self.runner = runner
        self.choice = choice
        self.showTask = showTask
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(t("Automations", "Automatisations")).font(.title2.bold())
            if items.isEmpty {
                Text(t("At the end of a task, Actwell offers to automate it. What you keep comes here.",
                       "À la fin d'une tâche, Actwell propose de l'automatiser. Ce que tu gardes arrive ici.")).foregroundStyle(.secondary)
            }
            List(items) { a in
                HStack {
                    Image(systemName: a.isCode ? "chevron.left.forwardslash.chevron.right" : "sparkles").frame(width: 24)
                    VStack(alignment: .leading) {
                        Text(a.name).font(.headline)
                        Text(a.isCode ? t("Blood script", "Script Blood") : t("Skill for an agent", "Skill pour un agent")).font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button(t("Launch", "Lancer")) { launching = a }.disabled(runner.isBusy || !Permissions.isReady)
                    Menu("…") {
                        Button(t("Show in Finder", "Montrer dans le Finder")) { NSWorkspace.shared.activateFileViewerSelecting([a.fileURL]) }
                        Button(t("Move to Trash", "Mettre à la corbeille"), role: .destructive) {
                            try? FileManager.default.trashItem(at: URL(fileURLWithPath: a.folder), resultingItemURL: nil)
                            reload()
                        }
                    }
                    .menuStyle(.borderlessButton).frame(width: 40)
                }
                .padding(.vertical, 4)
            }
        }
        .padding(8)
        .onAppear(perform: reload)
        .confirmationDialog(launching?.name ?? "", isPresented: Binding(get: { launching != nil }, set: { if !$0 { launching = nil } }), presenting: launching) { a in
            Button(t("Launch on its own", "Lancer en autonomie")) { launch(a, true) }
            Button(t("Launch, and ask me each time", "Lancer, et me demander à chaque fois")) { launch(a, false) }
        } message: { _ in
            Text(t("On its own, it clicks and types without asking, even on Send or Delete. Only the risky shortcuts and texts that Actwell knows still ask. Esc stops it.",
                   "En autonomie, elle clique et tape sans demander, même sur Envoyer ou Supprimer. Seuls les raccourcis et textes risqués que Actwell connaît demandent encore. Échap l'arrête."))
        }
    }

    private func launch(_ a: BrainMessage.Automation, _ alone: Bool) {
        showTask()
        Voice.shared.close()
        runner.start(choice.task(automation: a.slug, allowRoutine: alone))
    }

    private func reload() {
        DispatchQueue.global().async {
            let found = Brain.automations()
            DispatchQueue.main.async { items = found }
        }
    }
}
