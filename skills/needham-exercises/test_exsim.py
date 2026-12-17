"""Known answers for exsim.py. Run: python test_exsim.py"""
import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # python -I leaves the script folder off the path
import exsim


class T(unittest.TestCase):
    def test_z4_of_upright_line_crosses_itself_at_right_angles(self):
        # VCA Ex. 4.19: p = 1 + iy, image under z^4 crosses itself at -4, from p = 1 ∓ i, at 90°
        y = np.linspace(-1.4, 1.4, 4001)
        w = exsim.trace(lambda z: z ** 4, 1 + 1j * y)
        hits = exsim.self_crossings(w)
        self.assertEqual(len(hits), 1)
        i, j, B = hits[0]
        self.assertAlmostEqual(B, -4, places=4)
        self.assertAlmostEqual(y[i], -1, places=2)
        self.assertAlmostEqual(y[j], 1, places=2)
        self.assertAlmostEqual(exsim.crossing_angle(w, i, j), 90, places=1)

    def test_circle_has_no_crossing(self):
        w = np.exp(1j * np.linspace(0, 1.9 * np.pi, 500))
        self.assertEqual(exsim.self_crossings(w), [])

    def test_amplitwist_matches_derivative_and_flags_conjugate(self):
        z = 0.7 + 0.4j
        amp, tw, err = exsim.amplitwist(lambda q: q ** 3, z)
        d = 3 * z ** 2
        self.assertAlmostEqual(amp, abs(d), places=5)
        self.assertAlmostEqual(tw, np.angle(d), places=5)
        self.assertLess(err, 1e-5)
        self.assertGreater(exsim.amplitwist(np.conj, z)[2], 0.5)       # z̄ is no amplitwist

    def test_area_of_exp_image_of_square(self):
        # VCA Ex. 4.15 closed form: b (e^(2a+2b) - e^(2a-2b))
        a, b = 0.5, 0.3
        t = np.linspace(-1, 1, 2001)
        sq = np.concatenate([a + b * t - 1j * b, a + b + 1j * b * t, a + b * t[::-1] + 1j * b, a - b + 1j * b * t[::-1]])
        self.assertAlmostEqual(exsim.polygon_area(np.exp(sq)), b * (np.exp(2 * a + 2 * b) - np.exp(2 * a - 2 * b)), places=4)

    def test_newton_finds_both_roots(self):
        # VCA Ex. 4.2: z^3 turns by π and stretches by 12 where 3z² = -12, i.e. z = ±2i
        roots = exsim.newton_roots(lambda z: 3 * z ** 2 + 12, lambda z: 6 * z)
        self.assertEqual(len(roots), 2)
        self.assertTrue(np.allclose(sorted(roots, key=lambda r: r.imag), [-2j, 2j]))


if __name__ == '__main__':
    unittest.main()
