# freefall-in-blood

skyfall in blood with automation extra jam

A rewrite of [Freefall](https://github.com/walidboulanouar/freefall), the open-source agent that
sees your screen and uses your computer, in the [Blood](https://github.com/anomalyco/blood)
language.

**This is work in progress. It cannot control a computer yet**: there is no app, no screen capture
and no clicking. It can show a screenshot to a model and print what it would do.

## What works

| Part | State |
| --- | --- |
| Reading the commands a model writes (`click 400 300`, `type "hello"`, drawings, links, key names), also while the reply is still arriving | done |
| Safety rules: what is refused, what always asks first, what needs a risk check, on macOS, Windows and Linux | done |
| `freefall check`, to try both in a terminal | done |
| Models: Ollama, LM Studio, vLLM and other OpenAI-compatible servers on this computer | done, tried with a pretend server only |
| Models: OpenAI, OpenRouter | written, never tried with the real services |
| `freefall run`, a dry run on a screenshot | first version, simpler than the original's |
| Risk score by a model | not started |
| Anthropic, Gemini and the other providers | not started |
| Screen capture, mouse, keyboard, voice | not started |
| Mac, Windows and Linux apps | not started |

The Mac app will need a little Swift for screen capture, the microphone and clicks. Everything else
is meant to stay in Blood.

## Try it

Install Blood 0.0.23 ([how to](https://github.com/anomalyco/blood#readme)), then:

```sh
blood pkg fetch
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

## Give a task to a model

With [Ollama](https://ollama.com) running and a model that reads pictures:

```sh
./freefall run --provider ollama:qwen2.5vl:7b --image screenshot.png --text "open the settings"
```

It prints each line the model writes, with what Freefall would do. Nothing is executed. Without a
model, `python3 tools/fake_model.py` pretends to be one: use `--provider vllm:test`.

`openai:NAME` and `openrouter:NAME` read their key from `OPENAI_API_KEY` and `OPENROUTER_API_KEY`.
The screenshot is sent to them. Know this before you use a key: the encrypted connection is made by
Blood's own TLS code, which its authors call early, unaudited and not for production. Use a key with
a low spending limit, or stay with a local model.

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
- `model/`: what a model is told, and how it is reached
- `agent/`: one task, turn after turn
- `tools/fake_model.py`: a pretend model server
- `main.blood`: the command line

## License

MIT, see [LICENSE](LICENSE). Freefall is also under the MIT license: see [NOTICE](NOTICE).
