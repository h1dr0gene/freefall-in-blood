# Install Actwell

[En français](INSTALL.fr.md)

1. Install the app: [Mac](#mac) · [Windows](#windows) · [Linux](#linux)
2. [Choose your AI](#choose-your-ai)
3. [Try a first task](#try-a-first-task)

This test version is not signed, so your computer cannot check who made it. Only use the download links on
this page. You can also [check the file](docs/TECHNICAL.md#check-a-download) before you open it.

## Mac

You need a Mac with an Apple chip (M1 or later) and macOS 15 or later. To check, open the Apple menu >
**About This Mac**.

1. [Download Actwell for Mac](https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Actwell-Mac.zip).
2. Open the downloaded file, and move **Actwell** to your Applications folder.
3. Open Actwell. Your Mac blocks it, because Apple has not checked this test version. Click **Done**.
4. Open **System Settings > Privacy & Security**, scroll down, and click **Open Anyway**.
5. Actwell asks for two permissions: see the screen, and use the mouse and the keyboard. Click
   **Allow…** for each one, and turn Actwell on in the list that opens.
6. Quit Actwell, and open it again.

Your Mac asks for these permissions again after each new version.

## Windows

You need Windows 10 or 11.

1. [Download Actwell for Windows](https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Actwell-Windows.zip).
2. Right-click the downloaded file, and choose **Extract All**.
3. In the new folder, open **Actwell**, then **Actwell.exe**.
4. If you see "Windows protected your PC", click **More info**, then **Run anyway**.

Actwell cannot click in a window that was opened as administrator.

## Linux

You need Ubuntu 24.04, Debian 13 or a later version, an Intel or AMD processor, and an **X11** session.
On Ubuntu 24.04, choose "Ubuntu on Xorg" with the gear on the sign-in screen. Xfce works as it is.

Open a terminal, and paste this:

```sh
curl -LO https://github.com/h1dr0gene/freefall-in-blood/releases/download/preview/Actwell-Linux.tar.gz
tar xzf Actwell-Linux.tar.gz
Actwell/install.sh
```

Actwell is now in your applications menu. Keep the `Actwell` folder where it is.

## Choose your AI

Open the **Settings** tab in Actwell, and choose one:

| | What it costs | Where pictures of your screen go |
| --- | --- | --- |
| **ChatGPT subscription** | Included in your subscription, within its limits | To OpenAI |
| **Ollama** | Free, but needs a powerful computer | They stay on your computer |
| **OpenAI or OpenRouter key** | You pay for what you use | To the service you choose |

### ChatGPT subscription

Actwell goes through Codex, a free tool from OpenAI. It never sees your password.

1. Open **Terminal** (Mac, Linux) or **PowerShell** (Windows), and paste the line for your computer:
   - Mac or Linux: `curl -fsSL https://chatgpt.com/codex/install.sh | sh`
   - Windows: `powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"`
2. Close that window, open a new one, and type `codex login`. Sign in with ChatGPT in the page that opens.
3. In Actwell, choose **ChatGPT subscription (Codex)**, and leave the model name empty.

### Ollama

1. Install [Ollama](https://ollama.com/download).
2. Open **Terminal** (Mac, Linux) or **PowerShell** (Windows), and paste `ollama pull qwen2.5vl:7b`. It
   downloads about 6 GB.
3. In Actwell, choose **Ollama**, and write `qwen2.5vl:7b` as the model name.

### OpenAI or OpenRouter key

Choose the service in Actwell, then paste your key and write the name of a model that can read
pictures. Use a key with a low spending limit: the secure connection is made by new code that no expert
has checked yet.

## Try a first task

1. In the **Task** tab, write something small, such as "Open the calculator."
2. Leave "Ask me before each click and each text" checked. Without it, Actwell can click a button such as
   "Send" or "Delete" without asking.
3. Click **Start**, and answer the questions at the top right of the screen.

**Esc stops everything.**

If something does not work, [tell us here](https://github.com/h1dr0gene/freefall-in-blood/issues).
