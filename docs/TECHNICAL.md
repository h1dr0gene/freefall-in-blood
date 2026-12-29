# How Actwell works

For developers. To use the app, start with the [home page](../README.md).

Actwell is a rewrite of [Freefall](https://github.com/walidboulanouar/freefall) in
[Blood](https://github.com/anomalyco/blood). The commands, the safety rules, the model connections and
the automations are in Blood.

## What works

| Part | State |
| --- | --- |
| Reading the commands a model writes (`click 400 300`, `type "hello"`, drawings, links, key names), also while the reply is still arriving | done |
| Safety rules: what is refused, what always asks first, what needs a risk check, on macOS, Windows and Linux | done |
| `actwell check`, to try both in a terminal | done |
| Models: Ollama, LM Studio, vLLM and other OpenAI-compatible servers on this computer | done, tried with a pretend server only |
| Models: your ChatGPT subscription, through Codex, which Actwell downloads if you do not have it | done, tried with the real Codex 0.180: up to the sign-in page, then against a pretend server |
| Models: Claude, Gemini, OpenAI, OpenRouter, DeepSeek, Vercel AI Gateway | done, tried with a pretend server; the real services have only been asked to refuse a made-up key |
| `actwell run`, a dry run on a screenshot | first version, simpler than the original's |
| Mac app (Apple Silicon, macOS 15 or later): screenshots, mouse, keyboard, questions, stop | first version |
| Automations: a session becomes a skill for an agent, or a Blood program, and can be launched again | first version |
| Risk score by a model | not started: what needs one asks you instead |
| Zoom (`inspect`), drawings over the screen, task list, voice | not started |
| Windows and Linux apps (`desktop/`), x64 only | first version, X11 only on Linux. GitHub tries them on Windows Server and Ubuntu 24.04: not yet tried by hand on Windows 10, Windows 11 or Debian 13. Windows on Arm not tried |

The apps are a little Swift (Mac) or Python (Windows, Linux) around the Blood program: they take the
screenshots, post the events and show the windows. Everything is decided in Blood.

**To install one, see [INSTALL.md](../INSTALL.md).**

## Check a download

Each [version](https://github.com/h1dr0gene/freefall-in-blood/releases) has a `SHA256SUMS` file. Use the one on the
page of the version that you downloaded: the links of the guides give the latest one. It names
the commit that the apps were built from and the run that tested them, and the `evidence` files hold what the
tests saw. Compare the code that this prints with the one for your file, in capitals or not:

```sh
shasum -a 256 Actwell-Mac.dmg             # Mac
sha256sum Actwell-Linux.deb               # Linux, or Actwell-Linux.tar.gz
Get-FileHash Actwell-Windows-Setup.exe    # Windows, in PowerShell
```

This shows that the file is the published one. It does not replace a signature.

## Build the Mac app

You need a Mac with Apple Silicon and macOS 15 or later, Apple's command line tools
(`xcode-select --install`) and Blood 0.0.23 (`tools/install_blood.sh`). Then:

```sh
mac/bundle.sh
open mac/build/Actwell.app
mac/package.sh       # the .dmg
```

macOS asks for two permissions: Screen Recording and Accessibility. A build without your own signing
identity is a new app for macOS each time, so it asks again after each build.

- **Models.** The first launch asks for one, and Settings changes it (`model/setup.blood`). For a ChatGPT
  subscription, Actwell uses your Codex, or downloads one release from OpenAI's GitHub and checks its size
  and SHA-256 before it runs. Codex runs locked down: no shell, no apps, no MCP servers, a read-only
  sandbox. Actwell never reads your sign-in.
- **Keys.** A key is kept in the macOS keychain, in the Windows Credential Manager, or on Linux in
  `~/.actwell/keys.json`, a plain file that only your account can read.
- **Questions.** Each click and each text asks first, unless you turn that off. The risky shortcuts and
  texts in `gate/` ask even then, and the dangerous commands in it are refused. A click has no such rule:
  with the questions off, a click on "Send" or "Delete" runs. Text typed in pieces is judged as a whole. The
  rules catch known mistakes: they are not a wall against a model that hides what a command does.
- **Stop.** Esc, or the button on the panel. Everything that is held down is released.
- **Privacy.** Screenshots go to the model you chose. The windows of Actwell and of the password managers
  it knows (`Screen.swift`) are left out of them. Another one, or a password in a web page, is not.

## Build the Windows and Linux app

You need Blood 0.0.23 (`tools/install_blood.sh`, also in Git Bash) and Python 3.12 with Tk. Then:

```sh
desktop/bundle.sh
desktop/dist/Actwell/Actwell
desktop/package.sh   # the installer (Windows, with Inno Setup 6), or the .deb and the .tar.gz (Linux)
```

It works like the Mac app. Differences: on Linux it needs X11, and password managers are painted black in the screenshots. On Linux that
also hides what is above them, so minimize yours.

## Automations

At the end of a session, Actwell offers to automate it:

- **With an agent**: a `SKILL.md` with the goal, the steps in words and what was done. A model follows
  it again, looking at the screen, so it copes with windows that moved. Other agents can read it too.
- **With code**: a `main.blood` that gives the same lines again, without a model. It is faster and
  always the same, but blind, and it needs the same display size. Actwell reads its steps, which you
  can edit, and checks every line. If you also change its code, Actwell compiles it (this needs Blood)
  and runs it shut away from your files, the network and other programs, with macOS's `sandbox-exec`
  or `bubblewrap` on Linux. Not on Windows yet.

They are in `~/.actwell/automations`, one folder each, and in the Automations tab, which
launches them. They hold what was typed during the session: read them before you share them.

## Try the safety rules in a terminal

Install Blood 0.0.23 ([how to](https://github.com/anomalyco/blood#readme)), then:

```sh
blood pkg fetch
blood build --release -o actwell
printf 'click 400 300\ntype "sudo reboot"\npress cmd+q\npress cmd+c\n' | ./actwell check --platform macos
```

```
score   click 400 300
        a model scores its risk first
refuse  type "sudo reboot"
        dangerous shell text
ask     press cmd+q
        quits or closes: cmd+q
run     press cmd+c
```

`check` only prints what Actwell would do. It never clicks, types or runs anything. Add `--json`
for one JSON object per line.

## Give a task to a model

With [Ollama](https://ollama.com) running and a model that reads pictures:

```sh
./actwell run --provider ollama:qwen3-vl:4b-instruct --image screenshot.png --text "open the settings"
```

`--provider chatgpt:default` uses your ChatGPT subscription. It prints each line the model writes, with what Actwell would do. Nothing is executed. Without a
model, `python3 tools/fake_model.py` pretends to be one: use `--provider vllm:test`.

`openai:NAME`, `anthropic:NAME`, `gemini:NAME`, `openrouter:NAME`, `deepseek:NAME` and `vercel:NAME` read
their key from `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`,
`DEEPSEEK_API_KEY` and `AI_GATEWAY_API_KEY`. The screenshot is sent to them. Know this before you use a key: the encrypted connection is made by
Blood's own TLS code, which its authors call early, unaudited and not for production. Use a key with
a low spending limit, or stay with a local model. (With a ChatGPT subscription, Codex makes the
connection itself.)

## Tests

```sh
blood test --release --show-output
```

The tests replay the answers recorded from Freefall's own Python code (`fixtures/`, copied from the
original) and compare each one: about 24,000 command lines, 54,000 typed texts and 12,000 lines
through the safety rules, plus templates tried with 17,228 different characters. They pass only with
no difference at all.

`tools/try_session.sh ./actwell` tries a whole session and its automations with a pretend model and
a pretend app. `tools/try_mac_app.sh mac/build/Actwell.app evidence` tries the real Mac app in a
window of its own, and `tools/try_desktop_app.sh evidence desktop/dist/Actwell/Actwell` the one for
Windows and Linux. GitHub runs all of this on macOS, Linux and Windows for every change.

## Layout

- `py/`: text read the way Python reads it, since the original's rules depend on it
- `lines/`: the command lines
- `gate/`: the safety rules
- `model/`: what a model is told, and how it is reached
- `act/`: a command as mouse and keyboard events, and places on the screen
- `agent/`: one task, turn after turn, and the conversation with an app (`agent/app.blood`)
- `auto/`: the automations
- `mac/`: the Mac app
- `desktop/`: the Windows and Linux app
- `tools/fake_model.py`: a pretend model server
- `main.blood`, `serve.blood`: the command line, and one task for an app
