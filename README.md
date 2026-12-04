# Pixel Art to Beads

English | [简体中文](README.zh-CN.md)

**Turn pixel art into a fuse bead (or cross-stitch) pattern in your brand's real colors.**
MARD, Perler, Hama, Artkal, Nabbi, Yant and DMC thread, all in the browser.

**[✦ Open the generator](https://jenydu.github.io/pixel-art-to-beads/)**

> I make pixel art avatars for my friends and wanted to turn them into fuse bead patterns. But
> existing pattern makers just shrink the image, so every artifact or distortion in it turns into
> noise in the pattern. So I made a converter built for pixel art.

<p align="center"><img src="docs/images/screenshot.png" alt="The app: original, cleaned and pattern previews in the middle, the bead list and color adjustments on the right" width="860"></p>

- **Private.** Everything runs in your browser. Your image is never uploaded anywhere.
- **No AI.** Just signal processing and color math, so the same image always gives the same pattern. Nothing is guessed or invented.
- **Free.** No account, no watermark, no "upgrade to export".

## How to use it

1. **Drop in your pixel art.** Drag it onto the page, paste it (Ctrl/⌘ + V), or choose a file. A screenshot or a blurry JPEG is fine.
2. **Pick your bead brand.** The preview shows the original, the cleaned-up pixels, and the pattern in real bead colors.
3. **Adjust colors if you like.** Click any color in *Adjust colors* to see where it sits on the pattern and swap it for another bead.
4. **Save it.** *Save PNG* for one image per pegboard (plus a full sheet), *Print / PDF* for one page per board, or *.oxs* for apps like Cross Stitch Saga and Pattern Keeper.

## Why it's different

Most generators take any picture and shrink it to a grid of beads, which blurs edges and loses detail. This one assumes your image is *already* pixel art and recovers the original pixels.

Pixel art found online is rarely clean. It may be scaled by an odd factor, stretched, saved as a JPEG, blurred by a resize, screenshotted with a frame and a shadow, or drawn over grid lines. The tool finds the real pixel grid, reads the middle of each pixel where the damage is smallest, and restores one clean color per pixel before it picks any beads. A 32 × 32 sprite saved as a 1080 × 1920 JPEG screenshot comes back as the 32 × 32 sprite.

<table>
<tr>
<th width="33%">The input: a typical online copy</th>
<th width="33%">A typical generator: shrink to 32 × 32</th>
<th width="33%">This tool: recover the real pixels</th>
</tr>
<tr>
<td align="center"><img src="docs/images/input.jpg" alt="A 32 x 32 sprite saved as a JPEG screenshot, stretched, with a gray frame"></td>
<td align="center"><img src="docs/images/shrunk.png" alt="The screenshot averaged down to 32 x 32: blurred, shifted, with the frame as beads"></td>
<td align="center"><img src="docs/images/cleaned.png" alt="The 30 x 29 sprite recovered, frame removed"></td>
</tr>
<tr>
<td></td>
<td align="center"><img src="docs/images/shrunk_pattern.png" alt="Bead chart from the shrunk image: 46 colors, 1024 beads, mostly stray shades"></td>
<td align="center"><img src="docs/images/cleaned_pattern.png" alt="Bead chart from this tool: 10 colors, 637 beads"></td>
</tr>
</table>

*Left: the sprite as usually found, with a gray frame, JPEG damage and slightly stretched pixels. Middle: shrinking the whole picture averages the damage into the colors, so the chart is full of stray shades (46 colors!) and the frame becomes beads. Right: this tool finds the real grid, trims the frame and gives back the original sprite, 30 × 29 cells in 10 colors.*

### Rescuing a lost detail with *Adjust colors*

Colors are matched to the nearest bead automatically, but two similar shades can land on the same bead. Here the two dark browns of the hair, `#231610` and `#3b302a`, both become H16, so the outline melts into the hair. Click the `#231610` row: its cells light up on the preview, and the 12 closest beads are listed, nearest first, with their color difference (lower is closer). Pick H7 (black) and the outline is back. Nothing else changes.

<table>
<tr>
<th width="50%">Automatic: both browns are H16</th>
<th width="50%">After swapping #231610 to H7</th>
</tr>
<tr>
<td><img src="docs/images/swap_rows_before.png" alt="Adjust colors rows: #231610 and #3b302a both matched to H16"></td>
<td><img src="docs/images/swap_rows_after.png" alt="Adjust colors rows: #231610 swapped to H7, #3b302a still H16"></td>
</tr>
<tr>
<td align="center"><img src="docs/images/cleaned.png" alt="Pattern with flat dark brown hair" width="260"></td>
<td align="center"><img src="docs/images/cleaned_swapped.png" alt="Pattern with a black outline separating the hair" width="260"></td>
</tr>
</table>
<sup>Pixel art by <a href="https://github.com/jenydu">@jenydu</a> · Featuring <a href="https://github.com/ff-zhang">@ff-zhang</a></sup>

## Features

**Cleaning up the image**
- Finds the true pixel size, including fractional scales and non-square pixels. It copes with blur, smooth (bicubic) upscales and JPEG blocks.
- Trims screenshot frames, drop shadows and white margins, and ignores faint editor grid lines.
- Clears a white or transparent background but keeps the white inside the artwork (eye highlights survive!).
- *Merge similar colors* folds leftover stray shades together.
- An image with no pixel grid is treated as a photo and shrunk to a bead-sized grid. You can always type your own grid size, with the proportions kept.

**Picking the beads**
- Each color goes to the closest bead by perceptual color difference (CIEDE2000), not plain RGB.
- **Skin-tone protection:** for skin, hair and wood tones, the matcher prefers a slightly muted bead over a more vivid one, so a cheek shadow doesn't turn salmon pink. Other colors stay as bright as they are.
- *Adjust colors* shows which image color became which bead and lets you reassign any of them, from the closest suggestions or the full palette.
- Chart cells show the bead code or a symbol. Brands with long or all-number codes (Perler, DMC) default to symbols.

**Charts and saving**
- Splits big patterns into pegboards (29 × 29, 52 × 52, or any size), each one numbered.
- A zoomable chart for every board: pinch, Ctrl/⌘ + scroll or the buttons to zoom, drag to pan.
- A bead list with counts and a total. Click *Code* or *Count* to sort it, and the saved sheet follows.
- *Save PNG*, *Print / PDF* (charts are vector, so they stay sharp on paper) and *.oxs* (Open Cross Stitch) export.
- Works on phones and desktops, in English and Simplified Chinese.

## Supported brands

| Source | Brand | Colors |
| --- | --- | ---: |
| [beadcolors](https://github.com/maxcleme/beadcolors) | MARD (full) | 291 |
|  | MARD (basic) | 221 |
|  | Perler | 103 |
|  | Perler Mini | 41 |
|  | Perler Caps | 26 |
|  | Hama Midi | 92 |
|  | Hama Mini | 78 |
|  | Hama Maxi | 25 |
|  | Nabbi | 30 |
|  | Artkal A (2.6 mm) | 145 |
|  | Artkal C (2.6 mm) | 174 |
|  | Artkal M (2.6 mm) | 220 |
|  | Artkal R (5 mm) | 89 |
|  | Artkal S (5 mm) | 199 |
|  | Yant | 119 |
| [threadcolors.com](https://threadcolors.com/) | DMC (cross-stitch thread) | 454 |

Bead colors come from [beadcolors](https://github.com/maxcleme/beadcolors), a community-maintained collection (MIT licensed; contributors are credited in `data/palettes/*.csv`). MARD values come from the [pixel-beads.com MARD chart (2026 revised edition)](https://www.pixel-beads.com/mard-bead-color-chart); MARD (basic) is its series A–H and M, the standard 221 colors.

> **Heads up:** all colors are on-screen approximations. Real beads and thread vary by batch and lighting, so check a swatch before you commit to a 3,000-bead project.

## Good to know

- **No grid found, or the wrong size?** Very blurry or heavily compressed art can fool the detector. Type the grid size under *Pixel grid*.
- **Tiny upscales** (2× or less) aren't detected automatically. Type the size for those too.
- **Huge images** (over about 4000 px on a side) may run out of browser memory.
- **The first visit downloads about 10 MB** (Python for the browser). After that it's cached.

## How it works

1. **Trim** plain borders, frames and shadows.
2. **Detect the grid.** Pixel borders repeat along each axis; the spectrum of that edge signal gives the pixel size and its phase gives the offset. Harmonics, JPEG's 8 × 8 blocks and smooth upscales each get special handling.
3. **Sample** the median color from the middle of each cell, clear the background, and merge near-identical shades.
4. **Match** each color to the palette (CIEDE2000 with skin-tone protection), then count and draw the charts.

The image processing is plain Python (numpy and Pillow) that runs in your browser through [Pyodide](https://pyodide.org/). The page is plain HTML, CSS and JavaScript with no build step. The details are in [`ARCHITECTURE.md`](ARCHITECTURE.md).

## For developers

```sh
pip install numpy pillow pytest openpyxl
python build.py                 # sync ../beadcolors/raw, build dmc.csv, stage web/py
python -m http.server -d web    # then open http://localhost:8000
python -m pytest

# the same pipeline in the terminal
python cli.py image.png --brand mard_291 --board 52 --out out/
```

- `python build.py --no-sync` skips the palette sync (no `../beadcolors` checkout needed).
- `python tools/scrape_threadcolors.py` re-downloads the DMC table.
- Pushing to `main` deploys `web/` to GitHub Pages through `.github/workflows/pages.yml` (set Pages to "GitHub Actions" in the repo settings).

Made with love for tiny squares. Issues and pull requests are welcome. ✦
