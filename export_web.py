#!/usr/bin/env python3
"""Pre-render the bouquet into a self-contained web page.

The page holds every frame plus the player, so it needs no server or build
step.  The bloom plays once (18 s), then a seamless 15 s loop (rotation, sway
and falling petals all repeat exactly), with a typewritten note underneath.

Local page:   python3 export_web.py
Public site:  python3 export_web.py --out docs/index.html
"""

import argparse
import base64
import json
import os
import shutil
import zlib

import numpy as np

import bouquet
import petals
import renderer
from flowers import CHARS

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 150, 78
PERIOD = 15.0
INTRO = 18.0                      # bloom section length in seconds


def render_page(seed=7, fps=20, petal_count=26, message='', to='', sender='',
                title='~/for-you'):
    """Render every frame and return (html, stats)."""
    N = round(PERIOD * fps)       # seamless loop frames
    NI = round(INTRO * fps)       # bloom intro frames

    b = bouquet.build(seed=seed)
    ps = petals.PetalSystem(b.anchors, count=petal_count, period=PERIOD, loop=True)
    r = renderer.Renderer(b, period=PERIOD, petals=ps)
    r.sway_w = (2 * np.pi / PERIOD * 3, 2 * np.pi / PERIOD * 2)   # loop-safe sway

    # The bloom intro runs INTRO seconds; by then every head is open, so the
    # 15 s that follow repeat seamlessly (rotation, sway, petals all period P).
    times = [INTRO * i / NI for i in range(NI)] + [INTRO + PERIOD * i / N for i in range(N)]
    assert np.all(r.bloom_state(INTRO) > 0.95), 'bloom must finish before the loop'

    palette = {}
    frames = np.zeros((len(times), H * W), np.uint16)
    total = len(times)
    for i, t in enumerate(times):
        ch, col = r.project(t, W, H)
        ch, col = ch.ravel(), col.ravel()
        on = col >= 0
        idx = np.array([palette.setdefault(int(k), len(palette) + 1) for k in col[on]],
                       np.uint16)
        frames[i, on] = (idx << 4) | ch[on].astype(np.uint16)
        if (i + 1) % 60 == 0 or i + 1 == total:
            print(f'  rendered {i + 1}/{total} frames')
    assert len(palette) < 4096, f'palette too large: {len(palette)}'

    blob = base64.b64encode(zlib.compress(frames.astype('<u2').tobytes(), 9)).decode()
    colors = ['#%06x' % k for k, _ in sorted(palette.items(), key=lambda kv: kv[1])]
    meta = {
        'w': W, 'h': H, 'n': N, 'period': PERIOD, 'intro': INTRO, 'ni': NI,
        'chars': CHARS, 'palette': colors,
        'message': message, 'to': to, 'from': sender, 'title': title,
    }

    tpl = open(os.path.join(HERE, 'web', 'template.html'), encoding='utf-8').read()
    page = tpl.replace('__META__', json.dumps(meta)).replace('__BLOB__', blob)
    assert '__META__' not in page and '__BLOB__' not in page, 'template placeholders left'
    return page, {'frames': total, 'colors': len(colors), 'bytes': len(page)}


def main():
    ap = argparse.ArgumentParser(description='Render the Gerbera & Tulip bouquet into a web page.')
    ap.add_argument('--out', default=None,
                    help='where to write the page (default: both web/index.html and docs/index.html)')
    ap.add_argument('--seed', type=int, default=7, help='bouquet arrangement seed')
    ap.add_argument('--fps', type=int, default=20, help='frames per second (default 20)')
    ap.add_argument('--petals', type=int, default=26, help='number of drifting petals')
    ap.add_argument('--message', default='Every day with you blooms.', help='note under the bouquet')
    ap.add_argument('--to', default='', help='recipient, shown above the note')
    ap.add_argument('--from', dest='sender', default='', help='sender, shown below the note')
    ap.add_argument('--title', default='~/for-you', help='window title in the macOS bar')
    args = ap.parse_args()

    print(f'Rendering {W}x{H} @ {args.fps} fps, seed {args.seed}...')
    page, stats = render_page(args.seed, args.fps, args.petals, args.message,
                              args.to, args.sender, args.title)

    outs = [args.out] if args.out else [os.path.join(HERE, 'web', 'index.html'),
                                        os.path.join(HERE, 'docs', 'index.html')]
    for out in outs:
        out = os.path.abspath(out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f:
            f.write(page)
        # The page loads favicon.ico next to itself.
        icon = os.path.join(HERE, 'web', 'favicon.ico')
        dst_icon = os.path.join(os.path.dirname(out), 'favicon.ico')
        if os.path.isfile(icon) and os.path.abspath(icon) != os.path.abspath(dst_icon):
            shutil.copyfile(icon, dst_icon)
        print(f'wrote {out}')

    mb = stats['bytes'] / 1e6
    print(f"{stats['frames']} frames, {stats['colors']} colours, {mb:.1f} MB")


if __name__ == '__main__':
    main()
