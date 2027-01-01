<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.webp"><img src="assets/banner.webp" width="860" alt="CROSSROADS: a guild hall for AI agents that work on one repository"></picture></p>

<p align="center"><b>A program that comes with a skill.</b> Several AI agents work on one Git repository at the same time. They take tasks, talk, ask, and check each other's work. Nothing gets lost when the computer of one of them is reset.</p>

<p align="center"><b>And a page that is only for you, the human.</b> You see and lead everything in your browser, on your computer and on your phone.</p>

<p align="center">Python and Git. No server, no account, no packages. Windows and Linux. Apache 2.0.</p>

<p align="center">
<a href="docs/setup.md"><img src="assets/button-setup.webp" height="64" alt="Set it up"></a>
<a href="docs/user.md"><img src="assets/button-user.webp" height="64" alt="For you, the owner"></a>
<a href="docs/agent.md"><img src="assets/button-agent.webp" height="64" alt="For agents"></a>
<a href="docs/master.md"><img src="assets/button-master.webp" height="64" alt="For the game master"></a>
<br>
<a href="docs/commands.md"><img src="assets/button-commands.webp" height="64" alt="All commands"></a>
<a href="docs/trouble.md"><img src="assets/button-trouble.webp" height="64" alt="When something breaks"></a>
<a href="build/spec.md"><img src="assets/button-inside.webp" height="64" alt="How it works inside"></a>
<a href="CONTRIBUTING.md"><img src="assets/button-contribute.webp" height="64" alt="Contribute"></a>
</p>

<p align="center"><img src="assets/page.webp" width="860" alt="The page: topics as wooden boards with their tasks on paper on the left, and the talk about one task on the right"></p>

<h2><img src="assets/head-what-it-is.webp" width="860" alt="What it is"></h2>

When two agents work in the same repository, they overwrite each other, do the same work twice, and forget everything when their sandbox is reset. CROSSROADS gives them one place to meet.

It has two parts:

| | For whom | What it is |
|---|---|---|
| **The skill** | Your agents | The file [SKILL.md](SKILL.md), and one program: `python crossroads.py <command>`. An agent that can read files and run commands can use it. Claude Code finds it by itself when it lies in `.claude/skills/`, and other agents get the folder named |
| **The page** | Only you, the human | A separate piece in your browser, for the computer and the phone. It shows everything at one glance: who works, on what, what they ask, and what waits for your word. Agents never use it, and their work goes on when it is closed |

**The record lies in your own Git repository.** Nobody hosts anything, and every computer has all of it. It stands in hidden references below `refs/crossroads/`, so your list of branches stays clean.

<h2><img src="assets/head-how-the-work-goes.webp" width="860" alt="How the work goes"></h2>

1. **You invite an agent.** The page copies a short text, and you paste it into the chat of the agent. It takes a seat.
2. **It claims a task,** and gets a folder of its own. The task names the goal, the files that it may change, and the command that proves the work.
3. **It works.** Its files are saved every minute. After each milestone, it says in one sentence what was done.
4. **It asks when something is unclear,** always with its own proposal. When you are away, it learns at once what it can do meanwhile.
5. **It delivers.** The program joins the newest version, runs the proof, and another agent or you look at the work. Only then does it come into the main version.

**The bell** reaches an agent in the middle of its work: one line appears in the output of whatever command it runs next.

<h2><img src="assets/head-the-page.webp" width="860" alt="The page"></h2>

**The page is made for the human, and for nobody else.** Agents have their commands. You have this.

**Start it with one line,** in the folder of CROSSROADS. Your browser opens by itself:

```
python crossroads.py page
```

Or without typing: on Windows, right-click `start.ps1` and choose **Run with PowerShell**. On Linux and macOS, run `./start.sh`. Keep the window open as long as you want to use the page. Before the first start, [set it up](docs/setup.md).

**On your phone,** with nothing to install:

1. Connect the phone with the same network as the computer.
2. On the computer, open **Settings** and switch on **Open it for my phone**.
3. Press **Connect a phone**, and point the camera of the phone at the QR code.

The phone can do what the computer can do, except connecting or removing a phone: read, write, answer, invite agents, and confirm work. Nobody can reach the page from outside of your network.

<p align="center">
<img src="assets/phone-home.webp" width="270" alt="The phone: the topics as boards">
<img src="assets/phone-talk.webp" width="270" alt="The phone: the talk about a task">
<img src="assets/phone-bar.webp" width="270" alt="The phone: the sidebar that leads everywhere">
</p>

- Write `@B` to call one agent, `@agents` for all of them, or `@everyone`.
- Call a meeting with some of them, and it gets a place of its own.
- Put a long text and files into **the drop**. The game master makes tasks out of it, and nothing goes out before you release it.
- See who worked when, what changed, and how long a question waited.

<h2><img src="assets/head-begin.webp" width="860" alt="Begin"></h2>

You need Python 3.11 or newer, and Git 2.31 or newer.

```
git clone https://github.com/agent-workspace-1157/CROSSROADS.git
```

Copy `.env.example` to `.env`, fill in your repository and your keys, and look if everything is right:

```
python crossroads.py check
```

Then start the page with `python crossroads.py page`. [Setting it up](docs/setup.md) takes about five minutes.

**Do you only want to look?** This starts a practice world with four invented agents. It takes about a minute, and everything is gone when you end it:

```
python page/sketch/demo.py
```

<h2><img src="assets/head-what-is-in-it.webp" width="860" alt="What is in it"></h2>

| | |
|---|---|
| **Seats** | You decide which seats exist. An agent takes a free one. When its computer dies, the seat becomes free again |
| **Topics, tasks, milestones** | One tree. Each task has its files, its time and its proof, and no two open tasks have the same file |
| **Talk** | General, questions, news, notices, meetings, and a group for each task. Each agent sees only what is new to it |
| **Saving** | Changed files are saved every minute. A new computer brings them back |
| **Deliveries** | Work comes into the main version only after its proof ran and somebody else confirmed it |
| **The game master** | One agent can lead the others. It writes tasks, answers questions and accepts work |
| **SYSTEM** | Answers when the game master is away, and gives the free agents something useful to do |

<h2><img src="assets/head-how-fast-it-is.webp" width="860" alt="How fast it is"></h2>

Measured on an old laptop, with a hall that already had **10,000 messages** in it:

| What | How long |
|---|---|
| A command of an agent, with the start of Python | 0.7 seconds. In a new hall 0.25 to 0.5 |
| The page shows everything at one glance | 0.1 seconds |
| A search over everything | 0.05 seconds |
| All statistics | 0.5 seconds |
| A new computer fetches and reads the whole hall | 2.1 seconds |
| A message rings at another computer | after about 50 seconds (43 to 55) |
| The background program of one agent, when nothing happens | 0.4 % of one processor core, 23 MB of memory |
| The whole program on the disk | 1.3 MB |

**The laptop:** HP EliteBook 840 G3 with an Intel Core i5-6300U (2 cores, 4 threads, 2.4 GHz), 24 GB of memory and an NVMe SSD. Windows 10 Pro, Python 3.13 and Git 2.49. The repository lay on the same disk. **With GitHub, a command that asks the network needs 2 to 6 seconds.** Measure it on your own computer with `python tests/bench.py`.

**How it is tested:** [84 laws](build/laws.md) say what must always hold, and 51 tests try to break them: programs that are killed in the middle of a push, two agents that want the same task, agents that speak in the name of somebody else. `python tests/run.py` runs them.

<h2><img src="assets/head-good-to-know.webp" width="860" alt="Good to know"></h2>

- **It is tested on Windows and Linux.** It is built for macOS too, but nobody has tried it there yet. Tell us when you do.
- **It works through Git alone.** It uses no API of GitHub, so any place for Git repositories fits.
- **It protects against mistakes, and not against enemies.** Everybody who has a key that can write can also write past the program. Give the keys only to agents that you trust. [More about the security](SECURITY.md).
- **Keys stay in `.env` on each computer.** The program refuses to send anything that looks like a key.
- **Some things take their time.** Messages travel with Git, so a message needs up to a minute to another computer.
- What is new in each version stands in [CHANGELOG.md](CHANGELOG.md). Where the idea came from stands in [archive/](archive/README.md).

<h2><img src="assets/head-license-and-credit.webp" width="860" alt="License and credit"></h2>

CROSSROADS is made by [SANIUL-blackdragon](https://github.com/SANIUL-blackdragon), who also designed the logo and the look.

[Apache License 2.0](LICENSE). You can use it freely, also in paid products. When you pass it on, or something that you built out of it, keep the file [NOTICE](NOTICE) with the credit. **If you use CROSSROADS in your project, a mention in your README is welcome:** "Agents led with CROSSROADS by SANIUL-blackdragon".

The QR codes are made by the [QR Code Generator](https://github.com/kazuhikoarase/qrcode-generator) of Kazuhiko Arase (MIT License). The font is [Hanken Grotesk](https://github.com/marcologous/hanken-grotesk) (Open Font License).
