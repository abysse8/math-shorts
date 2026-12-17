"""Every claim and every number the example film shows. Run it before rendering: python check_example.py"""
import numpy as np
from example_film import B, H, N, area, cards, corners
from film_kit import X0, X1, Y0, Y1

want = B * H / 2
for k in np.linspace(-0.85, 0.85, 35):
    P = corners(k)
    assert abs(area(P) - want) < 1e-12, "the area changed"
    assert f"{area(P):.2f}" == f"{want:.2f}", "the number on screen would flicker"
    for n in (N, 48, 96):                   # every number of cards the film shows
        assert abs(sum(w * h for _, w, h in cards(k, n)) - want) < 1e-12, "the cards do not add up to the triangle"
    C = cards(k)
    assert all((w, h) == (w0, h0) for (_, w, h), (_, w0, h0) in zip(C, cards(0))), "a card changed size"
    xs = np.r_[P[:, 0], [c[0] - w / 2 for c, w, _ in C], [c[0] + w / 2 for c, w, _ in C]]
    assert X0 <= xs.min() and xs.max() <= X1 and Y0 <= P[:, 1].min() and P[:, 1].max() <= Y1, "outside the safe zone"
print(f"ok: area {want:.2f} for every slant, {N} cards")
