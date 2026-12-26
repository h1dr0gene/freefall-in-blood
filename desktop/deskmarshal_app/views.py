"""The window, and the small panel that stays above everything during a task."""

import os
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import brain
from .runner import Runner, Task
from .settings import PROVIDERS, Settings, help_for
from .voice import VoiceButton
from .words import t

BACK, CARD, INK, SOFT, LINE, BLOOD, DARK_BLOOD, WARN = "#f6f4f2", "#ffffff", "#221d1b", "#6f6762", "#ddd7d2", "#b3261e", "#8f1d17", "#a85a00"
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
MONO = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"
SIZE = 10


def style(root) -> None:
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BACK, foreground=INK, font=(FONT, SIZE), bordercolor=LINE, lightcolor=LINE, darkcolor=LINE, focuscolor=BLOOD)
    s.configure("Title.TLabel", font=(FONT, SIZE + 6, "bold"))
    s.configure("Head.TLabel", font=(FONT, SIZE + 1, "bold"))
    s.configure("Soft.TLabel", foreground=SOFT)
    s.configure("Warn.TLabel", foreground=WARN)
    s.configure("Mono.TLabel", font=(MONO, SIZE))
    s.configure("Card.TFrame", background=CARD, relief="solid", borderwidth=1, bordercolor=LINE)
    for name in ("TLabel", "Head.TLabel", "Soft.TLabel", "Warn.TLabel", "TRadiobutton"):
        s.configure("Card." + name, background=CARD)
    s.configure("Card.Head.TLabel", font=(FONT, SIZE + 1, "bold"))
    s.configure("Card.Soft.TLabel", foreground=SOFT)
    s.configure("Card.Warn.TLabel", foreground=WARN)
    s.map("Card.TRadiobutton", background=[("active", CARD)])
    s.map("TCheckbutton", background=[("active", BACK)])
    s.configure("TButton", padding=(14, 6), background=CARD)
    s.map("TButton", background=[("active", "#efeae6"), ("disabled", BACK)])
    s.configure("Main.TButton", background=BLOOD, foreground="white", bordercolor=BLOOD, lightcolor=BLOOD, darkcolor=BLOOD)
    s.map("Main.TButton", background=[("disabled", "#d9b3b0"), ("active", DARK_BLOOD)], foreground=[("disabled", "white")])
    s.configure("TNotebook", borderwidth=0, tabmargins=(12, 10, 12, 0))
    s.configure("TNotebook.Tab", padding=(16, 7), background=BACK, foreground=SOFT)
    s.map("TNotebook.Tab", padding=[("selected", (16, 7))], expand=[("selected", (0, 0, 0, 0))], background=[("selected", CARD)], foreground=[("selected", INK)])
    s.configure("TEntry", fieldbackground=CARD, padding=6)
    s.configure("TCombobox", fieldbackground=CARD, padding=6)
    s.map("TCombobox", fieldbackground=[("readonly", CARD)], selectbackground=[("readonly", CARD)], selectforeground=[("readonly", INK)])


def wrapping(parent, text: str, look: str = "TLabel", **more) -> ttk.Label:
    """A label whose lines follow its width."""
    label = ttk.Label(parent, text=text, style=look, justify="left", **more)
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 4)))
    return label


def text_box(parent, height: int, mono: bool = False) -> tk.Text:
    return tk.Text(parent, height=height, wrap="word", font=(MONO if mono else FONT, SIZE + (0 if mono else 1)), bg=CARD, fg=INK, insertbackground=INK,
                   relief="solid", bd=0, highlightthickness=1, highlightbackground=LINE, highlightcolor=BLOOD, padx=10, pady=8, undo=not mono)


class TaskTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=20)
        self.app, self.runner = app, app.runner
        self.text = ""
        self.shown = None
        self.body = ttk.Frame(self)
        self.show()

    def show(self) -> None:
        """Draw what the runner is doing. The form stays as it is while the user writes in it."""
        if self.shown == "idle" == self.runner.phase:
            return
        if self.shown == "idle":
            self.text = self.entry.get("1.0", "end").strip()
        self.shown = self.runner.phase
        self.body.destroy()
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        {"idle": self._form, "ended": self._ended, "saving": self._saving, "saved": self._saved}.get(self.shown, self._working)()

    def _form(self) -> None:
        b, settings = self.body, self.app.settings
        ttk.Label(b, text=t("What should Deskmarshal do?", "Que doit faire Deskmarshal ?"), style="Title.TLabel").pack(anchor="w")
        row, line = ttk.Frame(b), ttk.Frame(b)
        self.entry = text_box(row, 6)
        self.entry.insert("1.0", self.text)
        microphone = VoiceButton(row, self.app.voice, self.entry, line, {"back": BACK, "card": CARD, "line": LINE, "soft": SOFT, "blood": BLOOD})
        microphone.pack(side="right", anchor="n", padx=(10, 0))
        self.entry.pack(side="left", fill="x", expand=True)
        row.pack(fill="x", pady=(12, 0))
        line.pack(fill="x", pady=(0, 12))
        ask = tk.BooleanVar(self, settings.ask_each)

        def keep():
            settings.ask_each = ask.get()
            settings.save()

        ttk.Checkbutton(b, text=t("Ask me before each click and each text", "Me demander avant chaque clic et chaque texte"), variable=ask, command=keep).pack(anchor="w")
        self.ask = ask
        wrapping(b, t("What sends, deletes or closes always asks. Screenshots go to the model you chose in Settings. Esc stops everything.",
                      "Ce qui envoie, supprime ou ferme demande toujours. Les captures d'écran vont au modèle choisi dans Réglages. Échap arrête tout."), "Soft.TLabel").pack(fill="x", pady=(6, 14))
        why = self.app.system.why_not()
        go = ttk.Button(b, text=t("Start", "Lancer"), style="Main.TButton", command=self._start)
        go.pack(anchor="w")
        if why:
            wrapping(b, why, "Warn.TLabel").pack(fill="x", pady=(14, 0))

        def ready(_=None):
            go.state(["!disabled" if self.entry.get("1.0", "end").strip() and not why else "disabled"])

        self.entry.bind("<KeyRelease>", ready)
        microphone.on_text = ready
        self.entry.bind("<Control-Return>", lambda _: (go.invoke(), "break")[1])
        ready()

    def _start(self) -> None:
        self.text = self.entry.get("1.0", "end").strip()
        self.app.launch(Task(text=self.text, allow_routine=not self.app.settings.ask_each, **self.app.settings.model()))

    def _steps(self, height: int) -> None:
        box = text_box(self.body, height, mono=True)
        marks = {"done": ("✓", INK), "said": ("»", INK), "refused": ("✕", BLOOD), "declined": ("–", SOFT)}
        for kind, text in self.runner.log:
            box.tag_configure(kind, foreground=marks[kind][1], lmargin2=18)
            box.insert("end", f"{marks[kind][0]} {text}\n", kind)
        box.configure(state="disabled")
        box.see("end")
        box.pack(fill="x", pady=(10, 14))

    def _working(self) -> None:
        ttk.Label(self.body, text=t("Working", "En cours"), style="Title.TLabel").pack(anchor="w")
        wrapping(self.body, t("The panel at the top right shows what happens. Esc stops everything.", "Le panneau en haut à droite montre ce qui se passe. Échap arrête tout."), "Soft.TLabel").pack(fill="x", pady=8)

    def _ended(self) -> None:
        m, b = self.runner.message, self.body
        titles = {
            "done": t("Done", "Terminé"), "waits": t("Deskmarshal needs your answer", "Deskmarshal attend ta réponse"),
            "turns": t("Stopped: too many turns", "Arrêté : trop d'étapes"), "stopped": t("Stopped", "Arrêté"),
        }
        ttk.Label(b, text=titles.get(m["how"], t("It did not work", "Ça n'a pas marché")), style="Title.TLabel").pack(anchor="w")
        if m.get("text"):
            wrapping(b, m["text"]).pack(fill="x", pady=(8, 0))
        if self.runner.log:
            self._steps(6)
        if m.get("can_save"):
            self._offer(m)
        else:
            ttk.Button(b, text=t("New task", "Nouvelle tâche"), command=self._close).pack(anchor="w", pady=(8, 0))

    def _offer(self, m: dict) -> None:
        card = ttk.Frame(self.body, style="Card.TFrame", padding=16)
        card.pack(fill="x")
        ttk.Label(card, text=t("Automate this session?", "Automatiser cette session ?"), style="Card.Head.TLabel").pack(anchor="w", pady=(0, 8))
        kind = tk.StringVar(self, m.get("suggest") or "agent")
        advised = t("  (advised)", "  (conseillé)")
        choices = [("agent", t("With an agent: a skill that a model follows, looking at the screen", "Par agent : un skill qu'un modèle suit en regardant l'écran")),
                   ("code", t("With code: a Blood script that does the same steps again", "Par code : un script Blood qui refait les mêmes gestes"))]
        for value, text in choices:
            r = ttk.Radiobutton(card, text=text + (advised if value == m.get("suggest") else ""), value=value, variable=kind, style="Card.TRadiobutton")
            r.pack(anchor="w", pady=2)
            if value == "code" and not m.get("can_code"):
                r.state(["disabled"])
                wrapping(card, t("Not possible here: the display changed during the session.", "Impossible ici : l'écran a changé pendant la session."), "Card.Warn.TLabel").pack(fill="x")
        ttk.Label(card, text=t("Name", "Nom"), style="Card.TLabel").pack(anchor="w", pady=(10, 4))
        name = ttk.Entry(card, font=(FONT, SIZE))
        name.insert(0, (self.runner.task.text.splitlines() or [""])[0][:48])
        name.pack(fill="x", pady=(0, 12))
        row = ttk.Frame(card, style="Card.TFrame", borderwidth=0, relief="flat")
        row.configure(style="Plain.TFrame")
        ttk.Style(self).configure("Plain.TFrame", background=CARD)
        row.pack(anchor="w")
        ttk.Button(row, text=t("Create", "Créer"), style="Main.TButton", command=lambda: name.get().strip() and self.runner.save(kind.get(), name.get().strip())).pack(side="left")
        ttk.Button(row, text=t("No, thanks", "Non merci"), command=self._close).pack(side="left", padx=10)

    def _saving(self) -> None:
        ttk.Label(self.body, text=t("Writing the automation…", "Écriture de l'automatisation…"), style="Head.TLabel").pack(anchor="w")

    def _saved(self) -> None:
        m, b = self.runner.message, self.body
        ttk.Label(b, text=t("Saved in Automations", "Rangée dans Automatisations"), style="Title.TLabel").pack(anchor="w")
        wrapping(b, t("Read it: it holds what was typed during the session.", "Relis-la : elle contient ce qui a été tapé pendant la session."), "Soft.TLabel").pack(fill="x", pady=8)
        row = ttk.Frame(b)
        row.pack(side="bottom", anchor="w", pady=(12, 0))
        ttk.Button(row, text=t("New task", "Nouvelle tâche"), style="Main.TButton", command=self._close).pack(side="left")
        ttk.Button(row, text=t("Open the folder", "Ouvrir le dossier"), command=lambda: open_folder(m["automation"]["folder"])).pack(side="left", padx=10)
        box = text_box(b, 10, mono=True)
        box.insert("1.0", m.get("body", ""))
        box.configure(state="disabled")
        box.pack(fill="both", expand=True)

    def _close(self) -> None:
        # When the model asked something, the next task starts with the same text, to answer in.
        self.text = f"{self.runner.task.text}\n\n" if self.runner.message.get("how") == "waits" else ""
        self.runner.dismiss()


def open_folder(path: str) -> None:
    if sys.platform == "win32":
        os.startfile(path)
        return
    # A packed app changes the library path for itself, not for others.
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    try:
        subprocess.Popen(["xdg-open", path], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        messagebox.showinfo("Deskmarshal", path)


class AutomationsTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=20)
        self.app = app
        ttk.Label(self, text=t("Automations", "Automatisations"), style="Title.TLabel").pack(anchor="w", pady=(0, 10))
        self.list = ttk.Frame(self)
        self.list.pack(fill="both", expand=True)

    def reload(self) -> None:
        self.app.in_background(brain.automations, self.show)

    def show(self, items: list) -> None:
        for old in self.list.winfo_children():
            old.destroy()
        if not items:
            wrapping(self.list, t("At the end of a task, Deskmarshal offers to automate it. What you keep comes here.", "À la fin d'une tâche, Deskmarshal propose de l'automatiser. Ce que tu gardes arrive ici."), "Soft.TLabel").pack(fill="x")
        canvas = tk.Canvas(self.list, bg=BACK, highlightthickness=0)
        rows = ttk.Frame(canvas)
        bar = ttk.Scrollbar(self.list, orient="vertical", command=canvas.yview)
        inside = canvas.create_window(0, 0, anchor="nw", window=rows)
        canvas.configure(yscrollcommand=bar.set)
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(inside, width=e.width))
        rows.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        if len(items) > 5:
            bar.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        for a in items:
            card = ttk.Frame(rows, style="Card.TFrame", padding=12)
            card.pack(fill="x", pady=(0, 8), padx=1)
            # The buttons first: a long name is cut, never they.
            ttk.Button(card, text=t("Delete", "Supprimer"), command=lambda a=a: self.delete(a)).pack(side="right")
            ttk.Button(card, text=t("Open", "Ouvrir"), command=lambda a=a: open_folder(a["folder"])).pack(side="right", padx=8)
            ttk.Button(card, text=t("Launch", "Lancer"), style="Main.TButton", command=lambda a=a: self.launch(a)).pack(side="right")
            ttk.Label(card, text=a["name"], style="Card.Head.TLabel").pack(anchor="w")
            ttk.Label(card, text=t("Blood script", "Script Blood") if a["kind"] == "code" else t("Skill for an agent", "Skill pour un agent"), style="Card.Soft.TLabel").pack(anchor="w")

    def launch(self, a: dict) -> None:
        if self.app.runner.busy or self.app.system.why_not():
            return
        alone = messagebox.askyesnocancel(a["name"], t("Launch on its own?\n\nYes: it clicks and types without asking. What sends, deletes or closes still asks. Esc stops it.\nNo: it asks each time.",
                                                       "Lancer en autonomie ?\n\nOui : elle clique et tape sans demander. Ce qui envoie, supprime ou ferme demande quand même. Échap l'arrête.\nNon : elle demande à chaque fois."))
        if alone is not None:
            self.app.launch(Task(automation=a["slug"], allow_routine=alone, **self.app.settings.model()))

    def delete(self, a: dict) -> None:
        if messagebox.askokcancel(a["name"], t("Move this automation to the folder “trash” of .deskmarshal?", "Mettre cette automatisation dans le dossier « trash » de .deskmarshal ?")):
            trash = Path(a["folder"]).parent.parent / "trash"
            trash.mkdir(mode=0o700, exist_ok=True)
            n = 1
            while (place := trash / f"{a['slug']}-{n}").exists():
                n += 1
            shutil.move(a["folder"], place)
            self.reload()


class SettingsTab(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=20)
        self.settings = app.settings
        ttk.Label(self, text=t("Settings", "Réglages"), style="Title.TLabel").pack(anchor="w", pady=(0, 14))
        ttk.Label(self, text=t("Model", "Modèle"), style="Head.TLabel").pack(anchor="w", pady=(0, 4))
        self.names = list(PROVIDERS)
        self.choice = ttk.Combobox(self, state="readonly", values=[title for title, _ in PROVIDERS.values()], font=(FONT, SIZE))
        self.choice.current(self.names.index(self.settings.provider))
        self.choice.bind("<<ComboboxSelected>>", self._chosen)
        self.choice.pack(fill="x")
        self.more = ttk.Frame(self)
        self._fields()

    def _chosen(self, _) -> None:
        self.choice.selection_clear()
        self.settings.provider = self.names[self.choice.current()]
        self.settings.save()
        self._fields()

    def _fields(self) -> None:
        self.more.destroy()
        self.more = ttk.Frame(self)
        self.more.pack(fill="both", expand=True)
        s, provider = self.settings, self.settings.provider
        self._field(t("Model name", "Nom du modèle"), s.models, provider)
        if provider == "ollama":
            self._field(t("Address", "Adresse"), s.addresses, provider)
        if PROVIDERS[provider][1]:
            self._field(t("Key", "Clé"), s.keys, PROVIDERS[provider][1], show="•")
        wrapping(self.more, help_for(provider), "Soft.TLabel").pack(fill="x", pady=(16, 0))

    def _field(self, title: str, where: dict, name: str, **more) -> None:
        ttk.Label(self.more, text=title, style="Head.TLabel").pack(anchor="w", pady=(14, 4))
        entry = ttk.Entry(self.more, font=(FONT, SIZE), **more)
        entry.insert(0, where.get(name, ""))
        entry.pack(fill="x")

        def keep(_):
            where[name] = entry.get()
            self.settings.save()

        entry.bind("<KeyRelease>", keep)
        entry.bind("<FocusOut>", keep)


class Panel(tk.Toplevel):
    """Top right, above everything. It never takes the keyboard from the app that Deskmarshal works in."""

    WIDE = 360

    def __init__(self, root, runner: Runner, system):
        super().__init__(root, bg=LINE)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.runner, self.system = runner, system
        self.body = tk.Frame(self, bg=CARD)
        self.stays_in_pictures = not system.dress_panel(self)
        # Four thin windows around the place where a click would land.
        self.ring = []
        for _ in range(4):
            side = tk.Toplevel(root, bg="#ff2d20")
            side.withdraw()
            side.overrideredirect(True)
            side.attributes("-topmost", True)
            self.ring.append(side)

    def show(self) -> None:
        r = self.runner
        self.body.destroy()
        self.body = tk.Frame(self, bg=CARD, padx=16, pady=14)
        self.body.pack(fill="both", expand=True, padx=1, pady=1)
        self._ring(None)
        if r.phase not in ("working", "asking"):
            self.withdraw()
            return
        said = next((text for kind, text in reversed(r.log) if kind == "said"), "")
        if r.phase == "asking":
            self._question(r.message)
        else:
            row = tk.Frame(self.body, bg=CARD)
            row.pack(fill="x")
            self._stop(row)
            self._text(row, r.message.get("text", ""), MONO, wide=self.WIDE - 150).pack(side="left", anchor="w")
        if said:
            self._text(self.body, said, FONT, SOFT).pack(anchor="w", pady=(10, 0))
        self.update_idletasks()
        high = self.body.winfo_reqheight() + 2
        self.geometry(f"{self.WIDE}x{high}+{self.system.right_edge() - self.WIDE - 16}+44")
        self.deiconify()
        self.lift()

    def _text(self, parent, text: str, font: str, color: str = INK, wide: int = 0, bold: bool = False) -> tk.Label:
        text = text if len(text) <= 400 else text[:400] + "…"
        return tk.Label(parent, text=text, font=(font, SIZE, "bold") if bold else (font, SIZE), bg=CARD, fg=color, justify="left", wraplength=wide or self.WIDE - 36)

    def _button(self, parent, text: str, action, main: bool = False) -> tk.Button:
        return tk.Button(parent, text=text, command=action, font=(FONT, SIZE), bg=BLOOD if main else BACK, fg="white" if main else INK, activebackground=DARK_BLOOD if main else LINE,
                         activeforeground="white" if main else INK, relief="flat", bd=0, padx=12, pady=5, takefocus=0, highlightthickness=0)

    def _stop(self, row) -> None:
        self._button(row, t("Stop (Esc)", "Stop (Échap)"), self.runner.stop).pack(side="right")

    def _question(self, m: dict) -> None:
        b, r = self.body, self.runner
        self._text(b, t("Allow this action?", "Autoriser cette action ?"), FONT, bold=True).pack(anchor="w")
        self._text(b, m.get("line", ""), MONO).pack(anchor="w", pady=8)
        place = next(((e["x"], e["y"]) for e in reversed(m.get("events") or []) if e["kind"].startswith("mouse_") and "x" in e), None)
        if m["outcome"] == "ask":
            self._text(b, "⚠ " + m.get("reason", ""), FONT, WARN).pack(anchor="w", pady=(0, 8))
        elif place:
            self._text(b, t("The red square shows the place.", "Le carré rouge montre l'endroit."), FONT, SOFT).pack(anchor="w", pady=(0, 8))
        row = tk.Frame(b, bg=CARD)
        row.pack(fill="x")
        self._button(row, t("Allow", "Autoriser"), lambda: r.answer(True), main=True).pack(side="left")
        self._button(row, t("No", "Non"), lambda: r.answer(False)).pack(side="left", padx=8)
        self._stop(row)
        if m["outcome"] == "score":
            link = self._text(b, t("Allow clicks and typing for this task", "Autoriser clics et frappe pour cette tâche"), FONT, BLOOD)
            link.configure(cursor="hand2")
            link.bind("<Button-1>", lambda _: r.answer(True, always=True))
            link.pack(anchor="w", pady=(10, 0))
        self._ring(place)

    def _ring(self, place) -> None:
        for side in self.ring:
            side.withdraw()
        if place:
            x, y, half, thick = int(place[0]), int(place[1]), 26, 4
            boxes = [(2 * half, thick, x - half, y - half), (2 * half, thick, x - half, y + half - thick), (thick, 2 * half, x - half, y - half), (thick, 2 * half, x + half - thick, y - half)]
            for side, (wide, high, left, top) in zip(self.ring, boxes):
                side.geometry(f"{wide}x{high}{left:+d}{top:+d}")
                side.deiconify()
                side.lift()
