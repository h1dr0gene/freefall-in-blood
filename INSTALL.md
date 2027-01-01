# Install Actwell

[En français](INSTALL.fr.md)

1. Install the app: [Mac](#mac) · [Windows](#windows) · [Linux](#linux)
2. [Choose your AI](#choose-your-ai)
3. [Try a first task](#try-a-first-task)

This test version is not signed, so your computer cannot check who made it. Only use the download
links here or on the [official page of the versions](https://github.com/h1dr0gene/freefall-in-blood/releases). You can also [check the file](docs/TECHNICAL.md#check-a-download) before you open it.

The download links here always give the latest version. If you come from the page of one version, download the
file from there instead. Then open the section for your computer below, and skip only its download step.

## Mac

You need a Mac with an Apple chip (M1 or later) and macOS 15 or later. To check, open the Apple menu >
**About This Mac**.

1. [Download Actwell for Mac](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Mac.dmg).
2. Open the downloaded file, and drag **Actwell** onto the Applications folder beside it.
3. Open Actwell from your Applications. Your Mac blocks it, because Apple has not checked this test version. Click **Done**.
4. Open **System Settings > Privacy & Security**, scroll down, and click **Open Anyway**.
5. [Choose your AI](#choose-your-ai).
6. Actwell asks for two permissions: see the screen, and use the mouse and the keyboard. Click **Allow…**
   for each one, and turn on the switch next to Actwell in the list that opens.
7. Click **Restart Actwell**.

Your Mac asks for these permissions again after each new version.

## Windows

You need Windows 10 or 11, 64-bit, with an Intel or AMD processor. Not sure? Open **Settings > System > About**:
"System type" must say **64-bit operating system, x64-based processor**. Actwell does not work on 32-bit Windows, and nobody has tried it
on a PC with an Arm processor yet.

1. [Download Actwell for Windows](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Windows-Setup.exe).
2. Open the downloaded file. If you see "Windows protected your PC", click **More info**, then **Run
   anyway**.
3. Follow the installer. It does not need an administrator.
4. Open **Actwell** from the desktop or the Start menu.

Actwell cannot click in a window that was opened as administrator.

## Linux

You need Ubuntu 24.04, Debian 13 or a later version, in 64-bit, an Intel or AMD processor, and an **X11** session.
Only Ubuntu 24.04 is tested automatically: on the others, Actwell should work, but nobody has tried it yet.

To get an X11 session, sign out, click your name, and look for a session with "Xorg" or "X11" in the gear menu.

- **Ubuntu 24.04**: choose "Ubuntu on Xorg".
- **Ubuntu 25.10 or later**: the standard desktop no longer has such a session, so Actwell cannot work in it.
  Another desktop that still uses X11, such as Xfce, may work, but nobody has tried it on these versions.

**Ubuntu and Debian**

1. [Download Actwell for Ubuntu and Debian](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Linux.deb).
2. Double-click the downloaded file, and click **Install**. If nothing opens, open a terminal in the folder of
   the file, and paste `sudo apt install ./Actwell-Linux.deb`.
3. Open **Actwell** from your applications menu.

**Another Linux**

1. [Download Actwell for another Linux](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Linux.tar.gz).
2. Open a terminal in the folder of the file, and paste this:

   ```sh
   tar xzf Actwell-Linux.tar.gz
   Actwell/install.sh
   ```

3. Open **Actwell** from your applications menu. Keep the `Actwell` folder where it is.

To run a saved task whose code you changed, also install `bubblewrap` with your software manager.

## Choose your AI

Actwell asks this once, the first time you open it. You can change your choice later in **Settings**.

| | What to do | What it costs | Where pictures of your screen go |
| --- | --- | --- | --- |
| **My ChatGPT account** | Click **Sign in** | Uses your ChatGPT plan, within its limits | To OpenAI |
| **Another AI, with a key** | Click **Paste a key** | You pay the service for what you use | To the service of your key |
| **Free, on this computer** | Click **Install** | Free | They stay on your computer |

- **ChatGPT**: your browser opens. Sign in there, then come back to Actwell. It never sees your password. The
  first time, Actwell downloads Codex, OpenAI's own free tool, to connect you.
- **A key**: it can be from Claude, Gemini, OpenAI, OpenRouter, DeepSeek or Vercel. Actwell recognizes the
  service, and links to the page that gives a key. Use a key with a low spending limit: the secure connection
  is made by new code that no expert has checked yet.
- **Free**: it is slower, and needs a recent computer and a 3.3 GB download. If you do not have Ollama, the
  free program that runs the AI, Actwell shows you where to get it.

## Try a first task

1. In the **Task** tab, write something small, such as "Open the calculator."
2. Leave "Ask me before each click and each text" checked. Without it, Actwell can click a button such as
   "Send" or "Delete" without asking.
3. Click **Start**, and answer the questions at the top right of the screen.

**Esc stops everything.**

If something does not work, [tell us here](https://github.com/h1dr0gene/freefall-in-blood/issues).
