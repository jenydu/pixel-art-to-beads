"""Brand palettes (beadcolors raw CSVs), RGB->Lab, nearest-color matching."""
import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache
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

SYMBOL_BRANDS = {"dmc", "perler", "perler_mini", "perler_caps"}  # purely numeric codes, easily mistaken for row numbers
PREFIXES = {"perler": "80-", "perler_mini": "80-", "perler_caps": "80-"}  # on every code, so left off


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


def delta_e2000(lab1, lab2, gain_penalty=1.0):
    """CIEDE2000, broadcasting over leading dims. Inputs (..., 3): lab1 the image color and
    lab2 the candidate bead.

    gain_penalty (scalar or broadcastable array) > 1 makes chroma gained (bead more vivid than
    the image color) cost that many times as much as chroma lost, beyond CHROMA_GAIN_FREE."""
    L1, a1, b1 = (lab1[..., i] for i in range(3))
    L2, a2, b2 = (lab2[..., i] for i in range(3))
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm7 = ((C1 + C2) / 2) ** 7
    G = 0.5 * (1 - np.sqrt(Cm7 / (Cm7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh) / 2)
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hb = np.where(np.abs(h1p - h2p) <= 180, hs / 2,
                  np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2))
    hb = np.where(C1p * C2p == 0, hs, hb)
    T = (1 - 0.17 * np.cos(np.radians(hb - 30)) + 0.24 * np.cos(np.radians(2 * hb))
         + 0.32 * np.cos(np.radians(3 * hb + 6)) - 0.20 * np.cos(np.radians(4 * hb - 63)))
    dth = 30 * np.exp(-(((hb - 275) / 25) ** 2))
    Cb7 = Cbp ** 7
    Rc = 2 * np.sqrt(Cb7 / (Cb7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    dC = dCp / Sc
    gain_penalty = np.asarray(gain_penalty, dtype=np.float64)
    if np.any(gain_penalty != 1.0):
        dC = dC + (gain_penalty - 1) * np.maximum(dC - CHROMA_GAIN_FREE, 0)
    return np.sqrt((dLp / Sl) ** 2 + dC ** 2 + (dHp / Sh) ** 2 + Rt * dC * (dHp / Sh))


# Skin-tone protection. Over-saturated skin reads as wrong (sunburn, a salmon face) far more
# than a slightly muted one, and the same goes for the browns and tans of hair, wood and sand
# (they turn orange), while for a blue or a green the eye is forgiving either way. Video
# processors protect skin hues from saturation boosts for the same reason. So for skin-like
# image colors, a bead that is MORE chromatic costs up to CHROMA_GAIN_PENALTY times as much as
# one that is less; other colors are matched plainly. #e9937c (skin shading in the sample)
# goes to the dusty G21 in MARD 221 instead of the vivid salmon F1.
CHROMA_GAIN_PENALTY = 3.0
CHROMA_GAIN_FREE = 1.0   # chroma gain (in CIEDE2000 units) below which there is no penalty
SKIN_HUE = (48.0, 17.0, 15.0)  # CIELAB hue: centre, flat half-width, taper (deg): 31-65 full, 16-80 some
SKIN_CHROMA = (10.0, 18.0, 45.0, 60.0)  # rises 10 -> 18 (not near-grays), falls 45 -> 60
SKIN_LIGHTNESS = (22.0, 38.0)          # very dark browns are not skin shading


def _ramp(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def skin_weight(lab):
    """(..., 3) Lab -> (...) 0..1, how skin-like a color is (smooth in hue, chroma, lightness)."""
    lab = np.asarray(lab, dtype=np.float64)
    C = np.hypot(lab[..., 1], lab[..., 2])
    h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    centre, flat, taper = SKIN_HUE
    d = np.abs((h - centre + 180) % 360 - 180)
    t = np.clip((d - flat) / taper, 0.0, 1.0)
    hue = np.cos(np.pi / 2 * t) ** 2
    c0, c1, c2, c3 = SKIN_CHROMA
    chroma = _ramp(C, c0, c1) * (1 - _ramp(C, c2, c3))
    return hue * chroma * _ramp(lab[..., 0], *SKIN_LIGHTNESS)


def match_distance(src_lab, bead_lab):
    """The distance beads are chosen by: CIEDE2000 with skin-tone protection.
    src_lab (n, 3), bead_lab (m, 3) -> (n, m)."""
    src_lab = np.asarray(src_lab, dtype=np.float64)
    gain = 1 + (CHROMA_GAIN_PENALTY - 1) * skin_weight(src_lab)
    return delta_e2000(src_lab[:, None, :], np.asarray(bead_lab)[None, :, :],
                       gain_penalty=gain[:, None])


MATCH_CHUNK = 2048        # image colors per distance block: bounds memory (Pyodide) and stays in cache
MEMO_MAX = 1 << 20        # remembered RGB -> bead results per palette


def pack_rgb(rgb):
    """(..., 3) uint8 -> (...) uint32 0xRRGGBB, a cheap 1-D key for unique / lookup."""
    rgb = np.asarray(rgb, dtype=np.uint8)
    return ((rgb[..., 0].astype(np.uint32) << 16) | (rgb[..., 1].astype(np.uint32) << 8)
            | rgb[..., 2].astype(np.uint32))


def unpack_rgb(keys):
    keys = np.asarray(keys, dtype=np.uint32)
    return np.stack([(keys >> 16) & 255, (keys >> 8) & 255, keys & 255], axis=-1).astype(np.uint8)


@dataclass
class Palette:
    key: str
    label: str
    refs: list
    names: list
    rgb: np.ndarray  # (n, 3) uint8
    lab: np.ndarray  # (n, 3), precomputed once per palette
    # (sorted uint32 keys, bead indices): an image color is matched once per session, so
    # changing the board, labels, order or a color swap does not repeat CIEDE2000
    _memo: list = field(default_factory=list, repr=False, compare=False)

    def __len__(self):
        return len(self.refs)

    @property
    def prefers_symbols(self):
        """Codes too long to read in a cell (Perler's 80-15179), or bare numbers (DMC)."""
        return max(len(r) for r in self.refs) > 5 or self.key in SYMBOL_BRANDS

    def order(self):
        """Indices in the brand's own order (natural sort of ref)."""
        return sorted(range(len(self)), key=lambda i: natural_key(self.refs[i]))

    def match(self, rgb):
        """(..., 3) RGB -> (...) indices of the best palette colors (match_distance).

        Only distinct colors are matched, and only those not matched before."""
        rgb = np.asarray(rgb, dtype=np.uint8)
        uniq, inv = np.unique(pack_rgb(rgb.reshape(-1, 3)), return_inverse=True)
        return self._lookup(uniq)[inv.reshape(-1)].reshape(rgb.shape[:-1])

    def _lookup(self, keys):
        """Sorted unique uint32 keys -> bead indices, through the memo."""
        known_k, known_v = (self._memo or [(np.empty(0, np.uint32), np.empty(0, np.intp))])[0]
        pos = np.minimum(np.searchsorted(known_k, keys), max(len(known_k) - 1, 0))
        hit = known_k[pos] == keys if len(known_k) else np.zeros(len(keys), bool)
        out = np.empty(len(keys), np.intp)
        out[hit] = known_v[pos[hit]]
        miss = keys[~hit]
        if len(miss):
            new = self.nearest(unpack_rgb(miss))
            out[~hit] = new
            if len(known_k) + len(miss) > MEMO_MAX:   # a long session of photos: start over
                known_k, known_v = known_k[:0], known_v[:0]
            k = np.concatenate([known_k, miss])
            v = np.concatenate([known_v, new])
            order = np.argsort(k, kind="stable")
            self._memo[:] = [(k[order], v[order])]
        return out

    def nearest(self, rgb):
        """(n, 3) RGB -> (n,) best palette indices, no memo; in bounded blocks."""
        lab = rgb_to_lab(np.asarray(rgb).reshape(-1, 3))
        out = np.empty(len(lab), np.intp)
        for s in range(0, len(lab), MATCH_CHUNK):
            out[s:s + MATCH_CHUNK] = match_distance(lab[s:s + MATCH_CHUNK], self.lab).argmin(axis=1)
        return out


def parse_palette(key, text):
    refs, names, rgb = [], [], []
    for row in csv.reader(text.splitlines()):
        if not row:
            continue
        if len(row) < 5:
            raise ValueError(f"{key}: bad row {row}")
        ref = row[0].strip()
        if ref.startswith(PREFIXES.get(key, "\0")):
            ref = ref[len(PREFIXES[key]):]
        if ref in refs:
            raise ValueError(f"{key}: duplicate ref {ref}")
        refs.append(ref)
        names.append(row[1].strip())
        rgb.append([int(v) for v in row[2:5]])
    rgb = np.array(rgb, dtype=np.uint8)
    lab = rgb_to_lab(rgb)
    rgb.flags.writeable = lab.flags.writeable = False   # shared through load_palette's cache
    return Palette(key, BRANDS.get(key, key), refs, names, rgb, lab)


@lru_cache(maxsize=None)
def load_palette(key):
    """Parsed once per process (the page asks for the same brand on every change)."""
    return parse_palette(key, (PALETTE_DIR / f"{key}.csv").read_text(encoding="utf-8"))
