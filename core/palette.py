"""Brand palettes (beadcolors raw CSVs), RGB->Lab/OKLab, nearest-color matching."""
import csv
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PALETTE_DIR = Path(__file__).resolve().parent.parent / "data" / "palettes"

BRANDS = {
    "mard_291": "MARD 291 (full)",
    "mard_221": "MARD 221 (basic, A-H and M)",
    "perler": "Perler",
    "perler_mini": "Perler Mini",
    "perler_caps": "Perler Caps",
    "hama": "Hama Midi",
    "hama_mini": "Hama Mini",
    "hama_maxi": "Hama Maxi",
    "nabbi": "Nabbi",
    "artkal_a": "Artkal A (2.6mm)",
    "artkal_c": "Artkal C (2.6mm)",
    "artkal_m": "Artkal M (2.6mm)",
    "artkal_r": "Artkal R (5mm)",
    "artkal_s": "Artkal S (5mm)",
    "yant": "Yant",
    "dmc": "DMC",
}

SYMBOL_BRANDS = {"dmc"}  # short but purely numeric codes, easily mistaken for row numbers


def natural_key(ref):
    """Sort key: A2 < A10 < B1, and text before numbers (DMC's B5200, Ecru, White, then 150...)."""
    return [(1, int(p)) if p.isdigit() else (0, p) for p in re.split(r"(\d+)", ref) if p]


def rgb_to_lab(rgb):
    """(..., 3) uint8/float RGB -> (..., 3) CIELAB (D65)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16,
                     500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], axis=-1)


def rgb_to_oklab(rgb):
    """(..., 3) uint8/float sRGB -> (..., 3) OKLab (Ottosson 2020), scaled by 100 so distances
    are about the size of the old CIELAB ones (L runs 0..100)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return 100 * (np.cbrt(c @ m1.T) @ m2.T)


# Plain OKLab is lenient with chroma: a dark brown matched a neutral grey, and a pink cheek went
# orange. Counting the a/b (colour) axes 3x as much as lightness fixes that on the sample image
# and keeps the average CIEDE2000 error of random colours below the unweighted version.
CHROMA_WEIGHT = 3.0


# The nearest bead is not always the nicest one: a skin shade (#e9937c) went to the vivid salmon
# F1 because it is a hair closer than the dusty, natural-looking G21. A bead that is MORE
# colourful than the image colour looks garish, one that is a little duller just looks muted,
# so extra colourfulness costs this many times as much as lost colourfulness. 1 = no preference.
CHROMA_GAIN_PENALTY = 2.0


def oklab_distance(lab1, lab2, gain_penalty=1.0):
    """Euclidean distance in OKLab (x100) with the a/b axes weighted by CHROMA_WEIGHT,
    broadcasting over leading dims. lab1 is the image color and lab2 the bead (or other
    candidate); with gain_penalty > 1, a bead with more chroma than the image color is
    penalized (the distance is then not symmetric)."""
    lab1, lab2 = np.asarray(lab1), np.asarray(lab2)
    d = lab2 - lab1
    w = np.array([1.0, CHROMA_WEIGHT, CHROMA_WEIGHT])
    if gain_penalty != 1.0:
        c1, c2 = np.hypot(lab1[..., 1], lab1[..., 2]), np.hypot(lab2[..., 1], lab2[..., 2])
        dc = c2 - c1
        dab = np.hypot(d[..., 1], d[..., 2])
        dh = np.sqrt(np.maximum(dab ** 2 - dc ** 2, 0))   # the part that is a change of hue
        dc = np.where(dc > 0, dc * gain_penalty, dc)
        return np.sqrt(d[..., 0] ** 2 + (CHROMA_WEIGHT * dc) ** 2 + (CHROMA_WEIGHT * dh) ** 2)
    return np.linalg.norm(d * w, axis=-1)


@dataclass
class Palette:
    key: str
    label: str
    refs: list
    names: list
    rgb: np.ndarray  # (n, 3) uint8
    lab: np.ndarray  # (n, 3) OKLab x100

    def __len__(self):
        return len(self.refs)

    @property
    def prefers_symbols(self):
        """Codes too long to read in a cell (Perler's 80-15179), or bare numbers (DMC)."""
        return max(len(r) for r in self.refs) > 5 or self.key in SYMBOL_BRANDS

    def order(self):
        """Indices in the brand's own order (natural sort of ref)."""
        return sorted(range(len(self)), key=lambda i: natural_key(self.refs[i]))

    def match(self, rgb, natural=False):
        """(..., 3) RGB -> (...) indices of the nearest palette colors (OKLab distance).
        natural=True prefers a duller bead over a more vivid one (see CHROMA_GAIN_PENALTY)."""
        rgb = np.asarray(rgb, dtype=np.uint8)
        uniq, inv = np.unique(rgb.reshape(-1, 3), axis=0, return_inverse=True)
        d = oklab_distance(rgb_to_oklab(uniq)[:, None, :], self.lab[None, :, :],
                           CHROMA_GAIN_PENALTY if natural else 1.0)
        return d.argmin(axis=1)[inv.reshape(-1)].reshape(rgb.shape[:-1])


def parse_palette(key, text):
    refs, names, rgb = [], [], []
    for row in csv.reader(text.splitlines()):
        if not row:
            continue
        if len(row) < 5:
            raise ValueError(f"{key}: bad row {row}")
        ref = row[0].strip()
        if ref in refs:
            raise ValueError(f"{key}: duplicate ref {ref}")
        refs.append(ref)
        names.append(row[1].strip())
        rgb.append([int(v) for v in row[2:5]])
    rgb = np.array(rgb, dtype=np.uint8)
    return Palette(key, BRANDS.get(key, key), refs, names, rgb, rgb_to_oklab(rgb))


def load_palette(key):
    return parse_palette(key, (PALETTE_DIR / f"{key}.csv").read_text(encoding="utf-8"))
