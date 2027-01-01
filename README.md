# Actwell

**Do it once with AI. Replay it without.**

Tell your computer what to do, in your own words. Actwell looks at the screen, then uses the mouse
and the keyboard for you. When it is done, you can keep the task and launch it again later, even without
AI.

It is free and open source, for Mac, Windows and Linux.

## Download

| Your computer | File |
| --- | --- |
| Mac with an Apple chip (M1 or later), macOS 15 or later | **[Download for Mac](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Mac.dmg)** |
| Windows 10 or 11 (64-bit, Intel or AMD) | **[Download for Windows](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Windows-Setup.exe)** |
| Ubuntu 24.04 or Debian 13 (64-bit, Intel or AMD), with an [X11 session](INSTALL.md#linux) | **[Download for Ubuntu and Debian](https://github.com/h1dr0gene/freefall-in-blood/releases/latest/download/Actwell-Linux.deb)** |

Then follow the **[install guide](INSTALL.md)** ([en français](INSTALL.fr.md)). Your computer will warn
you the first time, because this test version is not signed yet. The guide shows what to click.

## How it works

1. **Choose your AI.** Sign in with your ChatGPT account, paste a key from another service (Claude, Gemini,
   OpenAI, OpenRouter, DeepSeek or Vercel), or install a free AI that stays on your computer.
2. **Write what you want.** For example: "Open my notes and write a shopping list."
3. **Watch, and say yes.** At first, Actwell asks before each click and each text. Press **Esc** to
   stop everything.
4. **Keep it for next time.** At the end, choose how to save the task:
   - **With code**: it repeats the same steps, without AI. Best when nothing on the screen moves.
   - **With an agent**: the AI does it again by looking at the screen. Best when things change.

## Before you start

- **This is a test version.** It has only been tested with a pretend AI so far. Start with something
  small, and stay in front of the screen.
- **Keep the questions on.** Actwell refuses the dangerous commands it knows, and asks before the risky
  shortcuts and texts it knows. It does not know them all, and it cannot tell what every button does: if
  you turn the questions off, it can click "Send" or "Delete" without asking.
- **Pictures of your screen go to the AI you choose.** With the free AI on your computer, they stay there.
  Actwell tries to hide the windows of well-known password managers, but it does not know them all, nor
  a password in a web page. Close what must stay private.
- **Saved tasks keep what was typed.** Read them before you share them.
- **You can only write to it for now.** It does not listen to your voice yet.

## Help

Something does not work, or you have an idea?
[Tell us here](https://github.com/h1dr0gene/freefall-in-blood/issues). Say if you are on Mac, Windows or
Linux, and what you saw. Do not post passwords or private pictures: everyone can read that page.

## For developers

Actwell is a rewrite of [Freefall](https://github.com/walidboulanouar/freefall) in
[Blood](https://github.com/anomalyco/blood), a new language. The windows are in Swift on Mac, and in
Python on Windows and Linux. How it is built, tested and used from a terminal is in
[docs/TECHNICAL.md](docs/TECHNICAL.md).

MIT license: see [LICENSE](LICENSE), and [NOTICE](NOTICE) for Freefall.
