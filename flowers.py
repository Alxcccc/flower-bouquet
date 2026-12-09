"""Procedural 3D geometry for the bouquet's structural elements.

Each generator returns a :class:`Part`: a cloud of sampled 3D points where
every point carries a position, a surface normal (for lighting), an RGB
colour and the ASCII character used to draw it.

This module holds the shared container, the math helpers, and the pieces
that build the bouquet itself: loose petals, stems, leaves and the ribbon.
The flower heads (Gerbera, Tulip, Lavender, Baby's breath) are added in the
next stage.
"""

import numpy as np

TAU = 2.0 * np.pi
GOLDEN = np.pi * (3.0 - np.sqrt(5.0))

# Every point stores an index into this table.
CHARS = " .:+*o%#=~-'@"
_CI = {c: i for i, c in enumerate(CHARS)}


def ci(c):
    return _CI[c]


# ---------------------------------------------------------------------------
# Point cloud container
# ---------------------------------------------------------------------------
class Part:
    def __init__(self, pos, nrm, col, ch, sway=None):
        self.pos = np.asarray(pos, np.float32).reshape(-1, 3)
        n = len(self.pos)
        self.nrm = np.asarray(nrm, np.float32).reshape(-1, 3)
        self.col = np.broadcast_to(np.asarray(col, np.float32), (n, 3)).copy()
        self.ch = np.broadcast_to(np.asarray(ch, np.uint8), (n,)).copy()
        # Sway: amplitude weight and phase per point (filled in by bouquet).
        self.sway = np.zeros(n, np.float32) if sway is None else sway
        self.phase = np.zeros(n, np.float32)
        self.bid = np.full(n, -1, np.int32)      # flower head index for blooming

    def __len__(self):
        return len(self.pos)

    def transformed(self, R, t=(0, 0, 0)):
        R = np.asarray(R, np.float32)
        p = Part(self.pos @ R.T + np.asarray(t, np.float32), self.nrm @ R.T,
                 self.col, self.ch, self.sway.copy())
        p.phase = self.phase.copy()
        p.bid = self.bid.copy()
        return p

    @staticmethod
    def concat(parts):
        parts = [p for p in parts if len(p)]
        out = Part(np.concatenate([p.pos for p in parts]),
                   np.concatenate([p.nrm for p in parts]),
                   np.concatenate([p.col for p in parts]),
                   np.concatenate([p.ch for p in parts]),
                   np.concatenate([p.sway for p in parts]))
        out.phase = np.concatenate([p.phase for p in parts])
        out.bid = np.concatenate([p.bid for p in parts])
        return out


# ---------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------
def normalize(v, axis=-1):
    v = np.asarray(v, np.float64)
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.where(n < 1e-9, 1.0, n)


def grid_normals(P):
    """Normals of a parametric surface sampled on a (u, v, 3) grid."""
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    n = np.cross(du, dv)
    bad = np.linalg.norm(n, axis=-1) < 1e-12
    n[bad] = (0.0, 1.0, 0.0)
    return normalize(n)


def frame(axis, twist=0.0):
    """Rotation matrix mapping local +Y onto ``axis`` (with a twist about it)."""
    a = normalize(axis)
    ref = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 0, 1.0])
    x = normalize(np.cross(a, ref))
    z = np.cross(x, a)
    c, s = np.cos(twist), np.sin(twist)
    x, z = c * x + s * z, -s * x + c * z
    return np.column_stack([x, a, z])


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def lerp(a, b, t):
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    t = np.asarray(t, np.float64)[..., None]
    return a + (b - a) * t


def bezier(p0, p1, p2, t):
    t = np.asarray(t)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


# ---------------------------------------------------------------------------
# A single loose petal (used by the falling-petal system)
# ---------------------------------------------------------------------------
def petal_template(length=0.034, width=0.024):
    """A small cupped oval in the local XZ plane, centred on the origin."""
    pts, ch = [], []
    for ring, (rf, n, c) in enumerate([(0.0, 1, 'o'), (0.5, 6, 'o'), (1.0, 10, '*')]):
        a = np.linspace(0, TAU, n, endpoint=False) + ring * 0.3
        x = rf * length * 0.5 * np.cos(a)
        z = rf * width * 0.5 * np.sin(a)
        y = 0.35 * (x ** 2 / (length * 0.5) + z ** 2 / (width * 0.5))
        pts.append(np.stack([x, y, z], -1))
        ch += [ci(c)] * n
    return np.concatenate(pts), np.array(ch, np.uint8)


# ---------------------------------------------------------------------------
# Stems: thin tubes along a quadratic Bezier
# ---------------------------------------------------------------------------
def stem(p0, p1, p2, radius=0.008, n=60, k=6, color=(0.25, 0.5, 0.18)):
    t = np.linspace(0, 1, n)
    C = bezier(np.asarray(p0), np.asarray(p1), np.asarray(p2), t)
    T = normalize(np.gradient(C, axis=0))
    ref = np.where(np.abs(T[:, 1:2]) < 0.9, [[0, 1.0, 0]], [[1.0, 0, 0]])
    U = normalize(np.cross(T, ref))
    V = np.cross(T, U)
    a = np.linspace(0, TAU, k, endpoint=False)
    ring = (np.cos(a)[None, :, None] * U[:, None, :]
            + np.sin(a)[None, :, None] * V[:, None, :])
    P = C[:, None, :] + radius * ring
    shade = 0.85 + 0.15 * np.cos(a)[None, :]
    col = np.asarray(color)[None, None, :] * shade[..., None] * np.ones((n, 1, 1))
    ch = np.where(np.arange(n)[:, None] % 4 == 0, ci('+'), ci(':')) * np.ones((1, k), int)
    return Part(P.reshape(-1, 3), ring.reshape(-1, 3), col.reshape(-1, 3),
                ch.astype(np.uint8).ravel())


# ---------------------------------------------------------------------------
# Leaves: curved blades with pointed tips, a folded midrib and veins
# ---------------------------------------------------------------------------
def leaf(base, direction, length=0.36, width=0.075, droop=0.45, fold=0.35,
         color=(0.18, 0.55, 0.2), twist=0.0, n_s=64, n_w=13):
    d = normalize(direction)
    down = np.array([0, -1.0, 0]) - np.dot([0, -1.0, 0], d) * d
    g = normalize(down if np.linalg.norm(down) > 1e-3 else np.array([1.0, 0, 0]))
    side = np.cross(d, g)
    c, s_ = np.cos(twist), np.sin(twist)
    g, side = c * g + s_ * side, -s_ * g + c * side

    s = np.linspace(0, 1, n_s)[:, None]
    w = np.linspace(-1, 1, n_w)[None, :]
    # Lanceolate outline: narrow petiole, widest ~35%, sharp pointed tip.
    hw = width * (s ** 0.55) * (1 - s) ** 0.9 * 2.1
    lat = w * hw
    along = length * s
    bend = droop * length * s ** 2                       # arches over / down
    vfold = -fold * np.abs(lat)                          # V-shaped midrib fold
    wave = 0.12 * hw * np.sin(s * 22 + w * 2)            # gently rippled edge
    P = (np.asarray(base)[None, None, :]
         + along[..., None] * d + (bend + vfold + wave * np.abs(w))[..., None] * g
         + lat[..., None] * side)
    N = grid_normals(P)

    S = np.broadcast_to(s, lat.shape)
    W = np.broadcast_to(w, lat.shape)
    col = np.asarray(color)[None, None, :] * (0.75 + 0.35 * S[..., None] * (1 - S[..., None]) * 2)
    rib = np.abs(W) < 0.1
    vein = (np.abs(np.sin((S * 9 - np.abs(W) * 1.4) * np.pi)) < 0.18) & ~rib
    col[rib] = col[rib] * 0.65 + np.array([0.7, 0.85, 0.45]) * 0.35
    col[vein] *= 1.18
    edge = np.abs(W) > 0.85
    col[edge] *= 0.9
    ch = np.full(lat.shape, ci('='), np.uint8)
    ch[vein] = ci('-')
    ch[rib] = ci(':')
    ch[edge] = ci('=')
    return Part(P.reshape(-1, 3), N.reshape(-1, 3),
                np.clip(col, 0, 1).reshape(-1, 3), ch.ravel())


# ---------------------------------------------------------------------------
# Ribbon: a band spiralled round the stem bundle, with two trailing tails
# ---------------------------------------------------------------------------
def ribbon(y_top=-0.9, y_bot=-1.12, radius=0.07, turns=3.0,
           color=(1.0, 0.35, 0.65), width=0.045):
    parts = []
    # Spiral band
    u = np.linspace(0, 1, 420)[:, None]
    w = np.linspace(-1, 1, 7)[None, :]
    a = TAU * turns * u
    y = y_top + (y_bot - y_top) * u + w * width * 0.5
    r = radius * (1 + 0.15 * np.cos(a * 0.5)) + 0.004 * w ** 2
    P = np.stack([r * np.cos(a) * np.ones_like(w), y, r * np.sin(a) * np.ones_like(w)], -1)
    N = normalize(np.stack([np.cos(a) * np.ones_like(w), 0.15 * np.ones_like(y),
                            np.sin(a) * np.ones_like(w)], -1))
    shade = 0.8 + 0.2 * np.cos(np.pi * w)
    col = np.asarray(color) * shade[..., None] * np.ones_like(u)[..., None]
    W = np.broadcast_to(w, y.shape)
    ch = np.where(np.abs(W) > 0.7, ci('-'), ci('='))
    parts.append(Part(P.reshape(-1, 3), N.reshape(-1, 3), col.reshape(-1, 3),
                      ch.astype(np.uint8).ravel()))

    # Knot and two loose tails that flutter down and outward
    knot = np.array([0.0, y_top, -radius * 1.1])
    for sgn in (-1, 1):
        s = np.linspace(0, 1, 120)[:, None]
        w = np.linspace(-1, 1, 6)[None, :]
        cx = sgn * (0.03 + 0.2 * s) + 0.03 * np.sin(s * 8) * sgn
        cy = -0.42 * s
        cz = -0.03 * s + 0.02 * np.sin(s * 10 + sgn)
        P = (knot + np.stack([cx + w * 0.022, cy + w * 0.012, cz + 0 * w], -1))
        N = grid_normals(P)
        N[N[..., 2] > 0] *= -1
        col = np.asarray(color) * (0.85 + 0.15 * np.cos(np.pi * w))[..., None] * np.ones_like(s)[..., None]
        ch = np.where(np.abs(np.broadcast_to(w, P.shape[:2])) > 0.7, ci('-'), ci('='))
        parts.append(Part(P.reshape(-1, 3), N.reshape(-1, 3), col.reshape(-1, 3),
                          ch.astype(np.uint8).ravel()))
    i = np.arange(160)
    zz = 1 - 2 * (i + 0.5) / 160
    rq = np.sqrt(1 - zz ** 2)
    d = np.stack([rq * np.cos(i * GOLDEN), zz, rq * np.sin(i * GOLDEN)], -1)
    parts.append(Part(knot + d * np.array([0.035, 0.025, 0.025]), d,
                      np.asarray(color) * 0.95, ci('o')))
    return Part.concat(parts)
