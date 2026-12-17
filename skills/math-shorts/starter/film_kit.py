"""Shared look for portrait proof films: frame, palette, captions, safe zone."""
from manim import *

config.pixel_width, config.pixel_height = 1080, 1920
config.frame_width, config.frame_height = 4.5, 8.0
config.background_color = "#0B0F14"

TEAL_, BLUE_, YELLOW_, WHITE_, DIM_ = "#2BB5A0", "#4C8DFF", "#FFD166", "#F4F7FA", "#93A1AF"

# Instagram covers the bottom and the right edge of a Reel (estimates, not official figures).
X0, X1, Y0, Y1 = -2.22, 1.75, -2.10, 3.80
MID = (X0 + X1) / 2


def in_safe_zone(mob):
    return (mob.get_left()[0] >= X0 - 1e-6 and mob.get_right()[0] <= X1 + 1e-6
            and mob.get_bottom()[1] >= Y0 - 1e-6 and mob.get_top()[1] <= Y1 + 1e-6)


def txt(body, size=20, color=WHITE_, weight=NORMAL):
    """Text drawn large then scaled down, which keeps letter spacing even at small sizes."""
    return Text(body, font_size=size * 4, color=color, weight=weight).scale(0.25)


class Film(Scene):
    """say() shows one complete thought: a headline, and one quieter line giving the reason."""
    caption = None

    def make_caption(self, line, why=""):
        rows = [txt(line, 18, WHITE_, BOLD)] + ([txt(why, 14, DIM_)] if why else [])
        cap = VGroup(*rows).arrange(DOWN, buff=0.16)
        assert cap.width <= X1 - X0, f"caption too wide, shorten it: {line!r} / {why!r}"
        cap.move_to([MID, 0, 0]).align_to([0, 3.45, 0], UP)
        assert in_safe_zone(cap)
        return cap

    def say(self, line, why="", first=False):
        new = self.make_caption(line, why)
        if first:                           # frame 1 is never empty
            self.add(new)
        else:
            self.play(FadeOut(self.caption, run_time=0.2))
            self.play(FadeIn(new, run_time=0.3))
        self.caption = new
