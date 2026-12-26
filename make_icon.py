#!/usr/bin/env python3
"""AsadSave logo icon banana.

Approved professional logo (navy rounded square, safed "A", neela download
arrow) asadsave.py ke andar embed hai (LOGO_PNG_B64) — wahi logo GUI sidebar,
splash screen, window icon aur is .ico mein use hota hai, taake har jagah
exact ek hi logo aye. PyInstaller --icon asadsave.ico use karta hai.
Asal approved file: assets/AsadSave-Logo.png
"""
import io
from pathlib import Path

from asadsave import logo_png_bytes

ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
              (128, 128), (256, 256)]


def build_icon(out_path):
    """Logo PNG se multi-size Windows .ico banao, path wapas do."""
    from PIL import Image
    img = Image.open(io.BytesIO(logo_png_bytes())).convert("RGBA")
    out_path = Path(out_path)
    img.save(out_path, format="ICO", sizes=ICON_SIZES)
    return out_path


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "asadsave.ico"
    print("Icon tayyar:", build_icon(target))
