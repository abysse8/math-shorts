"""Numerical simulation for Needham exercise films: compute the answer the film then shows.

Each helper works on numpy arrays of complex numbers, so a film can animate exactly what was computed.
The check script of an exercise film imports this module and asserts the simulated answer against the exact one.
Tests: python test_exsim.py
"""
import numpy as np


def trace(f, z):
    """Image of a sampled path z under f (vectorised)."""
    return f(np.asarray(z, dtype=complex))


def self_crossings(w, skip=2):
    """Where a sampled path w crosses itself.

    Returns a list of (i, j, point): segment i (w[i]→w[i+1]) meets segment j > i + skip, at point.
    Brute force O(n²) on segment pairs, vectorised per segment; fine for a few thousand samples.
    """
    a, b = w[:-1], w[1:]
    d = b - a
    out = []
    for i in range(len(a) - skip - 1):
        j = np.arange(i + skip + 1, len(a))
        # solve a_i + s d_i = a_j + u d_j with real s, u in [0, 1]
        den = (d[i].conjugate() * d[j]).imag
        ok = np.abs(den) > 1e-15
        r = a[j] - a[i]
        s = (r.conjugate() * d[j]).imag / np.where(ok, den, 1)
        u = (r.conjugate() * d[i]).imag / np.where(ok, den, 1)
        hit = ok & (s >= 0) & (s <= 1) & (u >= 0) & (u <= 1)
        for k in np.nonzero(hit)[0]:
            out.append((i, int(j[k]), a[i] + s[k] * d[i]))
    return out


def crossing_angle(w, i, j):
    """Angle in degrees, in [0, 90], between the path's directions at segments i and j."""
    t1, t2 = w[i + 1] - w[i], w[j + 1] - w[j]
    ang = abs(np.degrees(np.angle(t2 / t1))) % 180
    return min(ang, 180 - ang)


def amplitwist(f, z, h=1e-6):
    """Numerical local effect of f at z: (amplification, twist in radians, isotropy error).

    Measured by pushing tiny arrows in four directions; for an analytic f all four give the same
    complex ratio, and the spread of those ratios is the isotropy error (≈ 0 means a true amplitwist).
    """
    dirs = np.exp(1j * np.pi / 2 * np.arange(4))
    k = (f(z + h * dirs) - f(z)) / (h * dirs)
    m = k.mean()
    return abs(m), float(np.angle(m)), float(np.abs(k - m).max() / max(abs(m), 1e-300))


def polygon_area(w):
    """Shoelace area of a closed sampled boundary (any orientation)."""
    return 0.5 * abs(np.sum(w.real * np.roll(w.imag, -1) - np.roll(w.real, -1) * w.imag))


def newton_roots(F, dF, box=(-4, 4, -4, 4), n=25, tol=1e-12, iters=60):
    """All distinct roots of F in a box, by Newton's method from an n×n grid of seeds."""
    x0, x1, y0, y1 = box
    z = (np.linspace(x0, x1, n)[:, None] + 1j * np.linspace(y0, y1, n)[None, :]).ravel()
    for _ in range(iters):
        with np.errstate(all='ignore'):
            z = z - F(z) / dF(z)
    good = np.isfinite(z) & (np.abs(F(z)) < 1e-9) & (z.real >= x0) & (z.real <= x1) & (z.imag >= y0) & (z.imag <= y1)
    roots = []
    for r in z[good]:
        if all(abs(r - q) > 1e-6 for q in roots):
            roots.append(r)
    return sorted(roots, key=lambda r: (round(r.real, 6), round(r.imag, 6)))
