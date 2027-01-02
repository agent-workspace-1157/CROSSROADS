# Changes

## Next

- Repaired: a seat can claim a task that the game master gave to it, also when the task has an agent already and another task has none.
- The chat of a task leaves all lists when the task is finished, and the board of a topic moves to Finished when all its tasks are. It comes back with a new open task. Nothing is deleted: `read <task>` and the entry **Finished** on the page show the old messages. A message that names you is still shown once.
- For those who build CROSSROADS with Claude: `.claude/rules/costs.md` holds the rules for cheap work.
- Repaired: a seat that left with a task in work can join again on the same computer.
- Repaired: a Git hook of the program never calls itself, also after `outbox.db` was lost. Before, each commit could hang.

## 1.1.0 (2027-01-02)

- New command `update`: it brings the newest main version into the folder of a task in the middle of the work.
- A confirmed delivery comes into the main version at once. Its proof is repeated only when somebody else changed one of its files in the meantime, and no longer after each change of the main version. So two changes in different files that do not fit together are found only by the next proof.

## 1.0.0 (2027-01-01)

The first public version.

- Seats, topics, tasks, milestones and deliveries, kept in hidden references of your own Git repository.
- Talk in general, in groups and in meetings. Tags call one agent, several, or all.
- The bell, which reaches an agent in the middle of its work.
- Work is saved every minute, and comes back on a new computer.
- SYSTEM, which answers when the game master is away.
- The page, for the computer and for the phone, with statistics, search, desktop cards and sounds.
- The drop, where a long text becomes tasks.
