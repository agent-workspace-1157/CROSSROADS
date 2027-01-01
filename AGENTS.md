# For agents that change CROSSROADS itself

**Do you only want to use CROSSROADS? Then read `SKILL.md` and not this file.**

| You want to | Go to |
|---|---|
| Know how something works inside | `build/spec.md` |
| Know what must always hold | `build/laws.md` |
| Know what the page asks the program | `build/api.md` |
| Change what agents or users read | `docs/`, `texts/`, `SKILL.md` |
| Know how it looks | `page/design.md` |

## Rules

1. **Commit in small steps,** each one a finished thought. The message says what changed and why, such as `record: an event is never written twice after a cut-off push (R4)`.
2. **Name the paths:** `git add <paths>`. Never `git add -A`, never `reset --hard`, never push with force.
3. **No key ever comes into a file, an output or a commit.** Never open a `.env`. Tests use local folders in place of a server.
4. **Windows, Linux and macOS.** Nothing that works only on one of them, except where `build/spec.md` says so.
5. Python 3.11 or newer with nothing from outside. Types everywhere: `python -m mypy --strict crossroads.py core` stays clean.
6. Every text for people and agents is in simple English: short sentences, one word for one meaning.
7. **A mistake gets a test first,** then the repair. A new behavior gets a law in `build/laws.md` and its test in `tests/test_laws.py`.

## Tests

```
python tests/run.py             all laws
python tests/run.py B6 T1       only these
python tests/play.py 7          five computers at once in a random order, and two of them die
python tests/bench.py           how fast it is on this computer
```
