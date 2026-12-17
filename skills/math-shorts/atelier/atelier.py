"""atelier: a small 3D film engine that draws on the graphics chip. Text and formulas come from Manim.

A film is a pure function of time. `script()` lays out beats (headline, reason, optional spoken sentence) and moves named
values along a timeline; `draw(g, s, t)` paints one frame from those values, in immediate mode: tubes, arrows, balls,
surfaces, particles, shader planes, labels. So any frame can be drawn alone, and a contact sheet takes seconds.
A beat lasts as long as its spoken sentence, if it has one, or as long as its text takes to read, whichever is longer:
one render serves the silent and the spoken version. Recordings are yours to make: put their lengths in audio/durees.json,
{key: seconds}, with the keys that `lines` writes. Without a recording the length is guessed from the text.

    python atelier.py lines  f_el1 [...]      -> build/<slug>.lines.json   (the sentences to record, with their keys)
    python atelier.py words  f_el1 [...]      -> every text that is too long, in seconds, with no drawing
    python atelier.py sheet  f_el1 [...]      -> build/<slug>.sheet.jpg    (24 frames + layout audit + verify())
    python atelier.py frame  f_el1 12.5       -> build/<slug>.12.5.png     (one full-size frame)
    python atelier.py render f_el1 [...]      -> build/<slug>.raw.mp4 + build/<slug>.time.json

Units: the frame is 4.5 wide and 8 high, centred, as in the Manim starter kit. With the default camera the plane
z = 0 is the frame itself. World: y up; az, el in degrees turn the camera round the target. The picture keeps its size at
the target whatever the distance `dist`, so a very large dist is an orthographic view of the same picture.
Instagram safe zone for anything that must be read: x in [-2.2, 1.78], y in [-2.12, 3.75].
"""
import hashlib
import importlib
import itertools
import json
import math
import re
import os
import subprocess
import sys
from pathlib import Path

import moderngl
import numpy as np
from numba import njit

W, H, FPS = 1080, 1920, 30
FW, FH = 4.5, 8.0
PX = H / FH
HERE = Path(__file__).resolve().parent
BUILD, CACHE = HERE / 'build', HERE / 'cache'
AUDIO = HERE / 'audio'
FONT = 'Lato'                # install it, or name another font here: widths and line limits depend on it
SAFE = dict(x0=-2.22, x1=1.79, y0=-2.14, y1=3.8)

# one palette for every film; the ground changes with the season
Y, T, B, P, WH, DIM, OR = '#FFD166', '#2FC4AE', '#6FB4FF', '#FF8FA0', '#FFFFFF', '#9FB0C0', '#FF9F5A'
PK = P                       # pink, for files where P is the point-on-the-globe function
GROUND = {
    'needham': '#0B0F14', 'exercise': '#3A0A0E', 'electric': '#0C1024', 'earth': '#071720', 'noise': '#17101F',
    'count': '#0E1712',
}


def rgb(c, a=None):
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = list(c[:3])
    return np.array(c + [a] if a is not None else c, 'f4')


def mix(a, b, u):
    return rgb(a) * (1 - u) + rgb(b) * u


def hue3(h):
    """Soft colour wheel, h in turns (arrays welcome): for angles and phases, so that h and h + 1 are the same colour."""
    return np.clip(0.60 + 0.40 * np.cos(2 * np.pi * (np.asarray(h)[..., None] - np.array([0.0, 0.36, 0.66]))), 0, 1)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x, a=0.0, b=1.0):
    x = clamp((x - a) / (b - a)) if b != a else float(x >= a)
    return x * x * (3 - 2 * x)


EASE = {
    'lin': lambda u: u,
    'io': lambda u: u * u * u * (u * (6 * u - 15) + 10),
    'in': lambda u: u * u,
    'out': lambda u: 1 - (1 - u) ** 2.4,
    'back': lambda u: 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2,
}


# ------------------------------------------------------------------ geometry helpers
@njit(cache=True)
def _frames(P, closed):
    """Rotation-minimising frames along a polyline (double reflection), so tubes never pinch."""
    n = P.shape[0]
    Tn = np.empty_like(P)
    for i in range(n):
        if closed:
            d = P[(i + 1) % n] - P[(i - 1) % n]
        elif i == 0:
            d = P[1] - P[0]
        elif i == n - 1:
            d = P[n - 1] - P[n - 2]
        else:
            d = P[i + 1] - P[i - 1]
        L = np.sqrt((d * d).sum())
        Tn[i] = d / L if L > 1e-12 else (Tn[i - 1] if i else np.array([1.0, 0.0, 0.0]))
    N = np.empty_like(P)
    a = np.array([0.0, 0.0, 1.0]) if abs(Tn[0, 2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    v = a - (a * Tn[0]).sum() * Tn[0]
    N[0] = v / np.sqrt((v * v).sum())
    for i in range(n - 1):
        v1 = P[i + 1] - P[i]
        c1 = (v1 * v1).sum()
        if c1 < 1e-18:
            N[i + 1] = N[i]
            continue
        rl = N[i] - 2 / c1 * (v1 * N[i]).sum() * v1
        tl = Tn[i] - 2 / c1 * (v1 * Tn[i]).sum() * v1
        v2 = Tn[i + 1] - tl
        c2 = (v2 * v2).sum()
        N[i + 1] = rl - 2 / c2 * (v2 * rl).sum() * v2 if c2 > 1e-18 else rl
    return Tn, N


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def arc(a, b, n=64):
    """Great-circle arc between unit vectors a and b (the short way), n points on the unit sphere."""
    a, b = unit(a), unit(b)
    w = math.acos(clamp(float(a @ b), -1, 1))
    u = np.linspace(0, 1, n)[:, None]
    if w < 1e-9:
        return np.repeat(a[None], n, 0)
    return (np.sin((1 - u) * w) * a + np.sin(u * w) * b) / math.sin(w)


def ball_mesh(nu=40, nv=20):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu + 1), np.linspace(-np.pi / 2, np.pi / 2, nv + 1))
    N = np.stack([np.cos(v) * np.sin(u), np.sin(v), np.cos(v) * np.cos(u)], -1)
    return N


def grid_index(n, m):
    i = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel()
    return np.stack([i, i + 1, i + m, i + 1, i + m + 1, i + m], 1).astype('i4').ravel()


_BALL = {k: (ball_mesh(*k).reshape(-1, 3).astype('f4'), grid_index(k[1] + 1, k[0] + 1)) for k in ((14, 8), (40, 20), (120, 60))}

# ------------------------------------------------------------------ shaders
MESH_V = '''#version 330
uniform mat4 M; in vec3 p; in vec3 n; in vec4 c; in float e; out vec3 P; out vec3 N; out vec4 C; out float E;
void main(){ gl_Position = M*vec4(p,1); P=p; N=n; C=c; E=e; }'''
MESH_F = '''#version 330
uniform vec3 eye, L; uniform vec3 ground; uniform float fog0, fog1;
in vec3 P; in vec3 N; in vec4 C; in float E; out vec4 o;
void main(){
  vec3 V=normalize(eye-P), n=normalize(N); if(dot(n,V)<0.) n=-n;
  float d=max(dot(n,L),0.), w=0.5+0.5*dot(n,L);
  float s=pow(max(dot(n,normalize(L+V)),0.),48.), r=pow(1.-max(dot(n,V),0.),3.);
  vec3 lit=C.rgb*(0.20+0.30*w+0.62*d)+0.28*s+0.30*r*C.rgb;
  vec3 c=mix(lit,C.rgb,min(E,1.))*max(E,1.);
  float f=clamp((distance(eye,P)-fog0)/(fog1-fog0),0.,1.);
  o=vec4(mix(c,ground,f*f),C.a); }'''
PT_V = '''#version 330
uniform mat4 M; uniform float k; in vec3 p; in float s; in vec4 c; out vec4 C;
void main(){ gl_Position=M*vec4(p,1); gl_PointSize=max(1.5,s*k/gl_Position.w); C=c; }'''
PT_F = '''#version 330
in vec4 C; out vec4 o; uniform float soft;
void main(){ float r=length(gl_PointCoord-.5)*2.; float a=mix(1.-smoothstep(.78,1.,r), exp(-4.*r*r)-exp(-4.), soft); if(a<=0.) discard; o=vec4(C.rgb,C.a*a); }'''
FULL_V = '''#version 330
in vec2 q; out vec2 uv; void main(){ uv=q*.5+.5; gl_Position=vec4(q,0,1); }'''
BG_F = '''#version 330
in vec2 uv; out vec4 o; uniform vec3 ground; uniform vec3 glow; uniform vec2 at; uniform float amt;
void main(){ vec2 x=(uv-.5)*vec2(4.5,8.)-at; float r=length(x*vec2(1.,.82));
  o=vec4(ground*(1.-.18*smoothstep(1.,4.6,r))+glow*amt*exp(-r*r/3.4),1.); }'''
BLUR_F = '''#version 330
in vec2 uv; out vec4 o; uniform sampler2D t; uniform vec2 d; uniform float cut;
void main(){ vec3 s=vec3(0); float w=0.; for(int i=-8;i<=8;i++){ float g=exp(-float(i*i)/22.); vec3 c=texture(t,uv+d*float(i)).rgb;
  if(cut>0.){ float m=max(c.r,max(c.g,c.b)); c*=smoothstep(cut,cut+.5,m);} s+=g*min(c,vec3(3.)); w+=g;} o=vec4(s/w,1); }'''
POST_F = '''#version 330
in vec2 uv; out vec4 o; uniform sampler2D t,b1,b2; uniform vec3 ground; uniform float bloom, scrim, seed, fade;
float h(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233))+seed)*43758.5453); }
void main(){ vec3 c=texture(t,uv).rgb+bloom*(.55*texture(b1,uv).rgb+.75*texture(b2,uv).rgb);
  float y=(uv.y-.5)*8.;
  c=mix(c,ground*.9,scrim*smoothstep(1.75,2.45,y)*.86); c=mix(c,ground*.85,.45*smoothstep(-2.2,-3.6,y));
  vec3 k=max(c-.82,0.); c=min(c,.82)+.18*(1.-exp(-k/.30)); c=mix(ground,c,fade);
  o=vec4(c+(h(gl_FragCoord.xy)-.5)*.012,1); }'''
TXT_V = '''#version 330
in vec2 q; out vec2 uv; uniform vec4 box; void main(){ uv=q*.5+.5; gl_Position=vec4(box.xy+uv*box.zw,0,1); }'''
TXT_F = '''#version 330
in vec2 uv; out vec4 o; uniform sampler2D t; uniform float a; uniform vec4 tint; uniform float plain;
void main(){ vec4 c=plain>.5?tint:texture(t,vec2(uv.x,1.-uv.y)); o=vec4(c.rgb,c.a*a); }'''
QUAD_V = '''#version 330
uniform mat4 M; in vec3 p; in vec2 q; out vec2 uv; out vec3 P; void main(){ uv=q; P=p; gl_Position=M*vec4(p,1); }'''
GLSL = '''#version 330
in vec2 uv; in vec3 P; out vec4 o; uniform float time;
#define PI 3.14159265358979
vec2 mul(vec2 a,vec2 b){return vec2(a.x*b.x-a.y*b.y,a.x*b.y+a.y*b.x);} vec2 inv(vec2 a){return vec2(a.x,-a.y)/dot(a,a);}
vec2 dvd(vec2 a,vec2 b){return mul(a,inv(b));} vec2 cexp(vec2 z){return exp(z.x)*vec2(cos(z.y),sin(z.y));}
vec2 clog(vec2 z){return vec2(.5*log(dot(z,z)),atan(z.y,z.x));}
vec2 csin(vec2 z){return vec2(sin(z.x)*cosh(z.y),cos(z.x)*sinh(z.y));}
vec3 hue(float a){ vec3 k=.5+.5*cos(6.28318*(a+vec3(0.,.33,.67))); return mix(vec3(.10,.16,.26),k,.82); }
float hash(vec2 p){ return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y); }
float gridln(float x,float w){ float d=abs(fract(x-.5)-.5)/max(fwidth(x),1e-6); return 1.-smoothstep(w,w+1.2,d); }
'''


class GPU:
    def __init__(self, ss=1):
        self.ctx = c = moderngl.create_context(standalone=True, **({'backend': 'egl'} if sys.platform == 'linux' else {}))
        c.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
        self.prog = {k: c.program(vertex_shader=v, fragment_shader=f) for k, v, f in (
            ('mesh', MESH_V, MESH_F), ('pt', PT_V, PT_F), ('bg', FULL_V, BG_F), ('blur', FULL_V, BLUR_F),
            ('post', FULL_V, POST_F), ('txt', TXT_V, TXT_F))}
        tri = c.buffer(np.array([-1, -1, 3, -1, -1, 3], 'f4'))
        quad = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4'))
        self.full = {k: c.vertex_array(self.prog[k], [(tri, '2f', 'q')]) for k in ('bg', 'blur', 'post')}
        self.tq = c.vertex_array(self.prog['txt'], [(quad, '2f', 'q')])
        self.ms = c.framebuffer([c.renderbuffer((W, H), 4, samples=8, dtype='f2')], c.depth_renderbuffer((W, H), samples=8))
        self.col = c.texture((W, H), 4, dtype='f2')
        self.col.repeat_x = self.col.repeat_y = False
        self.res = c.framebuffer([self.col])
        self.b = []
        for k in (4, 12):
            pair = []
            for _ in range(2):
                t = c.texture((W // k, H // k), 4, dtype='f2')
                t.repeat_x = t.repeat_y = False
                pair.append((t, c.framebuffer([t])))
            self.b.append(pair)
        self.out_t = c.texture((W, H), 4)
        self.out = c.framebuffer([self.out_t])
        self.quads, self.tex = {}, {}

    def sprite(self, path):
        if path not in self.tex:
            from PIL import Image
            im = Image.open(path).convert('RGBA')
            t = self.ctx.texture(im.size, 4, im.tobytes())
            t.build_mipmaps()
            t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            t.anisotropy = 4
            self.tex[path] = t
        return self.tex[path]


# ------------------------------------------------------------------ text -> sprites (Pango and LaTeX, through Manim)
_SPR = {}
SPX = PX * 2


def sprite(kind, body, size, color, weight='NORMAL'):
    """-> (png path, width, height) in frame units. kind: 'txt' (str) or 'tex' (str, or list of (latex, colour))."""
    k = hashlib.sha1(json.dumps([kind, body, size, color, weight, 3]).encode()).hexdigest()[:20]
    if k in _SPR:
        return _SPR[k]
    CACHE.mkdir(exist_ok=True)
    png, meta = CACHE / f'{k}.png', CACHE / f'{k}.json'
    if not meta.exists():
        import manim as mn
        from PIL import Image
        mn.config.media_dir = str(CACHE / 'media')
        mn.config.verbosity = 'ERROR'
        if kind == 'txt':
            m = mn.Text(body, font=FONT, font_size=size, color=color, weight=weight, line_spacing=0.75)
        else:
            parts = [(body, None)] if isinstance(body, str) else body
            m = mn.MathTex(*[p[0] for p in parts], font_size=size, color=color)
            for q, (_, c) in zip(m, parts):
                if c:
                    q.set_color(c)
        pad = 0.03
        w, h = m.width + 2 * pad, m.height + 2 * pad
        m.move_to([0, 0, 0])
        pw, ph = max(2, round(w * SPX)), max(2, round(h * SPX))
        cam = mn.Camera(pixel_width=pw, pixel_height=ph, frame_width=w, frame_height=h, background_opacity=0)
        cam.capture_mobjects([m])
        a = cam.pixel_array.astype('f4')                       # cairo premultiplies: undo, or edges go dark
        al = np.maximum(a[..., 3:], 1) / 255
        a[..., :3] = np.clip(a[..., :3] / al, 0, 255)
        Image.fromarray(a.astype('u1'), 'RGBA').save(str(png) + '.tmp', 'PNG')
        os.replace(str(png) + '.tmp', png)
        meta.write_text(json.dumps([w, h]))
    w, h = json.loads(meta.read_text())
    _SPR[k] = (str(png), w, h)
    return _SPR[k]


# ------------------------------------------------------------------ one frame's drawing list
class G:
    """Immediate-mode painter handed to draw(). Colours: '#hex' or rgb; a = opacity; e = glow (1 flat, >1 blooms)."""

    def __init__(self, gpu, film, s, t):
        self.gpu, self.film, self.s, self.t = gpu, film, s, t
        self.op, self.tr, self.pts, self.quads, self.hud, self.boxes = [], [], [], [], [], []
        az, el = math.radians(s.az), math.radians(s.el)
        self.dir = np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])
        self.right = np.array([math.cos(az), 0, -math.sin(az)])
        self.up = np.cross(self.dir, self.right)
        if s.roll:
            c, q = math.cos(math.radians(s.roll)), math.sin(math.radians(s.roll))
            self.right, self.up = c * self.right + q * self.up, c * self.up - q * self.right
        self.tgt = np.array([s.tx, s.ty, s.tz], float)
        self.D = s.dist
        self.eye = self.tgt + self.D * self.dir
        n, f = max(0.05 * self.D, self.D - 60), self.D + 80
        z = s.zoom * self.D
        R, U, F = self.right, self.up, -self.dir
        rows = [np.append(R, -R @ self.eye) * z / (FW / 2), np.append(U, -U @ self.eye) * z / (FH / 2)]
        d = np.append(F, -F @ self.eye)
        rows[0] = rows[0] + d * s.sx / (FW / 2)
        rows[1] = rows[1] + d * s.sy / (FH / 2)
        self.M = np.array([rows[0], rows[1], d * (f + n) / (f - n) - np.array([0, 0, 0, 2 * f * n / (f - n)]), d])

    # -- projection: 3D point -> frame units (x, y) and depth in front of the target plane
    def proj(self, p):
        q = self.M @ np.append(np.asarray(p, float), 1)
        return q[0] / q[3] * FW / 2, q[1] / q[3] * FH / 2, self.D - q[3]

    def facing(self, p, n):
        """> 0 when the surface at p with normal n is turned to the eye."""
        v = self.eye - np.asarray(p, float)
        return float(v @ np.asarray(n, float) / np.linalg.norm(v))

    def scr(self, x, y, d=2.0):
        """World point that shows at screen place (x, y), d in front of the scene: for a dial or a small ball that must not turn away."""
        k = 1 - d / np.linalg.norm(self.eye - self.tgt)
        return self.tgt + k * ((x - self.s.sx) * self.right + (y - self.s.sy) * self.up) + d * self.dir

    # -- solids
    def mesh(self, X, N, I, col, a=1.0, e=0.0):
        n = len(X)
        C = np.empty((n, 4), 'f4')
        col = rgb(col) if isinstance(col, str) else np.asarray(col, 'f4')
        C[:, :3] = col[..., :3] if col.ndim == 1 else col[:, :3]
        C[:, 3] = col[:, 3] * a if col.ndim == 2 and col.shape[1] == 4 else a
        E = np.empty((n, 1), 'f4')
        E[:, 0] = e
        (self.op if np.min(C[:, 3]) > 0.985 else self.tr).append((np.hstack([X.astype('f4'), N.astype('f4'), C, E]), I))

    def tube(self, P_, r=0.02, c=WH, a=1.0, e=0.5, closed=False, k=8, caps=True):
        P_ = np.asarray(P_, float)
        if np.max(a) < 0.01 or len(P_) < 2:
            return
        n = len(P_)
        Tn, N = _frames(P_, closed)
        Bn = np.cross(Tn, N)
        th = np.linspace(0, 2 * np.pi, k + 1)
        ring = np.cos(th)[None, :, None] * N[:, None] + np.sin(th)[None, :, None] * Bn[:, None]
        rr = np.broadcast_to(np.asarray(r, float), (n,))[:, None, None]
        X = (P_[:, None] + rr * ring)
        col = rgb(c) if isinstance(c, str) else np.asarray(c, 'f4')
        if col.ndim == 2:
            col = np.repeat(col, k + 1, 0)
        al = np.repeat(np.asarray(a, 'f4'), k + 1) if np.ndim(a) else a
        if closed:
            X, ring = np.concatenate([X, X[:1]]), np.concatenate([ring, ring[:1]])
            if col.ndim == 2:
                col = np.concatenate([col, col[:k + 1]])
            # the frame comes back rotated along a closed curve; harmless for a round tube away from the seam
            X[-1], ring[-1] = X[0], ring[0]
            n += 1
        if np.ndim(al):
            c4 = np.empty((n * (k + 1), 4), 'f4')
            c4[:, :3] = col
            c4[:, 3] = al
            self.mesh(X.reshape(-1, 3), ring.reshape(-1, 3), grid_index(n, k + 1), c4, 1.0, e)
        else:
            self.mesh(X.reshape(-1, 3), ring.reshape(-1, 3), grid_index(n, k + 1), col, al, e)
        if caps and not closed and not np.ndim(a) and a > 0.98:
            r0, r1 = float(np.ravel(rr)[0]), float(np.ravel(rr)[-1])
            c0 = col if col.ndim == 1 else col[0]
            c1 = col if col.ndim == 1 else col[-1]
            self.ball(P_[0], r0, c0, 1, e, lod=0)
            self.ball(P_[-1], r1, c1, 1, e, lod=0)

    def line(self, p, q, r=0.016, c=WH, a=1.0, e=0.6, **k):
        self.tube(np.array([p, q], float), r, c, a, e, **k)

    def dash(self, p, q, r=0.012, c=DIM, a=1.0, e=0.6, step=0.14, on=0.55):
        p, q = np.asarray(p, float), np.asarray(q, float)
        L = np.linalg.norm(q - p)
        n = max(1, int(L / step))
        for i in range(n):
            self.tube(np.array([p + (q - p) * i / n, p + (q - p) * (i + on) / n]), r, c, a, e, caps=False, k=6)

    def arrow(self, p, q, r=0.028, c=Y, a=1.0, e=0.6, head=None):
        p, q = np.asarray(p, float), np.asarray(q, float)
        v = q - p
        L = np.linalg.norm(v)
        if L < 1e-4 or a < 0.01:
            return
        h = min(head or 6.5 * r, 0.6 * L)
        u = v / L
        m = q - h * u
        self.tube(np.array([p, m]), min(r, h / 5), c, a, e, caps=False, k=10)
        self.tube(np.array([m, m + 1e-4 * u, q]), np.array([h / 5, h * 0.40, 1e-4]), c, a, e, caps=False, k=14)

    def ball(self, p, r, c=WH, a=1.0, e=0.0, lod=1):
        if a < 0.01 or r < 1e-5:
            return
        N, I = _BALL[((14, 8), (40, 20), (120, 60))[lod]]
        self.mesh(N * r + np.asarray(p, 'f4'), N, I, c, a, e)

    def balls(self, Q, r, c=WH, a=1.0, e=0.0):
        """Many small balls in one batch; c may be (n,3)."""
        N, I = _BALL[(14, 8)]
        Q = np.asarray(Q, 'f4')
        n, m = len(Q), len(N)
        if not n:
            return
        rr = np.broadcast_to(np.asarray(r, 'f4'), (n,))[:, None, None]
        X = (Q[:, None] + rr * N[None]).reshape(-1, 3)
        idx = (I[None] + (np.arange(n) * m)[:, None].astype('i4')).ravel()
        col = rgb(c) if isinstance(c, str) else np.asarray(c, 'f4')
        if col.ndim == 2:
            col = np.repeat(col, m, 0)
        self.mesh(X, np.tile(N, (n, 1)), idx, col, a, e)

    def surf(self, X, c, a=1.0, e=0.0):
        """Surface from a grid of points X[n, m, 3]; c one colour or [n, m, 3/4]."""
        X = np.asarray(X, float)
        n, m = X.shape[:2]
        du, dv = np.gradient(X, axis=0), np.gradient(X, axis=1)
        N = np.cross(du, dv).reshape(-1, 3)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        c = rgb(c) if isinstance(c, str) else np.asarray(c, 'f4')
        if c.ndim == 3:
            c = c.reshape(-1, c.shape[-1])
        self.mesh(X.reshape(-1, 3), N, grid_index(n, m), c, a, e)

    def fan(self, P_, c, a=0.4, e=0.9, centre=None):
        """Flat filled shape (star-shaped from its centre)."""
        P_ = np.asarray(P_, float)
        o = P_.mean(0) if centre is None else np.asarray(centre, float)
        self.surf(np.stack([np.repeat(o[None], len(P_), 0), P_]), c, a, e)

    def box(self, o, size, c, a=1.0, e=0.0, rot=None):
        o, s = np.asarray(o, float), np.asarray(size, float) / 2
        X, N, I = [], [], []
        for ax in range(3):
            for sg in (-1, 1):
                u, v = (ax + 1) % 3, (ax + 2) % 3
                for i, (p, q) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
                    x = np.zeros(3)
                    x[ax], x[u], x[v] = sg * s[ax], p * s[u], q * s[v]
                    X.append(x)
                    n = np.zeros(3)
                    n[ax] = sg
                    N.append(n)
                b = len(X) - 4
                I += [b, b + 1, b + 2, b, b + 2, b + 3]
        X, N = np.array(X), np.array(N)
        if rot is not None:
            X, N = X @ np.asarray(rot).T, N @ np.asarray(rot).T
        self.mesh(X + o, N, np.array(I, 'i4'), c, a, e)

    def slab(self, x, lo, hi, z0, z1, c, a=1.0, e=0.35, pivot=None, ang=0.0):
        """Area between two curves over x, given a thickness in z; optionally turned by ang about pivot in the picture plane."""
        x, lo, hi = np.asarray(x, float), np.broadcast_to(lo, len(x)).astype(float), np.broadcast_to(hi, len(x)).astype(float)
        ca, sa = math.cos(ang), math.sin(ang)

        def pt(xx, yy, z):
            q = np.stack([xx, yy, np.full(len(xx), float(z))], 1)
            if pivot is not None:
                dx, dy = q[:, 0] - pivot[0], q[:, 1] - pivot[1]
                q[:, 0], q[:, 1] = pivot[0] + ca * dx - sa * dy, pivot[1] + sa * dx + ca * dy
            return q
        for A, B in ((pt(x, lo, z1), pt(x, hi, z1)), (pt(x, hi, z1), pt(x, hi, z0)), (pt(x, lo, z0), pt(x, lo, z1))):
            self.surf(np.stack([A, B]), c, a, e)

    def dots(self, Q, size=0.03, c=WH, a=1.0, soft=1.0, add=True):
        """Particles. size in frame units; a may be per particle; additive glow by default."""
        Q = np.asarray(Q, 'f4')
        if not len(Q):
            return
        D = np.empty((len(Q), 8), 'f4')
        D[:, :3] = Q
        D[:, 3] = size
        D[:, 4:7] = rgb(c) if isinstance(c, str) else c
        D[:, 7] = a
        self.pts.append((D, soft, add))

    def plane(self, name, corners, **u):
        """A custom shader (film.SHADERS[name]) painted on a quad: corners = 4 points, uv (0,0),(1,0),(0,1),(1,1)."""
        self.quads.append((name, np.asarray(corners, 'f4'), u))

    # -- words
    def _put(self, spr, x, y, a, anchor, kind, sc=1.0, key=None):
        png, w, h = spr
        w, h = w * sc, h * sc
        x0 = x - {'l': 0, 'c': w / 2, 'r': w}[anchor]
        if kind == 'label':                                    # a label that follows a moving point stays readable
            x0 += clamp(SAFE['x0'] + 0.01 - x0, 0, 0.5) - clamp(x0 + w - SAFE['x1'] + 0.01, 0, 0.5)
        self.hud.append((png, x0, y - h / 2, w, h, a))
        if a > 0.35 and kind:
            self.boxes.append((kind, key, x0 + 0.03 * sc, y - h / 2 + 0.03 * sc, x0 + w - 0.03 * sc, y + h / 2 - 0.03 * sc))

    def text(self, body, x, y, size=20, c=WH, a=1.0, anchor='c', weight='NORMAL', maxw=None, kind='label', sc=1.0):
        if a < 0.01:
            return
        sp = sprite('txt', body, size, c, weight)
        self._put(sp, x, y, a, anchor, kind, sc * (min(1, maxw / sp[1]) if maxw else 1), body)

    def tex(self, body, x, y, size=40, c=WH, a=1.0, anchor='c', plate=0.0, maxw=3.8, kind='label', sc=1.0):
        if a < 0.01:
            return
        sp = sprite('tex', body, size, c)
        sc *= min(1, maxw / sp[1])
        if plate:
            w, h = sp[1] * sc + 0.16, sp[2] * sc + 0.12
            x0 = x - {'l': 0.08, 'c': w / 2, 'r': w - 0.08}[anchor]
            self.hud.append((None, x0, y - h / 2, w, h, a * plate))
        self._put(sp, x, y, a, anchor, kind, sc, str(body))

    def at(self, p, body, dx=0.0, dy=0.0, size=20, c=WH, a=1.0, anchor='c', weight='NORMAL', tex=False, n=None, plate=0.0):
        """Label pinned to a 3D point; n = surface normal there: the label fades when it turns away."""
        x, y, _ = self.proj(p)
        if n is not None:
            a *= smooth(self.facing(p, n), 0.02, 0.22)
        if tex:
            self.tex(body, x + dx, y + dy, size, c, a, anchor, plate)
        else:
            self.text(body, x + dx, y + dy, size, c, a, anchor, weight)

    def image(self, path, x, y, h, a=1.0):
        from PIL import Image
        w0, h0 = Image.open(path).size
        self.hud.append((str(path), x - h * w0 / h0 / 2, y - h / 2, h * w0 / h0, h, a))

    def rect(self, x, y, w, h, c, a=1.0):
        """A flat bar fixed to the screen: left edge x, centre y."""
        if w > 1e-4 and a > 0.01:
            self.hud.append((c, x, y - h / 2, w, h, a))

    def veil(self, x0, y0, x1, y1, a):
        self.hud.append((None, x0, y0, x1 - x0, y1 - y0, a))

    # -- submit
    def flush(self):
        g, c, f, s = self.gpu, self.gpu.ctx, self.film, self.s
        gr = rgb(GROUND.get(f.ground, f.ground))
        mdl = moderngl
        g.ms.use()
        g.ms.clear(*gr, 1.0, depth=1.0)
        c.disable(mdl.DEPTH_TEST)
        c.blend_func = mdl.SRC_ALPHA, mdl.ONE_MINUS_SRC_ALPHA
        b = g.prog['bg']
        b['ground'], b['glow'], b['at'], b['amt'] = tuple(gr), tuple(rgb(f.glow)), (s.sx, s.sy), f.glow_amt
        g.full['bg'].render()
        c.enable(mdl.DEPTH_TEST)
        Mb = self.M.T.astype('f4').tobytes()
        for name, Q, u in self.quads:
            if name not in g.quads:
                pr = c.program(vertex_shader=QUAD_V, fragment_shader=GLSL + f.SHADERS[name])
                g.quads[name] = pr
            pr = g.quads[name]
            pr['M'].write(Mb)
            for k, v in dict(time=self.t, **u).items():
                if k in pr:
                    if isinstance(v, np.ndarray):
                        n = getattr(pr[k], 'array_length', 1)           # the driver drops array slots nobody reads
                        v = v.astype('f4')
                        pr[k].write((v[:n] if n > 1 else v).tobytes())
                    else:
                        pr[k] = v
            D = np.hstack([Q, np.array([[0, 0], [1, 0], [0, 1], [1, 1]], 'f4')])
            vb = c.buffer(D.tobytes())
            va = c.vertex_array(pr, [(vb, '3f 2f', 'p', 'q')] if 'q' in pr else [(vb, '3f 8x', 'p')])
            va.render(mdl.TRIANGLE_STRIP)
            va.release()
            vb.release()
        mp = g.prog['mesh']
        mp['M'].write(Mb)
        L = self.dir * 0.55 + self.up * 0.75 - self.right * 0.45
        mp['eye'], mp['L'], mp['ground'] = tuple(self.eye), tuple(L / np.linalg.norm(L)), tuple(gr)
        mp['fog0'], mp['fog1'] = self.D + s.fog, self.D + s.fog + 14.0
        for lst, depth in ((self.op, True), (self.tr, False)):
            if not lst:
                continue
            off, VV, II = 0, [], []
            for v, i in lst:
                VV.append(v)
                II.append(i + off)
                off += len(v)
            VV, II = np.concatenate(VV), np.concatenate(II).astype('i4')
            vb, ib = c.buffer(VV.tobytes()), c.buffer(II.tobytes())      # fresh buffers: reused ones lose triangles on some Windows drivers
            va = c.vertex_array(mp, [(vb, '3f 3f 4f 1f', 'p', 'n', 'c', 'e')], ib)
            g.ms.depth_mask = depth
            va.render(mdl.TRIANGLES)
            for q in (va, vb, ib):
                q.release()
        g.ms.depth_mask = False
        pp = g.prog['pt']
        for D, soft, add in self.pts:
            pp['M'].write(Mb)
            pp['k'], pp['soft'] = float(s.zoom * self.D * PX), float(soft)
            c.blend_func = (mdl.SRC_ALPHA, mdl.ONE) if add else (mdl.SRC_ALPHA, mdl.ONE_MINUS_SRC_ALPHA)
            vb = c.buffer(D.tobytes())
            va = c.vertex_array(pp, [(vb, '3f 1f 4f', 'p', 's', 'c')])
            va.render(mdl.POINTS)
            va.release()
            vb.release()
        g.ms.depth_mask = True
        c.disable(mdl.DEPTH_TEST)
        c.copy_framebuffer(g.res, g.ms)
        c.disable(mdl.BLEND)
        bl = g.prog['blur']
        src, cut = g.col, 0.62
        for (t0, f0), (t1, f1) in g.b:
            src.use(0)
            f0.use()
            bl['t'], bl['d'], bl['cut'] = 0, (1.0 / t0.width, 0), cut
            g.full['blur'].render()
            t0.use(0)
            f1.use()
            bl['d'], bl['cut'] = (0, 1.0 / t0.height), 0.0
            g.full['blur'].render()
            src, cut = t1, 0.0
        g.out.use()
        po = g.prog['post']
        g.col.use(0)
        g.b[0][1][0].use(1)
        g.b[1][1][0].use(2)
        po['t'], po['b1'], po['b2'] = 0, 1, 2
        po['ground'], po['bloom'], po['scrim'], po['seed'], po['fade'] = tuple(gr), f.bloom, 1.0, self.t % 10, float(s.fade)
        g.full['post'].render()
        c.enable(mdl.BLEND)
        c.blend_func = mdl.SRC_ALPHA, mdl.ONE_MINUS_SRC_ALPHA
        tp = g.prog['txt']
        for png, x, y, w, h, a in self.hud:
            tp['box'] = (x / (FW / 2), y / (FH / 2), w / (FW / 2), h / (FH / 2))
            flat = png is None or png[0] == '#'
            tp['a'], tp['plain'] = float(clamp(a)), float(flat)
            if flat:
                tp['tint'] = (*(gr * 0.8 if png is None else rgb(png)), 1.0)
            else:
                g.sprite(png).use(0)
                tp['t'] = 0
            g.tq.render(mdl.TRIANGLE_STRIP)
        return np.frombuffer(g.out.read(components=3, alignment=1), 'u1').reshape(H, W, 3)[::-1]


# ------------------------------------------------------------------ the film: timeline
class S:
    pass


class Film:
    slug = tag = ''
    ground, glow, glow_amt, bloom = 'needham', '#2A5C8A', 0.28, 0.55
    SHADERS = {}
    HEAD, SUB = 31, 20.5          # headline and reason sizes
    vars = {}
    subs = []                     # one translated line per beat, shown under the spoken sentence. Empty = no subtitles
    SUBT, SUBW = 12.6, 13.6      # size of the translated line, and of the spoken line above it
    BASE = dict(az=0.0, el=0.0, roll=0.0, dist=14.0, zoom=1.0, tx=0.0, ty=0.0, tz=0.0, sx=-0.2, sy=-0.1, fog=40.0, fade=1.0)

    def __init__(self):
        self.now, self.beats, self.tracks = 0.0, [], {}
        for k, v in {**self.BASE, **self.vars}.items():
            self.tracks[k] = [(0.0, 0.0, float(v), float(v), 'lin')]
        self.dur_ = json.loads((AUDIO / 'durees.json').read_text()) if (AUDIO / 'durees.json').exists() else {}
        self.missing = 0
        self._end = 0.0
        self.script()
        self._close()
        self.total = round(self.now + 0.4, 3)

    # -- writing
    def _voice(self, wo):
        k = hashlib.sha1(wo.strip().encode()).hexdigest()[:16]
        if k in self.dur_:
            return k, self.dur_[k]
        self.missing += 1
        return k, len(wo) / 14.5

    def _close(self):
        if self.beats:
            self.now = max(self.now, self._end)

    def beat(self, line, why='', wo='', least=2.4, tail=0.30):
        """Next sentence. It stays until its voice, its reading time and its moves are all over."""
        self._close()
        k, d = self._voice(wo) if wo else ('', 0.0)
        read = 0.9 + len(line.replace('\n', ' ') + why) / 21
        self.beats.append(dict(t=self.now, line=line, why=why, wo=wo, key=k, voice=d))
        self._end = self.now + max(least, d + 0.18 + tail, read)
        return self

    @property
    def left(self):
        """Time left in this beat."""
        return max(0.3, self._end - self.now)

    def go(self, dur=None, ease='io', at=0.0, hold=True, **to):
        """Move values to targets. dur None = the rest of the beat. hold=False leaves the clock where it is."""
        dur = self.left - at if dur is None else dur
        t0 = self.now + at
        for k, v in to.items():
            tr = self.tracks[k]
            tr.append((t0, t0 + dur, self.val(k, t0), float(v), ease))
        if hold:
            self.now = t0 + dur
        return self

    def set(self, **to):
        return self.go(0.0, **to)

    def wait(self, d=None):
        self.now += self.left if d is None else d
        return self

    def val(self, k, t):
        last = self.tracks[k][0]
        for seg in self.tracks[k]:
            if seg[0] <= t + 1e-9:
                last = seg
            else:
                break
        t0, t1, a, b, e = last
        # t1 <= t0: a .set() whose frame falls up to 1e-9 s before it
        return b if t >= t1 or t1 <= t0 else a + (b - a) * EASE[e]((t - t0) / (t1 - t0))

    def state(self, t):
        s = S()
        for k in self.tracks:
            setattr(s, k, self.val(k, t))
        return s

    def script(self):
        raise NotImplementedError

    def draw(self, g, s, t):
        raise NotImplementedError

    def verify(self):
        raise NotImplementedError('verify(): assert every number the film shows')

    def spoken(self, i):
        """Beat i's spoken sentence, cut at its pauses into pieces that fit on one line: [(time it starts, piece), ...].
        The times share the voice out by number of letters, so they are close to the voice, not measured from it."""
        b = self.beats[i]
        if 'said' not in b:
            q = re.split(r'(?<=[.:?!,]) +', b['wo'].strip())
            wide = lambda p: max(sprite('txt', x, self.SUBW, '#FFFFFF', 'NORMAL')[1] for x in p)
            for n in range(len(q)):                  # as few pieces as fit; of those, the cut whose longest piece is shortest
                cuts = [[' '.join(q[a:z]) for a, z in zip((0, *c), (*c, len(q)))] for c in itertools.combinations(range(1, len(q)), n)]
                parts = min(cuts, key=lambda p: max(map(len, p)))
                if wide(parts) <= 3.95 / 0.9:
                    break
            end = self.beats[i + 1]['t'] if i + 1 < len(self.beats) else self.total
            d, n, at = b['voice'] or 0.9 * (end - b['t']), sum(map(len, parts)), 0
            b['said'] = []
            for q in parts:
                b['said'].append((b['t'] + d * at / max(1, n), q))
                at += len(q)
        return b['said']

    # -- one frame
    def frame(self, gpu, t):
        s = self.state(t)
        g = G(gpu, self, s, t)
        self.draw(g, s, t)
        g.text(self.tag, -0.2, 3.62, 14.5, DIM, 1.0, weight='SEMIBOLD', kind='tag')
        for i, b in enumerate(self.beats):
            t1 = self.beats[i + 1]['t'] if i + 1 < len(self.beats) else self.total + 9
            if b['t'] - 1e-6 <= t < t1 + 0.28:
                a_in = 1.0 if i == 0 else smooth(t, b['t'], b['t'] + 0.32)
                a = a_in * (1 - smooth(t, t1, t1 + 0.22))
                if a < 0.01:
                    continue
                dy = -0.10 * (1 - a_in) + 0.08 * smooth(t, t1, t1 + 0.22)
                k = 'cap' if t < t1 and a_in > 0.99 else None
                sps = [sprite('txt', q, self.HEAD, WH, 'HEAVY') for q in b['line'].split('\n')]
                sc = min(1, 3.95 / max(q[1] for q in sps))
                top, h = 3.40, 0.0
                for q, sp in zip(b['line'].split('\n'), sps):
                    lh = 0.43 * sc if len(sps) > 1 else sp[2] * sc
                    g._put(sp, -0.2, top - h - lh / 2 + dy, a, 'c', k, sc, q)
                    h += lh
                if b['why']:
                    s2 = sprite('txt', b['why'], self.SUB, '#C9D4DE', 'NORMAL')
                    sc2 = min(1, 3.95 / s2[1])
                    g._put(s2, -0.2, top - h - 0.10 - s2[2] * sc2 / 2 + dy, a, 'c', k, sc2, b['why'])
                if self.subs:
                    g.veil(-2.25, -2.17, FW / 2, -1.79, 0.55 * a)
                    said = [q for at, q in self.spoken(i) if at <= t][-1:] or [self.spoken(i)[0][1]]
                    for q, size, y, c in ((said[0], self.SUBW, -1.83, '#FFFFFF'), (self.subs[i], self.SUBT, -2.035, '#A9CFFF')):
                        s3 = sprite('txt', q, size, c, 'NORMAL')
                        g._put(s3, -0.2, y, a, 'c', k and 'sub', min(1, 3.95 / s3[1]), q)
        return g.flush(), g.boxes


def audit(film, gpu, times, keep=True):
    """Draw the given frames; return images and layout faults (outside the safe zone, or words on top of words)."""
    ims, bad = [], {}
    n_ = lambda b: re.sub(r'\d', '#', str(b))          # one line per label, whatever number it shows
    for t in times:
        im, boxes = film.frame(gpu, t)
        if keep:
            ims.append(im.copy())
        for k, b, x0, y0, x1, y1 in boxes:
            if x0 < SAFE['x0'] or x1 > SAFE['x1'] or y0 < SAFE['y0'] or y1 > SAFE['y1']:
                bad.setdefault(('outside', k, n_(b)), (round(t, 1), [round(v, 2) for v in (x0, y0, x1, y1)]))
        for i in range(len(boxes)):
            for j in range(i):
                a, b = boxes[i], boxes[j]
                w, h = min(a[4], b[4]) - max(a[2], b[2]), min(a[5], b[5]) - max(a[3], b[3])
                if w > 0.02 and h > 0.02:
                    bad.setdefault(('overlap', *sorted((n_(a[1]), n_(b[1])))), round(t, 1))
    return ims, bad


def load(name):
    sys.path.insert(0, str(HERE))
    return importlib.import_module(name).FILM()


def words(f):
    """Every text that is too long for its place, all at once."""
    bad = []
    if f.subs:
        if len(f.subs) != len(f.beats):
            bad.append(('subtitles', len(f.subs), 'beats', len(f.beats)))
        for q, size in [(q, f.SUBT) for q in f.subs] + [(q, f.SUBW) for i in range(len(f.beats)) for _, q in f.spoken(i)]:
            sp = sprite('txt', q, size, WH, 'NORMAL')
            if 3.95 / sp[1] < 0.86:
                bad.append(('subtitle too long', q, f'{3.95 / sp[1]:.2f} < 0.86'))
    for b in f.beats:
        for k, size, lim in (('line', f.HEAD, 0.70), ('why', f.SUB, 0.74)):
            if b[k]:
                for q in b[k].split('\n'):
                    sp = sprite('txt', q, size, WH if k == 'line' else '#C9D4DE', 'HEAVY' if k == 'line' else 'NORMAL')
                    if 3.95 / sp[1] < lim:
                        bad.append(('too long', q, f'{3.95 / sp[1]:.2f} < {lim}'))
    return bad


def check(f):
    f.verify()
    bad = words(f)
    assert not bad, bad
    assert 20 <= f.total <= 75, ('length', f.total)


def main():
    cmd, names = sys.argv[1], sys.argv[2:]
    BUILD.mkdir(exist_ok=True)
    if cmd == 'lines':
        for n in names:
            f = load(n)
            (BUILD / f'{f.slug}.lines.json').write_text(json.dumps([{k: b[k] for k in ('line', 'why', 'wo', 'key')} for b in f.beats],
                                                                   ensure_ascii=False, indent=1), encoding='utf-8')
            print(f.slug, len(f.beats), 'beats', f.total, 's', f.missing, 'voices missing')
        return
    if cmd == 'words':
        for n in names:
            f = load(n)
            print('\n    '.join([f'{n} {f.total:.1f} s', *map(str, words(f) or ['texts ok'])]))
        return
    gpu = GPU()
    from PIL import Image
    if cmd == 'frame':
        f = load(names[0])
        for t in names[1:]:
            im, _ = f.frame(gpu, float(t))
            Image.fromarray(im).save(BUILD / f'{f.slug}.{t}.png')
        return
    rc = 0
    for n in names:
        f = load(n)
        try:
            check(f)
        except AssertionError as e:
            print(n, 'CHECK FAILED', e.args)
            rc = 1
            if cmd == 'render':
                continue
        if cmd == 'sheet':
            k = 24
            ts = [f.total * (i + 0.5) / k for i in range(k)]
            ts[0] = 0.0
            ims, bad = audit(f, gpu, ts)
            _, more = audit(f, gpu, np.arange(0.5, f.total, 0.5), keep=False)
            sh = Image.new('RGB', (270 * 8, 480 * 3))
            for i, im in enumerate(ims):
                sh.paste(Image.fromarray(im).resize((270, 480), Image.LANCZOS), (270 * (i % 8), 480 * (i // 8)))
            sh.save(BUILD / f'{f.slug}.sheet.jpg', quality=88)
            print(n, f.slug, f'{f.total:.1f}s', len(f.beats), 'beats', f.missing, 'voices missing')
            for q, v in {**more, **bad}.items():
                print('   ', q, v)
        elif cmd == 'render':
            out = BUILD / f'{f.slug}.raw.mp4'
            nf = int(round(f.total * FPS))
            ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                                   '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '4',
                                   '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart',
                                   '-vf', 'scale=out_color_matrix=bt709', str(out)], stdin=subprocess.PIPE)
            for i in range(nf):
                im, _ = f.frame(gpu, i / FPS)
                ff.stdin.write(im.tobytes())
            ff.stdin.close()
            assert ff.wait() == 0
            (BUILD / f'{f.slug}.time.json').write_text(json.dumps({'total': nf / FPS, 'beats': f.beats}, ensure_ascii=False, indent=1),
                                                       encoding='utf-8')
            print(n, 'rendered', f'{nf / FPS:.1f}s', f.missing, 'voices missing', flush=True)
    sys.exit(rc)


if __name__ == '__main__':
    main()
