# The laws of CROSSROADS

What must always hold. **The 50 laws with a bold number have a test that fails when the law is broken.** They are the ones where work, keys or order get lost. The name of the test begins with the number, such as `testW4...`. The others are kept by the way the program is built. "Order" means the order of the events (spec 4).

## K. Keys

| # | Law |
|---|---|
| **K1** | No key ever stands in an output, a log, an event, a command line, a file except `.env`, or the message of an error. The only exception is the text of `invite` and `setup` |
| **K2** | Nothing leaves this computer that holds the value of a key of this `.env`, or something that looks like a key: `ghp_`, `github_pat_`, `gho_`, `sk-`, `AKIA`, `xox`, `-----BEGIN ... PRIVATE KEY-----`. This counts for messages, files, steps and saves. The command says which file, and never what |
| K3 | A file with the name `.env` is never in a save, a step or a message |
| **K4** | `setup` never overwrites a `.env` that says something else |
| K5 | No key of the user that the system has stored is ever used |

## R. The record

| # | Law |
|---|---|
| R1 | No event is ever changed or taken out. A correction is a new event |
| **R2** | The same events give the same state, in whatever order they arrived |
| **R3** | An event that was made is never lost: not without a network, not when the program is killed at any moment, not when the remote refuses |
| **R4** | No event is in the record twice, also when a push was cut off and came again |
| **R5** | Nothing stands in `refs/heads/` except what a merge puts into the main version. Nothing of the program stands in the working folder of the user |
| R6 | The database can be deleted at any time, and the next command works as before |
| R7 | An event of a newer version is kept, and stops nothing |
| **R8** | The first fetch takes the main version out of the clone of the user, when it is one of the same repository. A large repository is not downloaded twice |

## S. Seats

| # | Law |
|---|---|
| **S1** | A seat has at most one writer. When two ask at the same moment, exactly one gets it, and the other one is told at once |
| S2 | An agent sees and gets only seats that are offered and free |
| S3 | A seat with signs of life and work in its time is never taken away, except by the master or the owner |
| **S4** | A seat is free after the minutes of the settings, and never before. A `busy` counts as work until it is over |
| **S5** | A computer whose seat was given away writes nothing into the record any more except its last save |
| S6 | Before a seat is freed by the master or the owner, its work is saved when its computer can be reached |
| S7 | Two seats on one computer never use each other's folder, bell or reading mark |
| **S8** | An agent cannot take the seat of the master, and no event of an agent counts as one of the master, the owner or SYSTEM |

## T. Tasks

| # | Law |
|---|---|
| **T1** | A task has never more agents than it allows |
| T2 | An agent has at most one task |
| **T3** | A second agent gets a task only when every other open task that can be taken has at least one, or when the game master gave the task to this seat |
| T4 | Two open tasks never own the same file, except when one waits for the other |
| T5 | A task that waits for another one cannot be taken before that one is done |
| T6 | Milestones are at most three levels deep. A finished one never changes |
| T7 | A task without one of its fields is refused, and the answer names the field |
| T8 | Only the master and the owner make topics and tasks, and change them |
| **T9** | When a task is given back, freed or lost, its work is saved, and the next one gets it |
| **T10** | A removed task or topic is in no list any more, and nobody can take it. Nothing is removed while somebody works on it |

## M. Messages

| # | Law |
|---|---|
| **M1** | Each seat sees each message that is for it exactly once as new, also when it arrives late, and also after a change of the computer |
| **M2** | A message above `messageSigns` is refused, and nothing of the text is lost. It counts signs, and not bytes. Notices have no limit |
| **M3** | Only the master and the owner write notices, and only with one of the four reasons |
| M4 | After `noticesPerHour`, the next notice needs `--yes`. The program says why |
| **M5** | A question without a pick or without `--blocked` is refused |
| M6 | News are written by the program, or accepted by the master or the owner |
| M7 | A group belongs to the task. Whoever takes the task is in it, and sees what was written before |
| M8 | The chat of a finished task is in no list, and nothing in it is new, except once for a reader whom it names. `read <task>` still shows it |

## W. Work

| # | Law |
|---|---|
| **W1** | A changed file is saved on the remote within two times `saveSeconds`, when the network is there |
| **W2** | A save never touches the index, the branch or the files of the agent |
| **W3** | Saved work comes back byte by byte. **A file that is missing in a save is taken away only when the receipt names it as deleted** |
| **W4** | `step` takes only files of the task. A file outside of its list refuses the whole step and changes nothing |
| **W5** | A file that is missing is committed as deleted only when it was named |
| **W6** | Nobody but the program commits and pushes on the computer of an agent. After `leave`, everything is as it was before `join` |
| W7 | After 10 minutes of changes without a `step`, the next command of the agent is held back. `step`, `save`, `read`, `card`, `busy` and `leave` always work |
| **W8** | `save` works when everything else is broken: without reading, with unread notices, in the middle of a merge |
| W9 | Each save has a receipt, and each receipt gets a word: taken, dropped or later. None disappears |
| **W10** | **An automatic save only protects against loss. It finishes nothing:** no milestone, no task and no delivery changes its state by it, and it never comes into the main version. Only `step` and `deliver` count, with all their rules (unread notices, proof, a yes of somebody else) |

## D. Deliveries

| # | Law |
|---|---|
| **D1** | Nothing comes into the main version without a proof of the delivery that ended with 0, and without a yes of somebody who wrote no step of it. The merge repeats the proof only when somebody else changed a file of this delivery in the meantime |
| **D2** | The main version only moves forward. No force, never |
| **D3** | A merge never takes back what somebody else has brought in |
| **D4** | `deliver` is refused while a notice, or something addressed to this seat, is unread |
| D5 | A proof that takes too long is ended with all its children, and counts as failed |
| D6 | The owner can overrule everything, and everybody concerned is told |
| **D7** | `update` brings the newest main version into the folder of a task and changes nothing else: no delivery, no proof, no event. It is refused while something is not committed |

## B. The bell

| # | Law |
|---|---|
| **B1** | What is for a seat rings in the next program in front, in the next command, and ends `wait` |
| **B2** | A program in front gives the same output, the same end and the same input as the real one. Only its error output has one line more, and only when it rings |
| B3 | The bell never rings twice for the same thing within `bellSeconds`, and never after it was read |
| B4 | No program of the user is overwritten, and after `leave` none of ours is left |
| **B5** | A program in front never calls itself, also when `PATH` holds its folder twice |
| **B6** | A tag in a message (`@B`, `@master`, `@owner`, `@agents`, `@everyone`) makes the message one that is for these seats, and for nobody else. `@agents` is everybody without the game master and the owner. An agent cannot call everybody |
| **B7** | A meeting of some seats has a place of its own. Only they, the game master and the owner read it and write in it. A meeting of everybody is in general |

## Y. SYSTEM

| # | Law |
|---|---|
| **Y1** | Who asks an absent master gets the answer of SYSTEM in the same command |
| **Y2** | Each thing that SYSTEM says stands in the state once, however many computers saw it |
| Y3 | It never says or guesses when the master comes back |
| Y4 | A helper is never given to somebody without both being told at the same moment |
| Y5 | It never decides a question, and it never gives away a milestone that was begun |
| **Y6** | What was done with a pick that is "not decided" is not merged before the yes |

## P. The page server

| # | Law |
|---|---|
| **P1** | It listens on 127.0.0.1. Only when the owner has switched on the phone, also on the one private address of this computer. Nobody without a key gets anything but the files of the page and the answer to a code |
| **P2** | Every request needs the key of this start. One without it, with a foreign `Host` or with a foreign `Origin` gets 403 and nothing else |
| P3 | It gives out only files below `page/`, and files of the record. No path leads out of there |
| **P4** | What the page does goes the same way as a command, with the same rules. It writes as `owner` |
| P5 | One thing that happens rings once for the owner: on the page when it is seen, otherwise on the desktop |
| P6 | A message on the desktop never takes the keyboard away from another program |
| **P8** | A code works once, for 5 minutes, and dies after 5 wrong tries. A device that was taken away gets nothing any more |
| **P7** | In the numbers, a commit counts once, also after a merge. Automatic saves count only as saves. What was not recorded is left out and never guessed |

## O. The drop

| # | Law |
|---|---|
| **O1** | Nothing of a drop is in the record, in a reference, in a save or in any other push before its release |
| **O2** | Only the owner and the seat of the master can read, name or change a drop. For every other seat, the command does not exist |
| **O3** | A draft becomes a task only by the release of the owner, or of the master when `releaseBy` says so |
| **O4** | The released task is the draft, field by field, and its files byte by byte. A release that was cut off and is repeated makes one task and not two |
| O5 | Nothing deletes a drop |

## X. Every system

| # | Law |
|---|---|
| X1 | All laws hold on Windows and Linux. What cannot hold on Windows is named in the spec (programs in front) |
| X2 | Every text of every language goes in and comes out unchanged, also on a Windows console |
| **X3** | After a kill at any moment, the next command works |
| X4 | A command without a network ends within 15 seconds and says that the text is kept |
