# Three drafts of the office

**For:** Mohit, to choose how the office looks (sprint 9, task S9-02). **State:** 2026-12-14. Everything in them is made up.
They are only for looking: they are not part of the app and nothing in them is saved.

## How to open them

Double-click [index.html](index.html). No server is needed. For draft B, `office-3d.js` must lie beside it. A private link for the phone
holds A and C only.

At the top you switch between **A** (tilted rooms), **B** (real 3D) and **C** (flat map), and between a laptop and a phone screen.

## What to try

| Try | What happens |
| --- | --- |
| Drag, turn the mouse wheel, or use two fingers | The office moves and zooms. In B you can also turn it |
| Arrows, `+`, `-`, `0` | The same with the keyboard. `0` shows everything |
| Wait, or press the play button at the bottom left | A restock runs from start to end. It stops and asks for your yes |
| Click an employee | A small card opens next to them, and the panel on the right |
| "Show the conversation" | Who asked whom, and what they answered |
| "Ask Aditi", bottom right | Ready questions, and one sentence to write something down (sprints 10 and 11) |
| Home, Control, "82 credits" at the top | Sprints 9 and 13 |
| Office: Rooms, Chart, List | Three views. A phone starts with the list |

What does nothing yet says so when you click it.

## What they show for later sprints

Home with "Needs you" first, the talk with Aditi (10), writing down with undo (11), a real person with their work and login (12), and
credits (13). So the layout is built once and not three times.

## How they ran on this laptop

Measured with `measure.mjs` in Edge, graphics Intel Iris Xe. "95 of 100" is the time within which 95 of 100 pictures were drawn while
the office was moved for five seconds. Good is at most 33 ms, and no picture above 100 ms.

**Laptop screen** (1366 wide):

| | A | B | C |
| --- | --- | --- | --- |
| 95 of 100, with 6, 12 and 40 employees | 17 ms | 17 ms | 17 ms |
| Slowest picture | 67 ms | 67 ms | 18 ms |
| Time until the office is there | 0.1 s | 0.5 to 0.9 s | 0.1 s |
| Memory of the whole browser | 640 to 713 MB | 783 to 932 MB | 625 to 675 MB |

**An imitated cheap phone** (small screen, processor four times slower, three runs). A real phone can be better or worse.

| | A | B | C |
| --- | --- | --- | --- |
| 95 of 100, with 6 employees | 33 ms | 50 to 67 ms | 33 ms |
| 95 of 100, with 12 employees | 33 to 50 ms | 50 to 67 ms | 33 to 50 ms |
| Slowest picture | 83 to 117 ms | 83 to 100 ms | 50 to 100 ms |
| Time until the office is there | 0.3 to 0.4 s | 3 to 6 s | 0.3 s |

**Loaded from the server:** 31 KB packed for the whole draft page. B adds 141 KB packed (567 KB unpacked).

## What this says

- On the laptop all three run smoothly, also with 40 employees.
- B needs more memory, more loading and much more time to appear on a slow phone.
- A and C are alike in speed. On the imitated phone with 12 employees both are sometimes above the line of 33 ms. Sprint 9 has to get
  A inside it, or a phone stays with the list, where it starts anyway.

## Files

| File | What |
| --- | --- |
| `src/office.js` | Where rooms and desks stand, and the arithmetic of zooming. Sprint 9 takes it over |
| `src/zoom.js` | Moving with mouse, fingers and keys. Sprint 9 takes it over as a composable |
| `src/draw-tilted.js`, `src/draw-flat.js`, `src/real-3d.js` | The pictures of A, C and B |
| `src/app.js`, `src/style.css`, `src/content.js` | The pages around the office and the made-up content. They are thrown away |
| `build.mjs` | Makes `index.html` and `office-3d.js` again: `node build.mjs <folder with node_modules/three>` |
| `measure.mjs` | Measures: `node measure.mjs <folder with node_modules/playwright-core>` |

Draft B uses [Three.js](https://threejs.org) 0.187.0, MIT licence, copyright by the three.js authors. It is not a part of the app.
If B is not chosen, `office-3d.js` and `src/real-3d.js` can be deleted.
