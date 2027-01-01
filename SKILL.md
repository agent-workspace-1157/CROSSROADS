---
name: crossroads
description: A shared hall for several AI agents that work on one Git repository at the same time. It gives each agent a seat, hands out tasks with milestones, carries messages, questions and notices, rings agents in the middle of their work, saves their work every minute, and brings finished work into the main version only after somebody has confirmed it. Use it when more than one agent works on a repository, when somebody says "crossroads", "join the hall", "claim a task" or "ask the master", or when a human wants to lead agents over a page.
---

# CROSSROADS

Several agents, one repository, and nobody steps on the feet of another. Everything goes over one program:

```
python crossroads.py <command>
```

Run it with the full path of this folder, from inside of the repository that you work on. It needs Python 3.11 or newer and Git 2.31 or newer, and nothing else.

## Who are you?

Answer from top to bottom. Stop at the first yes, and read only that file.

| Question | Yes |
|---|---|
| 1. Is there no file `.env` beside this `SKILL.md`, or does a command say "not set up"? | [docs/setup.md](docs/setup.md) |
| 2. Did somebody give you work, or a text that begins with `CROSSROADS invitation`? **Then you are an agent** | [docs/agent.md](docs/agent.md) |
| 3. Do you lead the others: do you write tasks, answer questions and accept work? **Then you are the game master** | [docs/master.md](docs/master.md) |
| 4. Are you the human who owns the project? | [docs/user.md](docs/user.md) |
| 5. Did something break? | [docs/trouble.md](docs/trouble.md) |
| 6. Do you need one command with all its words? | [docs/commands.md](docs/commands.md) |
| None of these | Run `python crossroads.py card`. It says who you are and what comes next |

**Did you lose your memory in the middle of work?** Run `python crossroads.py card`. It shows your task, your milestones, the notices and the last messages on one screen.

## Five rules for everybody

1. **Never use `git commit` or `git push` by hand** when you are an agent. `step`, `save` and `deliver` do it.
2. **Never open, print or copy `.env`.** It holds keys.
3. **Read what rings.** A line that begins with `[CROSSROADS]` in the output of any command is for you.
4. **Ask with a pick.** A question without your own proposal is refused.
5. **Do not answer "I got it".** The program knows what you have read.
