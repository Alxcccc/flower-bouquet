# flower-bouquet

A hand-tied bouquet of Gerberas and Tulips rendered as a rotating 3D point cloud,
drawn in coloured ASCII characters. It runs in the terminal and exports to a
single self-contained web page with an opening card, keepsake frames, a
typewritten note and an optional SoundCloud track.

The repository is intentionally generic: names, the note, the keepsake photo
and the video are private inputs and never live in Git.

## Requirements

- Python 3.10+ with `numpy` (`pip install -r requirements.txt`)
- A modern browser with `DecompressionStream` for the web player
- Node.js 22+ only if you want to edit or test the web page locally

## Terminal animation

```bash
python main.py
python main.py --fps 60 --period 15 --seed 7
```

## Private keepsakes

The web gift embeds two optional keepsakes. Put them here before exporting:

| Path | Content |
|---|---|
| `web/keepsakes/candle.jpg` | portrait photo for the tall paper frame |
| `web/keepsakes/together.mp4` | short muted looping video for the wide frame |

`web/keepsakes/` is ignored by Git. Both files are read by `export_web.py` and
inlined as data URIs in the generated page.

## Export the web gift

```bash
python export_web.py \
  --to "NAME" \
  --from "NAME" \
  --message "A private note" \
  --out .build/gift/index.html \
  --wait-out .build/wait.html
```

- `--out` receives the complete gift page (`index.html` plus `favicon.ico`).
- `--wait-out` receives the countdown page.
- `.build/`, `docs/`, `web/index.html` and `web/wait.html` are generated output
  and ignored by Git.

`web/countdown.html` is the source template for the countdown page. The
production countdown deployment is not rebuilt or modified by the gift release.

## Project layout

| Path | Purpose |
|---|---|
| `flowers.py` | procedural Gerbera, Tulip, filler, stem, leaf and ribbon geometry |
| `bouquet.py` | arrangement, calyxes and staggered bloom delays |
| `petals.py` | drifting petal system |
| `renderer.py` | projection, z-buffer, lighting and palette quantisation |
| `export_web.py` | renders frames and injects them into `web/template.html` |
| `web/template.html` | gift page: opening card, canvas player, keepsakes, note |
| `web/countdown.html` | countdown page template |
| `web/cactus-jack.woff`, `web/favicon.ico` | display font and favicon |
| `.github/workflows/release-gift.yml` | scheduled promotion of the prepared gift |

## Web player

- The bloom runs once and then loops seamlessly.
- Frames are decoded once and painted into an `ImageData` buffer with cached
  glyph masks and per-colour alpha tables, then committed with one
  `putImageData` call per frame.
- Includes `lang="es"`, `noindex`, `<noscript>`, reduced-motion support,
  screen-reader labels and a polite live region for the finished note.

## Private release flow (Amplify Gen 3)

Production keeps serving the countdown until the scheduled release. The gift is
built locally from private inputs and uploaded directly to Amplify as an
immutable prebuilt deployment; nothing personal is committed or pushed to
GitHub.

1. Upload the generated `.build/gift/` directory to the production environment
   with `auto-promote` disabled:
   `aws amplifygen3 deploy --prebuilt .build/gift --env production --app <app>`.
2. Record the resulting deployment id and the app name as tags on the release
   IAM role (`amplifyApp`, `targetDeploymentId`).
3. The scheduled GitHub Actions workflow assumes that role through GitHub OIDC
   and runs `aws amplifygen3 deployment promote` at the release time. Set the
   repository variable `AWS_ROLE_ARN` to the role ARN.
4. Keep production `deploy-on-push` and `auto-promote` disabled so a normal Git
   push cannot replace the live page.

The workflow is idempotent: if the target deployment is already active it
exits, and a second scheduled run acts as a backup. It also runs a check-only
pass when the workflow file changes, and `workflow_dispatch` defaults to that
safe check mode.

The role trusts only GitHub's OIDC subject for this repository's
`gift-release` environment; the app name and target deployment id live in role
tags rather than in the repository.
