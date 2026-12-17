---
name: needham-exercises
description: Make short films that each solve one textbook exercise by simulation first, for example from Tristan Needham's Visual Complex Analysis or Visual Differential Geometry. Use when asked to pick, simulate or film an exercise from a book the user has. Writing, rendering and review come from the math-shorts skill.
---

# Exercise films

Each film solves one exercise: compute the answer first, animate the computation, then explain why the number is what it is. Read the
`math-shorts` skill first; it holds the rules for claims, captions, safe zone and review. This one adds the format and a small simulation library.
It was written for Needham's two books and works for any book with visual exercises.

## Rules

- **Never publish the book.** The user supplies their own copy. Restate the exercise in your own words, draw your own pictures, and credit it:
  "Exercise 4.19 of Tristan Needham's *Visual Complex Analysis*, restated and solved with our own animation and simulation. Not affiliated."
- **Simulation first.** Compute the answer with `exsim.py`, then animate that computation: the trace filling in, the crossing being found, the angle
  being measured. The check script asserts each simulated number against the exact answer.
- **No new tool** in an exercise film: use what earlier films or the chapter have already shown.

## Picking an exercise

Prefer one whose answer is a place, a shape, an angle or a motion that a simulation can show. Skip pure symbol pushing. Read the exercise and its
section, work the exact answer by hand, and note the exercise number and edition.

## Structure

1. **Frame 1:** the picture and its question, in your words.
2. **Pause and try:** optional, about 2 s.
3. **Simulation:** what was computed, with its numbers on screen ("crossing found: w = −4.000", "measured: 90.0°").
4. **Recall:** a still of each tool used, about 2 s.
5. **Why:** the visual solution, the formula after the picture.
6. **Check:** a second route, such as the exact value beside the simulated one.
7. **Your turn:** another exercise from the same chapter. The next film answers it.

## `exsim.py`

Needs numpy only. `python test_exsim.py` runs its known-answer tests.

- `trace(f, path)`: image of a sampled path
- `self_crossings(w)`, `crossing_angle(w, i, j)`
- `amplitwist(f, z)`: amplification, twist, and an isotropy error that exposes a non-analytic map
- `polygon_area(w)`
- `newton_roots(F, dF, box)`: the roots found in a box from a grid of starting points. Not a proof that there are no others.

When an exercise needs another helper, add it with a known-answer test.
