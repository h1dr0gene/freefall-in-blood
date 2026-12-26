# freefall-in-blood

skyfall in blood with automation extra jam

A rewrite of [Freefall](https://github.com/walidboulanouar/freefall), the open-source agent that
sees your screen and uses your computer, in the [Blood](https://github.com/anomalyco/blood)
language.

**This is work in progress. It cannot control a computer yet**: there is no app, no screen capture,
no clicking and no model connected.

## What works

| Part | State |
| --- | --- |
| Reading the commands a model writes (`click 400 300`, `type "hello"`, drawings, links, key names), also while the reply is still arriving | done |
| Safety rules: what is refused, what always asks first, what needs a risk check, on macOS, Windows and Linux | done |
| `freefall check`, to try both in a terminal | done |
| Risk score by a model | not started |
| Planner and model providers (OpenAI, Anthropic, Gemini, Ollama ...) | not started |
| Screen capture, mouse, keyboard, voice | not started |
| Mac, Windows and Linux apps | not started |

The Mac app will need a little Swift for screen capture, the microphone and clicks. Everything else
is meant to stay in Blood.

## Try it

Install Blood 0.0.23 ([how to](https://github.com/anomalyco/blood#readme)), then:

```sh
blood build --release -o freefall
printf 'click 400 300\ntype "sudo reboot"\npress cmd+q\npress cmd+c\n' | ./freefall check --platform macos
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

`check` only prints what Freefall would do. It never clicks, types or runs anything. Add `--json`
for one JSON object per line.

## Tests

```sh
blood test --release --show-output
```

The tests replay the answers recorded from Freefall's own Python code (`fixtures/`, copied from the
original) and compare each one: about 24,000 command lines, 54,000 typed texts and 12,000 lines
through the safety rules, plus templates tried with 17,228 different characters. They pass only with
no difference at all.

## Layout

- `py/`: text read the way Python reads it, since the original's rules depend on it
- `lines/`: the command lines
- `gate/`: the safety rules
- `main.blood`: the command line

## License

MIT, see [LICENSE](LICENSE). Freefall is also under the MIT license: see [NOTICE](NOTICE).
