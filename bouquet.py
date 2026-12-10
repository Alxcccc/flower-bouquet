"""Arrange Gerberas and Tulips into a hand-tied bouquet.

Silhouette: a rounded spray of vivid blooms on top, a skirt of green
leaves underneath, and every stem converging into a long, slim bundle tied
with a blush-pink ribbon.

Placement aims to look arranged by hand: heads sit on a gently domed cap
with only small, irregular offsets; a large focal Gerbera crowns the centre
and heads get a little smaller toward the rim.  Species alternate and colours
are dealt out so no two neighbours share a colour family.  Lavender and
baby's breath go into the gaps that are left.

Every head also records a bloom centre, axis and start delay so the renderer
can open it from a closed bud (all heads together).
"""

import numpy as np

import flowers as F

# Palette ------------------------------------------------------------------
# (outer, inner) pairs: petal tips stay bright, the base and seams sink into
# a deep, saturated inner tone.  Same five colour families, full chroma so
# they glow against the black instead of fading to grey.
PASTELS = {
    'blush': ((1.00, 0.36, 0.66), (0.82, 0.10, 0.38)),
    'peach': ((1.00, 0.46, 0.20), (0.85, 0.19, 0.04)),
    'cream': ((1.00, 0.93, 0.80), (0.92, 0.62, 0.34)),
    'butter': ((1.00, 0.87, 0.14), (0.90, 0.53, 0.03)),
    'lilac': ((0.74, 0.36, 1.00), (0.45, 0.12, 0.80)),
}
FAMILY = {'blush': 'pink', 'peach': 'warm', 'cream': 'white',
          'butter': 'warm', 'lilac': 'purple'}

GERBERA_CENTER = ((0.24, 0.11, 0.05), (0.92, 0.60, 0.10))  # dark eye -> gold rim
TULIP_CENTER = (0.98, 0.78, 0.20)

LEAF_GREENS = [(0.30, 1.00, 0.34), (0.22, 0.86, 0.28),
               (0.48, 1.00, 0.40), (0.18, 0.76, 0.24)]
STEM_GREEN = (0.26, 0.88, 0.30)
RIBBON_PINK = (1.00, 0.28, 0.60)

SPRAY_C = np.array([0.0, -0.42, 0.0])  # centre of the cap the heads sit on
SPRAY_R = 0.8
SQUASH = 0.92                           # dome height relative to its radius
BIND = np.array([0.0, -0.98, 0.0])      # where the stems are tied together
STEM_BOTTOM = -1.75


def _head(kind, tint, rng, s=1.0):
    outer, inner = PASTELS[tint]
    if kind == 'gerbera':
        return F.gerbera(outer, inner, center=GERBERA_CENTER, radius=0.19 * s,
                         petal_w=0.16, n_petals=24, layers=2, droop=0.30,
                         rng=rng)
    return F.tulip(outer, inner, center=TULIP_CENTER, radius=0.15 * s,
                   height=0.27 * s, rng=rng)


# Species alternate around the spray; the crown is a Gerbera.
KINDS = ['gerbera', 'tulip'] * 10
KINDS = KINDS[:19]

# Colours available to each species (dealt out in order, see build()).
COLOR_POOL = {
    'gerbera': ['blush', 'cream', 'butter', 'peach', 'blush', 'cream', 'butter'],
    'tulip': ['peach', 'lilac', 'blush', 'cream', 'butter', 'blush', 'lilac'],
}


def cap_point(psi, az, r=SPRAY_R):
    return SPRAY_C + r * np.array([np.sin(psi) * np.cos(az), np.cos(psi) * SQUASH,
                                   np.sin(psi) * np.sin(az)])


def build(seed=7):
    rng = np.random.default_rng(seed)
    parts = []

    def add(part, sway=1.0):
        part.phase[:] = rng.uniform(0, F.TAU)
        h = np.clip(part.pos[:, 1] - BIND[1], 0, None)
        part.sway[:] = sway * h
        parts.append(part)

    def stem_to_bind(top):
        """Stem from a head down to the tie point, bowing in naturally."""
        ctrl = BIND + (top - BIND) * np.array([0.25, 0.55, 0.25])
        end = BIND + np.r_[rng.normal(0, 0.015), 0, rng.normal(0, 0.015)]
        return F.stem(top, ctrl, end, radius=0.006, n=70, color=STEM_GREEN)

    # --- flower heads: an even spray on a domed cap, gently irregular ------
    n_heads = 19
    spots = []
    for i in range(n_heads):
        f = (i + 0.5) / n_heads
        psi = np.radians(76) * np.sqrt(f) + rng.normal(0, 0.035)
        az = i * F.GOLDEN + rng.normal(0, 0.08)
        spots.append((f, psi, az, cap_point(psi, az, SPRAY_R + rng.uniform(-0.025, 0.025))))

    # Deal out colours so neighbours never share a colour family.
    pools = {k: list(v) for k, v in COLOR_POOL.items()}
    for pool in pools.values():
        rng.shuffle(pool)
    tints = []
    for i, (f, psi, az, pos) in enumerate(spots):
        kind = KINDS[i]
        near = {FAMILY[tints[j]] for j, s in enumerate(spots[:i])
                if np.linalg.norm(s[3] - pos) < 0.48}
        pool = pools[kind]
        pick = next((c for c in pool if FAMILY[c] not in near), pool[0])
        pool.remove(pick)
        if not pool:                                  # refill once it runs dry
            pools[kind] = COLOR_POOL[kind][:]
            rng.shuffle(pools[kind])
        tints.append(pick)

    heads, bloom_c, bloom_a, bloom_delay = [], [], [], []
    for i, ((f, psi, az, pos), kind, tint) in enumerate(zip(spots, KINDS, tints)):
        axis = F.normalize(pos - SPRAY_C + np.array([0, 0.3, 0]))
        R = F.frame(axis, twist=rng.uniform(0, F.TAU))
        s = 1.15 if i == 0 else 1.05 - 0.25 * f + rng.uniform(-0.06, 0.06)
        head = _head(kind, tint, rng, s=s).transformed(R, pos)
        head.bid[:] = i
        add(F.Part.concat([head, stem_to_bind(pos)]))
        heads.append(pos)
        bloom_c.append(pos)
        bloom_a.append(axis)
        bloom_delay.append(0.3)                    # every head opens together
    heads = np.array(heads)

    def gap_spots(count, min_head, min_self, psi_max=80):
        """Points on the cap that sit between heads rather than on them."""
        found = []
        for i in range(400):
            f = (i + 0.5) / 400
            psi = np.radians(psi_max) * np.sqrt(f)
            az = i * F.GOLDEN * 1.7
            p = cap_point(psi, az, SPRAY_R - 0.04)
            if np.min(np.linalg.norm(heads - p, axis=1)) < min_head:
                continue
            if found and np.min(np.linalg.norm(np.array(found) - p, axis=1)) < min_self:
                continue
            found.append(p)
        idx = rng.permutation(len(found))[:count]
        return [found[j] for j in idx]

    # --- lavender spikes and baby's breath tucked into the gaps ------------
    for pos in gap_spots(6, 0.17, 0.3):
        R = F.frame(pos - SPRAY_C + np.array([0, 0.5, 0]), twist=rng.uniform(0, F.TAU))
        lav = F.lavender(length=rng.uniform(0.24, 0.3),
                         color=np.array((0.70, 0.34, 1.0)) * rng.uniform(0.9, 1.05),
                         rng=rng)
        add(F.Part.concat([lav.transformed(R, pos), stem_to_bind(pos)]), sway=1.4)
    for pos in gap_spots(8, 0.16, 0.2):
        R = F.frame(pos - SPRAY_C, twist=rng.uniform(0, F.TAU))
        add(F.sprig(rng=rng, n_heads=6, spread=0.06).transformed(R, pos), sway=1.3)

    # --- leaves: a full skirt under the flowers, sloping down and out --------
    n_leaves = 40
    for k in range(n_leaves):
        az = k * F.GOLDEN * 2 + rng.uniform(-0.15, 0.15)
        tier = k % 3
        y = BIND[1] + 0.34 + 0.14 * tier + rng.uniform(-0.04, 0.04)
        rad = 0.05 + 0.12 * tier
        base = np.array([rad * np.cos(az), y, rad * np.sin(az)])
        dirn = np.array([np.cos(az), rng.uniform(0.1, 0.45) + 0.08 * tier, np.sin(az)])
        add(F.leaf(base, dirn, length=rng.uniform(0.42, 0.56),
                   width=rng.uniform(0.1, 0.14), droop=rng.uniform(0.4, 0.65),
                   color=LEAF_GREENS[k % 4], twist=rng.uniform(-0.5, 0.5)),
            sway=0.7)

    # --- stem bundle below the tie, and the ribbon -------------------------
    for dx, dz in rng.normal(0, 0.02, (16, 2)):
        top = BIND + np.r_[dx, 0.02, dz]
        bot = np.array([dx * 2.2, STEM_BOTTOM + rng.uniform(0, 0.06), dz * 2.2])
        p = F.stem(top, (top + bot) / 2, bot, radius=0.006, n=80, color=STEM_GREEN)
        add(p, sway=0.0)
    add(F.ribbon(y_top=BIND[1] + 0.03, y_bot=BIND[1] - 0.2, radius=0.055,
                 color=RIBBON_PINK), sway=0.0)

    b = F.Part.concat(parts)
    ymin, ymax = b.pos[:, 1].min(), b.pos[:, 1].max()
    shift = np.array([0, (ymin + ymax) / 2, 0], np.float32)
    b.pos -= shift
    b.bloom_c = (np.array(bloom_c) - shift).astype(np.float32)
    b.bloom_a = np.array(bloom_a, np.float32)
    b.bloom_delay = np.array(bloom_delay, np.float32)
    b.anchors = b.bloom_c + b.bloom_a * 0.05      # where loose petals come from
    return b
