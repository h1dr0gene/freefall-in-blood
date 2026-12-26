import Combine
import Foundation
import Security

/// Text in French on a Mac set to French, else in English.
func t(_ english: String, _ french: String) -> String {
    (Locale.preferredLanguages.first ?? "en").hasPrefix("fr") ? french : english
}

/// The services that need a key: their name for people, and the page that gives a key.
struct Service: Identifiable {
    let id, title, page: String

    static let all = [
        Service(id: "openai", title: "OpenAI", page: "https://platform.openai.com/api-keys"),
        Service(id: "anthropic", title: "Claude (Anthropic)", page: "https://platform.claude.com/settings/keys"),
        Service(id: "gemini", title: "Gemini (Google)", page: "https://aistudio.google.com/apikey"),
        Service(id: "openrouter", title: "OpenRouter", page: "https://openrouter.ai/settings/keys"),
        Service(id: "deepseek", title: "DeepSeek", page: "https://platform.deepseek.com/api_keys"),
        Service(id: "vercel", title: "Vercel AI Gateway", page: "https://vercel.com/ai-gateway"),
    ]
    static let server = "openai-compatible"

    static func title(_ provider: String) -> String {
        switch provider {
        case "chatgpt": return "ChatGPT"
        case "ollama": return t("Free, on this Mac (Ollama)", "Gratuit, sur ce Mac (Ollama)")
        case server: return t("Another server", "Un autre serveur")
        default: return all.first { $0.id == provider }?.title ?? provider
        }
    }
}

/// Keys, in the user's keychain.
struct Keychain {
    var service = "io.github.h1dr0gene.deskmarshal"

    private func query(_ name: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: name]
    }

    func read(_ name: String) -> String {
        var q = query(name)
        q[kSecReturnData as String] = true
        var found: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &found) == errSecSuccess, let data = found as? Data else { return "" }
        return String(decoding: data, as: UTF8.self)
    }

    /// An empty key removes it. Returns whether it could be kept.
    func write(_ name: String, _ value: String) -> Bool {
        SecItemDelete(query(name) as CFDictionary)
        if value.isEmpty { return true }
        var q = query(name)
        q[kSecValueData as String] = Data(value.utf8)
        return SecItemAdd(q as CFDictionary, nil) == errSecSuccess
    }
}

/// The AI that the user chose, and what to choose from. The self-test gives its own store and keys.
final class Choice: ObservableObject {
    static let shared = Choice()

    private let store: UserDefaults
    private let keys: Keychain
    @Published private(set) var provider: String
    @Published private(set) var isReady = false

    init(store: UserDefaults = .standard, keys: Keychain = Keychain()) {
        self.store = store
        self.keys = keys
        provider = store.string(forKey: "provider") ?? ""
        isReady = !provider.isEmpty && (!Service.all.contains { $0.id == provider } || !keys.read(provider).isEmpty)
    }

    var models: [String] { store.stringArray(forKey: "models.\(provider)") ?? [] }

    var model: String {
        get { store.string(forKey: "model.\(provider)") ?? "" }
        set {
            objectWillChange.send()
            store.set(newValue, forKey: "model.\(provider)")
        }
    }

    /// Keep what `setup` found. Returns whether the key could be kept.
    func connected(_ provider: String, model: String, models: [String], key: String, address: String) -> Bool {
        guard keys.write(provider, key) else { return false }
        store.set(provider, forKey: "provider")
        store.set(models, forKey: "models.\(provider)")
        store.set(address, forKey: "address.\(provider)")
        // A model that the user chose before stays, if it is still there.
        if !models.contains(store.string(forKey: "model.\(provider)") ?? "") { store.set(model, forKey: "model.\(provider)") }
        self.provider = provider
        isReady = true
        return true
    }

    func task(text: String = "", automation: String = "", allowRoutine: Bool) -> Runner.Task {
        let key = keys.read(provider)
        return Runner.Task(
            text: text, automation: automation, provider: "\(provider):\(model.isEmpty && provider == "chatgpt" ? "default" : model)",
            baseURL: store.string(forKey: "address.\(provider)") ?? "", secrets: key.isEmpty ? [:] : ["DESKMARSHAL_KEY": key], allowRoutine: allowRoutine)
    }
}
