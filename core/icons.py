#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SVG icon provider (migrated from widget/icons.py, Linux path rules)."""

from __future__ import annotations

import re
from pathlib import Path

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap

from glass.theme import current_theme


class GlassIconProvider:
    """Load the SVG icon set and re-tint it to a single theme colour.

    The shipped files are duotone/emoji artwork with baked-in brand colours
    (amber, pink, mint...). On a single-accent dark surface that reads as
    noise - and the gold ones read as "gold". ``mono`` therefore rewrites
    every baked colour at load time:

    * gradient fills become a soft wash of the requested colour
      (alpha ``0.16``) so the badge keeps its shape;
    * white inner details become the requested colour at full strength,
      which keeps the glyph legible;
    * single-silhouette icons (no white detail) stay solid.

    Every icon in the app is therefore one hue - the active theme accent or
    a neutral - with no leftover gold.
    """

    ICON_DIR = Path(__file__).resolve().parent.parent / "icon"
    # Brand mark: the mountain glyph is used for the title-bar logo and the
    # window / taskbar icon so the app reads the same everywhere.
    APP_ICON_NAME = "mountain-sun"
    _cache = {}
    _HEX = re.compile(r"#[0-9A-Fa-f]{6}")
    _RGBA = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)",
                       re.I)

    @classmethod
    def _variant(cls, dark=None):
        if dark is None:
            # Theme state lives on the scoped window / process-local fallback,
            # never on QApplication (the app can be embedded in a host).
            dark = current_theme().dark
        return "dark" if dark else "light"

    @classmethod
    def accent_for(cls, name, theme=None):
        """A stable, small-fresh hue for one module icon.

        A single accent for every icon reads as flat noise on a glass surface.
        Hashing the icon name into the theme's low-saturation palette gives each
        module its own hue while keeping the same icon the same colour in the
        nav rail, the welcome tiles and the placeholder pages.
        """
        t = theme or current_theme()
        palette = t.icon_palette or (t.accent_a,)
        value = 0
        for char in str(name or ""):
            value = (value * 31 + ord(char)) & 0xFFFFFFFF
        return palette[value % len(palette)]

    @classmethod
    def _find_svg(cls, name, dark=None):
        variant = cls._variant(dark)
        other = "dark" if variant == "light" else "light"
        for candidate in (cls.ICON_DIR / variant / ("%s.svg" % name),
                          cls.ICON_DIR / other / ("%s.svg" % name),
                          cls.ICON_DIR / ("%s.svg" % name)):
            if candidate.is_file():
                return candidate
        return None

    @classmethod
    def _mono(cls, svg, color):
        """Flatten baked-in artwork colours onto one tint."""
        if cls._HEX.search(svg) is None:
            return svg                     # already ``currentColor`` artwork
        color = str(color)
        detail = "#FFFFFF" in svg.upper()
        wash = "0.35" if detail else "0.9"
        # 1. gradient / pattern fills -> flat translucent wash of the tint
        svg = re.sub(r'fill="url\(#[^)]+\)"',
                     'fill="%s" fill-opacity="%s"' % (color, wash), svg)
        svg = re.sub(r'stroke="url\(#[^)]+\)"', 'stroke="%s"' % color, svg)
        # 2. white inner detail -> full-strength tint
        svg = re.sub(r'(fill|stroke)="#[Ff][Ff][Ff][Ff][Ff][Ff]"',
                     r'\1="%s"' % color, svg)
        # 3. any remaining baked colour -> tint
        svg = cls._HEX.sub(color, svg)
        return svg

    @classmethod
    def _rgb(cls, color):
        """Accept ``#RRGGBB``, ``rgba(r, g, b, a)`` (the theme token format) or
        a QColor, and return ``("#RRGGBB", alpha)``."""
        if isinstance(color, QColor):
            return color.name(), color.alphaF()
        text = str(color).strip()
        match = cls._RGBA.match(text)
        if match:
            r, g, b = (max(0, min(255, int(match.group(i)))) for i in (1, 2, 3))
            alpha = float(match.group(4)) if match.group(4) else 1.0
            return "#%02X%02X%02X" % (r, g, b), max(0.0, min(1.0, alpha))
        qcolor = QColor(text)
        if qcolor.isValid():
            return qcolor.name(), qcolor.alphaF()
        return current_theme().text, 1.0

    @classmethod
    def pixmap(cls, name, color=None, size=18, dark=None) -> QPixmap:
        color = color or current_theme().text_muted
        token, alpha = cls._rgb(color)
        key = (name, "%s@%.2f" % (token, alpha), int(size), cls._variant(dark))
        cached = cls._cache.get(key)
        if cached is not None:
            return cached
        path = cls._find_svg(name, dark)
        empty = QPixmap(size, size)
        empty.fill(Qt.transparent)
        if path is None:
            return empty
        svg = path.read_text(encoding="utf-8").replace("currentColor", token)
        svg = cls._mono(svg, token)
        if alpha < 0.99:                    # keep the ink's translucency
            head, rest = svg.split(">", 1)
            body = rest.rsplit("</svg>", 1)[0]
            svg = '%s><g opacity="%.3f">%s</g></svg>' % (head, alpha, body)
        try:
            from PyQt5.QtSvg import QSvgRenderer
        except ImportError:
            return empty
        renderer = QSvgRenderer(svg.encode("utf-8"))
        if not renderer.isValid():
            return empty
        ratio = 2
        pixmap = QPixmap(size * ratio, size * ratio)
        pixmap.fill(Qt.transparent)
        pixmap.setDevicePixelRatio(ratio)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing, True)
        renderer.render(p, QRectF(0, 0, size, size))
        p.end()
        cls._cache[key] = pixmap
        return pixmap

    @classmethod
    def load(cls, name, color=None, size=18, dark=None) -> QIcon:
        return QIcon(cls.pixmap(name, color, size, dark))

    @classmethod
    def app_icon(cls, theme=None, sizes=(16, 24, 32, 48, 64, 128)) -> QIcon:
        """The app mark: the mountain outline on its own, no plate or border.

        Only the stroke is tinted, with the active theme's accent, so the mark
        sits directly on the glass surface (title bar) and on the OS taskbar.
        Native-sized pixmaps (no devicePixelRatio) let QIcon pick the right one,
        including the 2x sizes a HiDPI taskbar asks for.
        """
        from PyQt5.QtSvg import QSvgRenderer

        t = theme or current_theme()
        glyph = cls.ICON_DIR / "light" / ("%s.svg" % cls.APP_ICON_NAME)
        icon = QIcon()
        if not glyph.is_file():
            return icon
        token, _alpha = cls._rgb(t.accent_a)
        svg = (glyph.read_text(encoding="utf-8")
               .replace("currentColor", token)
               .replace('stroke-width="1.8"', 'stroke-width="1.9"'))
        renderer = QSvgRenderer(svg.encode("utf-8"))
        for size in sizes:
            pm = QPixmap(size, size)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing, True)
            renderer.render(p, QRectF(0, 0, size, size))
            p.end()
            icon.addPixmap(pm)
        return icon

    @classmethod
    def clear_cache(cls):
        cls._cache.clear()

    @classmethod
    def names(cls):
        found = set()
        for sub in ("light", "dark", ""):
            directory = cls.ICON_DIR / sub
            if directory.is_dir():
                found.update(path.stem for path in directory.glob("*.svg"))
        return sorted(found)
