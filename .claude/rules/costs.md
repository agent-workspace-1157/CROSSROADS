# Cheap work

These rules are for every Claude that works on CROSSROADS.

1. **Code does what code can do.** Count, search, compare and change many lines with a command or a short script, and not by hand.
2. **Search before you read.** Then read only the part that you need, and never a whole large file.
3. **Run only the tests that your change touches:** `python tests/run.py B6 T1`. Run the whole suite once before a release, and not after each change.
4. **No subagents without an order** from the person.
5. **Short turns and short answers.** Put commands that do not need each other into one turn. Say what changed, what was tested and what is open.
6. **Never check twice what was checked.** A passed test stays passed until its code changes.
7. **One change is one commit,** with its test and its line in `CHANGELOG.md`.

A cheap way never skips the test of a change. It also never hides a check that did not run.
