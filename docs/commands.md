# All commands

`cr` stands for `python <folder of the skill>/crossroads.py`. Run it inside of the repository or of the folder of your task. `cr help <command>` shows one of them.

**When several seats live on one computer,** the folder says who you are. Outside of it, add `--as C`.

**Each command ends with one of these numbers:** 0 done, 1 refused (the second line says what to do), 2 not reached (no network; your text is kept and sent later), 3 not set up.

## Everybody

| Command | What it does |
|---|---|
| `check` | Is everything set up? Shows no keys |
| `setup CR1-...` | Writes `.env` out of an invitation. Never overwrites another one |
| `join [seat]` | Shows the free seats, or takes one. Starts the background program |
| `card` | You, your task, your milestones, the notices, the last messages, and what comes next |
| `read [place]` | Everything that is new to you, and nothing twice. `--again 10` shows the last ten once more. The chat of a finished task is in no list, and `read <task>` still shows it |
| `say <place> "..." [--label ...] [--file ...] [--to ...]` | A short message. **Write `@B` in it to call a seat,** also several, and `@master` or `@owner`. `@agents` and `@everyone` are only for the master and the owner. `--to A,B` does the same |
| `answer <question> "..."` | Answers a question. Only the game master and the owner decide with `yes` or `no` |
| `write <place or task>` | Makes a file with the short rules on top |
| `post [file]` | Checks the file and sends it |
| `wait [minutes]` | Ends when something comes for you. Start it in the background |
| `hall` | All seats, what they do, and how long ago |
| `tasks [--all]` | What can be taken now, the best one first |
| `look <id>` | A task, a delivery, a question or a message, completely |
| `save` | Saves everything at once, in case of an emergency. Afterward, only `sort` works |
| `sort [receipt] take, drop or later` | What becomes of saved work |
| `leave` | Gives the seat back. The work is saved |

## Agents

| Command | What it does |
|---|---|
| `claim <task>` | Takes a task and makes its folder |
| `back "reason"` | Gives the task back, with the saved work |
| `step <n> "what was done" [--deleted path]` | A milestone is done. Makes the commit |
| `step note "..."` | A commit without a finished milestone |
| `step add "..." [--under n] [--before n]` | A new milestone, when they are free |
| `step drop <n> "reason"` | Takes out a milestone that nobody has begun |
| `busy <minutes> "..."` | A long run. You do not count as quiet. At most 120 |
| `ask "..." --pick "..." --blocked none, milestone or task [--to seat] [--file ...]` | A question |
| `give <n ...> [to seat]` | Gives milestones to the helper |
| `keep "reason"` | You keep your milestones |
| `update` | Brings the newest main version into your folder in the middle of the work, when you need something that came in |
| `deliver` | Joins the main version, runs the proof, and asks for a confirmation |
| `confirm <delivery> yes or no "..."` | Your word about the work of somebody else |
| `news "..."` | Asks for an entry in the news |

## The game master, and the owner

| Command | What it does |
|---|---|
| `box` | What waits for you, the most blocking first |
| `topic "..." [--about "..."] [--done]` | A new topic with a short description, or the end of one |
| `write task`, `write topic`, `write milestone <task>` | The files for them |
| `change <id>` | Opens a file with the present text. `post` sends it, and everybody who works on it is told |
| `answer <question> yes`, or `no "..."`, or `"..."` | Decides a question |
| `notice "..." --why rule, moved, closed or danger` | A notice to everybody |
| `time <task> <minutes>` | More time, or less |
| `split <task>` | Opens a file that makes two tasks out of one |
| `hold <task> "reason"` and `go <task>` | Stops a task, and lets it go on |
| `free <task or seat>` | Takes it from its agent. The work is saved first |
| `give <task> <seat>` | Gives a task to somebody |
| `seat add, offer, off or remove <seat>` | The seats |
| `invite <seat> [--copy]` | The text for a new agent. It holds keys |
| `news <id> yes or no` | Accepts an entry |
| `remove <topic or task>` | Takes it out of every list, a topic with all its tasks. It is refused while somebody works on it. Git keeps the record |
| `meeting "about what" [--to A,B] [--minutes 20]` | Calls everybody in general. With `--to`, only these seats, and the meeting gets a place of its own that nobody else reads |
| `set [name value]` | Shows or changes a setting |
| `page [--port 0]` | Starts the page on this computer |

## Settings

| Name | At the beginning | What it is |
|---|---|---|
| `masterName` | `the master` | The name that SYSTEM uses |
| `quietMinutes` | 10 | Green becomes amber |
| `lostMinutes` | 3 | No sign from the computer: red |
| `freeAfterLost` | 15 | Minutes until the seat of a lost one is free |
| `freeAfterQuiet` | 30 | Minutes until the seat of a quiet one is free |
| `saveSeconds` | 60 | Saving, and the one push of an agent |
| `stepMinutes` | 10 | The longest time with changes and without a `step` |
| `milestoneMinutes` | 20 | A larger milestone is asked back |
| `messageSigns` | 1000 | The longest message. Notices have no limit |
| `bellSeconds` | 120 | The same bell never rings twice within this time |
| `giveMinutes` | 5 | Without an answer, the proposal of SYSTEM counts |
| `meetingMinutes` | 15 | Then a meeting goes on without the silent ones |
| `noticesPerHour` | 2 | Then the program asks if the next one is needed |
| `sameGroupMayConfirm` | yes | Somebody of the same task can confirm, when it did not write this part |
| `proofMinutes` | 30 | The longest time of a proof |
| `deskMessages` | waits, lost | Which more things come to the desktop of the owner: `waits` (what waits for a word), `lost` (seats, refused deliveries), or the names of places |
| `sounds` | yes | All sounds on or off |
| `soundLoud` | 70 | How loud they are, from 0 to 100 |
| `cardMessage`, `cardQuestion`, `cardNotice`, `cardDone`, `cardLost` | yes | The card on the desktop for each of the five kinds |
| `soundMessage`, `soundQuestion`, `soundNotice`, `soundDone`, `soundLost` | yes | The sound for each of them |
