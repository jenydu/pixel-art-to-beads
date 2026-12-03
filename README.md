# Pixel Art to Beads (PA2B)

English | [简体中文](README.zh-CN.md)

> I make pixel art avatars for my friends and wanted to turn them into fuse bead patterns. But existing pattern makers just downscale the image, so every artifact or distortion in it turns into noise in the pattern. So I made a converter built for pixel art.

A bead and cross-stitch pattern generator for pixel art. Supports MARD, Perler, Hama, Artkal, DMC and more.

**[Open the generator](https://jenydu.github.io/pixel-art-to-beads/)**. It runs in your browser, and your image is never uploaded.

**No AI.** Just ordinary signal processing and color math, so the same image always gives the same pattern. Nothing is guessed or invented.

## What makes it different

Most generators take a photo and shrink it to a grid of beads, which blurs edges and loses detail. This one assumes your image is already pixel art and recovers it exactly.

Pixel art found online is rarely clean. It may be scaled by an odd factor, stretched, saved as a JPEG, blurred by a resize, screenshotted with a frame and shadow, or drawn over grid lines. The tool finds the real pixel grid, reads the middle of each pixel where the damage is smallest, and restores one clean color per pixel. Then it matches those colors to the beads or thread you pick. A 32 x 32 sprite saved as a 1080 x 1920 JPEG screenshot comes back as the 32 x 32 sprite.

<table>
<tr>
<th width="33%">The input: a typical online copy</th>
<th width="33%">A typical generator: shrink to 32 x 32</th>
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

*Left: the sprite as usually found, with a gray frame, JPEG damage and slightly stretched pixels. Middle: shrinking the whole picture averages the damage into the colors, so the chart is full of stray shades and the frame becomes beads. Right: this tool finds the real grid, trims the frame and gives back the original sprite, 30 x 29 cells in 10 colors.*

**Fixing a lost detail with Color swap.** Colors are matched to the nearest bead automatically, but similar shades can land on the same bead. Here the two dark browns of the hair, #231610 and #3b302a, both become H16, so the outline blends into the hair. Open Color swap and click the #231610 row. It lists the 12 closest beads, nearest first, with their color difference (lower is closer). Pick H7 (black) and the contrast comes back. Nothing else changes.

<table>
<tr>
<th width="50%">Automatic: both browns are H16</th>
<th width="50%">After swapping #231610 to H7</th>
</tr>
<tr>
<td><img src="docs/images/swap_rows_before.png" alt="Color swap rows: #231610 and #3b302a both matched to H16"></td>
<td><img src="docs/images/swap_rows_after.png" alt="Color swap rows: #231610 swapped to H7, #3b302a still H16"></td>
</tr>
<tr>
<td align="center"><img src="docs/images/cleaned.png" alt="Pattern with a flat dark brown hair" width="260"></td>
<td align="center"><img src="docs/images/cleaned_swapped.png" alt="Pattern with a black outline separating the hair" width="260"></td>
</tr>
</table>
<sup>Pixel art by <a href="https://github.com/jenydu">@jenydu</a> | Featuring <a href="https://github.com/ff-zhang">@ff-zhang</a></sup>

## Features

**Cleaning up the image**
- Finds the true pixel size, including fractional scales and non-square pixels, and tolerates blur and JPEG artifacts.
- Trims screenshot frames, drop shadows and white margins. Faint editor grid lines are ignored.
- Clears the white or transparent background but keeps white inside the artwork.
- "Merge similar colors" folds leftover stray shades together.
- Images with no pixel grid are treated as photos and shrunk to a bead-sized grid. You can also set the grid size yourself (proportions stay locked).

**Making the pattern**
- Matches each color to the nearest bead or thread by perceptual distance (CIELAB, CIEDE2000).
- Color swap: see which image color became which bead, and reassign any of them. Each row suggests the closest alternatives, or you can pick from the full palette.
- Chart cells show the bead code or a symbol. Symbols are the default for brands with long or purely numeric codes (Perler, DMC).
- Pegboard size (52 by default) splits larger patterns into boards.
- Bead list with counts and a total, sorted by code or by count.

**Viewing and exporting**
- Zoom with the buttons, pinch or Ctrl/Cmd + scroll, drag to pan, and step through boards with Prev / Next or show them all.
- "Save PNG" opens the sheet (chart plus bead counts) in a new tab for saving. "Save PDF" opens the print dialog; choose Save as PDF for one page per pegboard. Charts are vector graphics, so they stay sharp zoomed or printed.
- Works on phones and desktops.

## Supported brands

<table>
<tr><th>Source</th><th>Brand</th><th align="right">Colors</th></tr>
<tr><td rowspan="2"><a href="https://www.pixel-beads.com/mard-bead-color-chart">pixel-beads.com MARD chart (2026 revised edition)</a>, via <a href="https://github.com/maxcleme/beadcolors">beadcolors</a></td><td>MARD (full)</td><td align="right">291</td></tr>
<tr><td>MARD (basic, series A–H and M)</td><td align="right">221</td></tr>
<tr><td rowspan="13"><a href="https://github.com/maxcleme/beadcolors">beadcolors</a></td><td>Perler</td><td align="right">103</td></tr>
<tr><td>Perler Mini</td><td align="right">41</td></tr>
<tr><td>Perler Caps</td><td align="right">26</td></tr>
<tr><td>Hama Midi</td><td align="right">92</td></tr>
<tr><td>Hama Mini</td><td align="right">78</td></tr>
<tr><td>Hama Maxi</td><td align="right">25</td></tr>
<tr><td>Nabbi</td><td align="right">30</td></tr>
<tr><td>Artkal A (2.6 mm)</td><td align="right">145</td></tr>
<tr><td>Artkal C (2.6 mm)</td><td align="right">174</td></tr>
<tr><td>Artkal M (2.6 mm)</td><td align="right">220</td></tr>
<tr><td>Artkal R (5 mm)</td><td align="right">89</td></tr>
<tr><td>Artkal S (5 mm)</td><td align="right">199</td></tr>
<tr><td>Yant</td><td align="right">119</td></tr>
<tr><td rowspan="1"><a href="https://threadcolors.com/">threadcolors.com</a>, scraped by <code>tools/scrape_threadcolors.py</code></td><td>DMC (cross-stitch thread)</td><td align="right">454</td></tr>
</table>

Bead colors come from [beadcolors](https://github.com/maxcleme/beadcolors), a community-maintained collection (MIT licensed; contributors are credited in `data/palettes/*.csv`). `build.py` copies it into `data/palettes/`.

All colors are on-screen approximations. Real beads and thread vary by batch and lighting, so check a swatch before a big project.

## How it works

1. **Trim** plain light borders and frames.
2. **Detect the grid**: edge strength along each axis repeats with a period equal to the pixel size, and its phase gives the grid offset. Only a sample of rows and columns is read, so huge images aren't slower.
3. **Sample** the median color from the middle of each cell, clear the background, and merge near-identical shades.
4. **Match** each color to the chosen palette, then count and render.

The Python runs in your browser through [Pyodide](https://pyodide.org/) (numpy and Pillow in WebAssembly). The page is plain HTML, CSS and JavaScript with no build step. See `ARCHITECTURE.md`.

## Limits

- Very blurry, sparse art may give "no grid found". Enter the grid size by hand.
- Images scaled up 2x or less aren't detected automatically.
- Images over about 4000 px per side may run out of browser memory.

## Run locally

```
pip install numpy pillow pytest openpyxl
python build.py                 # sync ../beadcolors/raw, build dmc.csv, stage web/py
python -m http.server -d web    # open http://localhost:8000
python cli.py image.png --brand mard_291 --board 52 --out out/    # same pipeline, in the terminal
python -m pytest
```

`python tools/scrape_threadcolors.py` re-downloads the DMC table. Pushing to `main` deploys `web/` to GitHub Pages via `.github/workflows/pages.yml` (set Pages to "GitHub Actions" in the repo settings).
