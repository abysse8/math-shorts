# math-shorts

An agent skill for making short portrait films that each **prove one thing**: one claim, the mechanism that forces it, one payoff. It comes from the
films at [geo.abysse8.fyi](https://geo.abysse8.fyi) and [@abysse888](https://www.instagram.com/abysse888/). Point it at your own textbook, notes or
exercises and make your own.

![Contact sheet of the example film](docs/example-sheet.jpg)

*The example film in `starter/`: slide the top corner of a triangle and its area never changes, because a deck of cards can slide without any card
changing size.*

![Contact sheet of the 3D model film](docs/atelier-sheet.jpg)

*The model film in `atelier/`: roll a sheet of paper and no length on it changes.*

## What is in it

| Path | What |
|---|---|
| `skills/math-shorts/SKILL.md` | How to go from a claim to a checked, reviewed film |
| `skills/math-shorts/look.md` | Finding a subject, what makes a film good, colours, beats |
| `skills/math-shorts/starter/` | A small Manim kit, a complete example film, its check script, a contact-sheet tool |
| `skills/math-shorts/atelier.md`, `atelier/` | A small 3D engine with glow, surfaces, particles and shaders, and a model film |
| `claude-instructions/CLAUDE.md` | The general working agreement the author gives Claude, without its private parts |
| `skills/needham-exercises/` | Companion skill: films that solve a textbook exercise by simulation first, with `exsim.py` |

## Path 1: bring your own agent

You need an agent that can read files and run commands (Claude Code or an equivalent), and:

- **Python** 3.11 or newer, then `pip install -r requirements.txt` (Manim Community 0.22.1)
- **LaTeX** with `latex` and `dvisvgm`: [MiKTeX](https://miktex.org) on Windows (let it install missing packages on the fly),
  [TeX Live](https://tug.org/texlive/) on Linux, [MacTeX](https://tug.org/mactex/) on macOS
- **ffmpeg** and `ffprobe` on the PATH

The starter kit is tested on Windows 11 with Python 3.12, MiKTeX and ffmpeg. The 3D engine needs a few more packages and the Lato font (see
`skills/math-shorts/atelier.md`); it is tested on Linux, and its contact sheet on Windows with an Intel chip. macOS is not tested.

Install the skills (bash, or Git Bash on Windows):

```bash
git clone https://github.com/abysse8/math-shorts
mkdir -p ~/.claude/skills
cp -r math-shorts/skills/* ~/.claude/skills/
```

If you already have a skill with the same name, move it first: the copy would overwrite it. With another agent, put the two folders where it reads
its skills, or tell it to read `skills/math-shorts/SKILL.md`.

Check that the tools work:

```bash
cd math-shorts/skills/math-shorts/starter
python check_example.py
python -m manim -ql example_film.py SlidingTriangle
```

Then open your own project and ask, for example:

> Use math-shorts. My source is `notes/chapter-4.pdf`. Propose three claims that would make a film, with the hidden shape, the mechanism and the
> number to show for each.

`claude-instructions/CLAUDE.md` is optional and is not needed by the skills. To use it, read it, change it to suit you, and merge it into your own
`~/.claude/CLAUDE.md` or a project's `CLAUDE.md`.

Use sources you have the right to use. The skill restates ideas in its own words and draws its own pictures; it never publishes a book's text or
figures.

## Path 2: no Claude subscription, through the YSRR book club

YSRR ("Yap. Sleep. Read. Repeat.") is a book club on WhatsApp. Join from [abysse8.fyi](https://abysse8.fyi), under *Club*. There is nothing to
install.

How it works today:

- **Rooms.** One room per subject or book, each with an AI agent that says it is one. You ask in the chat.
- **Finding a book.** A library room takes a title, author, ISBN or topic and answers with up to ten catalogue records. It uses ordinary web search
  over Open Library, Google Books, the Internet Archive, publishers, and the listings of Anna's Archive and LibGen. A listing is not a licence: the
  agent's rules ask for a basis, such as public domain, an open licence or library access, before it fetches a full text, and it does not pass book
  files around. There is no separate Anna's Archive command or API to call.
- **Films.** The idea is that members bring a source or a question and the film is made on the club's side, with these methods. There is no
  self-service film command: ask in a room. A person reviews each film before it is posted.

Rooms can be offline at times. This repo does not contain the club's software.

## Why this shape

It stays a **skill**, with a small runnable kit inside, rather than an MCP server.

- **What is worth sharing is judgement.** Which claim makes a film, what frame 1 must show, when a picture lies: these are decisions an agent needs
  in its context while it works. A skill is made for that. An MCP server offers tools to call, and the rules would end up squeezed into tool
  descriptions.
- **The tools already exist.** Manim, LaTeX and ffmpeg run from the command line, and an agent with a shell can use them. A server would wrap
  `manim render` and add a process to install and keep running.
- **Every film is new code.** A `make_film(topic)` tool would freeze the part that has to stay free.
- **Plain files travel.** You can read them, edit them, and use them with another agent.

Prose alone was not enough, though, so the rules that a machine can test are code: the kit refuses a caption that is too wide, the check script
asserts every number on screen, and the example shows both at work. An MCP server would start to make sense for something shared and stateful, such
as a render farm or a common film queue.

## What is not in it

This is a public edition of a private working skill. The posting tools, accounts, schedules and voice work are not included.

## Licence

[MIT](LICENSE), for the code and the text of this repo. It covers no book you use as a source. Not affiliated with Tristan Needham or his publishers.
