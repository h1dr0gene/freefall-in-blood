"""What the user chose. Keys are never written to the disk."""

import json
import os
from pathlib import Path

from .words import t

FILE = Path.home() / ".deskmarshal" / "app.json"

# The models the window offers: name, title, the variable that holds the key.
PROVIDERS = {
    "chatgpt": (t("ChatGPT subscription (Codex)", "Abonnement ChatGPT (Codex)"), None),
    "openai": (t("OpenAI, with a key", "OpenAI, avec une clé"), "OPENAI_API_KEY"),
    "ollama": (t("Ollama, on this computer or another", "Ollama, sur cet ordinateur ou un autre"), None),
    "openrouter": (t("OpenRouter, with a key", "OpenRouter, avec une clé"), "OPENROUTER_API_KEY"),
}


def help_for(provider: str) -> str:
    if provider == "chatgpt":
        return t("Uses the Codex that you installed, with your ChatGPT sign-in. Deskmarshal never sees your password. Leave the model empty to let Codex choose. If it says you are not signed in, run: codex login",
                 "Utilise le Codex que tu as installé, avec ta connexion ChatGPT. Deskmarshal ne voit jamais ton mot de passe. Laisse le modèle vide pour laisser Codex choisir. S'il dit que tu n'es pas connecté, lance : codex login")
    if provider == "ollama":
        return t("Screenshots only go to this Ollama. Choose a model that reads pictures. Leave the address empty for this computer, or write http://ADDRESS:11434/v1.",
                 "Les captures d'écran ne vont qu'à cet Ollama. Choisis un modèle qui lit les images. Laisse l'adresse vide pour cet ordinateur, ou écris http://ADRESSE:11434/v1.")
    return t("Screenshots are sent to this service. The secure connection uses Blood's own code, which its authors call unaudited: use a key with a low spending limit. The key is forgotten when you quit.",
             "Les captures d'écran sont envoyées à ce service. La connexion sécurisée utilise le code de Blood, que ses auteurs disent non audité : prends une clé avec une petite limite de dépense. La clé est oubliée quand tu quittes.")


class Settings:
    def __init__(self, file: Path = FILE):
        self.file = file
        self.provider, self.models, self.addresses, self.ask_each = "chatgpt", {"ollama": "qwen2.5vl:7b"}, {}, True
        self.keys = {v: os.environ.get(v, "") for _, v in PROVIDERS.values() if v}
        try:
            kept = json.loads(file.read_text("utf-8"))
            self.provider = kept["provider"] if kept["provider"] in PROVIDERS else "chatgpt"
            self.models.update({k: str(v) for k, v in kept["models"].items()})
            self.addresses.update({k: str(v) for k, v in kept["addresses"].items()})
            self.ask_each = kept["ask_each"] is not False
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def save(self) -> None:
        try:
            self.file.parent.mkdir(mode=0o700, exist_ok=True)
            self.file.write_text(json.dumps({"provider": self.provider, "models": self.models, "addresses": self.addresses, "ask_each": self.ask_each}, indent=1), "utf-8")
        except OSError:
            pass

    def model(self) -> dict:
        """The chosen model, as a `Task` takes it."""
        name = self.models.get(self.provider, "").strip()
        variable = PROVIDERS[self.provider][1]
        return {
            "provider": f"{self.provider}:{name or ('default' if self.provider == 'chatgpt' else '')}",
            "base_url": self.addresses.get(self.provider, "").strip() if self.provider == "ollama" else "",
            "secrets": {variable: self.keys.get(variable, "").strip()} if variable else {},
        }
