import AppKit
import SwiftUI

/// Getting an AI ready, with `deskmarshal setup` (model/setup.blood).
final class Connector: ObservableObject {
    enum Phase: Equatable {
        case choose, key, whose, server, noOllama, ready
        case busy(done: Int, all: Int)
        case browser(URL)
    }

    @Published private(set) var phase: Phase
    /// What went wrong, for the user, and as the brain said it.
    @Published private(set) var trouble = ""
    private(set) var detail = ""
    /// What is on this Mac already.
    @Published private(set) var signedIn = false
    @Published private(set) var local = ""
    @Published var key = ""
    @Published var address = ""

    let choice: Choice
    /// Once an AI is ready.
    var onReady: () -> Void = {}
    var openPage: (URL) -> Void = { NSWorkspace.shared.open($0) }
    private var brain: BrainProcess?
    private var looking: BrainProcess?
    private var what = ""

    init(_ choice: Choice, showing phase: Phase? = nil) {
        self.choice = choice
        self.phase = phase ?? (choice.isReady ? .ready : .choose)
    }

    func run(_ what: String, key: String = "", address: String = "") {
        cancel()
        self.what = what
        self.key = key
        self.address = address
        trouble = ""
        let b = BrainProcess()
        do {
            try b.start(Brain.executable, arguments: ["setup", what] + (address.isEmpty ? [] : ["--base-url", address]), secrets: key.isEmpty ? [:] : ["DESKMARSHAL_KEY": key], onMessage: { [weak self, weak b] m in
                if let self, let b, self.brain === b { self.hear(m) }
            }, onEnd: { [weak self, weak b] in
                if let self, let b, self.brain === b { self.failed("the brain ended") }
            })
        } catch { return failed("\(error)") }
        brain = b
        phase = .busy(done: 0, all: 0)
    }

    /// See what is on this Mac already.
    func lookAround() {
        let b = BrainProcess()
        try? b.start(Brain.executable, arguments: ["setup", "look"], secrets: [:], onMessage: { [weak self] m in
            self?.signedIn = m.chatgpt ?? false
            self?.local = m.local ?? ""
        }, onEnd: {})
        looking = b
    }

    func cancel() {
        brain?.kill()
        brain = nil
    }

    func go(_ phase: Phase) {
        cancel()
        trouble = ""
        key = ""
        address = phase == .server ? "http://127.0.0.1:1234/v1" : ""
        self.phase = phase
    }

    private func hear(_ m: BrainMessage) {
        switch m.type {
        case "progress": phase = .busy(done: m.done ?? 0, all: m.all ?? 0)
        case "open":
            guard let url = URL(string: m.url ?? ""), url.scheme == "https" else { return }
            phase = .browser(url)
            openPage(url)
        case "which":
            brain = nil
            phase = .whose
        case "ready":
            brain = nil
            guard choice.connected(m.provider ?? "", model: m.model ?? "", models: m.models ?? [], key: key, address: address) else { return failed("keychain") }
            key = ""
            phase = .ready
            onReady()
        case "failed": failed(m.text ?? "")
        default: break
        }
    }

    private func failed(_ why: String) {
        cancel()
        detail = why
        trouble = Self.plainly(why)
        if what == "local" && !why.contains("HTTP") && !why.contains("disk") {
            trouble = ""
            phase = .noOllama
        } else {
            phase = what == Service.server ? .server : key.isEmpty ? .choose : .key
        }
    }

    /// What went wrong, for who does not know what HTTP is. The same as desktop/deskmarshal_app/connect.py.
    static func plainly(_ why: String) -> String {
        if ["HTTP 400", "HTTP 401", "HTTP 403"].contains(where: why.contains) {
            return t("This key was not accepted. Copy it again, whole, or make a new one.", "Cette clé n'est pas acceptée. Copie-la à nouveau, en entier, ou crée-en une autre.")
        }
        if ["HTTP 402", "HTTP 429"].contains(where: why.contains) {
            return t("The key works, but the account has no credit left, or too many requests were made. Check it on the site of the service.",
                     "La clé marche, mais le compte n'a plus de crédit, ou il y a eu trop de demandes. Vérifie sur le site du service.")
        }
        if why.contains("nobody signed in") || why.contains("sign-in did not finish") {
            return t("The sign-in was not finished. Try again, and stay on the page until it says that it is done.", "La connexion n'a pas été terminée. Réessaie, et reste sur la page jusqu'à ce qu'elle dise que c'est fini.")
        }
        if why.contains("disk") { return t("There is not enough room on the disk.", "Il n'y a pas assez de place sur le disque.") }
        if why == "keychain" { return t("macOS refused to keep the key in your keychain.", "macOS a refusé de garder la clé dans ton trousseau.") }
        return t("It did not work. Check the internet connection, then try again.", "Ça n'a pas marché. Vérifie la connexion internet, puis réessaie.")
    }
}

/// Choosing an AI: the first thing that a new user sees, and the settings.
struct ConnectView: View {
    @ObservedObject var connector: Connector
    @ObservedObject var choice: Choice
    let welcome: Bool

    init(_ connector: Connector, welcome: Bool) {
        self.connector = connector
        choice = connector.choice
        self.welcome = welcome
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            switch connector.phase {
            case .choose: choose
            case .key: keyField
            case .whose: whose
            case .server: server
            case .busy(let done, let all): busy(done, all)
            case .browser(let url): browser(url)
            case .noOllama: noOllama
            case .ready: ready
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .onAppear { if connector.phase == .choose { connector.lookAround() } }
    }

    @ViewBuilder
    private func title(_ text: String, _ under: String = "") -> some View {
        Text(text).font(welcome ? .title.bold() : .title2.bold()).fixedSize(horizontal: false, vertical: true)
        if !under.isEmpty { soft(under) }
        if !connector.trouble.isEmpty {
            Label(connector.trouble, systemImage: "exclamationmark.triangle.fill").foregroundStyle(.orange).fixedSize(horizontal: false, vertical: true)
        }
    }

    private func soft(_ text: String) -> some View { Text(text).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true) }

    private func card(_ icon: String, _ title: String, _ text: String, _ button: String, main: Bool = false, _ action: @escaping () -> Void) -> some View {
        HStack(spacing: 14) {
            Image(systemName: icon).font(.title2).foregroundStyle(.tint).frame(width: 30)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.headline)
                soft(text).font(.callout)
            }
            Spacer(minLength: 8)
            if main {
                Button(button, action: action).buttonStyle(.borderedProminent).controlSize(.large).keyboardShortcut(.defaultAction)
            } else {
                Button(button, action: action).controlSize(.large)
            }
        }
        .padding(14)
        .background(.quaternary.opacity(0.5), in: RoundedRectangle(cornerRadius: 10))
    }

    private var back: some View { Button(t("Back", "Retour")) { connector.go(.choose) } }

    @ViewBuilder private var choose: some View {
        title(welcome ? t("Welcome! Which AI should Deskmarshal use?", "Bienvenue ! Quelle IA doit utiliser Deskmarshal ?") : t("Which AI should Deskmarshal use?", "Quelle IA doit utiliser Deskmarshal ?"),
              t("It looks at pictures of your screen to know where to click.", "Elle regarde des images de ton écran pour savoir où cliquer."))
        card("person.crop.circle", t("My ChatGPT account", "Mon compte ChatGPT"),
             connector.signedIn ? t("You are signed in on this Mac already.", "Tu es déjà connecté sur ce Mac.")
                 : t("The simplest. Your browser opens, you sign in, and that is all.", "Le plus simple. Ton navigateur s'ouvre, tu te connectes, et c'est tout."),
             connector.signedIn ? t("Use it", "L'utiliser") : t("Sign in", "Me connecter"), main: true) { connector.run("chatgpt") }
        card("key", t("Another AI, with a key", "Une autre IA, avec une clé"), "Claude, Gemini, OpenAI, OpenRouter, DeepSeek, Vercel", t("Paste a key", "Coller une clé")) { connector.go(.key) }
        card("laptopcomputer", t("Free, on this Mac", "Gratuit, sur ce Mac"),
             connector.local.isEmpty ? t("Nothing leaves your Mac. Slower, and it needs a recent machine. Download: 3.3 GB.", "Rien ne sort de ton Mac. Plus lent, et il faut une machine récente. Téléchargement : 3,3 Go.")
                 : t("\(connector.local) is ready.", "\(connector.local) est prêt."),
             connector.local.isEmpty ? t("Install", "Installer") : t("Use it", "L'utiliser")) { connector.run(connector.local.isEmpty ? "local" : "ollama") }
        HStack(spacing: 18) {
            Button(t("I have my own server", "J'ai mon propre serveur")) { connector.go(.server) }
            if choice.isReady { Button(t("Keep \(Service.title(choice.provider))", "Garder \(Service.title(choice.provider))")) { connector.go(.ready) } }
        }
        .buttonStyle(.link)
    }

    @ViewBuilder private var keyField: some View {
        title(t("Paste your key", "Colle ta clé"), t("Deskmarshal sees by itself which service it is from.", "Deskmarshal reconnaît tout seul de quel service elle vient."))
        SecureField(t("Key", "Clé"), text: $connector.key).textFieldStyle(.roundedBorder).controlSize(.large).onSubmit(sendKey)
        HStack {
            Button(t("Continue", "Continuer"), action: sendKey).buttonStyle(.borderedProminent).disabled(cleanKey.isEmpty)
            back
        }
        soft(t("No key yet? Get one from:", "Pas encore de clé ? En créer une chez :")).padding(.top, 8)
        LazyVGrid(columns: Array(repeating: GridItem(.flexible(), alignment: .leading), count: 3), alignment: .leading, spacing: 6) {
            ForEach(Service.all) { s in Button(s.title) { if let url = URL(string: s.page) { connector.openPage(url) } }.buttonStyle(.link) }
        }
        soft(t("The key is kept in your keychain. The secure connection uses new code that nobody has audited yet: choose a key with a low spending limit.",
               "La clé est gardée dans ton trousseau. La connexion sécurisée utilise du code récent que personne n'a encore audité : prends une clé avec une petite limite de dépense."))
            .font(.callout).padding(.top, 8)
    }

    private var cleanKey: String { connector.key.filter { !$0.isWhitespace } }
    private func sendKey() { if !cleanKey.isEmpty { connector.run("key", key: cleanKey) } }

    @ViewBuilder private var whose: some View {
        title(t("Which service is this key from?", "De quel service vient cette clé ?"))
        ForEach(Service.all) { s in
            Button { connector.run(s.id, key: connector.key, address: connector.address) } label: { Text(s.title).frame(maxWidth: .infinity) }.controlSize(.large)
        }
        back
    }

    @ViewBuilder private var server: some View {
        title(t("Your own server", "Ton propre serveur"),
              t("LM Studio, vLLM, or any server that speaks like OpenAI, with a model that reads pictures.", "LM Studio, vLLM, ou tout serveur qui parle comme OpenAI, avec un modèle qui lit les images."))
        TextField(t("Address", "Adresse"), text: $connector.address).textFieldStyle(.roundedBorder).controlSize(.large)
        SecureField(t("Key, if it needs one", "Clé, s'il en demande une"), text: $connector.key).textFieldStyle(.roundedBorder).controlSize(.large)
        HStack {
            Button(t("Continue", "Continuer")) { connector.run(Service.server, key: cleanKey, address: connector.address.trimmingCharacters(in: .whitespaces)) }
                .buttonStyle(.borderedProminent).disabled(connector.address.trimmingCharacters(in: .whitespaces).isEmpty)
            back
        }
    }

    @ViewBuilder
    private func busy(_ done: Int, _ all: Int) -> some View {
        title(t("One moment…", "Un instant…"))
        if all > 0 {
            ProgressView(value: Double(min(done, all)), total: Double(all))
            soft(t("Downloading, only this once: \(done) of \(all) MB", "Téléchargement, une seule fois : \(done) sur \(all) Mo"))
        } else {
            ProgressView().progressViewStyle(.linear)
        }
        Button(t("Cancel", "Annuler")) { connector.go(.choose) }
    }

    @ViewBuilder
    private func browser(_ url: URL) -> some View {
        title(t("Sign in, in your browser", "Connecte-toi dans ton navigateur"),
              t("A ChatGPT page just opened. Come back here afterwards: Deskmarshal sees by itself that you are signed in. It never sees your password.",
                "Une page ChatGPT vient de s'ouvrir. Reviens ici après : Deskmarshal voit tout seul que tu es connecté. Il ne voit jamais ton mot de passe."))
        ProgressView().progressViewStyle(.linear)
        HStack {
            Button(t("Open the page again", "Rouvrir la page")) { connector.openPage(url) }.buttonStyle(.borderedProminent)
            Button(t("Cancel", "Annuler")) { connector.go(.choose) }
        }
    }

    @ViewBuilder private var noOllama: some View {
        title(t("One free program first: Ollama", "D'abord un programme gratuit : Ollama"),
              t("It runs AI models on your Mac. Install it, open it, then come back here.", "Il fait tourner des modèles d'IA sur ton Mac. Installe-le, ouvre-le, puis reviens ici."))
        HStack {
            Button(t("Download Ollama", "Télécharger Ollama")) { connector.openPage(URL(string: "https://ollama.com/download")!) }.buttonStyle(.borderedProminent)
            Button(t("It is installed", "C'est installé")) { connector.run("local") }
            back
        }
    }

    @ViewBuilder private var ready: some View {
        title(t("Settings", "Réglages"))
        card("checkmark.circle.fill", Service.title(choice.provider), choice.provider == "chatgpt" ? t("Connected.", "Connecté.") : t("Ready.", "Prêt."), t("Change", "Changer")) { connector.go(.choose) }
        if choice.models.count > 1 {
            Picker(t("Model", "Modèle"), selection: Binding(get: { choice.model }, set: { choice.model = $0 })) {
                ForEach(choice.models, id: \.self) { Text($0).tag($0) }
            }
            soft(t("The first of the list is the advised one.", "Le premier de la liste est celui conseillé.")).font(.callout)
        }
    }
}
