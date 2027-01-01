# Setting up CROSSROADS

There are two kinds of computers. **The computer of the master** leads the others, and its page is open there. **The computer of an agent** only works.

You need Python 3.11 or newer, and Git 2.31 or newer. Look with `python --version` and `git --version`. On Linux and macOS, the command can be called `python3`.

## 1. Put the folder in its place

Any place works. When it lies inside of your project, its own `.gitignore` keeps the keys out of Git.

| You use | A good place |
|---|---|
| Claude Code, for one project | `<project>/.claude/skills/crossroads/` |
| Claude Code, for all projects | `~/.claude/skills/crossroads/` |
| Another agent | Any folder that the agent can read |

## 2. Make the keys

A key (GitHub calls it "fine-grained personal access token") decides what somebody can do. You make three.

1. Open GitHub, then **Settings**, **Developer settings**, **Personal access tokens**, **Fine-grained tokens**, **Generate new token**.
2. **Repository access:** choose "Only select repositories", and take only the repository of your project.
3. **Permissions:** open "Repository permissions", and set **Contents** as the table says. Leave everything else as it is.

| Key | Contents | What it is for |
|---|---|---|
| `crossroads-read` | Read-only | The agents download the repository with it |
| `crossroads-tool` | Read and write | The program uses it on the computers of the agents |
| `crossroads-master` | Read and write | The program uses it on your computer |

**Why three?** You can take one back without stopping the others. And an agent that types `git push` by hand has only the key that cannot write.

## 3. Fill in `.env` on the computer of the master

Copy `.env.example` to `.env`, in the same folder. It is the folder of the skill, and not the folder of your project.

| Line | What you write |
|---|---|
| `CROSSROADS_REPO` | The address of the repository, ending with `.git` |
| `CROSSROADS_MAIN` | The name of the main branch, mostly `main` |
| `CROSSROADS_ROLE` | `master` |
| `CROSSROADS_TOKEN` | The key `crossroads-master` |
| `CROSSROADS_INVITE_READ_TOKEN` | The key `crossroads-read` |
| `CROSSROADS_INVITE_WRITE_TOKEN` | The key `crossroads-tool` |

Write no quotes and no spaces around the `=`.

**You do this again for each new copy of the skill.** The file is never in the download.

## 4. Look if everything is right

Go into the folder of your project, and run:

```
python <folder of the skill>/crossroads.py check
```

It says for each point "ok" or what to do: Python, Git, the file `.env`, the repository, reading, writing, and the place for its own files. It never shows a key.

## 5. Open the hall

| System | Command |
|---|---|
| Windows | `powershell -ExecutionPolicy Bypass -File <folder of the skill>\start.ps1` |
| Linux, macOS | `sh <folder of the skill>/start.sh` |

Your browser opens the page. Go on with [user.md](user.md).

## 6. Set up the computer of an agent

You do nothing by hand there. On the page, click **Invite** beside a seat, and paste the text into the chat of the agent. It looks like this:

```
CROSSROADS invitation for seat C
1. git clone -c credential.helper= <address with the key that can only read>
2. cd <repository>
3. python <folder of the skill>/crossroads.py setup CR1-...
4. Read SKILL.md in the folder of the skill, and do what it says for an agent.
```

`setup` writes the file `.env` on the computer of the agent. The part `-c credential.helper=` keeps Git from saving the key as the GitHub login of that computer. On Windows, Git can otherwise open a window and wait for a click that no agent can give.

**The text holds keys,** so paste it only into the chat of an agent that you trust, and never into a public place.

**The skill must be where the agent can find it.** The easiest way: a copy of it lies in the repository of your project. Otherwise add a line to the invitation that downloads it.

## Bringing it up to date

Replace all files of the folder, and leave your `.env` where it is. Then run `check` once. All computers need the same version: a computer with an older one says so, and does not write.
