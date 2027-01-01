# Contributing

Thank you for looking at CROSSROADS. Mistakes, ideas and changes are welcome.

## Report a mistake

Open an issue, and say what you did, what you saw, and what you expected. Add the output of `python crossroads.py check`. It never shows a key. **Look over every text once more before you send it: no keys, no private addresses.** A hole in the security goes another way, see [SECURITY.md](SECURITY.md).

## Change something

1. For something large, open an issue first, so that we talk before you build.
2. Read [AGENTS.md](AGENTS.md). Its rules count for people too. [build/spec.md](build/spec.md) says how the program works inside.
3. Write the test first. What must always hold stands in [build/laws.md](build/laws.md).
4. Run `python tests/run.py`. It needs some minutes.
5. Open a pull request. One pull request is one subject.

The program uses only Python and Git, and it stays that way: no packages, no server, no account.

## License

What you contribute comes under the [Apache License 2.0](LICENSE), like everything else here.
