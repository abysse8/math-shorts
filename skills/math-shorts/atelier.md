# The atelier engine: 3D films

`atelier/` holds a small engine for films in 3D, with glow, surfaces, particles and shaders. It draws on the graphics chip; text and formulas
come from Manim. Use it when the claim lives in space or needs thousands of moving points. Use `starter/` for flat diagrams.

Everything in `SKILL.md` and `look.md` still holds. Copy the folder into the project, then copy `f_modele.py` to `f_<id>.py`.

## Setup

The main requirements, plus `pip install -r requirements.txt` in `atelier/`, OpenGL 3.3, and the free font
[Lato](https://fonts.google.com/specimen/Lato), installed on the system. Without Lato the headlines run too wide and the check fails; or set
another `FONT` at the top of `atelier.py` and shorten the lines.

## Commands

```bash
python atelier.py words  f_modele         # texts that are too long, no drawing
python atelier.py sheet  f_modele         # build/<slug>.sheet.jpg: 24 frames, verify(), layout faults
python atelier.py frame  f_modele 12.5    # one full-size frame
python atelier.py render f_modele         # build/<slug>.raw.mp4, silent
```

## A film file

- **docstring**: claim, proof, numbers with sources, honest limits, answer to "Your turn". Write it first.
- **`vars`**: every moving thing is a number with a name. `script()` moves them; `draw(g, s, t)` only reads them.
- **`script()`**: `self.beat(line, why, spoken, least=…)`, then `.go(dur, ease, at=, hold=, name=value)`. `dur=None` means the rest of the beat.
  `.set(…)` jumps and `.wait()` fills the beat. Eases: `'io'`, `'lin'`, `'in'`, `'out'`, `'back'`. The spoken sentence is optional.
- **`verify()`**: asserts every claim and every number on screen. `render` refuses a film whose check fails.

The frame is 4.5 wide and 8 high, y up, and the middle of the world shows at x = −0.2. The picture lives between y = −1.7 and 2.4, with a number
under it near y = −1.9. `az` and `el` turn the camera; `dist` changes perspective, not size; `sx` and `sy` move the whole scene.

| Drawing | Use | Sizes that look right |
|---|---|---|
| `g.surf(X[n,m,3], colour, a, e)` | any surface; a colour per point is allowed | a 0.90–0.94, e 0.35 |
| `g.tube(P, r, c, a, e, closed=)` | curves, with glow | thin grid 0.008 · edge 0.026 · the curve to follow 0.030–0.045, e 1.2–1.4 |
| `g.ball`, `g.balls`, `g.dots` | markers, many balls, particles | marker 0.08–0.10 · dots 0.026 for 1000 |
| `g.line`, `g.dash`, `g.arrow`, `g.box`, `g.fan`, `g.slab` | structure | arrow 0.026 |
| `g.plane(shader, corners, …)` | a picture computed for each pixel; shaders go in the film's `SHADERS` | |
| `g.text(body, x, y, size, c, a)`, `g.tex` | fixed on the screen | labels 22–26, the number 30–34 |
| `g.at(point, body, dx, dy, …, n=)` | label pinned to a 3D point; fades when its side turns away | |
| `g.veil(x0, y0, x1, y1, a)` | dark plate behind a number that sits on a picture | a 0.8 |

`a` is opacity. `e` is glow: 1 is flat colour, more than 1 blooms.

## Traps

- **Look at the sheet.** The checks compare texts with texts and with the safe zone, never with the drawing. A wrong picture passes them.
- `g.text` takes screen places and `g.tube` world places. They differ by `sx` and `sy`.
- To change scene inside a beat, fade out with `.go(0.4, old=0, hold=False)`, jump, then fade in. A plain `.set` moves the old picture while it
  can still be seen.
- A skin or shell must lie outside what it covers everywhere, or the inside shows through as a dark band.
- Many bright dots add up and burn white: make them smaller first.
