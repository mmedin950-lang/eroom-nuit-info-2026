#!/usr/bin/env python3
"""Calibrate AVIF qualities against the reference WebP settings (tool only, not used by the build).

For a given width, finds the lowest AVIF quality whose SSIM (vs the source resized to that width)
is >= the SSIM of the reference WebP setting. Needs scikit-image + numpy.
    python3 tools/avif_calibrate.py
"""
import io
from pathlib import Path
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

SRC = Image.open(Path(__file__).resolve().parent.parent / "src/assets/wafer-source.png").convert("RGB")
def ref(w): return SRC.resize((w, round(w * SRC.height / SRC.width)), Image.LANCZOS)
def enc(im, fmt, q, **k): b = io.BytesIO(); im.save(b, fmt, quality=q, **k); return b.getvalue()
def S(im, data): return ssim(np.asarray(im), np.asarray(Image.open(io.BytesIO(data)).convert("RGB")), channel_axis=2, data_range=255)

for w, wq in [(1600, 80), (1400, 50), (860, 50)]:
    im = ref(w); target = S(im, enc(im, "WEBP", wq, method=6))
    for aq in range(10, 96):
        a = enc(im, "AVIF", aq, speed=4)
        if S(im, a) >= target: print(f"{w}px WebP q{wq} ssim {target:.4f} -> AVIF q{aq} ({len(a)} B, WebP {len(enc(im,'WEBP',wq,method=6))} B)"); break
