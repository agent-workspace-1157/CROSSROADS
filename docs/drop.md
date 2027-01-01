# The commands of the drop

Only for the seat of the game master, on the computer of the owner. **Never name the drop to an agent:** for every other seat, these commands do not exist. Nothing of a drop leaves this computer before its release.

| Command | What it does |
|---|---|
| `drops [--all]` | All drops that are not done or closed, and what is new to you first |
| `drop <id>` | Everything about one, and the places of its files on the disk. It is read then |
| `drop new [file]` | Opens one as the master. Without a file, it makes an empty one for your text. Also: `--topic`, `--file` |
| `drop say <id> "..." [--file ...]` | Writes to the owner in it |
| `drop draft <id> <form> [--change n] [--file ...]` | Adds a draft of a task out of a filled form (`write task` makes the form), or replaces one that is not out. It takes all files of the drop with it, or only those that you name with `--file` |
| `drop close <id> "reason"` | Closes it. Nothing is deleted |
| `drop release <id> [n]` | Makes the tasks. Only when the setting `releaseBy` is `master` |

The setting `releaseBy` is `owner` at the beginning. `set releaseBy master` lets the game master release drafts too.
