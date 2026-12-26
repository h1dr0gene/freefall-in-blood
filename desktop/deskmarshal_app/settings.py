"""What the user chose. Keys are in the `Vault`, not here."""

import json
from pathlib import Path

from .vault import Vault
from .words import t

FILE = Path.home() / ".deskmarshal" / "app.json"

# Those that need a key: their name for people, and the page that gives a key.
WITH_KEY = {
    "openai": ("OpenAI", "https://platform.openai.com/api-keys"),
    "anthropic": ("Claude (Anthropic)", "https://platform.claude.com/settings/keys"),
    "gemini": ("Gemini (Google)", "https://aistudio.google.com/apikey"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/settings/keys"),
    "deepseek": ("DeepSeek", "https://platform.deepseek.com/api_keys"),
    "vercel": ("Vercel AI Gateway", "https://vercel.com/ai-gateway"),
}
TITLES = {
    **{k: title for k, (title, _) in WITH_KEY.items()},
    "chatgpt": "ChatGPT",
    "ollama": t("Free, on this computer (Ollama)", "Gratuit, sur cet ordinateur (Ollama)"),
    "openai-compatible": t("Another server", "Un autre serveur"),
}


class Settings:
    def __init__(self, file: Path = FILE, vault: Vault | None = None):
        self.file, self.vault = file, vault or Vault()
        self.provider, self.ask_each = "", True
        # By provider: the chosen model, those to choose from, and an address of the user's own.
        self.models, self.choices, self.addresses = {}, {}, {}
        try:
            kept = json.loads(file.read_text("utf-8"))
            self.provider = kept["provider"] if kept["provider"] in TITLES else ""
            self.ask_each = kept["ask_each"] is not False
            self.models = {k: str(v) for k, v in kept["models"].items()}
            self.addresses = {k: str(v) for k, v in kept["addresses"].items()}
            self.choices = {k: [str(m) for m in v] for k, v in kept.get("choices", {}).items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def save(self) -> None:
        kept = {"provider": self.provider, "ask_each": self.ask_each, "models": self.models, "addresses": self.addresses, "choices": self.choices}
        try:
            self.file.parent.mkdir(mode=0o700, exist_ok=True)
            self.file.write_text(json.dumps(kept, indent=1), "utf-8")
        except OSError:
            pass

    @property
    def ready(self) -> bool:
        return bool(self.provider) and (self.provider not in WITH_KEY or bool(self.vault.read(self.provider)))

    def connected(self, provider: str, model: str, choices: list, key: str = "", address: str = "") -> bool:
        """Keep what `setup` found. Returns whether the key could be kept."""
        self.provider, self.choices[provider] = provider, choices
        # A model that the user chose before stays, if it is still there.
        if self.models.get(provider) not in choices:
            self.models[provider] = model
        self.addresses[provider] = address
        self.save()
        return self.vault.write(provider, key) or not key

    def model(self) -> dict:
        """The chosen model, as a `Task` takes it."""
        name = self.models.get(self.provider, "")
        key = self.vault.read(self.provider)
        return {
            "provider": f"{self.provider}:{name or ('default' if self.provider == 'chatgpt' else '')}",
            "base_url": self.addresses.get(self.provider, ""),
            "secrets": {"DESKMARSHAL_KEY": key} if key else {},
        }
