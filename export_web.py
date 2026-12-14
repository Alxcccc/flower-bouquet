#!/usr/bin/env python3
"""Pre-render the bouquet into a self-contained web page.

The page holds every frame plus the player, so it needs no server or build
step.  The bloom plays once (18 s), then a seamless 15 s loop (rotation, sway
and falling petals all repeat exactly), with a typewritten note underneath.

The gift page is built for the midnight deploy; the countdown page is the
entry point until then. Neither page redirects on a timer: the countdown just
shows zeros when it reaches the unlock date, and the gift is published as
index.html by the scheduled deploy.

Local preview:  python3 export_web.py --out web/index.html --wait-out web/wait.html
Custom gift:    python3 export_web.py --to NAME --from NAME --message "..." --out .build/gift/index.html --wait-out .build/wait.html

The keepsake photo and video live outside Git in web/keepsakes/ (see README).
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
FONT = os.path.join(HERE, 'web', 'cactus-jack.woff')
CANDLE = os.path.join(HERE, 'web', 'keepsakes', 'candle.jpg')
JUNTOS = os.path.join(HERE, 'web', 'keepsakes', 'together.mp4')
UNLOCK = '2026-12-25T00:00:00'    # local time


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
    with open(FONT, 'rb') as fh:
        font = 'data:font/woff;base64,' + base64.b64encode(fh.read()).decode()
    with open(CANDLE, 'rb') as fh:
        candle = 'data:image/jpeg;base64,' + base64.b64encode(fh.read()).decode()
    with open(JUNTOS, 'rb') as fh:
        juntos = 'data:video/mp4;base64,' + base64.b64encode(fh.read()).decode()
    page = (tpl.replace('__META__', json.dumps(meta))
               .replace('__BLOB__', blob)
               .replace('__FONT_DATA__', font)
               .replace('__CANDLE__', candle)
               .replace('__JUNTOS__', juntos))
    for token in ('__META__', '__BLOB__', '__FONT_DATA__', '__CANDLE__', '__JUNTOS__'):
        assert token not in page, f'template placeholder left: {token}'
    return page, {'frames': total, 'colors': len(colors), 'bytes': len(page)}


def render_wait(to='', unlock=UNLOCK):
    """The countdown page that will sit at the root until the gift deploy."""
    tpl = open(os.path.join(HERE, 'web', 'countdown.html'), encoding='utf-8').read()
    with open(FONT, 'rb') as fh:
        font = 'data:font/woff;base64,' + base64.b64encode(fh.read()).decode()
    meta = {'unlock': unlock, 'to': to}
    page = (tpl.replace('__FONT_DATA__', font)
               .replace('__WAIT_META__', json.dumps(meta)))
    for token in ('__FONT_DATA__', '__WAIT_META__'):
        assert token not in page, f'countdown placeholder left: {token}'
    return page


def main():
    ap = argparse.ArgumentParser(description='Render the Gerbera & Tulip bouquet into a web page.')
    ap.add_argument('--out', default=None,
                    help='optional custom gift page (default: web/index.html and docs/gift.html)')
    ap.add_argument('--wait-out', default=None,
                    help='optional custom countdown page (default: web/wait.html and docs/index.html)')
    ap.add_argument('--unlock', default=UNLOCK,
                    help='local date/time when the gift unlocks (default 2026-12-25T00:00:00)')
    ap.add_argument('--seed', type=int, default=7, help='bouquet arrangement seed')
    ap.add_argument('--fps', type=int, default=20, help='frames per second (default 20)')
    ap.add_argument('--petals', type=int, default=26, help='number of drifting petals')
    ap.add_argument('--message', default='',
                    help='note under the bouquet')
    ap.add_argument('--to', default='', help='recipient, shown in the opening dedication')
    ap.add_argument('--from', dest='sender', default='',
                    help='sender, shown in the opening dedication')
    ap.add_argument('--title', default='~/for-you', help='window title in the macOS bar')
    args = ap.parse_args()

    print(f'Rendering {W}x{H} @ {args.fps} fps, seed {args.seed}...')
    page, stats = render_page(args.seed, args.fps, args.petals, args.message,
                              args.to, args.sender, args.title)
    wait_page = render_wait(args.to, args.unlock)

    gift_outs = [args.out] if args.out else [os.path.join(HERE, 'web', 'index.html'),
                                             os.path.join(HERE, 'docs', 'gift.html')]
    for out in gift_outs:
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

    wait_outs = [args.wait_out] if args.wait_out else [os.path.join(HERE, 'web', 'wait.html'),
                                                       os.path.join(HERE, 'docs', 'index.html')]
    for out in wait_outs:
        out = os.path.abspath(out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f:
            f.write(wait_page)
        print(f'wrote {out} (countdown)')

    mb = stats['bytes'] / 1e6
    kb = len(wait_page) / 1e3
    print(f"{stats['frames']} frames, {stats['colors']} colours, {mb:.1f} MB gift | {kb:.0f} kB countdown")


if __name__ == '__main__':
    main()
