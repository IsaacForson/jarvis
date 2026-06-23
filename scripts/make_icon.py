#!/usr/bin/env python
"""Render the Jarvis app icon to assets/Jarvis.icns using AppKit (no extra deps).

Draws a dark rounded tile with a glowing cyan ring and a "J", then emits every
size macOS wants and packs them into an .icns via `iconutil`.
"""
from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path

from AppKit import (
    NSBezierPath,
    NSBitmapImageRep,
    NSColor,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSGradient,
    NSGraphicsContext,
    NSMakePoint,
    NSMakeRect,
    NSMutableParagraphStyle,
    NSParagraphStyleAttributeName,
    NSShadow,
    NSString,
)
from Foundation import NSMakeSize

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


def _color(r, g, b, a=1.0):
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, a)


def _draw(px: int) -> NSBitmapImageRep:
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, px, px, 8, 4, True, False, "NSCalibratedRGBColorSpace", 0, 0
    )
    ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(ctx)

    s = float(px)
    # Rounded tile background with a vertical gradient (deep navy -> near black).
    inset = s * 0.06
    radius = s * 0.225
    tile = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(inset, inset, s - 2 * inset, s - 2 * inset), radius, radius
    )
    grad = NSGradient.alloc().initWithStartingColor_endingColor_(
        _color(0.10, 0.14, 0.22), _color(0.02, 0.03, 0.06)
    )
    grad.drawInBezierPath_angle_(tile, -90.0)

    cx = cy = s / 2.0

    # Glowing cyan ring.
    glow = NSShadow.alloc().init()
    glow.setShadowColor_(_color(0.20, 0.85, 1.0, 0.9))
    glow.setShadowBlurRadius_(s * 0.05)
    glow.setShadowOffset_(NSMakeSize(0, 0))
    glow.set()

    ring_r = s * 0.33
    ring = NSBezierPath.bezierPath()
    ring.appendBezierPathWithOvalInRect_(
        NSMakeRect(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
    )
    ring.setLineWidth_(s * 0.030)
    _color(0.36, 0.92, 1.0).set()
    ring.stroke()

    # The "J", centered on the icon. Drop the shadow so it stays crisp, and
    # center on the glyph's actual ink box (advance-box centering looks shifted).
    glow2 = NSShadow.alloc().init()
    glow2.setShadowColor_(_color(0.20, 0.85, 1.0, 0.7))
    glow2.setShadowBlurRadius_(s * 0.02)
    glow2.setShadowOffset_(NSMakeSize(0, 0))
    glow2.set()

    font = NSFont.fontWithName_size_("HelveticaNeue-Medium", s * 0.42) or NSFont.boldSystemFontOfSize_(s * 0.42)
    attrs = {
        NSFontAttributeName: font,
        NSForegroundColorAttributeName: _color(0.95, 0.99, 1.0),
    }
    text = NSString.stringWithString_("J")
    tsize = text.sizeWithAttributes_(attrs)
    text.drawInRect_withAttributes_(
        NSMakeRect(cx - tsize.width / 2.0, cy - tsize.height / 2.0, tsize.width, tsize.height),
        attrs,
    )

    NSGraphicsContext.restoreGraphicsState()
    return rep


def _png(rep: NSBitmapImageRep) -> bytes:
    data = rep.representationUsingType_properties_(4, {})  # 4 = PNG
    return bytes(data)


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    pairs = [(16, ""), (16, "@2x"), (32, ""), (32, "@2x"), (128, ""), (128, "@2x"),
             (256, ""), (256, "@2x"), (512, ""), (512, "@2x")]
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "Jarvis.iconset"
        iconset.mkdir()
        for base, suffix in pairs:
            px = base * (2 if suffix else 1)
            (iconset / f"icon_{base}x{base}{suffix}.png").write_bytes(_png(_draw(px)))
        out = ASSETS / "Jarvis.icns"
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)], check=True)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
