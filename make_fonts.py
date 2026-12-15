#!/usr/bin/env python3
"""Decode Baloo 2 (SIL OFL 1.1) woff2 and instance static 700/800 TTFs."""
import base64
import os

from fontTools import ttLib
from fontTools.varLib import instancer

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

with open(os.path.join(FONTS, "baloo2.woff2.b64"), "rb") as fh:
    woff2 = base64.b64decode(fh.read())

woff2_path = os.path.join(FONTS, "baloo2.woff2")
with open(woff2_path, "wb") as fh:
    fh.write(woff2)

for weight in (700, 800):
    font = ttLib.TTFont(woff2_path)
    font.flavor = None
    instancer.instantiateVariableFont(font, {"wght": weight}, inplace=True)
    out = os.path.join(FONTS, f"Baloo2-{weight}.ttf")
    font.save(out)
    print(out, os.path.getsize(out), "byte")
