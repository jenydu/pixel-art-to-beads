"""The vectorized / cached paths must give exactly what the plain per-cell algorithms give."""
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from core.clean import ALPHA_CUTOFF, sample_cells, unify_colors
from core.grid_detect import Grid
from core.palette import load_palette, match_distance, rgb_to_lab
from core.pattern import build_pattern
from core.render import _text_fill, render_chart


def _reference_sample(arr, grid, window=0.5, reduce="median"):
    """The original loop: one numpy reduction per cell."""
    stat = np.median if reduce == "median" else np.mean
    h, w = arr.shape[:2]

    def span(a, b, limit):
        lo, hi = max(a, 0.0), min(b, float(limit))
        mid, half = (lo + hi) / 2, max((hi - lo) * window / 2, 0.5)
        i0 = int(np.clip(np.floor(mid - half + 0.5), 0, limit - 1))
        return i0, int(np.clip(np.ceil(mid + half - 0.5), i0 + 1, limit))

    xe, ye = grid.x_edges(), grid.y_edges()
    out = np.zeros((grid.ny, grid.nx, 4), np.uint8)
    for j in range(grid.ny):
        y0, y1 = span(ye[j], ye[j + 1], h)
        for i in range(grid.nx):
            x0, x1 = span(xe[i], xe[i + 1], w)
            out[j, i] = stat(arr[y0:y1, x0:x1].reshape(-1, 4), axis=0)
    return out


def _reference_unify(rgba, tolerance):
    out = rgba.copy()
    solid = rgba[..., 3] >= ALPHA_CUTOFF
    colors, inv, counts = np.unique(rgba[solid][:, :3], axis=0, return_inverse=True,
                                    return_counts=True)
    lab = rgb_to_lab(colors)
    kept, target = [], np.zeros(len(colors), int)
    for i in np.argsort(-counts):
        for k in kept:
            if np.linalg.norm(lab[i] - lab[k]) <= tolerance:
                target[i] = k
                break
        else:
            kept.append(i)
            target[i] = i
    out[..., :3][solid] = colors[target[inv.reshape(-1)]]
    return out


def _noisy(h, w, seed):
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 256, (h, w, 4)).astype(np.uint8)
    a[..., 3] = np.where(rng.random((h, w)) < 0.1, 0, 255)
    return a


@pytest.mark.parametrize("grid", [
    Grid(1.0, 1.0, 40, 30, 0.0, 0.0, 0.0),            # 1:1 pixels
    Grid(6.0, 6.0, 10, 8, 0.0, 0.0, 1.0),             # integer scale
    Grid(7.37, 5.1, 9, 11, -2.4, 1.3, 1.0),           # fractional, offset, cropped first cell
])
@pytest.mark.parametrize("window,reduce", [(0.5, "median"), (1.0, "mean"), (0.3, "median")])
def test_vectorized_sampling_matches_per_cell_loop(grid, window, reduce):
    arr = _noisy(58, 66, seed=1)
    got = sample_cells(arr, grid, window, reduce)
    assert (got == _reference_sample(arr, grid, window, reduce)).all()


@pytest.mark.parametrize("tol", [0.5, 3, 8, 25])
def test_block_unify_matches_greedy_loop(tol):
    rng = np.random.default_rng(3)
    base = rng.integers(0, 256, (12, 3))
    a = np.zeros((60, 60, 4), np.uint8)
    a[..., :3] = np.clip(base[rng.integers(0, 12, (60, 60))] + rng.normal(0, 4, (60, 60, 3)), 0, 255)
    a[..., 3] = 255
    assert (unify_colors(a, tol) == _reference_unify(a, tol)).all()


def test_memoized_match_equals_full_distance():
    pal = load_palette("hama")
    rgb = np.random.default_rng(5).integers(0, 256, (3000, 3)).astype(np.uint8)
    want = match_distance(rgb_to_lab(rgb), pal.lab).argmin(axis=1)
    assert (pal.match(rgb[:1700]) == want[:1700]).all()   # fills the memo
    assert (pal.match(rgb) == want).all()                 # part hits, part new
    assert (pal.match(rgb[::-1]) == want[::-1]).all()     # all hits


def test_text_contrast_follows_wcag():
    # luma (0.299 R + 0.587 G + 0.114 B > 140) gave white on all of these
    for rgb in [(255, 0, 0), (0, 160, 0), (230, 110, 0)]:
        assert _text_fill(rgb) == "#000"
    for rgb in [(0, 0, 255), (90, 30, 120), (0, 0, 0)]:
        assert _text_fill(rgb) == "#fff"
    assert _text_fill((255, 255, 255)) == "#000"


def test_chart_draws_each_color_as_one_path_covering_its_cells():
    pal = load_palette("mard_291")
    rng = np.random.default_rng(7)
    picks = rng.integers(0, 4, (9, 13))
    a = np.zeros((9, 13, 4), np.uint8)
    a[..., :3] = pal.rgb[[0, 5, 9, 20]][picks]
    a[..., 3] = np.where(picks == 3, 0, 255)          # one "color" is empty cells
    p = build_pattern(a, pal)
    cell, m = 20, 16
    svg = render_chart(p, cell=cell)
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    filled = [e for e in root.iter(ns + "path") if e.get("fill") not in (None, "none")]
    assert len(filled) == len(p.counts())              # one path per bead color
    painted = np.full(p.shape, -1)
    for e in filled:
        idx = next(i for i in p.counts() if "#%02x%02x%02x" % tuple(pal.rgb[i]) == e.get("fill"))
        for seg in e.get("d").split("M")[1:]:
            xy, rest = seg.split("h", 1)
            x, y = (float(v) for v in xy.split())
            run = round(float(rest.split("v")[0]) / cell)
            j, i = round((y - m) / cell), round((x - m) / cell)
            assert (painted[j, i:i + run] == -1).all()   # no overlaps
            painted[j, i:i + run] = idx
    assert (painted == p.cells).all()                  # exactly the pattern, gaps stay empty
    assert svg.count("<text") >= (p.cells >= 0).sum()  # still one label per bead
