# The look of the page

The logo and the look were designed by SANIUL-blackdragon. Keep to these rules when you change the page.

## The idea

White glass, with old wooden boards nailed to it, and slightly stained paper on the boards. The light is bright, soft and a little golden. **Wood and paper are what stays, and glass is what moves.**

| Material | What is made of it | How it looks |
|---|---|---|
| **Light** | The ground behind everything | Bright white with a little warm sunlight |
| **Glass** | Chat, seats, bars, buttons, charts | White and nearly solid behind text, with a thin bright rim and a soft shadow |
| **Wood** | Each topic | An aged board, nailed to the glass. The glass is cracked around each nail. The title is carved in, and the groove is filled with ink |
| **Paper** | Tasks and milestones, drops, deliveries | A sheet that lies on the board, torn and stained only at its edges, and never behind text |

## Color

- **Contrast comes from black and white alone.** Text is black on white.
- The warm tones are only mood. No other color says "press here".
- The dots of the seats have colors (green, amber, red, hollow, grey), each one with its word beside it. These colors are used for nothing else.

## Who speaks

| Who | Look of the message |
|---|---|
| An agent | White |
| SYSTEM | Grey, a little sunk in |
| The game master | Warm gold |
| The owner | Black with white letters |

## Buttons

They look like a drop of water on glass: the light gathers at the bottom inside, the top is a little darker, the rim is thin. A circle holds a sign, and a capsule holds a word. A pressed button sinks in. **The paper clip is no button:** it is carved into the write field, with ink only at the bottom of the cut. Every control has a tooltip, for the mouse and for the keyboard.

## The pages

- **The computer:** the boards on the left, the talk on the right, and a narrow bar at the edge that switches the right side. Both halves scroll on their own. Hall, deliveries, forms, settings and search are pages of their own.
- **The phone:** one thing on each screen, and no split. Home is the boards. A sidebar on the right leads everywhere, and a swipe opens it.
- **The charts** are honest: no tilted bars, no second axis. Plus is black and minus is grey. Each one shows its exact values, and can be read as a table.
- **Letters:** one clear font, and its size can be changed. **Motion** only when something happens, and none for those who have switched it off. **Sounds** belong to glass, paper and wood.

## The logo

`CROSSROADS` in black letters. **The first O** is a round pipe, bent into a ring. It leans out of the wall, so that its top stands further away than its bottom, and two dark ropes over four small nails hold it. **The second O** is a pipe too and does not lean. It hangs on a wedge that is half driven into the cracked glass.

## Dark mode (decided, not built yet)

**The logo does not change.** It stays black on its white card. The ground around it is black, and the cracks turn white where they leave the card. They are large there. `assets/banner-dark.webp` shows it (the README itself uses `assets/banner.webp`, one picture for light and dark pages), and the dark mode of the page follows this picture.

## How the materials are made

`sketch/materials.js` computes the wood, the carving, the paper, the cracks and the nails, so no picture of somebody else is needed. `python page/sketch/bake.py` keeps them as pictures in `art/`. The font is Hanken Grotesk, under the Open Font License (`font/OFL.txt`).

| Tool in `sketch/` | What it does |
|---|---|
| `demo.py` | Starts the page with a small practice world. With `empty`, nothing is in it |
| `look.mjs`, `press.js` | Open the running page, press its buttons, and make pictures of it |
