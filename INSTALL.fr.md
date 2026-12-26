# Installer Deskmarshal

[In English](INSTALL.md)

1. Installe l'app : [Mac](#mac) · [Windows](#windows) · [Linux](#linux)
2. [Choisis ton IA](#choisis-ton-ia)
3. [Essaie une première tâche](#essaie-une-première-tâche)

Cette version de test n'est pas signée : ton ordinateur ne peut pas vérifier qui l'a faite. Utilise
seulement les liens de cette page. Tu peux aussi [vérifier le fichier](docs/TECHNICAL.md#check-a-download)
avant de l'ouvrir (en anglais).

## Mac

Il faut un Mac avec une puce Apple (M1 ou plus récent) et macOS 15 ou plus. Pour vérifier, ouvre le menu
Pomme > **À propos de ce Mac**.

1. [Télécharge Deskmarshal pour Mac](https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Deskmarshal-Mac.zip).
2. Ouvre le fichier téléchargé, et glisse **Deskmarshal** dans ton dossier Applications.
3. Ouvre Deskmarshal. Ton Mac le bloque, car Apple n'a pas vérifié cette version de test. Clique sur
   **Terminé**.
4. Ouvre **Réglages Système > Confidentialité et sécurité**, descends, et clique sur **Ouvrir quand même**.
5. Deskmarshal demande deux droits : voir l'écran, et utiliser la souris et le clavier. Clique sur
   **Autoriser…** pour chacun, et active Deskmarshal dans la liste qui s'ouvre.
6. Quitte Deskmarshal, puis rouvre-le.

Ton Mac redemande ces droits à chaque nouvelle version.

## Windows

Il faut Windows 10 ou 11.

1. [Télécharge Deskmarshal pour Windows](https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Deskmarshal-Windows.zip).
2. Fais un clic droit sur le fichier téléchargé, et choisis **Extraire tout**.
3. Dans le nouveau dossier, ouvre **Deskmarshal**, puis **Deskmarshal.exe**.
4. Si tu vois « Windows a protégé votre ordinateur », clique sur **Informations complémentaires**, puis sur
   **Exécuter quand même**.

Deskmarshal ne peut pas cliquer dans une fenêtre ouverte en administrateur.

## Linux

Il faut Ubuntu 24.04, Debian 13 ou une version plus récente, un processeur Intel ou AMD, et une session
**X11**. Sur Ubuntu 24.04, choisis « Ubuntu sur Xorg » avec la roue dentée de l'écran de connexion. Xfce
marche directement.

Ouvre un terminal, et colle ceci :

```sh
curl -LO https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Deskmarshal-Linux.tar.gz
tar xzf Deskmarshal-Linux.tar.gz
Deskmarshal/install.sh
```

Deskmarshal est maintenant dans ton menu des applications. Laisse le dossier `Deskmarshal` à sa place.

## Choisis ton IA

Ouvre l'onglet **Réglages** de Deskmarshal, et choisis :

| | Ce que ça coûte | Où vont les images de ton écran |
| --- | --- | --- |
| **Abonnement ChatGPT** | Compris dans ton abonnement, dans ses limites | Chez OpenAI |
| **Ollama** | Gratuit, mais il faut un ordinateur puissant | Elles restent sur ton ordinateur |
| **Clé OpenAI ou OpenRouter** | Tu paies ce que tu utilises | Chez le service choisi |

### Abonnement ChatGPT

Deskmarshal passe par Codex, un outil gratuit d'OpenAI. Il ne voit jamais ton mot de passe.

1. Ouvre **Terminal** (Mac, Linux) ou **PowerShell** (Windows), et colle la ligne de ton ordinateur :
   - Mac ou Linux : `curl -fsSL https://chatgpt.com/codex/install.sh | sh`
   - Windows : `powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"`
2. Ferme cette fenêtre, ouvres-en une autre, et tape `codex login`. Connecte-toi à ChatGPT dans la page
   qui s'ouvre.
3. Dans Deskmarshal, choisis **Abonnement ChatGPT (Codex)**, et laisse le nom du modèle vide.

### Ollama

1. Installe [Ollama](https://ollama.com/download).
2. Ouvre **Terminal** (Mac, Linux) ou **PowerShell** (Windows), et colle `ollama pull qwen2.5vl:7b`. Le
   téléchargement fait environ 6 Go.
3. Dans Deskmarshal, choisis **Ollama**, et écris `qwen2.5vl:7b` comme nom de modèle.

### Clé OpenAI ou OpenRouter

Choisis le service dans Deskmarshal, puis colle ta clé et écris le nom d'un modèle qui sait lire les
images. Prends une clé avec une petite limite de dépense : la connexion sécurisée utilise du code récent
qu'aucun expert n'a encore vérifié.

## Essaie une première tâche

1. Dans l'onglet **Tâche**, écris quelque chose de simple, comme « Ouvre la calculatrice ».
2. Laisse cochée la case « Me demander avant chaque clic et chaque texte ». Sans elle, Deskmarshal peut
   cliquer sur un bouton comme « Envoyer » ou « Supprimer » sans demander.
3. Clique sur **Lancer**, et réponds aux questions en haut à droite de l'écran.

**Échap arrête tout.**

Si quelque chose ne marche pas, [dis-le ici](https://github.com/h1dr0gene/freefall-in-blood/issues).
