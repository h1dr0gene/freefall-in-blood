import Foundation
import Security

/// Text in French on a Mac set to French, else in English.
func t(_ english: String, _ french: String) -> String {
    (Locale.preferredLanguages.first ?? "en").hasPrefix("fr") ? french : english
}

/// Where the model comes from.
enum Provider: String, CaseIterable, Identifiable {
    case chatgpt, openai, ollama, openrouter
    var id: String { rawValue }

    var title: String {
        switch self {
        case .chatgpt: return t("ChatGPT subscription (Codex)", "Abonnement ChatGPT (Codex)")
        case .openai: return t("OpenAI, with a key", "OpenAI, avec une clé")
        case .ollama: return t("Ollama, on this Mac", "Ollama, sur ce Mac")
        case .openrouter: return t("OpenRouter, with a key", "OpenRouter, avec une clé")
        }
    }

    /// The variable in which the brain expects the key.
    var keyVariable: String? {
        switch self {
        case .openai: return "OPENAI_API_KEY"
        case .openrouter: return "OPENROUTER_API_KEY"
        default: return nil
        }
    }

    var help: String {
        switch self {
        case .chatgpt:
            return t("Uses the Codex app or command line that you installed, with your ChatGPT sign-in. Deskmarshal never sees your password. Leave the model empty to let Codex choose. If it says you are not signed in, run: codex login",
                     "Utilise l'app ou la commande Codex que tu as installée, avec ta connexion ChatGPT. Deskmarshal ne voit jamais ton mot de passe. Laisse le modèle vide pour laisser Codex choisir. S'il dit que tu n'es pas connecté, lance : codex login")
        case .openai, .openrouter:
            return t("Screenshots are sent to this service. The secure connection uses Blood's own code, which its authors call unaudited: use a key with a low spending limit.",
                     "Les captures d'écran sont envoyées à ce service. La connexion sécurisée utilise le code de Blood, que ses auteurs disent non audité : prends une clé avec une petite limite de dépense.")
        case .ollama:
            return t("Nothing leaves this Mac. Choose a model that reads pictures.", "Rien ne sort de ce Mac. Choisis un modèle qui lit les images.")
        }
    }
}

/// Keys, in the user's keychain.
enum Keychain {
    private static func query(_ name: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "io.github.h1dr0gene.deskmarshal", kSecAttrAccount as String: name]
    }

    static func read(_ name: String) -> String {
        var q = query(name)
        q[kSecReturnData as String] = true
        var found: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &found) == errSecSuccess, let data = found as? Data else { return "" }
        return String(decoding: data, as: UTF8.self)
    }

    static func write(_ name: String, _ value: String) {
        SecItemDelete(query(name) as CFDictionary)
        if value.isEmpty { return }
        var q = query(name)
        q[kSecValueData as String] = Data(value.utf8)
        SecItemAdd(q as CFDictionary, nil)
    }
}
