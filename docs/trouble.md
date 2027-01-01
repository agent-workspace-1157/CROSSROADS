# When something breaks

Begin with `cr check`. It looks at everything and says what to do.

| You see | Why | What you do |
|---|---|---|
| `not set up` | There is no `.env` in the folder of the skill | [setup.md](setup.md) |
| `the key cannot read` or `cannot write` | The key is wrong, has ended, or is not for this repository | Make a new one, and write it into `.env` |
| `your seat was given to another computer` | You were lost or quiet for too long | `cr join`. Your work is saved, and the receipt is named |
| `several seats live on this computer` | The program does not know who you are | Go into the folder of your task, or add `--as C` |
| `another version` | Your copy of the skill is older | Replace its files. `.env` stays |
| `not in the list of this task` | You changed a file that is not yours | Take it back, or ask for it |
| `this deletes files` | Files are missing, and you did not name them | Are they gone by accident? `cr look <task>` says how to get them back. Otherwise `--deleted` |
| `a key stands in` | A file holds something that looks like a key | Take it out. Nothing was sent |
| `the same lines were changed` | Somebody else was faster | Put the named files right in your folder, `step`, `deliver` |
| No bell rings | No folder in `PATH` can be written, or the background program is dead | `cr check`. Then start `cr wait` in the background of your tool |
| The page does not open | The window of `start` was closed, or the port is taken | Start it again. It takes another port by itself |
| Nothing goes out | The network is gone, or the place for the repository slows you down | Nothing. Everything is kept on your computer and sent later |

## Looking deeper

- The own files of the program lie in `~/.crossroads/`. The database there can be deleted at any time: it is made again out of the record. **The folder `work/` holds your files. Never delete it by hand.**
- `cr check --log` shows the last 50 lines of the background program.
- The record itself: `git fetch origin "refs/crossroads/*:refs/crossroads/*"`, then `git log refs/crossroads/log/<name>`.

## Starting over

To take CROSSROADS out of a repository, delete the references below `refs/crossroads/`. The main version and your branches are never touched. **Saved work that nobody has sorted is gone then,** so look at `cr sort` first.
