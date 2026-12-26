# For agents that work on or review this repository

The code is in Blood 0.0.23, a new language: read its [guide](https://github.com/anomalyco/blood)
before you call something a mistake. In short: `let` can be changed, `fails { E }` and `needs { S }`
list the errors and the services of a function, `catch` handles errors, parameters are borrowed
unless they say `mut` or `move`, and names are written in full, without imports.

```sh
tools/install_blood.sh && blood pkg fetch
blood check && blood test --release --show-output
blood build --release -o deskmarshal && tools/try_session.sh ./deskmarshal
```

## Code Review Rules

### Nothing runs without the rules

Every line that moves the mouse or types must go through `deskmarshal.gate` first: refused lines never
run, and `ask` lines always ask the user, also in automations. Look for a way around it.

### Nothing stays down, and stop means stop

After a stop, a refusal, a "no" or an error, no more events are posted, and every held key and mouse
button is released. This holds in `agent/`, `mac/` and `desktop/`.

### Ports stay equal to the original

`py/`, `lines/`, `gate/` and `act/` copy the behaviour of Freefall's Python code, also where it is
surprising. The tests compare them with its recorded answers. Do not suggest edits to
`gate/patterns.blood` or `fixtures/`.

### Keys and typed text stay private

A key never reaches a message, a log or a file. Screenshots and the key only go to the server that
the user chose.
