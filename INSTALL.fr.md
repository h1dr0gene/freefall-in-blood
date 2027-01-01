# Installer Actwell

[In English](INSTALL.md)

1. Installe l'app : [Mac](#mac) · [Windows](#windows) · [Linux](#linux)
2. [Choisis ton IA](#choisis-ton-ia)
3. [Essaie une première tâche](#essaie-une-première-tâche)

Cette version de test n'est pas signée : ton ordinateur ne peut pas vérifier qui l'a faite. Utilise
seulement les liens de ce guide ou de la [page officielle des versions](https://github.com/h1dr0gene/freefall-in-blood/releases). Tu peux aussi [vérifier le fichier](docs/TECHNICAL.md#check-a-download)
avant de l'ouvrir (en anglais).

Les liens de téléchargement donnent toujours la dernière version. Si tu viens de la page d'une version précise,
télécharge plutôt le fichier là-bas. Ouvre ensuite la partie de ton ordinateur ci-dessous, et saute seulement
l'étape du téléchargement.

## Mac

Il faut un Mac avec une puce Apple (M1 ou plus récent) et macOS 15 ou plus. Pour vérifier, ouvre le menu
Pomme > **À propos de ce Mac**.

1. [Télécharge Actwell pour Mac](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Mac.dmg).
2. Ouvre le fichier téléchargé, et glisse **Actwell** sur le dossier Applications juste à côté.
3. Ouvre Actwell depuis tes Applications. Ton Mac le bloque, car Apple n'a pas vérifié cette version de
   test. Clique sur **Terminé**.
4. Ouvre **Réglages Système > Confidentialité et sécurité**, descends, et clique sur **Ouvrir quand même**.
5. [Choisis ton IA](#choisis-ton-ia).
6. Actwell demande deux droits : voir l'écran, et utiliser la souris et le clavier. Clique sur
   **Autoriser…** pour chacun, et active l'interrupteur à côté de Actwell dans la liste qui s'ouvre.
7. Clique sur **Redémarrer Actwell**.

Ton Mac redemande ces droits à chaque nouvelle version.

## Windows

Il faut Windows 10 ou 11 en 64 bits, avec un processeur Intel ou AMD. Tu ne sais pas ? Ouvre **Paramètres >
Système > Informations système** : « Type du système » doit indiquer **Système d'exploitation 64 bits, processeur x64**. Actwell ne marche pas sur
Windows 32 bits, et personne ne l'a encore essayé sur un PC avec un processeur Arm.

1. [Télécharge Actwell pour Windows](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Windows-Setup.exe).
2. Ouvre le fichier téléchargé. Si tu vois « Windows a protégé votre ordinateur », clique sur
   **Informations complémentaires**, puis sur **Exécuter quand même**.
3. Suis l'installation. Elle ne demande pas d'administrateur.
4. Ouvre **Actwell** depuis le bureau ou le menu Démarrer.

Actwell ne peut pas cliquer dans une fenêtre ouverte en administrateur.

## Linux

Il faut Ubuntu 24.04, Debian 13 ou une version plus récente, en 64 bits, un processeur Intel ou AMD, et une session
**X11**. Seul Ubuntu 24.04 est testé automatiquement : sur les autres, Actwell devrait marcher, mais personne ne l'a
encore essayé.

Pour avoir une session X11, ferme ta session, clique sur ton nom, et cherche une session « Xorg » ou « X11 » dans le menu de
la roue dentée.

- **Ubuntu 24.04** : choisis « Ubuntu sur Xorg ».
- **Ubuntu 25.10 ou plus récent** : le bureau normal n'a plus de session de ce type, donc Actwell n'y marche pas.
  Un autre bureau qui utilise encore X11, comme Xfce, peut marcher, mais personne ne l'a essayé sur ces versions.

**Ubuntu et Debian**

1. [Télécharge Actwell pour Ubuntu et Debian](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Linux.deb).
2. Double-clique sur le fichier téléchargé, et clique sur **Installer**. Si rien ne s'ouvre, ouvre un terminal
   dans le dossier du fichier, et colle `sudo apt install ./Actwell-Linux.deb`.
3. Ouvre **Actwell** depuis ton menu des applications.

**Un autre Linux**

1. [Télécharge Actwell pour un autre Linux](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Linux.tar.gz).
2. Ouvre un terminal dans le dossier du fichier, et colle ceci :

   ```sh
   tar xzf Actwell-Linux.tar.gz
   Actwell/install.sh
   ```

3. Ouvre **Actwell** depuis ton menu des applications. Laisse le dossier `Actwell` à sa place.

Pour relancer une tâche gardée dont tu as changé le code, installe aussi `bubblewrap` avec ton gestionnaire de
logiciels.

## Choisis ton IA

Actwell le demande une seule fois, à la première ouverture. Tu peux changer plus tard dans **Réglages**.

| | Quoi faire | Ce que ça coûte | Où vont les images de ton écran |
| --- | --- | --- | --- |
| **Mon compte ChatGPT** | Clique sur **Me connecter** | Utilise ton forfait ChatGPT, dans ses limites | Chez OpenAI |
| **Une autre IA, avec une clé** | Clique sur **Coller une clé** | Tu paies au service ce que tu utilises | Chez le service de ta clé |
| **Gratuit, sur cet ordinateur** | Clique sur **Installer** | Gratuit | Elles restent sur ton ordinateur |

- **ChatGPT** : ton navigateur s'ouvre. Connecte-toi, puis reviens dans Actwell. Il ne voit jamais ton mot de
  passe. La première fois, Actwell télécharge Codex, l'outil gratuit d'OpenAI, pour te connecter.
- **Une clé** : elle peut venir de Claude, Gemini, OpenAI, OpenRouter, DeepSeek ou Vercel. Actwell reconnaît le
  service, et donne le lien de la page où créer une clé. Prends une clé avec une petite limite de dépense : la
  connexion sécurisée utilise du code récent qu'aucun expert n'a encore vérifié.
- **Gratuit** : c'est plus lent, et il faut un ordinateur récent et un téléchargement de 3,3 Go. Si tu n'as pas
  Ollama, le programme gratuit qui fait tourner l'IA, Actwell te montre où le prendre.

## Essaie une première tâche

1. Dans l'onglet **Tâche**, écris quelque chose de simple, comme « Ouvre la calculatrice ».
2. Laisse cochée la case « Me demander avant chaque clic et chaque texte ». Sans elle, Actwell peut
   cliquer sur un bouton comme « Envoyer » ou « Supprimer » sans demander.
3. Clique sur **Lancer**, et réponds aux questions en haut à droite de l'écran.

**Échap arrête tout.**

Si quelque chose ne marche pas, [dis-le ici](https://github.com/h1dr0gene/freefall-in-blood/issues).
