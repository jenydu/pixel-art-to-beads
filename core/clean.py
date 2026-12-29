"""Turn an image and its grid into one color per cell, and strip borders and backgrounds."""
import numpy as np

from .palette import rgb_to_lab

ALPHA_CUTOFF = 128  # alpha below this means no bead


def sample_cells(arr, grid, window=0.5, reduce="median"):
    """One color per cell -> (ny, nx, 4) uint8.

    Pixel art: the median of the central `window` fraction of the cell, since blur and
    resampling damage sits at the borders. A photo (window=1, reduce="mean") is averaged
    (area averaging). Vectorized per row of cells: a Python loop per cell costs seconds for a
    200 x 200 grid under Pyodide."""
    arr = np.asarray(arr)
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.full(arr.shape[:2] + (1,), 255, arr.dtype)], axis=2)
    h, w = arr.shape[:2]
    y0, y1 = _spans(grid.y_edges(), window, h)
    x0, x1 = _spans(grid.x_edges(), window, w)
    out = np.zeros((grid.ny, grid.nx, 4), np.uint8)
    if reduce != "median":
        nxs = (x1 - x0)[:, None]
        for j in range(grid.ny):
            # column sums of the row strip, then per-cell sums by a running total (exact ints)
            col = arr[y0[j]:y1[j]].sum(axis=0, dtype=np.int64)
            run = np.concatenate([np.zeros((1, 4), np.int64), col.cumsum(axis=0)])
            out[j] = (run[x1] - run[x0]) / (nxs * (y1[j] - y0[j]))
        return out
    kx = int((x1 - x0).max())
    xi = x0[:, None] + np.arange(kx)[None, :]            # (nx, kx) pixel columns of each cell
    xpad = xi >= x1[:, None]                             # past the cell's own span
    xi = np.minimum(xi, w - 1)
    nx_cnt = (x1 - x0)
    for j in range(grid.ny):
        ky = int(y1[j] - y0[j])
        strip = arr[y0[j]:y1[j]].astype(np.int16)        # (ky, w, 4)
        g = strip[:, xi]                                 # (ky, nx, kx, 4)
        g[:, xpad] = _PAD                                # sorts after every real value
        g = np.sort(g.transpose(1, 0, 2, 3).reshape(grid.nx, ky * kx, 4), axis=1)
        n = ky * nx_cnt
        lo = np.take_along_axis(g, ((n - 1) // 2)[:, None, None], axis=1)[:, 0]
        hi = np.take_along_axis(g, (n // 2)[:, None, None], axis=1)[:, 0]
        out[j] = (lo + hi) / 2                          # np.median of an even count
    return out


_PAD = np.int16(1 << 14)


def _spans(edges, window, limit):
    """Pixel index ranges [i0, i1) of the central part of each cell, clipped, >= 1 px."""
    lo, hi = np.maximum(edges[:-1], 0.0), np.minimum(edges[1:], float(limit))
    mid, half = (lo + hi) / 2, np.maximum((hi - lo) * window / 2, 0.5)
    i0 = np.clip(np.floor(mid - half + 0.5), 0, limit - 1).astype(np.intp)
    i1 = np.clip(np.ceil(mid + half - 0.5), i0 + 1, limit).astype(np.intp)
    return i0, i1


def unify_colors(rgba, tolerance=6.0):
    """Merge near-identical colors (left by blur / JPEG) into the most common one.

    Colors are visited most common first; each joins the first kept color within
    `tolerance` (Lab distance), otherwise it is kept.

    Same greedy result as one color at a time, but in blocks: a block is first compared with
    everything kept before it at once, and only its unmatched colors are walked one by one."""
    rgba = np.asarray(rgba)
    out = rgba.copy()
    solid = rgba[..., 3] >= ALPHA_CUTOFF
    if not solid.any():
        return out
    colors, inv, counts = np.unique(rgba[solid][:, :3], axis=0, return_inverse=True,
                                    return_counts=True)
    lab = rgb_to_lab(colors)
    n = len(colors)
    target = np.zeros(n, int)
    kept_lab = np.empty((n, 3))
    kept_idx = np.empty(n, int)
    k = 0   # number kept so far
    order = np.argsort(-counts)
    s = 0
    while s < n:
        size = int(np.clip(_UNIFY_BLOCK // max(k, 1), 16, 1024))
        blk = order[s:s + size]
        s += size
        rest = blk
        if k:
            d = np.sqrt(((lab[blk, None, :] - kept_lab[None, :k, :]) ** 2).sum(axis=-1))
            within = d <= tolerance
            has = within.any(axis=1)
            target[blk[has]] = kept_idx[within[has].argmax(axis=1)]
            rest = blk[~has]
        k0 = k   # colors kept inside this block can still absorb later ones in it
        for i in rest:
            if k > k0:
                d = np.sqrt(((lab[i] - kept_lab[k0:k]) ** 2).sum(axis=-1))
                hit = np.flatnonzero(d <= tolerance)
                if hit.size:
                    target[i] = kept_idx[k0 + hit[0]]
                    continue
            kept_lab[k], kept_idx[k], target[i] = lab[i], i, i
            k += 1
    out[..., :3][solid] = colors[target[inv.reshape(-1)]]
    return out


_UNIFY_BLOCK = 1 << 18   # block size x kept colors per distance matrix


def transparent_mask(rgba):
    return np.asarray(rgba)[..., 3] < ALPHA_CUTOFF


_SAMPLES = 512  # pixels per line used to judge whether a row/column is plain


def _plain_lines(rgb, axis, tol=75, frac=0.98, min_light=150, min_gray=90, max_tint=20):
    """Bool per row (axis=0) or column (axis=1): a light or mid-gray, near-uniform line.

    Light or neutral gray (a screenshot frame), so a dark or colored ring that is part of the
    art is never taken for a frame; near-uniform
    (within `tol` summed RGB of the median for `frac` of its pixels), so JPEG noise and faint
    grid lines don't count as content."""
    other = 1 - axis
    n = rgb.shape[other]
    if n > _SAMPLES:
        rgb = np.take(rgb, np.linspace(0, n - 1, _SAMPLES).astype(int), axis=other)
    med = np.median(rgb, axis=other)
    shape = (-1, 1, 3) if axis == 0 else (1, -1, 3)
    dist = np.abs(rgb.astype(np.int32) - med.reshape(shape)).sum(axis=-1)
    uniform = (dist <= tol).mean(axis=other) >= frac
    light = med.mean(axis=-1)
    gray = (light >= min_gray) & (med.max(axis=-1) - med.min(axis=-1) <= max_tint)
    return uniform & ((light >= min_light) | gray)


def _over_white(rgba):
    if rgba.shape[-1] == 3 or rgba[..., 3].min() == 255:  # opaque: no blending needed
        return rgba[..., :3]
    a = rgba[..., 3:4].astype(np.float32) / 255
    return (rgba[..., :3] * a + 255 * (1 - a)).astype(np.uint8)


def trim_border(rgba):
    """Crop plain light margins (white canvas, screenshot frame, drop shadow).

    Repeats on all sides, since a frame only turns into plain rows once the frame across
    the other axis is gone. Returns (cropped, (x0, y0, x1, y1))."""
    rgba = np.asarray(rgba)
    rgb = _over_white(rgba)
    y0, y1, x0, x1 = 0, rgb.shape[0], 0, rgb.shape[1]
    for _ in range(12):
        view = rgb[y0:y1, x0:x1]
        rows, cols = _plain_lines(view, 0), _plain_lines(view, 1)
        if rows.all() or cols.all():
            return rgba, (0, 0, rgba.shape[1], rgba.shape[0])
        t = int(np.argmin(rows))
        b = int(np.argmin(rows[::-1]))
        l = int(np.argmin(cols))
        r = int(np.argmin(cols[::-1]))
        if t == b == l == r == 0:
            break
        y0, y1, x0, x1 = y0 + t, y1 - b, x0 + l, x1 - r
    return rgba[y0:y1, x0:x1], (x0, y0, x1, y1)


def _border_color_mask(rgba, lab, tol, min_share):
    """Cells within `tol` (Lab distance) of the color that covers most of the image border.

    A flat colored backdrop (light purple, sky blue) is as much a background as white is. Needs
    the one color to fill at least `min_share` of the border, so art that touches the edge in
    several places (or a photo) is left alone.

    The margins are already trimmed here, so a sprite's own outline can be most of what touches
    the border. It is not a backdrop: a border with transparent cells has had its background
    removed already, and a real backdrop also fills the corners (at least 3 of the 4)."""
    none = np.zeros(rgba.shape[:2], bool)
    edge = none.copy()
    edge[0], edge[-1], edge[:, 0], edge[:, -1] = True, True, True, True
    if (rgba[edge][:, 3] < ALPHA_CUTOFF).any():
        return none
    colors, counts = np.unique(rgba[edge][:, :3], axis=0, return_counts=True)
    if counts.max() < min_share * edge.sum():
        return none
    seed = rgb_to_lab(colors[counts.argmax()][None, None, :])[0, 0]
    near = np.sqrt(((lab - seed) ** 2).sum(axis=-1)) <= tol
    return near if near[[0, 0, -1, -1], [0, -1, 0, -1]].sum() >= 3 else none


def clear_background(rgba, min_lightness=92.0, max_chroma=8.0, backdrop_tol=8.0,
                     backdrop_share=0.5):
    """Empty the transparent, near-white or flat-backdrop cells that connect to the outside.

    The backdrop is the color most of the border shares (see _border_color_mask). White inside
    an outline (a face, a highlight) stays: a 4-neighbour flood fill from the edge cannot
    reach it."""
    rgba = np.asarray(rgba).copy()
    lab = rgb_to_lab(rgba[..., :3])
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    bg = (rgba[..., 3] < ALPHA_CUTOFF) | ((lab[..., 0] >= min_lightness) & (chroma <= max_chroma))
    bg |= _border_color_mask(rgba, lab, backdrop_tol, backdrop_share)
    ny, nx = bg.shape
    reach = np.zeros_like(bg)
    stack = [(y, x) for y in range(ny) for x in (0, nx - 1)] + \
            [(y, x) for x in range(nx) for y in (0, ny - 1)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < ny and 0 <= x < nx and bg[y, x] and not reach[y, x]:
            reach[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    rgba[reach, 3] = 0
    return rgba


def crop_to_content(rgba):
    """Drop empty outer rows and columns."""
    solid = np.asarray(rgba)[..., 3] >= ALPHA_CUTOFF
    if not solid.any():
        return rgba
    ys, xs = np.nonzero(solid)
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
