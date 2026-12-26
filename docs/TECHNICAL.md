# How Deskmarshal works

For developers. To use the app, start with the [home page](../README.md).

Deskmarshal is a rewrite of [Freefall](https://github.com/walidboulanouar/freefall) in
[Blood](https://github.com/anomalyco/blood). The commands, the safety rules, the model connections and
the automations are in Blood.

## What works

| Part | State |
| --- | --- |
| Reading the commands a model writes (`click 400 300`, `type "hello"`, drawings, links, key names), also while the reply is still arriving | done |
| Safety rules: what is refused, what always asks first, what needs a risk check, on macOS, Windows and Linux | done |
| `deskmarshal check`, to try both in a terminal | done |
| Models: Ollama, LM Studio, vLLM and other OpenAI-compatible servers on this computer | done, tried with a pretend server only |
| Models: your ChatGPT subscription, through the Codex CLI or app that you installed | done, tried with the real Codex 0.180 against a pretend server |
| Models: OpenAI, OpenRouter | written, never tried with the real services |
| `deskmarshal run`, a dry run on a screenshot | first version, simpler than the original's |
| Mac app (Apple Silicon, macOS 15 or later): screenshots, mouse, keyboard, questions, stop | first version |
| Automations: a session becomes a skill for an agent, or a Blood program, and can be launched again | first version |
| Risk score by a model | not started: what needs one asks you instead |
| Zoom (`inspect`), drawings over the screen, task list, voice | not started |
| Anthropic, Gemini and the other providers | not started |
| Windows and Linux apps (`desktop/`) | first version, X11 only on Linux |

The apps are a little Swift (Mac) or Python (Windows, Linux) around the Blood program: they take the
screenshots, post the events and show the windows. Everything is decided in Blood.

**To install one, see [INSTALL.md](../INSTALL.md).**

## Check a download

The [test version](https://github.com/h1dr0gene/freefall-in-blood/releases/tag/preview) has one
`SHA256SUMS` file per system. It names the commit that the app was built from and the run that tested it,
and the `evidence` file beside it holds what the tests saw. Compare the code that this prints with the one
for your file:

```sh
shasum -a 256 Deskmarshal-Mac.zip             # Mac
sha256sum Deskmarshal-Linux.tar.gz            # Linux
Get-FileHash Deskmarshal-Windows.zip          # Windows, in PowerShell
```

This shows that the file is the published one. It does not replace a signature.

## Build the Mac app

You need a Mac with Apple Silicon and macOS 15 or later, Apple's command line tools
(`xcode-select --install`) and Blood 0.0.23 (`tools/install_blood.sh`). Then:

```sh
mac/bundle.sh
open mac/build/Deskmarshal.app
```

macOS asks for two permissions: Screen Recording and Accessibility. A build without your own signing
identity is a new app for macOS each time, so it asks again after each build.

- **Models.** Choose one in Settings. With a ChatGPT subscription, install Codex, run `codex login`,
  and choose "ChatGPT subscription". Codex runs locked down: no shell, no apps, no MCP servers, a
  read-only sandbox. Deskmarshal never reads your sign-in.
- **Questions.** Each click and each text asks first, unless you turn that off. The risky shortcuts and
  texts in `gate/` ask even then, and the dangerous commands in it are refused. A click has no such rule:
  with the questions off, a click on "Send" or "Delete" runs.
- **Stop.** Esc, or the button on the panel. Everything that is held down is released.
- **Privacy.** Screenshots go to the model you chose. The windows of Deskmarshal and of the password managers
  it knows (`Screen.swift`) are left out of them. Another one, or a password in a web page, is not.

## Build the Windows and Linux app

You need Blood 0.0.23 (`tools/install_blood.sh`, also in Git Bash) and Python 3.12 with Tk. Then:

```sh
desktop/bundle.sh
desktop/dist/Deskmarshal/Deskmarshal
```

It works like the Mac app. Differences: on Linux it needs X11, a key is never saved (you type it
again, or set the variable), and password managers are painted black in the screenshots. On Linux that
also hides what is above them, so minimize yours.

## Automations

At the end of a session, Deskmarshal offers to automate it:

- **With an agent**: a `SKILL.md` with the goal, the steps in words and what was done. A model follows
  it again, looking at the screen, so it copes with windows that moved. Other agents can read it too.
- **With code**: a `main.blood` that gives the same lines again, without a model. It is faster and
  always the same, but blind, and it needs the same display size. Deskmarshal reads its steps, which you
  can edit, and checks every line. If you also change its code, Deskmarshal compiles it (this needs Blood)
  and runs it shut away from your files, the network and other programs, with macOS's `sandbox-exec`
  or `bubblewrap` on Linux. Not on Windows yet.

They are in `~/.deskmarshal/automations`, one folder each, and in the Automations tab, which
launches them. They hold what was typed during the session: read them before you share them.

## Try the safety rules in a terminal

Install Blood 0.0.23 ([how to](https://github.com/anomalyco/blood#readme)), then:

```sh
blood pkg fetch
blood build --release -o deskmarshal
printf 'click 400 300\ntype "sudo reboot"\npress cmd+q\npress cmd+c\n' | ./deskmarshal check --platform macos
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

`check` only prints what Deskmarshal would do. It never clicks, types or runs anything. Add `--json`
for one JSON object per line.

## Give a task to a model

With [Ollama](https://ollama.com) running and a model that reads pictures:

```sh
./deskmarshal run --provider ollama:qwen2.5vl:7b --image screenshot.png --text "open the settings"
```

`--provider chatgpt:default` uses your ChatGPT subscription. It prints each line the model writes, with what Deskmarshal would do. Nothing is executed. Without a
model, `python3 tools/fake_model.py` pretends to be one: use `--provider vllm:test`.

`openai:NAME` and `openrouter:NAME` read their key from `OPENAI_API_KEY` and `OPENROUTER_API_KEY`.
The screenshot is sent to them. Know this before you use a key: the encrypted connection is made by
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

`tools/try_session.sh ./deskmarshal` tries a whole session and its automations with a pretend model and
a pretend app. `tools/try_mac_app.sh mac/build/Deskmarshal.app evidence` tries the real Mac app in a
window of its own, and `tools/try_desktop_app.sh evidence desktop/dist/Deskmarshal/Deskmarshal` the one for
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
