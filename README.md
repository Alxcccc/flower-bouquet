# ASCII Flower Bouquet

A hand-tied bouquet of **Gerberas and Tulips** in vivid pinks, corals, creams,
butter yellows and lilacs, built from 3D math and drawn in ASCII on pure black.
The flowers open together from closed buds, then the bouquet turns a full 360°
while petals drift, swirl and tumble around it. On the web page a note types
itself out underneath the bouquet.

Everything is procedural: every petal, leaf, stem and the ribbon is a cloud of
sampled 3D points (each with position, surface normal, colour and glyph). Every
frame the renderer opens the buds, sways the heads, rotates and tilts the
bouquet, adds the drifting petals, projects with perspective, resolves depth
with a Z-buffer, lights each point (Lambert + specular + depth cueing), inks
silhouette edges, and picks a glyph from a brightness ramp.

## Terminal version

Requires Python 3.10+ and NumPy.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 main.py                  # Windows: python main.py
```

Press **Ctrl+C** to quit. Options:

| flag | default | meaning |
|------|---------|---------|
| `--fps` | 30 | target frame rate |
| `--period` | 15 | seconds per full rotation |
| `--seed` | 7 | changes the arrangement |
| `--petals` | 26 | number of drifting petals |
| `--no-petals` | off | turn the falling petals off |
| `--no-bloom` | off | start with every flower already open |
| `--music` | `web/audio/song.mp3` | song to play 1 s after start (macOS `afplay`) |
| `--no-music` | off | run silently |
| `--frames` | 0 | stop after N frames (0 = forever) |

Use a terminal with true colour (VS Code, iTerm2, Ghostty, Kitty, WezTerm).

## Web version

The page is fully static: every frame plus the player lives inside one HTML
file, so it needs no server or build step.

```bash
python3 export_web.py                  # writes web/index.html and docs/index.html
python3 export_web.py --message "Happy birthday!" --to Anna --from Tom --title "~/for-anna"
python3 export_web.py --out docs/index.html
```

The bloom plays once (18 s), then a seamless 15 s loop runs forever. A
typewritten note sits under the bouquet; the **Replay bloom** button restarts
both the bloom and the typing. The page opens with a glowing **Open** button
(needed when the browser blocks autoplay) that starts the SoundCloud song and
the bloom together.

The note can also be overridden in the URL:
`index.html?msg=Hello&to=Anna&from=Tom&title=~/for-anna`.

The public site is the same page built with `--out docs/index.html`:

- **GitHub Pages** serves `docs/` from `main`.
- **Vercel** needs no build: output directory `docs`.

## Files

| file | contents |
|------|----------|
| `main.py` | terminal entry point, setup/restore, animation loop |
| `flowers.py` | procedural geometry: Gerberas, Tulips, lavender, baby's breath, leaves, stems, ribbon, loose petal |
| `bouquet.py` | pastel arrangement on a domed cap, filler gaps, leaf skirt, stem bundle, ribbon, bloom metadata |
| `petals.py` | drifting-petal system with curved, swirling, tumbling flights (loopable) |
| `renderer.py` | bloom animation, rotation, perspective, Z-buffer, lighting, silhouette outlines, ANSI frames |
| `export_web.py` | renders bloom + loop into `web/index.html` / `docs/index.html` |
| `web/template.html` | the page: canvas player, typewriter note, macOS bar, Open gate, SoundCloud music |

## Credits

Inspired by [ascii-flower-bouquet](https://github.com/huyyen1123/ascii-flower-bouquet)
and [ascii-bouquet](https://github.com/JakubSdf/ascii-bouquet).
Music: "I Root" by Michael Nau, streamed through SoundCloud's embedded player.
