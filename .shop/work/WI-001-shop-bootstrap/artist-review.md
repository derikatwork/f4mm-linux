# Artist review — WI-001 baseline review of main 9727b69

**Reviewer:** Graphics Artist (acting role).

**Scope:** every image in the repository: `bethmm/gui/icon.svg` and `docs/screenshots/*.png` (4 files).

## Summary

| Asset | Original or licensed | Format | Alt text | Notes |
| --- | --- | --- | --- | --- |
| `bethmm/gui/icon.svg` | Original: a hand-written 64×64 SVG, a yellow "B" and a green dot on a slate rounded square. It imitates no trademark. | SVG, 4 elements, 0.6 KB | n/a (the window icon) | Legible at 16, 32 and 48 px (rendered with Qt at 16/32/48 px; the image is kept locally in `.shop/private/evidence/icon-sizes.png`) |
| `docs/screenshots/*.png` | Made by the project's own `tools/make_screenshots.py` from the running app, with invented mods and a demo home (`/home/player`). No real user data. | PNG, 1280×800 at 2× | Present and descriptive in README.md (lines 7, 237, 266, 291) | See ART-1 |

**Licensing:** before WI-001 the repo had no license and no asset record. That is fixed in WI-001 by `LICENSE` and `ASSETS.md`, and logged as a pre-existing finding there. Game names appear only in their descriptive sense; ASSETS.md and the README say so.

**1 finding:** Low 1.

### ART-1: The README screenshots aren't optimised
- **Severity:** Low
- **Route to:** Artist
- **Stage of origin:** 2 Build
- **Build:** 9727b69
- **What:** lossless optimisation (`optipng -o2`, no change to a single pixel) cuts the four PNGs from 384,662 to 285,064 bytes, **−26%**. Every visitor loads them on the repository page.
- **Evidence:** `du -cb docs/screenshots/*.png` → `384662 total`; after `optipng -quiet -o2` on copies → `285064 total`.
- **Recommended change:** optimise the committed files losslessly, and have `tools/make_screenshots.py` optimise them when it writes them, using optipng if it is installed, so future runs stay small.
- **Status:** Open

## Nits (not defects)
1. The app has a single SVG icon. Desktop environments scale it well, so separate PNG sizes aren't needed.
