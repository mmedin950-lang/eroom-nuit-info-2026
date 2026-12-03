#!/usr/bin/env python3
"""Subset Fraunces 700 to Latin + French (tool only; output committed in src/assets).

Keeps every glyph a French or English heading can use and every OpenType layout feature,
so headings render exactly as with the full file.   python3 tools/subset_font.py
"""
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

A = Path(__file__).resolve().parent.parent / "src" / "assets"
TEXT = ("".join(chr(c) for c in range(0x20, 0x7F))
        + "àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ«»‹›’‘“”–—…·•€°× ")  # last char: no-break space
o = subset.Options(); o.flavor = "woff2"; o.layout_features = ["*"]; o.name_IDs = ["*"]; o.notdef_outline = True
f = TTFont(A / "fraunces-700.woff2"); s = subset.Subsetter(o); s.populate(text=TEXT); s.subset(f)
f.flavor = "woff2"; f.save(A / "fraunces-700-latin.woff2")
print("glyphs", len(f.getGlyphOrder()), "bytes", (A / "fraunces-700-latin.woff2").stat().st_size,
      "from", (A / "fraunces-700.woff2").stat().st_size)
