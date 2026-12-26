"""Choosing an AI: the first thing that a new user sees, and the top of the settings. One click for
ChatGPT, one field for a key, one click for a free model on this computer. The work is done by
`deskmarshal setup` (model/setup.blood)."""

import re
import sys
from tkinter import ttk

from . import brain
from .settings import TITLES, WITH_KEY
from .words import t

OLLAMA_PAGE = "https://ollama.com/download"
OTHER = "openai-compatible"


def plainly(why: str) -> str:
    """What went wrong, for who does not know what HTTP is."""
    code = re.search(r"HTTP (\d+)", why)
    if code and code[1] in ("400", "401", "403"):
        return t("This key was not accepted. Copy it again, whole, or make a new one.", "Cette clé n'est pas acceptée. Copie-la à nouveau, en entier, ou crée-en une autre.")
    if code and code[1] in ("402", "429"):
        return t("The key works, but the account has no credit left, or too many requests were made. Check it on the site of the service.",
                 "La clé marche, mais le compte n'a plus de crédit, ou il y a eu trop de demandes. Vérifie sur le site du service.")
    if "nobody signed in" in why or "sign-in did not finish" in why:
        return t("The sign-in was not finished. Try again, and stay on the page until it says that it is done.", "La connexion n'a pas été terminée. Réessaie, et reste sur la page jusqu'à ce qu'elle dise que c'est fini.")
    if "disk" in why:
        return t("There is not enough room on the disk.", "Il n'y a pas assez de place sur le disque.")
    return t("It did not work. Check the internet connection, then try again.", "Ça n'a pas marché. Vérifie la connexion internet, puis réessaie.")


class Connect(ttk.Frame):
    """`done` is called once an AI is ready."""

    def __init__(self, parent, app, look, done, welcome: bool = False):
        super().__init__(parent)
        self.app, self.settings, self.look, self.done, self.welcome = app, app.settings, look, done, welcome
        self.setup = None
        self.key = self.address = self.vendor = ""
        self.trouble = self.detail = ""
        self.here = {}  # What is on this computer already.
        self.body = ttk.Frame(self)
        self.phase = ""
        self.show("ready" if self.settings.ready and not welcome else "choose")

    # What it does

    def run(self, what: str, key: str = "", address: str = "") -> None:
        self.cancel()
        self.key, self.address, self.vendor, self.trouble, self.detail = key, address, what, "", ""
        argv = [brain.program(), "setup", what] + (["--base-url", address] if address else [])
        try:
            self.setup = brain.Brain(argv, {"DESKMARSHAL_KEY": key}, self.app.jobs.put, self._hear, self._left)
        except OSError as e:
            return self._failed(str(e))
        self.show("busy")

    def cancel(self) -> None:
        if self.setup:
            self.setup.kill()
            self.setup = None

    def _hear(self, setup, m: dict) -> None:
        if setup is not self.setup:
            return
        kind = m.get("type")
        if kind == "progress":
            self.words.configure(text=t("Downloading, only this once…", "Téléchargement, une seule fois…"))
            self.bar.stop()
            self.bar.configure(mode="determinate", maximum=max(1, m["all"]), value=m["done"])
            self.count.configure(text=t("{} of {} MB", "{} sur {} Mo").format(m["done"], m["all"]))
        elif kind == "open" and str(m.get("url", "")).startswith("https://"):
            self.show("browser", m["url"])
            self.app.open_outside(m["url"])
        elif kind == "ready":
            self.setup = None
            if not self.settings.connected(m["provider"], m["model"], m["models"], self.key, self.address):
                return self._failed("disk")
            self.key = ""
            self.show("ready")
            self.done()
        elif kind == "which":
            self.setup = None
            self.show("whose")
        elif kind == "failed":
            self._failed(m.get("text", ""))

    def _left(self, setup) -> None:
        if setup is self.setup:
            self._failed("the brain ended")

    def _failed(self, why: str) -> None:
        self.cancel()
        self.trouble, self.detail = plainly(why), why
        self.show("no-ollama" if self.vendor == "local" and "HTTP" not in why and "disk" not in why else "key" if self.key else "server" if self.address else "choose")

    def look_around(self) -> None:
        """See what is on this computer already, without a word if it fails."""
        try:
            brain.Brain([brain.program(), "setup", "look"], {}, self.app.jobs.put, lambda _, m: self._saw(m), lambda b: b.finish())
        except OSError:
            pass

    def _saw(self, m: dict) -> None:
        self.here = m
        if self.winfo_exists() and self.phase == "choose" and not self.trouble:
            self.show("choose")

    def local(self) -> None:
        self.run("ollama" if self.here.get("local") else "local")

    # What it shows

    def show(self, phase: str, *more) -> None:
        self.phase = phase
        self.body.destroy()
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        {"choose": self._choose, "key": self._key, "whose": self._whose, "server": self._server, "busy": self._busy, "browser": self._browser, "no-ollama": self._no_ollama, "ready": self._ready}[phase](*more)

    def _title(self, text: str, under: str = "") -> None:
        ttk.Label(self.body, text=text, style="Title.TLabel" if self.welcome else "Head.TLabel").pack(anchor="w")
        if under:
            self.look.wrapping(self.body, under, "Soft.TLabel").pack(fill="x", pady=(6, 0))
        if self.trouble:
            self.look.wrapping(self.body, self.trouble, "Warn.TLabel").pack(fill="x", pady=(12, 0))

    def _card(self, title: str, text: str, button: str, action, main: bool = False) -> ttk.Button:
        card = ttk.Frame(self.body, style="Card.TFrame", padding=14)
        card.pack(fill="x", pady=(10, 0))
        press = ttk.Button(card, text=button, command=action, style="Main.TButton" if main else "TButton")
        press.pack(side="right", padx=(12, 0))
        ttk.Label(card, text=title, style="Card.Head.TLabel").pack(anchor="w")
        self.look.wrapping(card, text, "Card.Soft.TLabel").pack(fill="x", pady=(2, 0))
        return press

    def _link(self, text: str, action) -> None:
        link = ttk.Label(self.body, text=text, style="Link.TLabel", cursor="hand2")
        link.bind("<Button-1>", lambda _: action())
        link.pack(anchor="w", pady=(12, 0))

    def _choose(self) -> None:
        self._title(t("Welcome! Which AI should Deskmarshal use?", "Bienvenue ! Quelle IA doit utiliser Deskmarshal ?") if self.welcome else t("Which AI should Deskmarshal use?", "Quelle IA doit utiliser Deskmarshal ?"),
                    t("It looks at pictures of your screen to know where to click.", "Elle regarde des images de ton écran pour savoir où cliquer."))
        signed = self.here.get("chatgpt")
        self.first = self._card(t("My ChatGPT account", "Mon compte ChatGPT"),
                                t("You are signed in on this computer already.", "Tu es déjà connecté sur cet ordinateur.") if signed else
                                t("The simplest. Your browser opens, you sign in, and that is all.", "Le plus simple. Ton navigateur s'ouvre, tu te connectes, et c'est tout."),
                                t("Use it", "L'utiliser") if signed else t("Sign in", "Me connecter"), lambda: self.run("chatgpt"), main=True)
        self._card(t("Another AI, with a key", "Une autre IA, avec une clé"), "Claude, Gemini, OpenAI, OpenRouter, DeepSeek, Vercel", t("Paste a key", "Coller une clé"), lambda: self._fresh("key"))
        self._card(t("Free, on this computer", "Gratuit, sur cet ordinateur"),
                   t("{} is ready.", "{} est prêt.").format(self.here["local"]) if self.here.get("local") else
                   t("Nothing leaves your computer. Slower, and it needs a recent machine. Download: 3.3 GB.", "Rien ne sort de ton ordinateur. Plus lent, et il faut une machine récente. Téléchargement : 3,3 Go."),
                   t("Use it", "L'utiliser") if self.here.get("local") else t("Install", "Installer"), self.local)
        self._link(t("I have my own server", "J'ai mon propre serveur"), lambda: self._fresh("server"))
        if self.settings.ready and not self.welcome:
            self._link(t("Keep {}", "Garder {}").format(TITLES[self.settings.provider]), lambda: self._fresh("ready"))

    def _fresh(self, phase: str) -> None:
        self.cancel()
        self.trouble = self.key = self.address = ""
        self.show(phase)

    def _row(self, *buttons) -> None:
        row = ttk.Frame(self.body)
        row.pack(anchor="w", pady=(14, 0))
        for i, (text, action) in enumerate(buttons):
            ttk.Button(row, text=text, command=action, style="TButton" if i else "Main.TButton").pack(side="left", padx=(10 if i else 0, 0))

    def _entry(self, title: str, value: str, **more) -> ttk.Entry:
        ttk.Label(self.body, text=title, style="Head.TLabel").pack(anchor="w", pady=(16, 4))
        entry = ttk.Entry(self.body, font=self.look.TEXT, **more)
        entry.insert(0, value)
        entry.pack(fill="x")
        return entry

    def _key(self) -> None:
        self._title(t("Paste your key", "Colle ta clé"), t("Deskmarshal sees by itself which service it is from.", "Deskmarshal reconnaît tout seul de quel service elle vient."))
        self.entry = self._entry(t("Key", "Clé"), self.key, show="•")
        self.entry.focus_set()

        def go(_=None):
            key = "".join(self.entry.get().split())
            if key:
                self.run("key", key)

        self.entry.bind("<Return>", go)
        self._row((t("Continue", "Continuer"), go), (t("Back", "Retour"), lambda: self._fresh("choose")))
        ttk.Label(self.body, text=t("No key yet? Get one from:", "Pas encore de clé ? En créer une chez :"), style="Soft.TLabel").pack(anchor="w", pady=(20, 4))
        row = ttk.Frame(self.body)
        row.pack(anchor="w")
        for i, (title, page) in enumerate(WITH_KEY.values()):
            link = ttk.Label(row, text=title, style="Link.TLabel", cursor="hand2")
            link.bind("<Button-1>", lambda _, page=page: self.app.open_outside(page))
            link.grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 24), pady=2)
        self.look.wrapping(self.body, self._where_keys_are(), "Soft.TLabel").pack(fill="x", pady=(16, 0))

    def _where_keys_are(self) -> str:
        kept = t("The key is kept in the Windows Credential Manager.", "La clé est gardée dans le Gestionnaire d'identification de Windows.") if sys.platform == "win32" else \
            t("The key is kept in a file that only your account can read.", "La clé est gardée dans un fichier que seul ton compte peut lire.")
        return kept + " " + t("The secure connection uses new code that nobody has audited yet: choose a key with a low spending limit.",
                              "La connexion sécurisée utilise du code récent que personne n'a encore audité : prends une clé avec une petite limite de dépense.")

    def _whose(self) -> None:
        self._title(t("Which service is this key from?", "De quel service vient cette clé ?"))
        for vendor, (title, _) in WITH_KEY.items():
            ttk.Button(self.body, text=title, command=lambda v=vendor: self.run(v, self.key)).pack(fill="x", pady=(8, 0))
        self._link(t("Back", "Retour"), lambda: self._fresh("choose"))

    def _server(self) -> None:
        self._title(t("Your own server", "Ton propre serveur"), t("LM Studio, vLLM, or any server that speaks like OpenAI, with a model that reads pictures.", "LM Studio, vLLM, ou tout serveur qui parle comme OpenAI, avec un modèle qui lit les images."))
        address = self._entry(t("Address", "Adresse"), self.address or "http://127.0.0.1:1234/v1")
        key = self._entry(t("Key, if it needs one", "Clé, s'il en demande une"), "", show="•")

        def go():
            if address.get().strip():
                self.run(OTHER, key.get().strip(), address.get().strip())

        self._row((t("Continue", "Continuer"), go), (t("Back", "Retour"), lambda: self._fresh("choose")))

    def _busy(self) -> None:
        self._title(t("One moment…", "Un instant…"))
        self.words = ttk.Label(self.body, text="", style="Soft.TLabel")
        self.words.pack(anchor="w", pady=(6, 10))
        self.bar = ttk.Progressbar(self.body, mode="indeterminate")
        self.bar.pack(fill="x")
        self.bar.start(15)
        self.count = ttk.Label(self.body, text="", style="Soft.TLabel")
        self.count.pack(anchor="w", pady=(6, 0))
        self._link(t("Cancel", "Annuler"), lambda: self._fresh("choose"))

    def _browser(self, url: str) -> None:
        self._title(t("Sign in, in your browser", "Connecte-toi dans ton navigateur"),
                    t("A ChatGPT page just opened. Come back here afterwards: Deskmarshal sees by itself that you are signed in. It never sees your password.",
                      "Une page ChatGPT vient de s'ouvrir. Reviens ici après : Deskmarshal voit tout seul que tu es connecté. Il ne voit jamais ton mot de passe."))
        self.words = self.count = ttk.Label(self.body)
        self.bar = ttk.Progressbar(self.body, mode="indeterminate")
        self.bar.pack(fill="x", pady=(16, 0))
        self.bar.start(15)
        self._row((t("Open the page again", "Rouvrir la page"), lambda: self.app.open_outside(url)), (t("Cancel", "Annuler"), lambda: self._fresh("choose")))

    def _no_ollama(self) -> None:
        self.trouble = ""
        self._title(t("One free program first: Ollama", "D'abord un programme gratuit : Ollama"),
                    t("It runs AI models on your computer. Install it, open it, then come back here.", "Il fait tourner des modèles d'IA sur ton ordinateur. Installe-le, ouvre-le, puis reviens ici."))
        self._row((t("Download Ollama", "Télécharger Ollama"), lambda: self.app.open_outside(OLLAMA_PAGE)), (t("It is installed", "C'est installé"), lambda: self.run("local")), (t("Back", "Retour"), lambda: self._fresh("choose")))

    def _ready(self) -> None:
        s = self.settings
        self.trouble = ""
        self._card("✓ " + TITLES[s.provider],
                   t("Connected.", "Connecté.") if s.provider == "chatgpt" else t("Ready.", "Prêt."), t("Change", "Changer"), lambda: self._fresh("choose"))
        choices = s.choices.get(s.provider, [])
        if len(choices) > 1:
            ttk.Label(self.body, text=t("Model", "Modèle"), style="Head.TLabel").pack(anchor="w", pady=(16, 4))
            pick = ttk.Combobox(self.body, state="readonly", values=choices, font=self.look.TEXT)
            pick.set(s.models.get(s.provider, choices[0]))

            def picked(_):
                pick.selection_clear()
                s.models[s.provider] = pick.get()
                s.save()

            pick.bind("<<ComboboxSelected>>", picked)
            pick.pack(fill="x")
            self.look.wrapping(self.body, t("The first of the list is the advised one.", "Le premier de la liste est celui conseillé."), "Soft.TLabel").pack(fill="x", pady=(4, 0))
