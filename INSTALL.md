# Installer Deskmarshal / Install Deskmarshal

Les fichiers sont dans la [version de test](https://github.com/h1dr0gene/freefall-in-blood/releases/tag/preview).
Les trois apps y sont refaites ensemble quand un changement passe tous les tests. (English below.)

## Mac (Apple Silicon, macOS 15 ou plus)

1. Télécharge `Deskmarshal-Mac.zip`, ouvre-le, et glisse **Deskmarshal** dans Applications.
2. Ouvre Deskmarshal. macOS refuse, car l'app n'est pas signée par Apple : clique sur Terminé.
3. Ouvre Réglages Système > Confidentialité et sécurité, descends, et clique sur **Ouvrir quand même**.
4. Deskmarshal demande deux droits : voir l'écran, et utiliser la souris et le clavier. Autorise les deux,
   puis quitte Deskmarshal et rouvre-le.

macOS redemande ces droits à chaque nouvelle version.

## Windows 10 ou 11

1. Télécharge `Deskmarshal-Windows.zip`, puis clic droit > Extraire tout.
2. Ouvre `Deskmarshal.exe`. Si Windows affiche « Windows a protégé votre ordinateur », clique sur
   Informations complémentaires, puis Exécuter quand même.

Deskmarshal ne peut pas cliquer dans une fenêtre lancée en administrateur.

## Linux (Ubuntu 24.04, Debian 13 ou plus récent, processeur Intel ou AMD)

```sh
curl -LO https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Deskmarshal-Linux.tar.gz
tar xzf Deskmarshal-Linux.tar.gz
Deskmarshal/install.sh   # le met dans le menu des applications
Deskmarshal/Deskmarshal
```

Il faut une session **X11** : avec Wayland, une app n'a pas le droit de bouger la souris. Sur Ubuntu
24.04, à l'écran de connexion, clique sur la roue dentée et choisis « Ubuntu sur Xorg ». Xfce marche
directement.

## Choisir un modèle

Dans l'onglet Réglages :

- **Abonnement ChatGPT** : installe Codex, puis connecte-toi avec `codex login`.
  Mac et Linux : `curl -fsSL https://chatgpt.com/codex/install.sh | sh`.
  Windows : `powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"`.
- **Ollama** : gratuit et privé. Le modèle doit lire les images, par exemple `qwen2.5vl:7b`.
- **OpenAI ou OpenRouter** : avec une clé. Lis l'avertissement affiché.

Commence par une petite tâche, et laisse cochée la case « Me demander avant chaque clic ».
**Échap arrête tout.**

---

## English

- **Mac** (Apple Silicon, macOS 15 or later): open `Deskmarshal-Mac.zip` and move Deskmarshal to
  Applications. It is not signed by Apple: after the first refusal, choose Open Anyway in System
  Settings > Privacy & Security. Then allow Screen Recording and Accessibility, and open it again.
- **Windows 10 or 11**: extract `Deskmarshal-Windows.zip` and open `Deskmarshal.exe`. If SmartScreen warns,
  choose More info, then Run anyway.
- **Linux** (glibc 2.39 or later, x86-64, an X11 session): extract `Deskmarshal-Linux.tar.gz`, run
  `Deskmarshal/install.sh` for the applications menu, then `Deskmarshal/Deskmarshal`.
- Choose a model in Settings. A ChatGPT subscription needs Codex and `codex login`.
