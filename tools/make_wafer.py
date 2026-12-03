"""Generate the single source artwork: a silicon wafer seen from above.
Deterministic (seeded) so builds are reproducible."""
import numpy as np, sys
from PIL import Image, ImageDraw, ImageFilter
W, H = 1600, 900
rng = np.random.default_rng(1965)  # Moore's paper year
y, x = np.mgrid[0:H, 0:W].astype(np.float32)
cx, cy, R = W * 0.5, H * 0.53, 400.0
d = np.hypot(x - cx, y - cy)
# background: deep night gradient
bg = np.zeros((H, W, 3), np.float32)
bg[..., 0] = 10 + 20 * (y / H)
bg[..., 1] = 18 + 22 * (y / H)
bg[..., 2] = 30 + 40 * (1 - x / W)
# wafer iridescence
ang = np.arctan2(y - cy, x - cx)
hue = (ang / (2 * np.pi) + 0.5 + d / 900) % 1.0
def hsv(h, s, v):
    i = np.floor(h * 6); f = h * 6 - i; p = v * (1 - s); q = v * (1 - f * s); t = v * (1 - (1 - f) * s)
    i = i.astype(int) % 6
    r = np.choose(i, [v, q, p, p, t, v]); g = np.choose(i, [t, v, v, q, p, p]); b = np.choose(i, [p, p, t, v, v, q])
    return np.stack([r, g, b], -1)
wafer = hsv(hue, 0.35 + 0.25 * (d / R), 0.55 + 0.35 * np.cos(d / 37) ** 2) * 255
img = np.where((d < R)[..., None], wafer, bg)
# die grid with transistor texture
die = 34
gx = ((x - cx) % die < 2) | ((y - cy) % die < 2)
img[(d < R) & gx] *= 0.35
cells = rng.random((H // 3 + 1, W // 3 + 1))
tex = np.kron(cells, np.ones((3, 3)))[:H, :W]
img[d < R] *= (0.78 + 0.32 * tex[d < R])[..., None]
# notch + rim
img[(d > R - 3) & (d < R + 2)] = [210, 220, 235]
img[(np.hypot(x - cx, y - (cy + R)) < 18)] = bg[(np.hypot(x - cx, y - (cy + R)) < 18)]
# film grain everywhere (honest weight for the "abundance" tier)
img += rng.normal(0, 7, img.shape)
im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
im = im.filter(ImageFilter.GaussianBlur(0.6))
im.save(sys.argv[1], quality=97)
print("ok", im.size)
