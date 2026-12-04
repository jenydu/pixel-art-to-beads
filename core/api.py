"""Entry points for the web page (called from JS through Pyodide). Plain Python otherwise."""
import hashlib
import io
import json

import numpy as np
from PIL import Image

from .palette import BRANDS, load_palette
from .oxs import render_oxs
from .pipeline import build, prepare, sample
from .render import (full_board_box, render_chart, render_preview, render_sheet,
                     tile_boxes)

_cache = {}

# Wording of the saved sheet. The page passes translations of these.
SHEET_TEXTS = {
    "title": "{brand} bead pattern: {colors} colors, {beads} beads",
    "subtitle": "{cols} x {rows} cells",
}


def brands():
    return [{"key": k, "label": v, "symbols": load_palette(k).prefers_symbols}
            for k, v in BRANDS.items()]


def _prepare(data, clean_edges):
    """Decode and prepare the image. Cached for the last image, so changing the brand,
    colors or board size does not repeat the (relatively slow) grid detection."""
    key = (hashlib.sha1(data).hexdigest(), clean_edges)
    if _cache.get("key") != key:
        rgba = np.array(Image.open(io.BytesIO(data)).convert("RGBA"))
        _cache.clear()
        _cache.update(key=key, prep=prepare(rgba, clean_edges), cells={})
    return _cache["prep"]


def _cells(prep, cells_x, cells_y, tolerance, clean_edges):
    """sample() for the current image, cached per grid / tolerance (a few recent settings),
    so a color swap or a new brand, board size, label or order skips sampling and merging."""
    key = (cells_x, cells_y, float(tolerance), clean_edges)
    memo = _cache["cells"]
    if key not in memo:
        if len(memo) >= 4:
            memo.pop(next(iter(memo)))
        memo[key] = sample(prep, cells_x, cells_y, tolerance, clean_edges)
    return memo[key]


def run(data, brand="mard_291", cells_x=0, cells_y=0, tolerance=6.0, board=0,
        order="code", clean_edges=True, labels="code", swaps="{}", texts="{}",
        mirror=False, natural=None, board_h=0):
    """Image bytes -> everything the page shows.

    cells_x / cells_y > 0 replaces the detected grid (relative to the trimmed art).
    board > 0 splits the chart into pegboards of board (wide) x board_h (tall) cells;
    board_h = 0 means square.
    order: "code" or "count" for the bead list. Returns plain dict/list/str/bytes.
    natural: ignored (kept so an old cached page can still call this); matching now protects
    skin tones by itself (palette.match_distance)."""
    data = data.to_py().tobytes() if hasattr(data, "to_py") else bytes(data)
    prep = _prepare(data, bool(clean_edges))
    if brand not in BRANDS:
        brand = "mard_291"
    palette = load_palette(brand)
    cx, cy = (int(cells_x), int(cells_y)) if int(cells_x) > 0 and int(cells_y) > 0 else (0, 0)
    cells = _cells(prep, cx, cy, tolerance, bool(clean_edges))
    pattern = build(prep, palette, swaps=json.loads(swaps or "{}"), mirror=bool(mirror),
                    cells=cells)
    labels = "symbol" if labels == "symbol" else "code"
    ny, nx = pattern.shape
    board = int(board) if board and board > 0 else None
    if board:
        board = (board, int(board_h) if board_h and board_h > 0 else board)
    legend = pattern.legend(order)
    total = sum(c["count"] for c in legend)
    words = {**SHEET_TEXTS, "brand": palette.label, **json.loads(texts or "{}")}
    title = words["title"].format(brand=words["brand"], colors=len(legend), beads=total)
    subtitle = words["subtitle"].format(cols=nx, rows=ny)
    tiles = []
    # no board: one chart of the whole pattern (the page zooms and pans it)
    for box in tile_boxes(pattern.shape, tile=(nx, ny), board=board):
        # a pegboard at the edge is still drawn as a whole board, the rest left empty
        full = full_board_box(box, pattern.shape, board) if board else box
        tile = {"box": list(box),
                "svg": render_chart(pattern, *full, labels=labels)}
        if board:
            tile["board"] = [box[1] // board[1] + 1, box[0] // board[0] + 1]
        tiles.append(tile)
    g = prep.grid
    return {
        "title": title,
        "oxs": render_oxs(pattern, title),
        "subtitle": subtitle,
        "kind": prep.kind,
        "original": list(prep.original_size),
        "grid": {"nx": nx, "ny": ny, "period": float(g.period_x),
                 "manual": int(cells_x) > 0 and int(cells_y) > 0,
                 "detected": [int(g.nx), int(g.ny)]},
        "legend": legend,
        "total": total,
        "preview": render_preview(pattern, scale=max(1, min(16, 640 // max(nx, ny)))),
        "cleaned": render_preview(pattern, scale=max(1, min(16, 384 // max(nx, ny))), cleaned=True),
        "sheet": render_sheet(pattern, legend, title, board=board, labels=labels,
                              subtitle=subtitle),
        "conversions": pattern.conversions(),
        "palette": [{"ref": r, "rgb": c.tolist()} for r, c in zip(palette.refs, palette.rgb)],
        "tiles": tiles,
    }
