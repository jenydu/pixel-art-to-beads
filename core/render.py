"""Draw a Pattern as SVG: chart tiles (bead code in each cell) and a full printable sheet.

SVG rather than a PNG: text and lines stay sharp at any zoom, on high-DPI screens and in a
printed / saved PDF, where a raster image would be resampled and look soft."""
import io
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image

FONT = ("system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', "
        "'Noto Sans CJK SC', 'Hiragino Sans GB', Helvetica, Arial, sans-serif")
GRID_MINOR = "#bdbdbd"    # every cell
GRID_FIVE = "#707070"     # every 5 cells (dashed)
GRID_TEN = "#111111"      # every 10 cells
BOARD_LINE = "#d62839"
INK = "#191919"
MUTED = "#6e6e6e"


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


# WCAG 2 relative luminance at which black and white text have the same contrast ratio:
# (L + 0.05) / 0.05 == 1.05 / (L + 0.05)
_EQUAL_CONTRAST = (1.05 * 0.05) ** 0.5 - 0.05   # ~0.179


def luminance(rgb):
    """WCAG 2 relative luminance of an sRGB color, 0 (black) .. 1 (white)."""
    c = [v / 255 for v in (int(x) for x in rgb)]
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _text_fill(rgb):
    """Black or white, whichever has the higher contrast ratio on this bead.

    Plain luma (0.299 R + 0.587 G + 0.114 B) on gamma-encoded values puts white on red,
    green and orange beads, where black reads clearly better (pure red: 5.3:1 against 4.0:1)."""
    return "#000" if luminance(rgb) > _EQUAL_CONTRAST else "#fff"


def _num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _lines(xs, y0, y1, vertical=True):
    if vertical:
        return "".join(f"M{_num(x)} {_num(y0)}V{_num(y1)}" for x in xs)
    return "".join(f"M{_num(y0)} {_num(x)}H{_num(y1)}" for x in xs)


def _chart_elements(pattern, x0, y0, x1, y1, cell, major, local_numbers, board, labels="code"):
    """SVG elements for cells [y0:y1, x0:x1] in a (width, height) box with a numbered margin."""
    ny, nx = pattern.shape
    x1 = nx if x1 is None else x1
    y1 = ny if y1 is None else y1   # a crop may reach past the pattern (a pegboard): empty cells
    w, h = x1 - x0, y1 - y0
    m = cell * 0.8
    out = []
    # cells: one path per bead color, each horizontal run of equal cells one rectangle.
    # Far fewer elements than a <rect> per cell (faster to parse, rasterize and print), and
    # no hairline seams between neighbouring cells when the chart is scaled.
    names = pattern.labels(labels)
    sub = np.full((h, w), -1, int)
    hh, ww = max(min(h, ny - y0), 0), max(min(w, nx - x0), 0)
    sub[:hh, :ww] = pattern.cells[y0:y0 + hh, x0:x0 + ww]
    rgb = pattern.palette.rgb
    fills = {int(i): _text_fill(rgb[i]) for i in np.unique(sub[sub >= 0])}
    paths = {i: [] for i in fills}
    for j in range(h):
        row = sub[j]
        cut = np.flatnonzero(np.diff(row)) + 1
        for a, b in zip(np.r_[0, cut], np.r_[cut, w]):
            if row[a] >= 0:
                paths[int(row[a])].append(f"M{_num(m + a * cell)} {_num(m + j * cell)}"
                                          f"h{_num((b - a) * cell)}v{_num(cell)}"
                                          f"h{_num(-(b - a) * cell)}z")
    out.append('<g shape-rendering="crispEdges">')
    for i, d in paths.items():
        out.append(f'<path fill="{_hex(rgb[i])}" d="{"".join(d)}"/>')
    out.append("</g>")
    texts = {"#000": [], "#fff": []}   # grouped by ink: no fill attribute on every label
    for j, i in zip(*np.nonzero(sub >= 0)):
        idx = int(sub[j, i])
        px, py = m + i * cell, m + j * cell
        label = names[idx]
        size = ""
        if labels == "symbol":
            if len(label) > 1:   # two-character symbols
                size = f' font-size="{_num(cell * 0.26)}"'
        elif len(label) > 3:   # long codes shrink to stay inside the cell
            size = f' font-size="{_num(cell * min(0.34, 0.86 / (0.62 * len(label))))}"'
        texts[fills[idx]].append(f'<text x="{_num(px + cell / 2)}" y="{_num(py + cell / 2)}"'
                                 f'{size}>{escape(label)}</text>')

    def number(pos, local):
        return local if local_numbers else pos + local

    ten = major * 2

    def level(pos, i):   # 0 = plain line, 1 = every `major` cells, 2 = every `ten` cells
        n = number(pos, i)
        return 2 if n % ten == 0 else 1 if n % major == 0 else 0

    xl = [(m + i * cell, level(x0, i)) for i in range(w + 1)]
    yl = [(m + j * cell, level(y0, j)) for j in range(h + 1)]
    box = (m, m + w * cell, m, m + h * cell)
    for lv, color, width, dash in ((0, GRID_MINOR, 1, ""), (1, GRID_FIVE, 2, ' stroke-dasharray="8 5"'),
                                   (2, GRID_TEN, 3, "")):
        xs = [p for p, k in xl if k == lv]
        ys = [p for p, k in yl if k == lv]
        d = _lines(xs, box[2], box[3]) + _lines(ys, box[0], box[1], vertical=False)
        out.append(f'<path d="{d}" stroke="{color}" stroke-width="{width}"{dash} fill="none" '
                   f'shape-rendering="crispEdges"/>')
    fs = cell * (0.34 if labels == "code" else 0.52)
    ink = "".join(f'<g fill="{c}">{"".join(t)}</g>' for c, t in texts.items() if t)
    out.append(f'<g font-family="{FONT}" font-size="{_num(fs)}" text-anchor="middle" '
               f'dominant-baseline="central">{ink}</g>')
    if board:
        bw, bh = _board_size(board)
        bx = [m + i * cell for i in range(w + 1) if (x0 + i) % bw == 0 and 0 < x0 + i < nx]
        by = [m + j * cell for j in range(h + 1) if (y0 + j) % bh == 0 and 0 < y0 + j < ny]
        d = _lines(bx, box[2], box[3]) + _lines(by, box[0], box[1], vertical=False)
        if d:
            out.append(f'<path d="{d}" stroke="{BOARD_LINE}" stroke-width="3" fill="none"/>')
    labels = []
    def bold(n):   # every 10th number is bold
        return ' font-weight="bold"' if n % ten == 0 else ""

    for i in range(w):
        n = number(x0, i + 1)
        labels.append(f'<text x="{_num(m + i * cell + cell / 2)}" y="{_num(m / 2)}"{bold(n)}>{n}</text>')
    for j in range(h):
        n = number(y0, j + 1)
        labels.append(f'<text x="{_num(m / 2)}" y="{_num(m + j * cell + cell / 2)}"{bold(n)}>{n}</text>')
    out.append(f'<g font-family="{FONT}" font-size="{_num(cell * 0.28)}" fill="{INK}" '
               f'text-anchor="middle" dominant-baseline="central">{"".join(labels)}</g>')
    return m + w * cell + 2, m + h * cell + 2, "".join(out)


def _svg(width, height, body, scale=1.0):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_num(width)} {_num(height)}" '
            f'width="{_num(width * scale)}" height="{_num(height * scale)}">'
            f'<rect width="100%" height="100%" fill="#fff"/>{body}</svg>')


def render_chart(pattern, x0=0, y0=0, x1=None, y1=None, cell=40, major=5,
                 local_numbers=False, board=None, labels="code"):
    """SVG text of cells [y0:y1, x0:x1], every row and column numbered.

    local_numbers: number from 1 at the top-left of this crop (a pegboard tile), otherwise
    numbers are positions in the whole pattern. board: red lines between boards of that
    many cells (whole-pattern coordinates). labels: "code" or "symbol" inside each cell."""
    w, h, body = _chart_elements(pattern, x0, y0, x1, y1, cell, major, local_numbers, board,
                                 labels)
    return _svg(w, h, body)


def _board_size(board):
    """A pegboard as (width, height) in cells: an int means a square board."""
    if isinstance(board, (tuple, list)):
        return int(board[0]), int(board[1])
    return int(board), int(board)


def tile_boxes(shape, tile=(32, 40), board=None):
    """(x0, y0, x1, y1) crops covering (ny, nx).

    With board: pegboard-sized rectangles (board is an int or (width, height)) from the top-left (edge ones are clipped to the pattern;
    the page draws them as full boards).
    Otherwise evenly sized pieces of at most tile=(cols, rows)."""
    ny, nx = shape
    if board:
        bw, bh = _board_size(board)
        return [(x, y, min(x + bw, nx), min(y + bh, ny))
                for y in range(0, ny, bh) for x in range(0, nx, bw)]
    cols, rows = -(-nx // tile[0]), -(-ny // tile[1])
    xs = [round(i * nx / cols) for i in range(cols + 1)]
    ys = [round(i * ny / rows) for i in range(rows + 1)]
    return [(xs[i], ys[j], xs[i + 1], ys[j + 1]) for j in range(rows) for i in range(cols)]


def full_board_box(box, shape, board):
    """Crop for drawing a pegboard tile: the whole board, so edge boards show their empty part.
    Only a pattern that fits on a single board is trimmed to its own size."""
    ny, nx = shape
    x0, y0, x1, y1 = box
    bw, bh = _board_size(board)
    if nx <= bw and ny <= bh:
        return box
    return (x0, y0, x0 + bw, y0 + bh)


def render_preview(pattern, scale=12, cleaned=False):
    """Small unlabeled overview of the whole pattern, as PNG bytes; empty cells transparent.

    cleaned=True draws the image colors the cells were sampled as (the cleaned-up pixel art,
    before matching to beads) instead of the beads."""
    solid = pattern.cells >= 0
    rgba = np.zeros(pattern.cells.shape + (4,), np.uint8)
    rgba[..., :3] = pattern.source if cleaned else pattern.rgb_image()
    rgba[..., 3] = np.where(solid, 255, 0)
    img = Image.fromarray(rgba, "RGBA")
    img = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def render_sheet(pattern, legend, title, board=None, cell=40, labels="code", subtitle=None):
    """Printable sheet as SVG: title, whole chart, bead counts.

    title / subtitle are the finished texts (the page supplies them in the chosen language)."""
    # no board edge lines on the full sheet: the boards are in the separate charts
    cw, ch, chart = _chart_elements(pattern, 0, 0, None, None, cell, 5, False, None, labels)
    pad = 36
    width = max(cw, 900) + 2 * pad
    symbols = labels == "symbol"
    chip_w, chip_h, gap = (260 if symbols else 190), 52, 14
    per_row = max(int((width - 2 * pad + gap) // (chip_w + gap)), 1)

    items, y, col = [], 0, 0
    for c in legend:
        if col == per_row:
            y += chip_h + gap
            col = 0
        items.append((c, pad + col * (chip_w + gap), y))
        col += 1
    head = 110
    top = head + ch + 30
    height = top + y + chip_h + pad

    sub = subtitle
    if sub is None:
        sub = f"{pattern.shape[1]} x {pattern.shape[0]} cells"
    parts = [f'<g font-family="{FONT}">',
             f'<text x="{pad}" y="52" font-size="36" fill="{INK}">{escape(title)}</text>',
             f'<text x="{pad}" y="86" font-size="20" fill="{MUTED}">{escape(sub)}</text>',
             "</g>", f'<g transform="translate({pad} {head})">{chart}</g>']
    for c, x, yy in items:
        yy += top
        rgb = c["rgb"]
        mark = c["symbol"] if symbols else c["ref"]
        shown = (f'<text x="{x + 120}" y="{yy + chip_h / 2}" font-size="22" fill="{INK}">'
                 f'{escape(c["ref"])}</text>') if symbols else ""
        parts.append(
            f'<rect x="{x}" y="{yy}" width="{chip_w}" height="{chip_h}" rx="8" fill="#fafafa" '
            f'stroke="#bebebe" stroke-width="2"/>'
            f'<rect x="{x + 6}" y="{yy + 6}" width="{100 if symbols else 90}" '
            f'height="{chip_h - 12}" rx="6" fill="{_hex(rgb)}"/>'
            f'<g font-family="{FONT}" dominant-baseline="central">'
            f'<text x="{x + (56 if symbols else 51)}" y="{yy + chip_h / 2}" '
            f'font-size="{26 if symbols else _num(min(22, 80 / (0.62 * max(len(mark), 1))))}" '
            f'text-anchor="middle" '
            f'fill="{_text_fill(rgb)}">{escape(mark)}</text>{shown}'
            f'<text x="{x + chip_w - 12}" y="{yy + chip_h / 2}" font-size="24" '
            f'text-anchor="end" fill="{INK}">{c["count"]}</text></g>')
    return _svg(width, height, "".join(parts))
