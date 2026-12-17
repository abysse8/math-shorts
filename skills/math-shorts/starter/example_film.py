"""Example film: slide the top corner of a triangle along a line parallel to the base. Its area never changes.

Claim    A triangle with base b and height h has area bh/2, whatever its slant.
Proof    Cut it into n horizontal cards of height h/n, each as wide as the triangle at the card's mid-height.
         Their total area is sum of b(1 - (i + 1/2)/n) h/n = bh/2, exactly, for every n.
         Slanting the triangle only slides each card sideways. A slide changes no area. Let n grow: the cards fill the triangle.
Limits   Euclidean plane. Finitely many cards have stair-step edges; they fill the triangle only in the limit.
Your turn (answer, never shown on screen): a tilted cone with the same base and height keeps its volume, by the same slide
         of its slices (Cavalieri's principle).
"""
from film_kit import *

B, H, FOOT = 2.6, 3.0, -1.25                # base, height, y of the base
N = 24                                      # number of cards at first; the film then cuts them thinner


def corners(k):
    """Corners of the triangle whose top is moved sideways by k."""
    return np.array([[MID - B / 2, FOOT, 0], [MID + B / 2, FOOT, 0], [MID + k, FOOT + H, 0]])


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def cards(k, n=N):
    """(centre, width, height) of each card."""
    u = (np.arange(n) + 0.5) / n
    return [(np.array([MID + k * q, FOOT + H * q, 0]), B * (1 - q), H / n) for q in u]


class SlidingTriangle(Film):
    def construct(self):
        k = ValueTracker(-0.75)             # everything that moves is a number; the drawings only read them
        whole, deck_on = ValueTracker(1), ValueTracker(0)
        self.n = N

        def draw_triangle():
            a = whole.get_value()
            return Polygon(*corners(k.get_value()), stroke_color=TEAL_, stroke_width=4, stroke_opacity=a,
                           fill_color=TEAL_, fill_opacity=0.35 * a)

        def draw_cards():
            a = deck_on.get_value()
            if a < 0.01:
                return VGroup()
            return VGroup(*[
                Rectangle(width=w, height=h, stroke_color=config.background_color, stroke_width=24 / self.n, stroke_opacity=a,
                          fill_color=interpolate_color(ManimColor(TEAL_), ManimColor(BLUE_), i / self.n),
                          fill_opacity=0.95 * a).move_to(c)
                for i, (c, w, h) in enumerate(cards(k.get_value(), self.n))])

        rail = DashedLine([X0, FOOT + H, 0], [X1, FOOT + H, 0], color=DIM_, stroke_width=2)
        shape, deck = always_redraw(draw_triangle), always_redraw(draw_cards)
        top = always_redraw(lambda: Dot(corners(k.get_value())[2], radius=0.08, color=YELLOW_))
        # the number is measured on the triangle being drawn, never typed
        number = always_redraw(lambda: txt(f"area {area(corners(k.get_value())):.2f}", 28, YELLOW_, BOLD)
                               .move_to([MID, -1.75, 0]))

        self.say("Slide the top corner.", "The area never changes. Why?", first=True)
        self.add(rail, shape, deck, top, number)
        self.play(k.animate.set_value(0.85), run_time=2.6)
        self.play(k.animate.set_value(-0.3), run_time=2.0)

        self.say("Cut it into thin cards.", "Each one is a flat strip.")
        self.play(deck_on.animate.set_value(1), whole.animate.set_value(0), run_time=1.2)
        self.wait(1.4)

        self.say("Now push the deck.", "Cards slide. No card changes size.")
        self.play(k.animate.set_value(0.85), run_time=3.2)
        self.play(k.animate.set_value(-0.85), run_time=3.6)

        self.say("Make the cards thinner.", "In the limit they fill the triangle.")
        for self.n in (48, 96):             # same total area at every step
            self.wait(1.0, frozen_frame=False)      # a plain wait() shows one still frame and skips the redraw
        self.play(whole.animate.set_value(1), deck_on.animate.set_value(0), run_time=1.2)

        self.say("So the slant never matters.", "Only base and height do.")
        formula = MathTex(r"\text{area}", "=", r"\tfrac12", r"\,b", r"\,h", color=YELLOW_).scale(0.95).move_to([MID, -1.75, 0])
        assert in_safe_zone(formula)
        self.play(FadeOut(number), FadeIn(formula), run_time=0.6)
        self.play(k.animate.set_value(0.6), run_time=3.0)

        self.say("Your turn: tilt a cone.", "Same base, same height. Same volume?")
        self.play(k.animate.set_value(-0.75), run_time=3.2)
