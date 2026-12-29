# Architecture

Pixel Art to Beads (PA2B) turns existing pixel art into a bead (or cross-stitch) chart in a chosen
brand's colors. Everything runs in the browser from static files on GitHub Pages: no server.

## How it runs

The image-processing code is plain Python (numpy + Pillow) that runs in the browser through
Pyodide (CPython on WebAssembly) inside a Web Worker. The JavaScript only draws the UI and passes
messages. The same `core/` runs under pytest and in a CLI. The first visit downloads about 10 MB
(Pyodide, numpy, Pillow); the browser caches it afterwards.

```
core/             pure Python, no browser imports
  grid_detect.py  find the true pixel grid of a scaled / blurred / compressed image
  clean.py        trim borders, sample one color per cell, clear the background, merge shades
  palette.py      brand palettes, RGB -> Lab, nearest color (CIEDE2000)
  pattern.py      Pattern: palette indices per cell, counts, legend, symbols, color-swap data
  pipeline.py     image -> Pattern (shared by the page and the CLI)
  render.py       Pattern -> SVG charts and sheet, PNG preview
  api.py          the entry points the page calls through Pyodide
data/             palettes/*.csv (generated, committed) and dmc_threadcolors.xlsx
web/              the GitHub Pages root: index.html style.css app.js viewer.js i18n.js worker.js
tools/            scrape_threadcolors.py
build.py          sync palettes, build dmc.csv, version the page files, stage web/py
cli.py            the same pipeline from the terminal
tests/
```

## Data

Row format of `data/palettes/*.csv`: `ref, name, r, g, b, contributor`, no header.

- **Bead brands** are copied by `build.py` from `../beadcolors/raw` (MIT; its LICENSE is kept next
  to them). Pages cannot read a sibling repo, so the snapshot is committed; rerun `build.py` to
  refresh. Diamond Dotz is skipped: it is diamond painting.
- **MARD** ships as `mard_291` (all of beadcolors' `mard.csv`) and `mard_221` (series A-H and M,
  the standard range according to pixel-beads.com).
- **DMC** comes from `data/dmc_threadcolors.xlsx` (454 threads, scraped from threadcolors.com by
  `tools/scrape_threadcolors.py`); `build.py` turns it into `dmc.csv`.
- `BRANDS` in `palette.py` lists the offered brands. Brands with long codes (Perler) and DMC
  default to symbols on the chart.

## Pipeline

```
image -> trim_border -> detect_grid -> sample_cells -> clear_background -> crop_to_content
      -> unify_colors -> match to palette (Pattern) -> render
```

**trim_border** crops plain light rows and columns on every side until stable, which removes
white canvas, screenshot frames and drop shadows. It tolerates JPEG noise and faint grid lines
and never trims a dark ring that is part of the art.

**detect_grid**
- Per axis, an edge profile is built from thresholded first and second differences, using at most
  256 evenly spread lines, so the cost does not depend on image size (3200 x 2000 takes ~0.05 s).
  Pixel borders form a periodic pulse train in it.
- In its spectrum the real pixel size is the lowest-frequency line whose harmonics are also
  strong. That rejects f/2 (weak odd harmonics) and multiples of f. Only real lines compete:
  prominent over the local noise floor (8) AND carrying at least 10% of the strongest line's
  power. Prominence alone over-rates high frequencies of a blurred image, whose noise floor is
  almost zero there (a 28.6 px grid was read as its 8th harmonic, 3.58 px). The period is refined
  by a direct DFT and the phase comes from the DFT angle. If the image is almost exactly n cells
  wide the period snaps to width / n. First-difference edges decide whether the phase marks
  borders (sharp pixels) or cell centers (bilinear ramps).
- A real line at a whole multiple of the pick that carries MORE power than it wins: the pick
  was a harmonic (a sharp 8 px grid read as 4 px). A false 2x line is always weak.
- x and y get separate periods when they differ by more than 4% and are not a 2-12x harmonic
  (stretched pixels); a whole-number ratio means one axis locked onto a harmonic.
- JPEG: its 8 x 8 / 16 x 16 blocks put lines at 16/k px (16, 8, 5.33, 4, 3.2 ...). When the answer
  is one of those, the part of the profile that repeats every 16 px is removed (any offset) and
  the search is repeated. The new answer is kept only if it is also a strong line in the
  untouched profile (at least half the power of the first), so a real 4 / 8 / 16 px upscale
  stays.
- Big smooth upscales (bicubic x30, blurred) have no single-pixel step above the noise threshold:
  when nothing is found the image is halved (2 x 2 box) and searched again, down to ~96 px.
- No structure (under 0.1% edge pixels, or no real line): images up to 150 px are used pixel for
  pixel, bigger ones are treated as a photo and averaged to 50 cells on the long side. The user
  can always type a grid size.
- Known limits: scales of 2x or less, small (~120 px) and very large (x40) bilinear upscales, very heavy blur
  (Gaussian sigma ~ half a cell) or JPEG quality ~30 can be missed. On a synthetic benchmark
  (random art and sprites at 2.5-40x, nearest / bilinear / bicubic / Lanczos, blur up to 0.2 cell,
  JPEG down to quality 50) 62% of grids are found, against 31% before these changes; on
  sharp and JPEG'd 4 / 8 / 16 px upscales 103 of 192, against 87.

**sample_cells** takes the median of each cell's middle, where blur and resampling damage is
smallest (photos: the mean of the whole cell). The middle is a quarter of the cell per axis, at
least ~3 px and at most half (`pipeline.sample_window`): narrower stays clear of blurred and
ringing edges, but too few pixels let JPEG noise through. It works a row of cells at a time with array
operations, never a Python loop per cell, which under Pyodide cost seconds at 200 x 200.
**clear_background** empties near-white or transparent cells connected to the edge
(4-neighbour flood fill, so white inside an outline stays). **unify_colors** merges shades within
a small Lab distance, most common first. It compares a block of colors with all kept colors at
once and walks only the unmatched ones in order, so the greedy result is unchanged.
`tests/test_perf_paths.py` checks both against the plain per-cell / per-color loops.

**Matching** uses CIEDE2000 over the unique colors only, in blocks of 2048 colors (bounded memory
in WebAssembly). Palettes are parsed once (`load_palette` is cached, Lab precomputed) and each
palette remembers RGB -> bead, so a swap or a change of board, labels or order
matches nothing again. `api.py` also caches the sampled cells per grid and tolerance.
Matching protects skin tones (`palette.match_distance`): for skin-like image colors (CIELAB hue
31-65 degrees, tapering to 16-80; chroma 18-45, tapering from 10 and to 60; not very dark), a
bead MORE chromatic than the image color costs up to 3x as much (`CHROMA_GAIN_PENALTY`), so a
skin shade does not turn into a vivid salmon (#e9937c: G21, not F1). All other colors match by
plain CIEDE2000, so blues, greens, magentas and pale highlights are not dulled. This replaced a
"natural colors" switch that applied the penalty to every color. A reference-weighted CIEDE2000
(terms from the image color only, which removes the formula's lean towards vivid beads in
near-ties) was tried and dropped: it also turned dark navy outlines royal blue and out-of-gamut
blues slate gray.
`Pattern.conversions()` lists each image
color, its bead and the 12 nearest alternatives; the page sends back `{rrggbb: ref}` swaps and
`build_pattern(swaps=...)` applies them per image color. Symbols are punctuation and shapes (no
letters or digits), assigned in code order so a color keeps its symbol.

**render** produces SVG, because text and lines stay sharp when zoomed, on high-DPI screens and
in a printed PDF, where a raster would be resampled. Cells are one `<path>` per bead color, a
rectangle per horizontal run, not a `<rect>` per cell: a fraction of the size and no hairline
seams between cells when scaled. Labels are black or white by WCAG contrast ratio (luminance
above ~0.179 gets black), the same rule as the page's swatches in `app.js`.
Pegboard size (default 52) splits the chart
into boards numbered from 1, with red board lines on the full sheet.

## Frontend

- `app.js` holds the state and renders results; `worker.js` loads Pyodide and calls `core.api`.
  Python files are fetched with `no-cache` so a new deploy never mixes old Python with a new page.
- `viewer.js` shows each chart part fitted to its box, with zoom (buttons, Ctrl/Cmd + wheel,
  pinch), drag to pan and double-click to toggle. Several boards are shown one at a time with
  Prev / Next, or all at once.
- Outputs: "Save PNG" opens a new tab (inside the click, as browsers require) and fills it with
  the sheet rasterized on a canvas (capped at 12M pixels, since iOS Safari cannot go much
  higher); the user saves it from there. "Save PDF" opens the print dialog (the page title
  becomes the suggested file name); the print stylesheet shows only the chart parts, one per
  page, and the bead list. Charts are SVG, so they stay sharp in print.
- `i18n.js` holds the English and Simplified Chinese text (`t(key, values)`; `{name}` marks a
  filled-in value; `data-i18n` marks static HTML). The language is remembered in `localStorage`.
  Python never knows the language: the page passes the wording of the saved sheet to
  `api.run(texts=...)`. `tests/test_i18n.py` checks both languages have the same keys and
  placeholders. Color names and bead codes are not translated.
- Layout: a sticky top bar (name, the Python engine's state as a dot: loading / ready / error,
  language switch); settings on the left (image and brand, then pattern, pixel grid, cleanup). The
  middle is the preview, the main view: the original and the cleaned image (`api.run`'s
  `cleaned`: the sampled cell colors before matching) side by side, the pattern big below, under
  a header of stat chips and the save buttons. The right rail holds the bead list and Adjust
  colors, so a swap is made beside the preview it changes; opening a row outlines its cells on
  the cleaned image and the pattern. The chart (zoomable, one board at a time or all) comes after
  the preview. Under ~66rem the rail moves below the preview (bead list and swaps side by side);
  under 56rem it is one column (image and brand, preview, bead list, swaps, chart, settings) with
  the save buttons in a bar at the bottom (`display: contents` on the column wrappers, `order`).
- An image can be chosen, dropped anywhere on the page or pasted, also while Python still loads
  (the run starts when it is ready). Before an image, the middle shows a drop zone.
- The crop button beside the "Image" heading opens a dialog to cut away titles, captions and the
  like before grid detection. The upload is kept (`sourceBlob`), so the crop can be changed or
  undone; the cropped part goes to Python as a PNG, as if it had been uploaded.
- Pegboard is a preset (don't split, 29, 52) or "Custom size…", which shows a number box; cell
  labels are a segmented radio group (`radio()` / `setRadio()` in app.js). The bead list sorts by
  clicking its Code or Count header (`aria-sort`); the saved sheet's list follows.
- "Working…" floats at the top with a spinner; errors show at the bottom in red and go away after
  a few seconds. Style: warm neutral surfaces, hairline borders, one teal accent (`--accent`).
- `build.py` stamps the page's own files with a content hash (`style.css?v=...`) because GitHub
  Pages lets browsers reuse files for ten minutes.

## Deploy

`.github/workflows/pages.yml` runs the tests and `build.py --no-sync`, then publishes `web/`.
