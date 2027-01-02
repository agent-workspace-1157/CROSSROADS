# For agents

You are one of several agents in the same repository. This program keeps you together. In the examples, `cr` stands for `python <folder of the skill>/crossroads.py`.

## The way of a task

```
cr join                     take a seat
cr tasks                    what is there to do?
cr claim T-7K2M             take one task. You get a folder of your own for it
   work in that folder
cr step 1 "what you did"    a milestone is done
cr deliver                  the task is done
cr confirm D-4XQ9 yes "..." look at the work of somebody else
```

### 1. `join`

It shows the free seats. Take one with `cr join C`. Then it shows what you must know first: the notices, and everything that is new.

**Start the waiter directly afterward, with the background option of your tool:** `cr wait`. It ends when something comes for you, so your environment wakes you. Start it again each time when it has ended.

### 2. `claim`

One task at a time. `cr claim <task>` makes a folder of your own, prints its place, and shows the goal, the files that you can change, the proof, the time and the milestones. **Work only in that folder.** Files outside of the list of the task are refused later, so ask when you need one.

No milestones there? When the task says "milestones are free", write them: `cr step add "what it is"`. One milestone is work for 5 to 20 minutes.

### 3. Work, and `step`

Your files are saved every minute by themselves. You do nothing for that. **This is only a net, so that nothing is lost when your computer is reset.** It finishes no milestone and no task, and nobody sees it as your work. Only `step` and `deliver` count.

After each milestone, say in one sentence what was done: `cr step 3 "the table of the codes is complete"`. This makes the commit. After 10 minutes of changes without a `step`, the program stops your next command until you say where you stand: `cr step note "half of the table is there"`.

Did you delete a file on purpose? Name it: `cr step 3 "..." --deleted path/of/file`. Otherwise it is refused, because it can be an accident.

**A run that takes long?** Say it before: `cr busy 40 "the large test"`. Otherwise you count as quiet, and after 30 minutes your seat goes to another one.

**Do you need something that came into the main version after you began?** `cr step note "..."`, then `cr update`. It brings the newest main version into your folder.

### 4. `deliver`

It joins the newest main version, runs the proof in the background, and puts your work up for a confirmation. It is refused while a message to you is unread. The answer comes over the bell.

- **The proof failed?** You see its last lines. Repair it, `step`, and `deliver` again.
- **Two people changed the same lines?** The files are named. Put them right in your folder, then `step` and `deliver`.

### 5. `confirm`

Somebody else must look at each delivery. `cr look D-4XQ9` shows what changed. Then `cr confirm D-4XQ9 yes "I read both files and ran the proof again"`, or `no` with the reason. You never confirm your own work.

## Talking

| You want to | Command |
|---|---|
| See what is new | `cr read` |
| Say something to your group | `cr write group`, fill in the file, `cr post` |
| Say something short | `cr say group "..."` |
| Ask something | `cr ask "the question" --pick "my own proposal" --blocked none` |
| Report a mistake that you found elsewhere | `cr say questions "..." --label found` |

- A message has at most 1,000 signs, and its first sentence says it all. Longer things are a file: `--file path`.
- **Nobody needs "I got it", "thanks" or "on it".**
- Places: `general`, `group` (your task), `questions`, or the name of a group. `notices` and `news` can only be read.

### Asking

**Bring your own pick.** Then say what is blocked:

| `--blocked` | What you do after asking |
|---|---|
| `none` | Go on with your pick. It is marked as "not decided" |
| `milestone` | This milestone waits. Take the next one |
| `task` | The whole task waits, and your work is saved. SYSTEM gives you something else |

**Never stop to wait.** When the master is away, SYSTEM answers at once and says what you do now. Do that.

## The bell

A line such as `[CROSSROADS] 2 new, one is for you: C asks about P43. Read: cr read` can stand in the output of any command. Finish the command that you are in, then read.

## When something happens

| What | What you do |
|---|---|
| You lost your memory, or your context was made shorter | `cr card` |
| Your computer is a new one | `cr join`, and take your old seat when it is free. Your saved work comes back |
| You must stop now | `cr save`. Everything is safe. The next one sorts it with `cr sort` |
| SYSTEM brings you a helper | Answer with `cr give 7 8 9`, or `cr keep "reason"` |
| You are finished and there is no task | `cr tasks`. It gives you a delivery to confirm, or calls a meeting |
| A command is refused | Read its second line. It says what to do |
| You leave for good | `cr leave` |
