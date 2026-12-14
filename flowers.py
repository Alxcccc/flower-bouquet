"""Procedural 3D geometry for the bouquet's structural elements.

Each generator returns a :class:`Part`: a cloud of sampled 3D points where
every point carries a position, a surface normal (for lighting), an RGB
colour and the ASCII character used to draw it.

This module holds the shared container, the math helpers, the flower heads
(Gerbera, Tulip), the fillers (Lavender, Baby's breath), and the pieces that
build the bouquet itself: loose petals, stems, leaves and the ribbon.

Flowers are built in a local frame where +Y is the flower's facing axis and
the base of the head sits at the origin.  :func:`frame` builds the rotation
that points that axis anywhere in the bouquet.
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
# Gerbera: strap-shaped ray petals round a big two-tone disc
# ---------------------------------------------------------------------------
def gerbera(outer, inner=None, center=((0.22, 0.10, 0.04), (0.74, 0.44, 0.09)),
            radius=0.18, petal_w=0.17, n_petals=24, layers=2,
            droop=0.32, cup=0.35, notch=True, n_center=420, rng=None):
    """A Gerbera daisy built petal by petal.

    A large domed disc of florets sits in the middle, ringed by staggered
    rings of long, strap-shaped ray petals.  Petals leave the base almost
    upright, arch out, cup across their width and fall away at the rounded
    tips, which is what gives the flower its full, round face.

    ``outer`` is the lit petal colour and ``inner`` the deeper tone tucked
    into the base and seams; each petal blends between them.
    """
    rng = rng or np.random.default_rng()
    outer = np.asarray(outer, np.float64)
    inner = np.asarray(outer * 0.55 if inner is None else inner, np.float64)
    c_inner, c_outer = np.asarray(center[0], np.float64), np.asarray(center[1], np.float64)
    parts = []

    # Domed disc on a Fibonacci (phyllotaxis) spiral.
    rc = radius * 0.34
    i = np.arange(n_center)
    rr = rc * np.sqrt((i + 0.5) / n_center)
    a = i * GOLDEN
    dome = 0.5 * rc * (1 - (rr / rc) ** 2) + 0.02 * radius
    P = np.stack([rr * np.cos(a), dome, rr * np.sin(a)], -1)
    N = normalize(np.stack([P[:, 0] * 1.6, np.full(n_center, rc), P[:, 2] * 1.6], -1))
    t = rr / rc
    ccol = lerp(c_inner, c_outer, t ** 0.7)              # dark eye -> warm rim
    ch = np.where(i % 3 == 0, ci('o'),
                  np.where(t < 0.35, ci('%'), np.where(t < 0.75, ci('*'), ci(':'))))
    parts.append(Part(P, N, np.clip(ccol, 0, 1), ch))

    # Ring of small upright florets frilling the rim of the disc.
    n_frill = 28
    for k in range(n_frill):
        ang = TAU * k / n_frill + rng.normal(0, 0.03)
        c = np.array([rc * 0.94 * np.cos(ang),
                      dome.max() * 0.55 + 0.003 * rng.normal(),
                      rc * 0.94 * np.sin(ang)])
        m = 10
        j = np.arange(m)
        zz = 1 - 2 * (j + 0.5) / m
        rq = np.sqrt(1 - zz ** 2)
        d = np.stack([rq * np.cos(j * GOLDEN), zz, rq * np.sin(j * GOLDEN)], -1)
        tint = outer * rng.uniform(0.7, 1.0)
        parts.append(Part(c + d * radius * 0.05, d, tint,
                          np.where(j % 2, ci(':'), ci('o'))))

    # Ray petals: tapered straps that rise, cup and droop at the tips.
    L = radius - rc * 0.82
    n_s, n_w = 26, 9
    s = np.linspace(0, 1, n_s)[:, None]
    w = np.linspace(-1, 1, n_w)[None, :]
    for layer in range(layers):
        count = n_petals if layer == 0 else n_petals - 2
        for k in range(count):
            ang = TAU * (k + 0.5 * layer) / count + rng.normal(0, 0.04)
            ln = L * rng.uniform(0.9, 1.04) * (1.0 if layer == 0 else 0.82)
            # Strap profile: narrow base, near-parallel sides, rounded tip.
            prof = np.sin(np.pi * np.clip(0.04 + 0.92 * s, 0, 0.96)) ** 0.35
            hw = ln * petal_w * prof * (0.72 + 0.28 * np.clip(s * 2.5, 0, 1))
            if notch:                                     # Gerbera's soft notched tip
                hw = hw * (1 - 0.22 * np.exp(-((s - 1) / 0.1) ** 2))
            radial = rc * 0.82 + ln * s
            lift = ln * (0.42 * s - droop * s ** 2)
            lift = lift + cup * ln * w ** 2 * np.sin(np.pi * s)
            if layer:
                lift = lift * 0.9 + 0.015 * radius
            lat = w * hw
            ca, sa = np.cos(ang), np.sin(ang)
            Pp = np.stack([radial * ca - lat * sa,
                           np.broadcast_to(lift, lat.shape),
                           radial * sa + lat * ca], -1)
            Np = grid_normals(Pp)
            Np[Np[..., 1] < 0] *= -1
            T = np.broadcast_to(s, lat.shape)
            shade = 0.9 + 0.1 * np.cos(np.pi * np.broadcast_to(w, lat.shape))
            pc = lerp(inner, outer, 0.3 + 0.7 * T ** 0.8)  # deep base -> vivid tip
            pc = pc * (shade * (0.9 + 0.1 * T))[..., None]
            if layer:
                pc = pc * 0.92
            pch = np.full(lat.shape, ci('*'), np.uint8)
            pch[np.abs(np.broadcast_to(w, lat.shape)) < 0.3] = ci('o')
            pch[np.broadcast_to(s, lat.shape) < 0.14] = ci('+')
            pch[np.broadcast_to(s, lat.shape) > 0.9] = ci('%')
            parts.append(Part(Pp.reshape(-1, 3), Np.reshape(-1, 3),
                              np.clip(pc, 0, 1).reshape(-1, 3), pch.ravel()))
    return Part.concat(parts)


# ---------------------------------------------------------------------------
# Tulip: two interlocking rings of broad, cupped tepals
# ---------------------------------------------------------------------------
def tulip(outer, inner=None, center=(0.96, 0.80, 0.30), radius=0.14, height=0.26,
          n_tepals=3, layers=2, cup=0.55, rng=None):
    """A tulip built from six tepals: two rings of three, offset by 60 deg.

    Each tepal sweeps out from the base and up into a rounded cup, its edges
    curling inward, so the flower reads as an egg-shaped goblet from every
    side.  ``outer`` is the lit colour and ``inner`` the deeper tone at the
    base and seams.  A small golden pistil and anther ring sits inside the cup.
    """
    rng = rng or np.random.default_rng()
    outer = np.asarray(outer, np.float64)
    inner = np.asarray(outer * 0.55 if inner is None else inner, np.float64)
    ctr = np.asarray(center, np.float64)
    parts = []
    n_s, n_w = 24, 11
    s = np.linspace(0, 1, n_s)[:, None]
    w = np.linspace(-1, 1, n_w)[None, :]
    for layer in range(layers):
        # Outer ring wider and taller; inner ring tucked inside and offset.
        scale_r = 1.0 if layer == 0 else 0.82
        scale_h = 1.0 if layer == 0 else 0.93
        for k in range(n_tepals):
            ang0 = TAU * (k + 0.5 * layer) / n_tepals
            half = np.pi / n_tepals * 1.18                # broad, overlapping span
            shape = np.sin(np.pi * np.clip(0.12 + 0.84 * s, 0, 0.93)) ** 0.5
            ph = ang0 + w * half * shape
            r0 = radius * 0.12 * scale_r
            spread = radius * 0.62 * scale_r
            rr = r0 + spread * (0.35 * s + 0.65 * s ** 0.8)
            rr = rr * (1 - cup * 0.45 * s * np.abs(w) ** 2)   # edges curl inward
            y = height * scale_h * (s ** 0.85)
            y = y - height * cup * 0.10 * s ** 2 * np.abs(w) ** 2
            P = np.stack([rr * np.cos(ph), y, rr * np.sin(ph)], -1)
            N = grid_normals(P)
            out = np.stack([P[..., 0], np.zeros_like(P[..., 1]), P[..., 2]], -1)
            N = N * np.sign(np.sum(N * out, -1, keepdims=True) + 1e-9)
            T = np.broadcast_to(s, rr.shape)
            W = np.broadcast_to(w, rr.shape)
            col = lerp(inner, outer, 0.22 + 0.78 * T ** 0.85)    # deep base -> lit tip
            seam = np.clip((np.abs(W) - 0.72) / 0.28, 0, 1) ** 1.5
            col = col * (1 - 0.2 * seam)[..., None]              # richer overlapping edges
            if layer:
                col = col * 0.92
            ch = np.full(rr.shape, ci('o'), np.uint8)
            ch[T < 0.25] = ci(':')
            ch[(T > 0.8) | (np.abs(W) > 0.75)] = ci('*')
            parts.append(Part(P.reshape(-1, 3), N.reshape(-1, 3),
                              np.clip(col, 0, 1).reshape(-1, 3), ch.ravel()))

    # Golden pistil inside the cup, ringed by six anthers.
    m = 60
    i = np.arange(m)
    zz = 1 - 2 * (i + 0.5) / m
    rq = np.sqrt(1 - zz ** 2)
    d = np.stack([rq * np.cos(i * GOLDEN), zz, rq * np.sin(i * GOLDEN)], -1)
    parts.append(Part(d * radius * 0.16 + np.array([0, height * 0.42, 0]), d,
                      ctr, ci('+')))
    for k in range(6):
        ang = TAU * k / 6
        base = np.array([0.0, height * 0.3, 0.0])
        tip = np.array([radius * 0.16 * np.cos(ang), height * 0.52,
                        radius * 0.16 * np.sin(ang)])
        parts.append(stem(base, (base + tip) / 2, tip, radius=radius * 0.035,
                          n=8, k=4, color=ctr))
    return Part.concat(parts)


# ---------------------------------------------------------------------------
# Lavender: a spike of tiny florets whorled up a tapering stalk
# ---------------------------------------------------------------------------
def lavender(length=0.34, color=(0.62, 0.36, 0.9), rng=None):
    rng = rng or np.random.default_rng()
    parts = []
    n_whorl = 34
    pts, nrms, cols, chs = [], [], [], []
    for j in range(n_whorl):
        s = j / (n_whorl - 1)
        y = length * s
        bend = 0.06 * length * s ** 2                        # spike nods over
        spread = 0.028 * (1 - 0.65 * s) + 0.004
        rf = 0.014 * (1 - 0.55 * s) + 0.004
        for k in range(5):
            a = TAU * k / 5 + j * 0.9
            c = np.array([spread * np.cos(a) + bend, y, spread * np.sin(a)])
            # tiny floret: a small sphere sampled with a Fibonacci lattice
            m = 18
            i = np.arange(m)
            zz = 1 - 2 * (i + 0.5) / m
            rr = np.sqrt(1 - zz ** 2)
            th = i * GOLDEN
            d = np.stack([rr * np.cos(th), zz, rr * np.sin(th)], -1)
            pts.append(c + d * rf * rng.uniform(0.8, 1.2))
            nrms.append(normalize(d + np.array([np.cos(a), 0, np.sin(a)])))
            tint = rng.uniform(0.75, 1.15)
            base = np.asarray(color) * tint
            if s > 0.85:
                base = base * 0.8 + np.array([0.25, 0.15, 0.35]) * 0.2
            cols.append(np.broadcast_to(base, (m, 3)))
            ch = np.where(i % 4 == 0, ci('*'), np.where(i % 2, ci('o'), ci(':')))
            chs.append(ch)
    parts.append(Part(np.concatenate(pts), np.concatenate(nrms),
                      np.clip(np.concatenate(cols), 0, 1), np.concatenate(chs)))
    parts.append(stem(np.zeros(3), np.array([0, 0.28 * length, 0]),
                      np.array([0.03 * length, 0.55 * length, 0]),
                      radius=0.005, n=28))
    return Part.concat(parts)


# ---------------------------------------------------------------------------
# Baby's breath / small filler sprays
# ---------------------------------------------------------------------------
def sprig(color=(0.97, 0.95, 1.0), n_heads=16, spread=0.09, rng=None):
    rng = rng or np.random.default_rng()
    parts = []
    for _ in range(n_heads):
        d = normalize(np.array([rng.normal(0, 0.6), 1.0, rng.normal(0, 0.6)]))
        tip = d * spread * rng.uniform(0.5, 1.0)
        parts.append(stem(np.zeros(3), tip * 0.35,
                          tip * 0.62, radius=0.0025, n=12, color=(0.22, 0.45, 0.2)))
        m = 26
        i = np.arange(m)
        zz = 1 - 2 * (i + 0.5) / m
        rr = np.sqrt(1 - zz ** 2)
        th = i * GOLDEN
        dd = np.stack([rr * np.cos(th), zz, rr * np.sin(th)], -1)
        r = 0.012 * rng.uniform(0.7, 1.2)
        tint = np.asarray(color) * rng.uniform(0.85, 1.0)
        ch = np.where(i % 3 == 0, ci('*'), np.where(i % 3 == 1, ci('.'), ci('o')))
        parts.append(Part(tip + dd * r, dd, tint, ch))
    return Part.concat(parts)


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
