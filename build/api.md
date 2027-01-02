# The door between the program and the page

The page is written by somebody else at the same time. So this file counts exactly: names, kinds and codes.

- `crossroads.py page` starts the server on `127.0.0.1` with a free port, and opens `http://127.0.0.1:<port>/#key=<32 signs by chance>`. `start.ps1` and `start.sh` call it.
- The page sends the key in the head `X-Crossroads-Key` with each request. For the stream and for files, it stands in the address: `?key=`.
- `GET /` and `GET /page/...` give the files of `page/` (without the key, because they hold no secret). Everything below `/api/` needs the key.
- All answers are JSON in UTF-8: `{"ok": true, ...}`, or `{"ok": false, "why": "...", "do": "..."}` with the code 400 (refused), 403 (key), 404 (unknown) or 503 (remote not reached, text kept).

## Reading

### `GET /api/state`

Everything for the first picture, without the texts of the messages:

```json
{
  "ok": true, "clock": 873, "version": "1.0.0", "now": "2027-01-01T05:12:40Z",
  "me": {"by": "owner", "project": "my-repository", "main": "main", "mainCommit": "4303f1083"},
  "online": {"reached": true, "last": "2027-01-01T05:12:31Z", "waiting": 0},
  "master": {"seat": "master", "name": "the master", "state": "working", "last": "2027-01-01T05:10:02Z", "away": false},
  "seats": [
    {"seat": "C", "state": "working", "offered": true, "since": "...", "last": "...", "busyUntil": null, "busyWith": null,
     "task": "T-7K2M", "doing": "step 3: the table of the codes", "computer": "Linux", "unread": 2, "savedAt": "..."}
  ],
  "topics": [
    {"topic": "P-3XQ8", "title": "Runner", "state": "open", "about": "Runs the program of a user, line by line",
     "tasks": [
       {"task": "T-7K2M", "title": "...", "goal": "...", "state": "open", "agents": 1, "seats": ["C"], "files": ["src/a.py"], "proof": "python -m unittest",
        "minutes": 60, "usedMinutes": 22, "waitsFor": null, "freeMilestones": true, "confirm": "agents", "saved": ["S-9QF2"], "place": "T-7K2M",
        "attached": [{"file": "<sha256>", "name": "order.md", "size": 5120}],
        "milestones": [{"n": "3", "under": null, "text": "...", "state": "open", "by": null, "at": null, "sentence": null, "commit": null, "children": []}]}
     ]}
  ],
  "places": [{"place": "general", "title": "General", "kind": "general", "unread": 4, "lastClock": 870, "last": "...", "finished": false}],
  "questions": [{"question": "Q-9F2A", "by": "C", "to": "master", "text": "...", "pick": "...", "blocked": "task", "task": "T-7K2M", "milestone": null, "at": "...", "state": "open", "answers": []}],
  "deliveries": [{"delivery": "D-4XQ9", "task": "T-7K2M", "by": "C", "state": "waits", "at": "...", "proof": {"exit": 0, "seconds": 12.4, "last": "..."}, "files": [{"file": "src/a.py", "plus": 12, "minus": 3}], "confirmed": []}],
  "news": [{"id": "N-2C7D", "text": "...", "state": "asked", "by": "C", "at": "..."}],
  "box": [{"what": "question", "id": "Q-9F2A", "weight": 3, "first": "..."}],
  "drops": {"unread": 1, "ready": 2},
  "settings": {"quietMinutes": 10}
}
```

| Field | Values |
|---|---|
| `seats[].state` | `working`, `quiet`, `lost`, `free`, `off`, `sorting` |
| `places[].kind` | `notices`, `news`, `general`, `questions`, `group`, `meeting`. A meeting also has `with` and `until`. `finished` is true for the group of a task that is done: the page shows it only below "Finished" |
| `tasks[].state` | `open`, `hold`, `done` |
| `milestones[].state` | `open`, `done`, `dropped`, `wait` |
| `deliveries[].state` | `proving`, `waits`, `merging`, `merged`, `refused` |
| `questions[].state` | `open`, `answered`, `decided` |
| `box[].weight` | 3 a whole task is blocked, 2 a milestone, 1 nothing |

### The others

| Request | Answer |
|---|---|
| `GET /api/place/<place>?before=<clock>&limit=50` | `{"ok": true, "messages": [...], "more": true}`, the newest last. A message: `{"id", "clock", "at", "by", "as", "kind": "message", "text", "label", "to", "files", "about"}`. `kind` is also `answer`, `proposal`, `notice`, `news`, `system` |
| `GET /api/thing/<short name>` | One task, question or delivery, completely |
| `GET /api/diff/<delivery>?file=<path>` | `{"ok": true, "text": "<unified diff>"}`, at most 500,000 signs, with `"cut": true` when it was longer |
| `GET /api/file/<sha256>?name=<name>&key=` | The attached file, always as a download |
| `GET /api/about/<topic, task or milestone>?before=<clock>&limit=50` | The same form as `/api/place/`: the talk about one thing and about everything below it. A milestone is written as `T-7K2M/3` |
| `GET /api/stats?from=<time>&to=<time>&topic=&task=&seat=` | All numbers for the charts, see below. Every filter can be left out |
| `GET /api/search?q=<words>&by=<seat, master, owner or SYSTEM>&limit=60` | `{"ok": true, "found": [{"kind", "id", "title", "text", "by", "at", "place"}]}`, the newest first. `kind` is `message`, `task`, `topic`, `milestone`, `question`, `delivery` or `seat`. `text` has up to 200 signs around the first hit. `by` is null for tasks and topics, and `at` is null for topics. Drops are not in it |
| `GET /api/phones` | Only on the computer: `{"ok": true, "on": false, "address": "http://192.168.0.5:4319/" or null, "phones": [{"id", "name", "since", "last"}]}` |
| `GET /api/drops` | `{"ok": true, "drops": [{"id", "by", "at", "last", "text": "<the first 300 signs>", "topic", "state", "files": 2, "notes": 3, "unread": true, "drafts": [{"n", "title", "state", "task"}]}]}`, the newest `last` first |
| `GET /api/drop/<id>` | `{"ok": true, "id", "by", "at", "last", "text", "topic", "state", "closed": "<the reason, or null>", "files": [{"file", "name", "size"}], "notes": [{"by", "at", "text", "files"}], "drafts": [{"n", "state", "reason", "task", "by", "at", "title", "topic", "goal", "files", "proof", "minutes", "agents", "waitsFor", "freeMilestones", "confirm", "milestones": ["..."], "attached": [...]}]}`. It is read then |
| `GET /api/stream?key=` | Server-sent events. `event: change`, `data: {"clock": 874, "what": ["seats", "place:general"]}`. A `: ping` line every 15 seconds. The page then asks for what it needs |

### `GET /api/stats`

```json
{
  "ok": true, "from": "...", "to": "...",
  "totals": {"commits": 0, "saves": 0, "plus": 0, "minus": 0, "files": 0, "tasksDone": 0, "milestonesDone": 0, "messages": 0, "questions": 0},
  "hours": [{"hour": "2027-01-01T05:00:00Z", "seat": "C", "topic": "P-3XQ8", "task": "T-7K2M", "commits": 1, "plus": 12, "minus": 3, "messages": 2, "milestones": 1}],
  "tasks": [{"task": "T-7K2M", "title": "...", "topic": "P-3XQ8", "state": "open", "planned": 60, "used": 22, "made": "...", "claimed": "...", "done": null,
             "commits": 4, "plus": 80, "minus": 12, "milestones": 9, "milestonesDone": ["..."], "deliveries": 2, "sentBack": 1}],
  "seats": [{"seat": "C", "spans": [{"state": "working", "from": "...", "to": "..."}]}],
  "questions": [{"question": "Q-9F2A", "by": "C", "at": "...", "answered": "..."}],
  "deliveries": [{"delivery": "D-4XQ9", "task": "T-7K2M", "by": "C", "at": "...", "state": "merged", "decided": "...", "proofSeconds": 12.4}],
  "files": [{"file": "src/a.py", "plus": 40, "minus": 8, "commits": 3}]
}
```

| Field | What counts |
|---|---|
| `commits` | Each commit once, also after it was merged. Merge commits do not count. A commit from outside of CROSSROADS has `seat` and `task` as `null` |
| `saves` | The automatic saves. Their lines are in no other number |
| `tasks[].milestonesDone` | The time of each one, the oldest first |
| `tasks[].sentBack` | Deliveries whose proof was right, and which were not taken afterward |
| `seats[].spans` | Only `working`: recorded signs (events, steps, saves) that are not further from each other than `quietMinutes`. What was not recorded is left out |
| `files` | The 100 that changed the most |

### What rings

The stream also brings `event: ring`, `data: {"id", "kind", "title", "text", "place", "state", "sound": true, "loud": 70}`. `kind` is `message`, `question`, `notice`, `done` or `lost`. **The page plays `page/sounds/<kind>.wav` with the loudness `loud` (0 to 100) when `sound` is true.** One thing rings once: the program gives it to the page that was opened last when the page is seen, and otherwise to a card on the desktop.

`POST /api/seen` with `{"seen": true}` every 20 seconds while the page is seen, and `{"seen": false}` when it is hidden. After 45 seconds without a word, it counts as hidden. A press on a card opens the page with `&at=<place>` behind the key in the address, such as `#key=...&at=Q-9F2A`.

## Doing

`POST /api/do` with `{"command": "...", ...}`. The answer is `{"ok": true, "id": "<short name, when there is one>", "text": "<what the command would print>"}`.

| `command` | Further fields |
|---|---|
| `say` | `place`, `text`, `label`, `to`, `files`, `about`. With `about` (a topic, a task, or a milestone such as `T-7K2M/3`), no `place` is needed: the message stands in the group of the task, and for a topic in `general` |
| `answer` | `question`, `text`, `decision` (`yes`, `no`, null) |
| `notice` | `text`, `why` (`rule`, `moved`, `closed`, `danger`), `sure` |
| `topic` | `title`, `about` (at most 160 signs, can be empty), `topic` and `state` to change one |
| `task` | all fields of a task as in `state`, `topic`, `milestones` as a list of texts. With `task`, it changes one |
| `milestone` | `task`, `n`, `text`, `under`, `before`, `drop` |
| `time` | `task`, `minutes` |
| `hold`, `go` | `task`, `reason` |
| `free` | `task` or `seat` |
| `give` | `task`, `seat` |
| `seat` | `seat`, `state` (`offered`, `off`, `removed`) |
| `invite` | `seat`. The answer has `"invitation"`. The page puts it into the clipboard and never shows it |
| `confirm` | `delivery`, `decision`, `sentence` |
| `back` | `delivery`, `reason` |
| `news` | `id`, `decision` |
| `overrule` | `what`, `text` |
| `remove` | `what`: a topic or a task. 400 while somebody works on it, or while a delivery of it waits |
| `meeting` | `about`, `to` (a list: seats, `master`, `agents`, `everyone`), `minutes`. With some seats, the answer has the `id` of the new place, such as `G-AA4K` |
| `set` | `name`, `value` |
| `read` | `place` |

### The phone

`POST /api/do` on the computer only (a phone gets 403): `phone` with `on`, and `phoneOff` with `id`, answer like `GET /api/phones` with a `text`. `phoneCode` answers `{"ok": true, "code": "482913", "until": "..."}`.

`POST /api/pair` with `{"code", "name"}`, only at the address for the phone and without a key: `{"ok": true, "key": "..."}`, or 403. The phone then uses this key as the page on the computer uses its own.

### The drop

Only for the owner here, and for the master on its command line. Nothing of it leaves this computer before its release.

| `command` | Further fields |
|---|---|
| `drop` | `text`, `files`, `topic`. Answers with the `id` |
| `dropSay` | `id`, `text`, `files` |
| `dropDraft` | `id`, `n`, and the fields that the owner changed. A draft that came back is a `draft` again |
| `dropRelease` | `id`, `n`. Without `n`, all that are `draft`, in their order. **When one is refused, the code is 400,** `why` names it, and also the tasks that were made before it. The refused one stays a `draft` with its `reason` |
| `dropBack` | `id`, `n`, `reason` |
| `dropClose` | `id`, `reason` |

- The state of a drop is `new`, `talk`, `ready`, `out`, `done` or `closed`. The state of a draft is `draft`, `back` or `out`, and its `task` is null until it is `out`.
- In `milestones`, two spaces in front of a line make it a step of the one above.
- `POST /api/upload?name=<name>&for=drop` keeps the file on this computer. `files` takes its id. `GET /api/file/...` finds it too.

`POST /api/upload?name=<name>` with the bytes of a file (at most 20 MB) gives `{"ok": true, "file": "<sha256>", "name": "...", "size": 1}`. Its id then goes into `files`.
