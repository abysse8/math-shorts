"""MODEL FILM: copy it to f_<id>.py and change everything. (Slug modele-0.)

1. Write the claim here first, with its proof, every number and its source, the honest limits, and the answer to "Your turn".
   Claim: rolling a sheet of paper changes no length on it. X_b(u, v) = (sin(bu)/b, v, (cos(bu) - 1)/b): the metric is du² + dv² for every bend b.
   So the path of an ant keeps its length, and the straight line between two points of the sheet stays the shortest path on the tube: a helix.
   Honest limits: paper without thickness. Your turn: can you roll it into a ball? No: a ball's two bendings multiply to 1, paper's to 0.
"""
from atelier import *

A, H_ = 1.75, 0.95                                                       # half sizes of the sheet, in frame units
B1 = np.pi / A                                                           # the bend at which the two sides meet
_u, _v = np.meshgrid(np.linspace(-A, A, 121), np.linspace(-H_, H_, 33), indexing='ij')


def X(u, v, b):
    """2. The shape as ONE function of its parameters: every in-between state is itself meaningful (here: same lengths all along)."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    if b < 1e-6:
        return np.stack([u, v, 0 * u], -1)
    return np.stack([np.sin(b * u) / b, v, (np.cos(b * u) - 1) / b + 0.28 * b], -1)


def walk(n=160):
    q = np.linspace(0, 1, n)
    return -1.45 + 2.9 * q, -0.70 + 1.40 * q                             # a generic path: no symmetry, nothing special


class FILM(Film):
    slug = 'modele-0'
    tag = 'SEASON NAME · 0'
    ground, glow, glow_amt = 'needham', '#3A3A86', 0.28
    # 3. Everything that moves is a number with a name. draw() only reads them.
    vars = dict(az=-28, el=22, dist=11, sy=-0.15, bend=0, sheet=1, grid=1, walk=1, num=0, edge=1)

    def script(self):
        # 4. Hook: the finished, most beautiful picture is already there and already moving. No title card, no fade from black.
        self.beat('Roll a sheet of paper.\nNo length on it changes.', 'An ant on it notices nothing.', least=4.8)
        self.set(bend=0.15).go(None, 'io', bend=B1, az=18)
        # 5. Back to the start: one new thing per beat, and the camera drifts 10 to 40 degrees while the thing happens.
        self.beat('Start with it flat.', 'Draw a path: straight, so shortest.')
        self.go(0.8, 'io', bend=0, az=-12, walk=0, num=1).go(None, 'lin', walk=1)
        self.beat('Now roll it.', 'Watch the number, not the shape.', least=5.4)
        self.go(None, 'io', bend=B1, az=24)
        self.beat('The path became a helix.', 'Still the shortest way on the tube.', least=4.6)
        self.go(None, 'io', az=80, el=12)
        self.beat('Why does nothing stretch?', 'It bends one way only.', least=4.6)
        self.go(None, 'io', bend=0.6 * B1, az=35, el=30)
        self.beat('The measure of it: zero.', 'Two bendings, one of them 0.')
        self.go(None, 'io', bend=B1, az=10)
        # 6. The last two beats: a question that can be answered in a comment, then the next film.
        self.beat('Your turn: wrap a ball.', 'Can paper do it without a crease?')
        self.go(0.6, num=0).go(None, 'io', bend=0.3, az=-20)
        self.beat('Next: the film that follows.', 'One line that makes you want it.')
        self.go(None, 'io', bend=B1, az=30)

    def draw(self, g, s, t):
        c = hue3(_u / (4 * A) + 0.55) * 0.75                             # colour carries a meaning: here, the place on the sheet
        g.surf(X(_u, _v, s.bend), c.astype('f4'), 0.94 * s.sheet, 0.35)
        z, w = np.linspace(-A, A, 120), np.linspace(-H_, H_, 30)
        for q in np.linspace(-A, A, 15):                                 # thin white lines: the eye reads the bending from them
            g.tube(X(q + 0 * w, w, s.bend), 0.008, WH, 0.6 * s.grid, 0.8, k=5, caps=False)
        for q in np.linspace(-H_, H_, 9):
            edge = abs(abs(q) - H_) < 1e-9
            g.tube(X(z, q + 0 * z, s.bend), 0.026 if edge else 0.008, '#C9D4DE' if edge else WH, 0.9 if edge else 0.6 * s.grid, 0.9, k=6, caps=False)
        U, V = walk()
        m = max(3, int(s.walk * (len(U) - 1)) + 1)
        L = X(U[:m], V[:m], s.bend)
        g.tube(L, 0.032, Y, 1, 1.3)                                      # yellow: the one thing to follow
        g.ball(L[-1], 0.080, OR, 1, 1.2)
        if s.num > 0.01:                                                 # the number is measured on what is drawn, never typed
            g.text(f'path: {np.linalg.norm(np.diff(L, axis=0), axis=1).sum():.2f}', -0.2, -1.90, 32, Y, s.num, weight='HEAVY')

    def verify(self):
        # 7. Every claim and every number on screen, asserted. It runs before anything is drawn.
        U, V = walk(2000)
        want = math.hypot(2.9, 1.4)
        for b in np.linspace(0, B1, 9):
            assert abs(np.linalg.norm(np.diff(X(U, V, b), axis=0), axis=1).sum() - want) < 1e-5
        assert '%.2f' % np.linalg.norm(np.diff(X(*walk(), B1), axis=0), axis=1).sum() == '%.2f' % want
        assert np.linalg.norm(X(A, 0.3, B1) - X(-A, 0.3, B1)) < 1e-12    # the two sides meet: a closed tube
