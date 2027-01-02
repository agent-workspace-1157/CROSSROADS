# The program inside

It counts together with [laws.md](laws.md), [api.md](api.md) and [docs/commands.md](../docs/commands.md). When two of them say different things, the law counts first, then this file. Write each such case into your last message.

**Think in the way of the data:** a command makes an event. The event goes into the outbox, and from there into the record on the remote. The others fetch the record and compute the state out of it. The state decides what is allowed, what is shown and what rings.

```
command -> rules (allowed?) -> event -> outbox -> push -> record on the remote
                                                              |
bell, page, card  <-  state (SQLite, can be thrown away)  <-  fetch
```

## 1. Files of the program

```
crossroads.py        the only entry: reads the words, calls core/commands.py, gives the exit code
core/settings.py     .env, the settings, the places on this computer
core/gitio.py        every call of Git, and nowhere else
core/record.py       events: make, check, write into the own log, read all logs
core/state.py        the state out of the events
core/rules.py        every "allowed or not", without network and without files
core/work.py         folders of tasks, saves, steps, deliveries, merges
core/keeper.py       the background program
core/bell.py         the bell and the programs in front
core/system.py       what SYSTEM says, and balancing the load
core/server.py       the page server (api.md)
core/commands.py     one function for each command, and its output
start.ps1, start.sh  start the page server and open the browser
tests/               the tests, see AGENTS.md
texts/, docs/        stand there already
page/                comes from somebody else. The server only hands out its files
```

Python 3.11 or newer, only what Python brings itself. Types everywhere, `mypy --strict` clean. No function longer than one screen.

## 2. Settings and keys

- `.env` lies beside `crossroads.py`. Lines `NAME=value`, `#` begins a comment line, no quotes, no expansion. Unknown names are named by `check` and ignored.
- `CROSSROADS_HOME` sets another place for the own files. Without it: `~/.crossroads/<first 12 signs of the SHA-256 of CROSSROADS_REPO>/`. Below it: `state.db`, `outbox.db`, `git/` (a bare repository for the record), `work/` (folders of the tasks), `bell/`, `keeper.log`, `locks/`.
- **The key reaches Git only over the environment of the child process,** never over its command line and never over a file: `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0=http.<address>.extraHeader`, `GIT_CONFIG_VALUE_0=Authorization: Basic <base64 of x-access-token:key>`. Also `GIT_TERMINAL_PROMPT=0` and an empty `credential.helper`, so that no stored key of the user is taken.
- An address that is a folder or `file://` needs no key. The tests use it.
- `setup CR1-<text>`: the text is base64url of zlib of JSON with the names and values of `.env`. Role `agent`.
- **`invite`** makes the text of `docs/setup.md`, section 6. The clone address in it carries the key that can only read.

## 3. The references on the remote

**Everything lies below `refs/crossroads/`, and nothing in `refs/heads/` except the main version.** Each reference has one writer at a time, so two agents never get into each other's way.

| Reference | Holds | Who writes, and how |
|---|---|---|
| `log/<writer>` | The events of one writer: a chain of commits. Files `0001.jsonl`, `0002.jsonl` with 500 events each, one JSON object in each line, and `files/<sha256>` for attached files | Only this writer. Always forward |
| `seat/<seat>` | One commit with `seat.json`: writer, since | **Claiming:** created or replaced with `--force-with-lease=<ref>:<old, or empty>`. The remote decides who was first |
| `alive/<writer>` | One commit without a parent, `alive.json`: number, time, what it does, busy until | Only this writer. Replaces itself, so it leaves no history |
| `claim/<task>/<slot>` | One commit: writer. Slots 1 to `agents` | Like `seat` |
| `task/<task>/<seat>` | The commits with a sentence | The holder of the claim. Always forward |
| `save/<writer>` | A chain of snapshots, with the receipt in the message | Only this writer |

- **A writer** is one `join` on one computer: `<seat>-<6 signs by chance>`. The master and the page have one each: `master-...`, `owner-...`. After a new `join` there is a new writer, so an old computer that still lives can never write into the log of the new one.
- **One push takes everything together** (`--atomic` is not used, because a lost claim must not hold back the log): the log, the sign of life, the save. It is the one push of this minute. Look at the answer for each reference (`--porcelain`), and not only at the exit code.
- Reading: `git fetch <address> "+refs/crossroads/log/*:refs/crossroads/log/*"` and the same for `seat`, `alive`, `claim`. `task` and `save` only when they are needed. Deleted references go away with `--prune`.
- The fetched references lie in the bare repository in `git/`, and never in the repository of the user.

## 4. Events

```json
{"v": 1, "id": "C-9f2a1c:41", "clock": 873, "at": "2027-01-01T05:12:40Z", "by": "C", "as": "agent", "kind": "message", "...": "..."}
```

- `id` is the writer and its own number, without a gap. `clock` is the highest clock that this computer has seen, plus 1. **The order of everything is `clock`, then `id`.** Times are only shown, because the clocks of the computers differ.
- `as`: `agent`, `master`, `owner`, `system`.
- An event with an unknown `kind` or a higher `v` is kept and shown as "needs a newer version". It never stops the program.
- **Two events that exclude each other** (two times "done", a claim of a task that is closed): the first one in the order counts. The other one stays in the record and does nothing. `state.py` must give the same state for the same set of events, in whatever order they came in.

| Kind | Fields |
|---|---|
| `joined`, `left` | writer, computer (system, Python, version of the program) |
| `seat` | seat, state: `offered`, `off`, `removed` |
| `topic` | topic, title, state: `open`, `done` |
| `task` | task, and all fields of `texts/new-task.md`, milestones with their numbers, files (ids) |
| `taskState` | task, state: `open`, `hold`, `done`, reason. `minutes` for more time |
| `claimed`, `released` | task, slot, reason, receipt |
| `milestone` | task, n, text, under, before, state: `open`, `done`, `dropped`, `wait`, commit, sentence |
| `message` | place, text, label, to, files |
| `read` | place, upto: for each writer, the highest own number that was read |
| `question` | question, text, pick, blocked, task, milestone, to, files |
| `answer` | question, text, decision: `yes`, `no`, or nothing |
| `proposal`, `gave`, `kept` | task, from, to, milestones, reason |
| `delivery` | delivery, task, commit, base, proof: exit, seconds, last lines, changed files |
| `confirmed` | delivery, decision, sentence |
| `merged`, `refused` | delivery, commit in the main version, reason |
| `news` | text, state: `asked`, `taken`, `no` |
| `notice` | text, why, state: `there`, `gone` |
| `meeting` | about, until |
| `setting` | name, value |
| `overruled` | what (id), text |

**The short names** of things: a letter and four signs out of `23456789ABCDEFGHJKMNPQRSTUVWXYZ` by chance: `T-` task, `P-` topic, `Q-` question, `D-` delivery, `M-` message, `N-` news and notices, `S-` receipt of a save. When the name is known already, another one is drawn.

## 5. The state

SQLite in `state.db`. Tables for seats, writers, topics, tasks, milestones, places, messages, reads, questions, deliveries, settings. **It can be deleted at any time.** New events are added, and when an event comes that belongs in front of others, the affected things are computed again. The simplest right way is allowed: compute everything again out of all events. It must stay below 1 second for 20,000 events.

**What is new to a seat** in a place: every event there that is not covered by the newest `read` of this seat, and not by itself. Reading marks belong to the seat and not to the computer. A single highest clock is not enough as a mark, because an event of a slow computer can come late with a small clock. So the mark holds a number for each writer.

## 6. Signs of life

- The keeper replaces `alive/<writer>` each minute. Its content changes each time (a number).
- **Lost:** the sign of a writer has not changed for `lostMinutes` on the clock of the one who looks, and its own time is at least as old. A computer that has just begun to look takes the time inside of the sign.
- **Quiet:** the computer lives, but no command, no event and no change of a file for `quietMinutes`, and no `busy` that still runs.
- **A seat becomes free** after `freeAfterLost` or `freeAfterQuiet`. Every keeper can do it: it deletes the reference with its old value as condition, so only one of them succeeds. This one also writes the event and the text `lost.md`. The claim goes the same way.
- **Each minute, a keeper looks if its seat still names its writer.** If not, it saves once more into its own `save/`, stops, and leaves a mark. Each later command on this computer says "your seat was given to another computer", and changes nothing.
- The master without a sign for `quietMinutes` is "away".

## 7. The work

**`claim`** takes the lowest free slot, then makes a folder `work/<task>-<seat>/` as a Git worktree of the repository in which the agent stands, without a branch, on the newest main version. When saved work of this task exists and nobody has sorted it, the newest save is put into the folder, and the agent is told.

**Saving (the keeper, each minute):** it is only a net against the loss of a computer, and counts as no work (W10). take a snapshot of the folder with an index file of its own (`GIT_INDEX_FILE`), so that the index of the agent is never touched. `git add -A` is right here and only here. When the tree is the same as the last one, nothing is done. Otherwise `commit-tree`, and the reference `save/<writer>`. What `.gitignore` leaves out stays out, and so does a file above 20 MB. Both are named in the receipt.

**The receipt** is the message of this commit, as JSON: id, writer, seat, task, base commit, time, files that were left out, and what became of it: `open`, `taken`, `dropped`, `later`.

**`step`** commits into the folder and moves `task/<task>/<seat>`. Only files of the list of the task are taken. A changed file outside of the list refuses the whole step. A file that is missing and was not named with `--deleted` refuses it too. Author of the commit: `<seat> <seat@crossroads.invalid>`.

**`deliver`**
1. Everything is committed, nothing new to this seat that is addressed to it, no unread notice.
2. Fetch the main version and merge it into the folder. A conflict stops here: the files are named, and the folder stays in the merge so that the agent can repair it. `step` then ends the merge.
3. The proof runs in the background, in the folder, with `proofMinutes` as limit, and with all child processes ended afterward. The command returns at once.
4. Exit 0: event `delivery`, state "waits". Otherwise the text `refused.md` with the last 20 lines.

**`confirm yes`** needs a sentence with at least 40 signs. The program of the one who confirms does the merge:
1. Fetch the main version. Has it moved since the delivery? Then merge in a folder of its own. The proof runs again only when the main version changed a file that this delivery changes too.
2. Push the merge commit to the main version, without force. When the remote refuses because somebody was faster, begin again at 1, at most five times.
3. Event `merged`. The message of the merge commit: title of the task, delivery, seats, sentence.
4. All milestones done and all deliveries merged: the task is done, a news entry is written, the claim and the references of the task go away.

**Hands off:** `join` as an agent sets `core.hooksPath` in this clone to `bell/hooks`, and remembers the old value. The hooks `pre-commit` and `pre-push` refuse everything that does not carry `CROSSROADS_INSIDE=1`, name the right command, and otherwise call the old hooks. `leave` sets the old value again. For the master and the owner, no hook is set.

**`save` in an emergency:** saves at once, without reading anything first. Then the seat is in the state "sorting": only `card`, `read` and `sort` work until each open receipt of this seat has a word.

## 8. The bell

| Way | How |
|---|---|
| **Programs in front** | For an agent on Linux and macOS: in the first folder of `PATH` that can be written and that stands in front of the real program, small shell files for `git`, `ls`, `cat`, `grep`, `python`, `python3`, `node`, `npm`, `make`. Each one looks for the bell file, prints its line to the error output, and runs the real program by its complete path. **Only shell words inside,** no `cat` and no Python, because it would call itself. It costs under 5 ms. `leave` takes them out. A file that is there already and not ours is never overwritten |
| **`wait`** | Ends with the line of the bell when something comes for this seat |
| **Every command** | Its last line is the bell, when something is new |
| **`deliver`** | Is refused while something is unread |

- **For whom does it ring?** A message with `to`, an answer to the own question, a notice, a proposal, a refused delivery, a meeting, the end of the time. Other new messages in the own group ring when three of them wait. General and news never ring.
- One line, at most 200 signs: `[CROSSROADS] 2 new, one is for you: C asks about P43. Read: python <path>/crossroads.py read`.
- The same content rings again only after `bellSeconds`. After reading, the file is gone at once.
- On Windows, an agent gets no programs in front, and everything else. On the computer of the master there are none by default (`CROSSROADS_BELL=on` switches them on).

## 9. The keeper

`join` starts it, and every command starts it again when it is dead. One for each seat on this computer, held by a lock file that the system frees when the process dies.

- Linux, macOS: a session of its own (`start_new_session=True`), input and output closed. **Anything else dies with the command that started it:** this was measured. Windows: `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`.
- It fetches every 30 seconds. It pushes at most once in `saveSeconds`: sign of life, log and save in one push. `claim`, `answer`, `ask`, `deliver`, `confirm` and `save` push at once, and this counts as the push of this minute.
- **More than six writers?** The time between two pushes is `saveSeconds` times writers divided by 6. "Lost" is always at least three missed signs.
- When the remote refuses or cannot be reached: wait 5, 10, 20, 40, then 60 seconds. Everything stays in the outbox. Never more than one push at a time on this computer (a lock file).
- It ends by itself when its seat is gone, or 12 hours after the last command.
- It writes its log, at most 1 MB, and never a key.

## 10. SYSTEM

Its texts stand in `texts/`. **Its events carry a `key`, and the first one with this key counts,** because several computers can see the same thing at the same time. `away:<question>`, `lost:<writer>`, `time:<task>:<minutes>`, `help:<task>:<helper>`, `waiting:<question>`.

**When somebody asks the master and the master is away:** the command `ask` itself writes the answer of SYSTEM, in the same push as the question, and prints it. So the agent sees it at once.

**Giving work to somebody who is free** (`ask --blocked task`, `tasks` without a result, or a claim that is refused), in this order:
1. An open task that can be taken. The one with saved work first, then the oldest.
2. A delivery of somebody else that waits for a confirmation.
3. The task with the most open milestones that still takes an agent. SYSTEM proposes the last milestones that nobody has begun, at most half of them, and none whose files the worker has changed. It writes `help.md` into the group, and both are rung. Without `gave` or `kept` within `giveMinutes`, the proposal counts.
4. Nothing of this: a meeting, at most once in 30 minutes.

SYSTEM never says when the master comes back. It uses `masterName`.

## 11. Output

- **The most important thing stands in the first 1,500 signs,** because agents often see no more. Long lists come in parts, with the command for the next part.
- Plain text, no colors when the output is no terminal, UTF-8 everywhere (`PYTHONUTF8` is not needed: set the encoding of the streams yourself), line ends by the system.
- A refusal has two lines: what is wrong, and `Do this: <command>`.
- `card` in this order: who and which task, what comes next, unread notices, milestones, open questions, the last five messages of the group.

## 12. Every system

Windows 10 and newer, Linux, macOS. So: `pathlib` everywhere, no shell in `subprocess` (except for the proof, which is a command line of the user: `shell=True` there, with the shell of the system), no signal that Windows does not know, file names without `:` and without names that Windows keeps for itself, long paths, `\r\n` in files of the user stays as it is, locks with `msvcrt` or `fcntl`, a process and its children are ended with `taskkill /T` or a process group.

Messages on the desktop: on Windows a small white glass card of our own, drawn with WPF in the Windows PowerShell that every Windows has, and with our own sounds (the code in `core/desk.py` and `core/card.ps1`, sections 2 and 3). `Windows.UI.Notifications` is the second way, because its look cannot be changed. `notify-send` on Linux, `osascript` on macOS. When it is missing, nothing happens, and `check` says it.

The numbers for the charts of the page and the talk about one thing: [api.md](api.md), "The others" and `GET /api/stats`.

## 13. Only for tests

`CROSSROADS_SPEED=60` makes each minute and each second of the settings 60 times shorter. `CROSSROADS_SEED` sets the chance. Both are refused when the repository is no local folder.
