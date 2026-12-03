"""Grid detection on blurred, smoothly resampled and JPEG-damaged pixel art."""
import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from core.grid_detect import detect_grid
from test_pipeline import make_art


def sprite(ny, nx, seed, bg=(0, 0, 0)):
    """Art in the middle of a plain background, like a character sprite."""
    out = np.empty((ny, nx, 3), np.uint8)
    out[:] = bg
    a = make_art(int(ny * .7), seed=seed, m=int(nx * .6))
    y0, x0 = (ny - a.shape[0]) // 2, (nx - a.shape[1]) // 2
    out[y0:y0 + a.shape[0], x0:x0 + a.shape[1]] = a
    return out


def degrade(art, scale, resample=Image.NEAREST, blur=0.0, jpeg=None):
    im = Image.fromarray(art).resize((round(art.shape[1] * scale), round(art.shape[0] * scale)),
                                     resample)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur * scale))
    if jpeg:
        b = io.BytesIO()
        im.save(b, "JPEG", quality=jpeg)
        im = Image.open(b).convert("RGB")
    return np.array(im)


def _ok(g, art, scale):
    return (g.ny, g.nx) == art.shape[:2] and g.period_x == pytest.approx(scale, rel=0.02) \
        and g.period_y == pytest.approx(scale, rel=0.02)


def test_blurred_sprite_keeps_one_period_on_both_axes():
    # a 26 x 37 sprite at 28.6 px with soft edges: y used to lock onto 3.58 = 28.6 / 8 (an
    # edge-ringing harmonic) and come out 26 x 297
    art = sprite(37, 26, seed=4)
    g = detect_grid(degrade(art, 28.6, Image.BILINEAR, blur=0.1, jpeg=90))
    assert _ok(g, art, 28.6)


@pytest.mark.parametrize("resample", [Image.BICUBIC, Image.LANCZOS])
def test_big_smooth_upscale_is_found_on_a_smaller_copy(resample):
    # no single-pixel step is above the noise threshold at x40 (bilinear x40 is still a known
    # limit: its ramps span the whole cell)
    art = make_art(24, seed=1, m=30)
    assert _ok(detect_grid(degrade(art, 40, resample)), art, 40)


@pytest.mark.parametrize("scale,resample,jpeg", [(12, Image.BICUBIC, 70), (9.3, Image.LANCZOS, 50),
                                                 (23, Image.NEAREST, 50)])
def test_jpeg_block_grid_does_not_win(scale, resample, jpeg):
    art = make_art(40, seed=3, m=44)
    assert _ok(detect_grid(degrade(art, scale, resample, jpeg=jpeg)), art, scale)


@pytest.mark.parametrize("scale", [4, 8, 16])
@pytest.mark.parametrize("jpeg", [None, 70])
def test_real_grid_at_a_jpeg_block_size_stays(scale, jpeg):
    art = sprite(36, 30, seed=1, bg=(255, 255, 255))
    assert _ok(detect_grid(degrade(art, scale, jpeg=jpeg)), art, scale)
