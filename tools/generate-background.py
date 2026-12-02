#!/usr/bin/env python3
# =============================================================================
#  generate-background.py — galactic background of the Deepfield Discord theme
#
#  A 100 % procedural deep-sky image, no downloaded asset:
#    - a diagonal Milky Way band with a golden central bulge and dark dust rifts
#    - ~50,000 stars with real spectral colours (O → M), glow on the bright ones
#    - five emission nebulae (Hα red, OIII teal, Hβ blue, SII orange…) made of
#      domain-warped fractal noise
#
#  Star colour proportions and nebula palettes are adapted from the KDE Plasma
#  wallpaper plugin "Starfield" by piece (GPL-2.0-or-later).
#
#  Fixed seed → the very same image on every run (reproducible builds).
#  Usage: generate-background.py <output.webp> [width] [height]
#  Needs: Python 3, numpy, Pillow
# =============================================================================
import sys

import numpy as np
from PIL import Image

OUTPUT = sys.argv[1]
W = int(sys.argv[2]) if len(sys.argv) > 2 else 5120   # wide enough for 32:9 screens, never upscaled
H = int(sys.argv[3]) if len(sys.argv) > 3 else 1600
rng = np.random.default_rng(2026)                      # fixed seed

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


# --- Helpers -----------------------------------------------------------------
def noise(scale):
    """Smooth 0..1 noise: a random grid upscaled with bicubic interpolation."""
    gw, gh = max(2, int(W / scale)), max(2, int(H / scale))
    grid = rng.random((gh, gw)).astype(np.float32)
    return np.asarray(Image.fromarray(grid, mode="F").resize((W, H), Image.BICUBIC))


def fbm(scale, octaves=6, persistence=0.5):
    """Fractal noise: sum of finer and finer octaves (0..1)."""
    total, amp, norm = np.zeros((H, W), np.float32), 1.0, 0.0
    for _ in range(octaves):
        total += amp * noise(scale)
        norm += amp
        amp *= persistence
        scale = max(2.0, scale / 2)
    return total / norm


def warp(field, strength_x, strength_y, scale):
    """Domain warping: sample `field` at noise-shifted coordinates
    → filamentary, organic shapes, like real gas."""
    dx = (fbm(scale, 5) - 0.5) * strength_x
    dy = (fbm(scale, 5) - 0.5) * strength_y
    x = np.clip(xx + dx, 0, W - 1.001)
    y = np.clip(yy + dy, 0, H - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = x - x0, y - y0
    a, b = field[y0, x0], field[y0, x0 + 1]
    c, d = field[y0 + 1, x0], field[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def blur(img, sigma):
    """Gaussian blur through FFT (works for any image size)."""
    fy = np.fft.fftfreq(H)[:, None]
    fx = np.fft.rfftfreq(W)[None, :]
    kernel = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)).astype(np.float32)
    if img.ndim == 2:
        return np.fft.irfft2(np.fft.rfft2(img) * kernel, s=(H, W)).astype(np.float32)
    return np.stack([blur(img[..., c], sigma) for c in range(img.shape[2])], axis=-1)


def smoothstep(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


image = np.zeros((H, W, 3), np.float32)


# --- 1. Milky Way: diagonal band -----------------------------------------------
# Band axis: a line through (0.62 W, 0.45 H), tilted by -24°
angle = np.deg2rad(-24)
cx, cy = 0.62 * W, 0.45 * H
along = (xx - cx) * np.cos(angle) + (yy - cy) * np.sin(angle)         # position along the axis
across = -(xx - cx) * np.sin(angle) + (yy - cy) * np.cos(angle)       # distance from the axis
across += (fbm(W / 3, 4) - 0.5) * H * 0.18                            # wavy band

width = H * 0.23
band = np.exp(-(across / width) ** 2)
clumps = fbm(W / 10, 9, 0.58)                                         # star clouds
band_light = band * (0.25 + 0.75 * smoothstep(clumps, 0.30, 0.75))

# Central bulge (the golden core of the galaxy)
bulge = np.exp(-((along / (H * 0.55)) ** 2 + (across / (H * 0.20)) ** 2))

# Dust rifts: dark filaments along the middle of the band
ridge = 1 - np.abs(warp(fbm(W / 8, 6), W * 0.06, H * 0.10, W / 6) * 2 - 1)
dust = smoothstep(ridge, 0.55, 0.95) * np.exp(-(across / (width * 0.55)) ** 2)
dust = np.clip(dust * 1.15, 0, 0.85)

band_tint = np.array([0.62, 0.66, 0.85], np.float32)                  # cold starlight
bulge_tint = np.array([1.00, 0.78, 0.52], np.float32)                 # old golden stars
image += band_light[..., None] * band_tint * 0.32
image += bulge[..., None] * bulge_tint * 0.22


# --- 2. Emission nebulae ---------------------------------------------------------
PALETTES = {
    "H II":        [(0.95, 0.14, 0.24), (0.04, 0.86, 0.72), (0.26, 0.42, 1.00)],
    "planetary":   [(0.00, 0.88, 0.82), (0.90, 0.10, 0.36), (0.14, 0.64, 0.96)],
    "supernova":   [(1.00, 0.34, 0.04), (0.92, 0.08, 0.16), (0.06, 0.72, 0.92)],
    "Wolf-Rayet":  [(0.22, 0.32, 1.00), (0.00, 0.88, 0.76), (0.68, 0.18, 1.00)],
    "reflection":  [(0.34, 0.50, 1.00), (0.18, 0.32, 0.90), (0.58, 0.70, 1.00)],
}
# (centre x, centre y, radius, palette, strength) — on and around the band
NEBULAE = [
    (0.70, 0.36, 0.30, "H II",       1.00),   # the big one, next to the bulge
    (0.22, 0.70, 0.20, "Wolf-Rayet", 0.75),
    (0.90, 0.80, 0.16, "supernova",  0.55),
    (0.44, 0.20, 0.13, "reflection", 0.60),
    (0.08, 0.18, 0.12, "planetary",  0.50),
]

for nx, ny, nr, name, strength in NEBULAE:
    r = nr * H * 1.4
    dist = np.sqrt(((xx - nx * W) / 1.7) ** 2 + (yy - ny * H) ** 2)
    envelope = np.exp(-(dist / r) ** 2 * 2.2)
    gas = warp(fbm(W / 7, 9, 0.58), W * 0.08, H * 0.12, W / 5)        # 9 octaves: fine detail
    gas = smoothstep(gas, 0.36, 0.70) * envelope
    # Three colours spread by another noise → emission-line gradients
    c = np.array(PALETTES[name], np.float32)
    m = fbm(W / 9, 4)
    p0 = 1 - smoothstep(m, 0.35, 0.55)
    p2 = smoothstep(m, 0.55, 0.72)
    p1 = np.clip(1 - p0 - p2, 0, 1)
    colour = p0[..., None] * c[0] + p1[..., None] * c[1] + p2[..., None] * c[2]
    # Brighter filaments inside the gas ("ionised" structure)
    fil = smoothstep(1 - np.abs(fbm(W / 20, 7, 0.6) * 2 - 1), 0.80, 0.985)
    image += colour * (gas * 0.40 + gas * fil * 0.70)[..., None] * strength
    # Soft glow around the nebula
    image += blur(colour * gas[..., None], 40) * 0.35 * strength

# Dust absorbs everything behind it (band AND nebulae)
image *= (1 - dust)[..., None]


# --- 3. Stars (spectral classes) -------------------------------------------------
def spectral_colour(n):
    """Star colours by spectral class, with a little random variation."""
    v = rng.random(n)
    j = rng.random((n, 3)).astype(np.float32)
    one = np.ones(n, np.float32)
    classes = [   # (cumulative threshold, r, g, b)
        (0.04, 0.55 + j[:, 0] * .15, 0.67 + j[:, 1] * .12, one),                   # O blue
        (0.22, 0.78 + j[:, 0] * .14, 0.86 + j[:, 1] * .10, one),                   # B/A
        (0.52, one, 0.97 + j[:, 1] * .03, 0.88 + j[:, 2] * .12),                   # F white
        (0.67, one, 0.92 + j[:, 1] * .06, 0.60 + j[:, 2] * .18),                   # G yellow
        (0.82, one, 0.66 + j[:, 1] * .14, 0.30 + j[:, 2] * .14),                   # K orange
        (1.01, one, 0.38 + j[:, 1] * .18, 0.14 + j[:, 2] * .12),                   # M red
    ]
    out = np.empty((n, 3), np.float32)
    low = 0.0
    for threshold, r, g, b in classes:
        k = (v >= low) & (v < threshold)
        out[k] = np.stack([r[k], g[k], b[k]], axis=-1)
        low = threshold
    return out


def place(count, band_weight, bright_min, bright_max, slope):
    """Place `count` stars; `band_weight` = share concentrated in the Milky Way."""
    prob = (1 - band_weight) + band_weight * (band * (1 - 0.8 * dust) * 3)
    prob = (prob / prob.sum()).ravel()
    idx = rng.choice(W * H, size=count, p=prob)
    sy, sx = np.divmod(idx, W)
    brightness = bright_min + (bright_max - bright_min) * rng.random(count) ** slope
    layer = np.zeros((H, W, 3), np.float32)
    np.add.at(layer, (sy, sx), spectral_colour(count) * brightness[:, None].astype(np.float32))
    return layer


# Star dust (unresolved background) + medium stars + a few giants
faint = place(48000, 0.75, 0.05, 0.45, 3.0)
medium = place(4600, 0.50, 0.30, 1.20, 2.5)
giants = place(55, 0.35, 2.50, 9.00, 2.5)

image += blur(faint, 0.45) * 4.0        # pin-sharp: about one pixel
image += blur(medium, 0.55) * 5.0
# Glows: bright stars "shine"
image += blur(medium, 3.0) * 2.0
image += blur(giants, 1.0) * 5.0 + blur(giants, 5.0) * 30.0 + blur(giants, 18.0) * 50.0


# --- 4. Finishing ----------------------------------------------------------------
image += np.array([0.006, 0.007, 0.018], np.float32)                   # barely blue black
u, v = xx / W, yy / H
vignette = 1 - 0.35 * ((u - 0.55) ** 2 * 1.4 + (v - 0.45) ** 2 * 1.8)
image *= np.clip(vignette, 0.5, 1)[..., None]

image = 1 - np.exp(-np.clip(image, 0, None) * 2.2)                    # soft tone curve
image = image ** 1.05
image += (rng.random((H, W, 1)).astype(np.float32) - 0.5) / 255 * 1.5  # dithering against banding
rgb = (np.clip(image, 0, 1) * 255 + 0.5).astype(np.uint8)
# High-quality WebP (q=93): keeps faint coloured stars intact
Image.fromarray(rgb, "RGB").save(OUTPUT, "WEBP", quality=93, method=6)
