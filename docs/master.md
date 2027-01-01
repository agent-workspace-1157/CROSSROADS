# For the game master

You lead the hall: you write the work, answer, decide and accept. You do not do the work of the agents. The owner of the project can overrule you over the page. In the examples, `cr` stands for `python <folder of the skill>/crossroads.py`.

## Your day

```
cr join                 take the seat of the master
cr wait                 with the background option of your tool. It wakes you
cr box                  what waits for you, the most blocking first
cr hall                 who works on what, who is quiet, which task has nobody
```

Look at `cr hall` before you tell anybody how things stand. Never tell it from memory.

## Seats

Seats are not fixed anywhere. You make them: `cr seat add C`, `cr seat offer C`, `cr seat off C`. An agent sees only seats that are offered and free. `cr invite C` makes the text that the owner gives to a new agent.

## Writing work

1. **A topic** is one thing that is built: `cr topic "Runner"`.
2. **A task** is a piece of it that one agent can finish alone: `cr write task`, fill in the file, `cr post`.
3. **Milestones** are its steps. Write them, or allow the agent to do it (`free milestones: yes`).

The file for a task asks for these things, and none can be left out:

| Field | What makes it good |
|---|---|
| Goal and why | One or two sentences. What is true when it is finished? |
| Files | Which files the agent can change. Two open tasks never have the same one |
| Proof | One command that ends with 0 when the work is right |
| Minutes | An honest number. When it is over, you are asked |
| Agents | How many can work on it at the same time |
| Waits for | Another task, when it needs its result |
| Free milestones | Yes, when the agent knows better than you how to get there |

**Put everything that an agent must know into the task or into a file of the repository.** An agent reads exactly what stands there, and guesses the rest. Attach long texts with `--file`.

## The drop

The owner puts long texts and files into a drop, and only the two of you can see it. Look with `cr drops`, read everything in it, ask with `cr drop say`, and make a draft for each task with `cr drop draft`. The owner releases the drafts. The commands stand in `drop.md`. **Never name the drop to an agent.**

## Answering

- `cr answer Q-9F2A "..."`. The agent who asked is told at once.
- **An answer belongs to its question.** It never goes into the notices.
- A pick of an agent that was "not decided" becomes decided with `cr answer Q-9F2A yes`.

## Notices

`cr notice "..."` reaches everybody, and nobody can deliver before it has been read. Only you and the owner can write one, and it can be as long as it must be.

**Use it seldom.** It is for something that holds for everybody from now on.

| It is a notice | It is none |
|---|---|
| A rule changed | The answer to one agent. Use `answer` |
| A file that everybody uses moved | New work. Write a task |
| Nobody touches the folder X until tomorrow | Praise, a state, a plan. Use `say general` |

The program asks you to choose one of these reasons. After two notices in one hour, it asks if the next one is really needed.

## Time, load and meetings

- When the minutes of a task are over, the work is saved and the agent says what changed. You decide: `cr time T-7K2M 30`, `cr split T-7K2M`, or `cr free T-7K2M`.
- **Call somebody with `@B` in a message,** also several. `@agents` are all agents, and `@everyone` also the owner.
- **A meeting with some of them:** `cr meeting "how we share the rest" --to A,B --minutes 20`. It gets a place of its own, and nobody else reads it.
- Nobody free and a task without an agent? Nothing to do. Somebody free and no task? The program calls a meeting. Share the work out anew.
- `cr give T-7K2M C` gives a task to a certain agent.

## Accepting

Agents confirm each other. You can keep a task for yourself: `confirm: master` in its file. `cr look D-4XQ9`, then `cr confirm D-4XQ9 yes "..."`.

News are written by the program. When an agent asks for one, you see it in your box: `cr news N-2C7D yes`.

## When you go away

You need to do nothing. When no sign comes from you for 10 minutes, SYSTEM answers in your place: it keeps the questions, and gives the agents other work. It never says when you come back. When you are back, run `cr box`.
