#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Liquid-glass design tokens and the three workspace themes.

The material model follows the common open-source glassmorphism recipe:

    backdrop -> blur -> tint -> saturation -> rim -> sheen -> shadow -> content

Every token is a CSS-like colour string so the exact same value can be used by
QSS and by QPainter (see :mod:`glass.painter`). No platform specific APIs are
used; the defaults target Linux/X11 and Wayland with a CJK font stack.

Colour policy (2026-12 revision)
--------------------------------
* ``gold`` is gone. The old ``amber`` flavour was a light, warm backdrop with
  golden light lobes and dark-brown ink; on a 1440px workspace it collapsed
  into one low-contrast orange field. It is replaced by ``graphite``.
* All three flavours now share one rule: **a neutral, low-saturation canvas,
  bright ink, and exactly one accent hue per flavour.** Only the accent and the
  faint colour wash change between Graphite / Violet / Aqua, so switching theme
  never changes how easy the UI is to read.
* Surfaces are square where they are structural (window, menu bar, panels) and
  only interactive controls are rounded. ``radius_xl`` is 0 on purpose.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from PyQt5.QtGui import QFontDatabase
from PyQt5.QtWidgets import QApplication


def rgba(r: int, g: int, b: int, a: float = 1.0) -> str:
    """Return a Qt/CSS compatible ``rgba(...)`` colour string."""
    return "rgba(%d, %d, %d, %s)" % (r, g, b, ("%.3f" % a).rstrip("0").rstrip(".") or "0")


def _hex_rgb(value: str):
    text = str(value).lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def _lighten(value: str, ratio: float) -> str:
    """Mix ``value`` toward white (used for the first accent gradient stop)."""
    return "#%02X%02X%02X" % tuple(
        int(c + (255 - c) * ratio) for c in _hex_rgb(value))


@dataclass(frozen=True)
class GlassTheme:
    """A complete, immutable token set for one liquid-glass flavour."""

    name: str
    display_name: str
    dark: bool = True

    # ---- world / backdrop -------------------------------------------------
    bg_top: str = "#000000"
    bg_mid: str = "#000000"
    bg_bottom: str = "#000000"
    bg_glow_a: str = rgba(255, 255, 255, 0.0)
    bg_glow_b: str = rgba(255, 255, 255, 0.0)
    bg_glow_c: str = rgba(255, 255, 255, 0.0)
    wave_a: str = rgba(255, 255, 255, 0.0)
    wave_b: str = rgba(255, 255, 255, 0.0)
    wave_c: str = rgba(255, 255, 255, 0.0)
    leaf: str = rgba(255, 255, 255, 0.06)
    sparkle: str = rgba(255, 255, 255, 0.55)
    # Multi-stop sky gradient. Empty falls back to top/mid/bottom (dark themes).
    # ``bg_gradient_end`` is the gradient vector as a fraction of (w, h).
    bg_stops: tuple = ()
    bg_gradient_end: tuple = (0.25, 1.0)

    # ---- glass material ---------------------------------------------------
    sheet_fill: str = rgba(255, 255, 255, 0.035)
    card_fill: str = rgba(255, 255, 255, 0.055)
    modal_fill: str = rgba(20, 24, 31, 0.94)
    droplet_fill: str = rgba(255, 255, 255, 0.085)
    fill_gradient_a: str = rgba(255, 255, 255, 0.075)
    fill_gradient_b: str = rgba(255, 255, 255, 0.02)
    rim: str = rgba(255, 255, 255, 0.12)
    rim_strong: str = rgba(255, 255, 255, 0.26)
    rim_soft: str = rgba(255, 255, 255, 0.07)
    sheen: str = rgba(255, 255, 255, 0.20)
    inner_shadow: str = rgba(0, 0, 0, 0.40)
    shadow: str = rgba(0, 0, 0, 0.55)
    glow: str = rgba(255, 255, 255, 0.16)
    focus: str = rgba(255, 255, 255, 0.85)
    disabled: str = rgba(255, 255, 255, 0.04)

    # ---- foreground -------------------------------------------------------
    text: str = "#E8EDF4"
    text_muted: str = rgba(226, 234, 244, 0.76)
    text_dim: str = rgba(196, 208, 224, 0.50)
    on_accent: str = "#FFFFFF"
    heading: str = "#F5F8FC"
    selection: str = rgba(255, 255, 255, 0.14)

    # ---- accent -----------------------------------------------------------
    accent_a: str = "#FFFFFF"
    accent_b: str = "#DDDDDD"
    accent_soft: str = rgba(255, 255, 255, 0.18)
    accent_line: str = rgba(255, 255, 255, 0.70)
    # Optional 3+ stop accent gradient for primary pills / filled controls.
    accent_stops: tuple = ()
    # low-saturation "small fresh" hues, one per module icon
    icon_palette: tuple = (
        "#6FB6FF", "#B79BFF", "#5FE0C0", "#FFC08A", "#FF9DB3", "#9BDD9B", "#F0CE7A",
    )

    # ---- native-popup / interaction colours (light themes) ------------------
    # QSS cannot blur, so popups need an opaque *light* colour; deriving them
    # from a darkened bg_mid (the old rule) made every dropdown charcoal on a
    # white glass theme. Empty values fall back to _popup_fill()/_popup_hover().
    popup_fill: str = ""
    popup_hover: str = ""
    hover_fill: str = ""     # translucent wash layered on hovered glass

    # ---- semantic ---------------------------------------------------------
    success: str = "#4ADE9B"
    warning: str = "#FFA35C"
    danger: str = "#FF7B8A"
    info: str = "#6FC4FF"
    chip_a: str = rgba(255, 255, 255, 0.10)
    chip_b: str = rgba(255, 255, 255, 0.04)

    # ---- geometry ---------------------------------------------------------
    radius_sm: int = 6
    radius_md: int = 8
    radius_lg: int = 10
    radius_droplet: int = 22    # pill-like liquid droplets
    radius_xl: int = 0          # structural surfaces are square
    space_xs: int = 4
    space_sm: int = 8
    space_md: int = 12
    space_lg: int = 16
    space_xl: int = 24
    space_2xl: int = 32
    control_h: int = 34
    nav_width: int = 236
    blur_radius: int = 14
    saturation: float = 1.10
    font_family: str = "'Noto Sans CJK SC','WenQuanYi Micro Hei','DejaVu Sans',sans-serif"
    font_mono: str = "'JetBrains Mono','DejaVu Sans Mono',monospace"

    # tier used for a widget: sheet / card / modal
    tier: str = "card"


# ---------------------------------------------------------------------------
# Three flavours, one contrast budget.
# ---------------------------------------------------------------------------

GRAPHITE = GlassTheme(
    name="graphite",
    display_name="Graphite / 石墨",
    dark=True,
    bg_top="#090B0F",
    bg_mid="#0F1319",
    bg_bottom="#161C24",
    bg_glow_a=rgba(110, 170, 255, 0.18),
    bg_glow_b=rgba(70, 120, 200, 0.14),
    bg_glow_c=rgba(40, 70, 120, 0.12),
    wave_a=rgba(185, 220, 255, 0.13),
    wave_b=rgba(110, 160, 230, 0.09),
    wave_c=rgba(60, 100, 170, 0.07),
    leaf=rgba(160, 200, 240, 0.035),
    sparkle=rgba(215, 235, 255, 0.28),
    sheet_fill=rgba(255, 255, 255, 0.030),
    card_fill=rgba(255, 255, 255, 0.050),
    modal_fill=rgba(19, 23, 30, 0.95),
    fill_gradient_a=rgba(255, 255, 255, 0.070),
    fill_gradient_b=rgba(255, 255, 255, 0.018),
    rim=rgba(255, 255, 255, 0.11),
    rim_strong=rgba(255, 255, 255, 0.24),
    rim_soft=rgba(255, 255, 255, 0.065),
    sheen=rgba(255, 255, 255, 0.18),
    inner_shadow=rgba(0, 0, 0, 0.42),
    shadow=rgba(0, 0, 0, 0.55),
    glow=rgba(90, 160, 255, 0.20),
    focus=rgba(140, 200, 255, 0.90),
    disabled=rgba(255, 255, 255, 0.04),
    text="#E8EDF4",
    text_muted=rgba(226, 234, 244, 0.76),
    text_dim=rgba(196, 208, 224, 0.50),
    on_accent="#06121F",
    heading="#F5F8FC",
    selection=rgba(90, 160, 255, 0.26),
    accent_a="#5AA7FF",
    accent_b="#2C6FD8",
    accent_soft=rgba(90, 160, 255, 0.20),
    accent_line=rgba(150, 200, 255, 0.70),
    success="#4ADE9B",
    warning="#FFA35C",
    danger="#FF7B8A",
    info="#6FC4FF",
    chip_a=rgba(90, 160, 255, 0.20),
    chip_b=rgba(90, 160, 255, 0.09),
)

VIOLET = GlassTheme(
    name="violet",
    display_name="Violet / 深夜紫",
    dark=True,
    bg_top="#0A0813",
    bg_mid="#12101F",
    bg_bottom="#1A1630",
    bg_glow_a=rgba(150, 112, 255, 0.18),
    bg_glow_b=rgba(108, 70, 200, 0.14),
    bg_glow_c=rgba(70, 40, 140, 0.12),
    wave_a=rgba(214, 196, 255, 0.13),
    wave_b=rgba(150, 118, 240, 0.09),
    wave_c=rgba(100, 70, 190, 0.07),
    leaf=rgba(210, 190, 255, 0.035),
    sparkle=rgba(232, 222, 255, 0.28),
    sheet_fill=rgba(255, 255, 255, 0.030),
    card_fill=rgba(255, 255, 255, 0.050),
    modal_fill=rgba(22, 18, 34, 0.95),
    fill_gradient_a=rgba(255, 255, 255, 0.070),
    fill_gradient_b=rgba(255, 255, 255, 0.018),
    rim=rgba(255, 255, 255, 0.11),
    rim_strong=rgba(255, 255, 255, 0.24),
    rim_soft=rgba(255, 255, 255, 0.065),
    sheen=rgba(255, 255, 255, 0.18),
    inner_shadow=rgba(0, 0, 0, 0.42),
    shadow=rgba(0, 0, 0, 0.55),
    glow=rgba(150, 112, 255, 0.20),
    focus=rgba(196, 172, 255, 0.90),
    disabled=rgba(255, 255, 255, 0.04),
    text="#EDE9F8",
    text_muted=rgba(232, 226, 248, 0.76),
    text_dim=rgba(205, 196, 230, 0.50),
    on_accent="#0B0518",
    heading="#F7F4FF",
    selection=rgba(150, 120, 255, 0.26),
    accent_a="#A78BFF",
    accent_b="#6E45DA",
    accent_soft=rgba(150, 120, 255, 0.20),
    accent_line=rgba(200, 182, 255, 0.70),
    success="#4ADE9B",
    warning="#FFA35C",
    danger="#FF7B8A",
    info="#8FC0FF",
    chip_a=rgba(150, 120, 255, 0.20),
    chip_b=rgba(150, 120, 255, 0.09),
)

AQUA = GlassTheme(
    name="aqua",
    display_name="Aqua / 极光青",
    dark=True,
    bg_top="#04100F",
    bg_mid="#071A1C",
    bg_bottom="#0B2426",
    bg_glow_a=rgba(80, 220, 200, 0.16),
    bg_glow_b=rgba(40, 160, 160, 0.13),
    bg_glow_c=rgba(20, 100, 120, 0.11),
    wave_a=rgba(190, 250, 240, 0.12),
    wave_b=rgba(90, 210, 200, 0.09),
    wave_c=rgba(50, 150, 160, 0.07),
    leaf=rgba(180, 245, 235, 0.03),
    sparkle=rgba(214, 252, 246, 0.26),
    sheet_fill=rgba(255, 255, 255, 0.030),
    card_fill=rgba(255, 255, 255, 0.050),
    modal_fill=rgba(9, 27, 28, 0.95),
    fill_gradient_a=rgba(255, 255, 255, 0.070),
    fill_gradient_b=rgba(255, 255, 255, 0.018),
    rim=rgba(255, 255, 255, 0.11),
    rim_strong=rgba(255, 255, 255, 0.24),
    rim_soft=rgba(255, 255, 255, 0.065),
    sheen=rgba(255, 255, 255, 0.18),
    inner_shadow=rgba(0, 0, 0, 0.42),
    shadow=rgba(0, 0, 0, 0.55),
    glow=rgba(80, 220, 200, 0.20),
    focus=rgba(150, 240, 225, 0.90),
    disabled=rgba(255, 255, 255, 0.04),
    text="#E6FAF6",
    text_muted=rgba(220, 246, 240, 0.76),
    text_dim=rgba(190, 220, 215, 0.50),
    on_accent="#031A16",
    heading="#F2FFFC",
    selection=rgba(80, 210, 190, 0.24),
    accent_a="#4FE3C1",
    accent_b="#1FA08F",
    accent_soft=rgba(80, 210, 190, 0.18),
    accent_line=rgba(160, 250, 232, 0.70),
    success="#4ADE9B",
    warning="#FFA35C",
    danger="#FF7B8A",
    info="#6FE0E0",
    chip_a=rgba(80, 210, 190, 0.20),
    chip_b=rgba(80, 210, 190, 0.09),
)


PAPER = GlassTheme(
    name="paper",
    display_name="Paper / 云白",
    dark=False,
    # soft off-white sky with a mint + sky-blue wash (Primer Light / Tailwind slate)
    bg_top="#F7FAFC",
    bg_mid="#EEF3F6",
    bg_bottom="#E6EEEF",
    bg_stops=((0.0, "#FBFDFF"), (0.34, "#F2F8FB"),
              (0.68, "#E7F2F3"), (1.0, "#DCEDEF")),
    bg_gradient_end=(0.30, 1.0),
    # Apple Liquid Glass recipe: keep the world *saturated* behind the glass so
    # the panels have something to refract. Three overlapping colour lobes
    # (mint / sky / lilac) instead of one flat mint wash.
    bg_glow_a=rgba(94, 214, 196, 0.62),
    bg_glow_b=rgba(108, 170, 242, 0.58),
    bg_glow_c=rgba(186, 156, 240, 0.44),
    wave_a=rgba(120, 205, 190, 0.30),
    wave_b=rgba(120, 170, 220, 0.24),
    wave_c=rgba(160, 210, 200, 0.18),
    leaf=rgba(20, 120, 110, 0.06),
    sparkle=rgba(255, 255, 255, 0.95),
    # Glass material: near-milky (Apple: 0.22 -> 0.07, saturate 185%). The old
    # 0.30/0.46/0.70 fills buried the backdrop and read as flat white plastic;
    # these values let the mint/sky/lilac world transmit through the shell.
    sheet_fill=rgba(255, 255, 255, 0.20),
    card_fill=rgba(255, 255, 255, 0.32),
    modal_fill=rgba(255, 255, 255, 0.46),
    droplet_fill=rgba(255, 255, 255, 0.38),
    fill_gradient_a=rgba(255, 255, 255, 0.52),
    fill_gradient_b=rgba(214, 238, 234, 0.26),
    rim=rgba(31, 45, 55, 0.10),
    rim_strong=rgba(31, 45, 55, 0.18),
    rim_soft=rgba(31, 45, 55, 0.06),
    sheen=rgba(255, 255, 255, 0.95),
    inner_shadow=rgba(31, 45, 55, 0.07),
    shadow=rgba(31, 45, 55, 0.16),
    glow=rgba(20, 150, 140, 0.12),
    focus=rgba(15, 118, 110, 0.55),
    disabled=rgba(31, 45, 55, 0.05),
    # foreground: deep ink on light glass
    text="#24313B",
    text_muted=rgba(44, 60, 70, 0.78),
    text_dim=rgba(70, 88, 98, 0.58),
    on_accent="#FFFFFF",
    heading="#16232C",
    selection=rgba(20, 150, 140, 0.16),
    # accent: fresh teal (small-fresh, low saturation)
    accent_a="#0E9488",
    accent_b="#0B7C72",
    accent_stops=((0.0, "#3FB9AC"), (0.52, "#0E9488"), (1.0, "#0A7369")),
    accent_soft=rgba(20, 150, 140, 0.14),
    accent_line=rgba(20, 150, 140, 0.45),
    # deeper, low-saturation hues stay legible on frosted white glass
    icon_palette=(
        "#0E9488", "#3E82C8", "#8A6FD1", "#D98347", "#CD6C88", "#4E9A62", "#B89236",
    ),
    success="#1F8A5B",
    warning="#C8801E",
    danger="#C8454E",
    info="#2C7CBF",
    chip_a=rgba(20, 150, 140, 0.12),
    chip_b=rgba(20, 150, 140, 0.05),
    popup_fill="#FBFEFF",
    popup_hover="#E6F5F2",
    hover_fill=rgba(255, 255, 255, 0.52),
)


# ---------------------------------------------------------------------------
# Pastel gradient flavours (2026-12).
#
# Palette research, all gradient-based glassmorphism references:
#   * Apple Liquid Glass (WWDC25): #BFE3FF sky / glass white #FFFFFF, lens-like
#     chrome over saturated bokeh (#FF7EB3, #7AF0FF, #FFE56D, #7D5CFF),
#     135deg sheen and a white/white translucent panel gradient.
#   * Glassmorphism style reference (GitHub, html-slide-creator):
#     cool #667eea -> #764ba2 -> #f093fb, warm #f8cdda -> #a6c1ee -> #1d6fa4,
#     mint #a8edea -> #fed6e3 -> #a8edea, plus blurred colour orbs.
#   * Glassmorphism Blue (thegradients.com): #E0F2FE -> #BFDBFE at 135deg.
#   * Pastel gradients (colorscreens.com): cotton candy #FFD1DC -> #CDECF9,
#     mint cream #D7F9E0 -> #CDECF9, lilac dawn #E5D4FF -> #FFD1DC,
#     butter #FFF3C4 -> #FFD1DC, and the five-stop full sweep.
#   * SaaS pastel (screensnap.pro): lavender mist #ede9fe -> #c4b5fd,
#     mint whisper #ecfdf5 -> #a7f3d0, cream peach #fff7ed -> #fed7aa,
#     sky fade #eff6ff -> #bfdbfe.
#   * Glass card gradient (pixocraft): 135deg rgba(59,130,246,.15) ->
#     rgba(139,92,246,.10), i.e. the *glass itself* is a gradient, not a flat
#     white wash.
#
# Each flavour therefore carries three gradients: a 4-5 stop sky, three bokeh
# lobes (mesh gradient), and a tinted top-to-bottom glass fill. Primary pills
# use a three-stop accent gradient (see accent_stops).
# ---------------------------------------------------------------------------

def light_theme(name, display_name, *, stops, glows, accent, accent_deep,
                ink, heading, icon_palette, popup_fill, popup_hover,
                fill_gradient_b) -> GlassTheme:
    """Build one pastel, gradient-backed light flavour.

    ``stops``  : ``((position, "#RRGGBB"), ...)`` multi-stop sky gradient
    ``glows``  : three ``(r, g, b, alpha)`` bokeh lobes (mesh gradient)
    ``ink``    : ``(r, g, b)`` deep ink used for rims, shadows, muted text
    ``accent`` / ``accent_deep``: endpoints of the primary pill gradient
    """
    ir, ig, ib = ink
    ar, ag, ab = _hex_rgb(accent)
    ga, gb, gc = glows
    return GlassTheme(
        name=name,
        display_name=display_name,
        dark=False,
        bg_top=stops[0][1],
        bg_mid=stops[len(stops) // 2][1],
        bg_bottom=stops[-1][1],
        bg_stops=tuple(stops),
        bg_gradient_end=(0.32, 1.0),
        bg_glow_a=rgba(*ga),
        bg_glow_b=rgba(*gb),
        bg_glow_c=rgba(*gc),
        wave_a=rgba(ga[0], ga[1], ga[2], min(0.30, ga[3] * 0.66)),
        wave_b=rgba(gb[0], gb[1], gb[2], min(0.24, gb[3] * 0.60)),
        wave_c=rgba(gc[0], gc[1], gc[2], min(0.18, gc[3] * 0.52)),
        leaf=rgba(ir, ig, ib, 0.05),
        sparkle=rgba(255, 255, 255, 0.92),
        # Liquid-glass fill: thin enough for the saturated pastel world below
        # to transmit, with a bright top stop and a tinted bottom stop.
        sheet_fill=rgba(255, 255, 255, 0.20),
        card_fill=rgba(255, 255, 255, 0.32),
        modal_fill=rgba(255, 255, 255, 0.46),
        droplet_fill=rgba(255, 255, 255, 0.38),
        fill_gradient_a=rgba(255, 255, 255, 0.52),
        fill_gradient_b=fill_gradient_b,
        rim=rgba(ir, ig, ib, 0.10),
        rim_strong=rgba(ir, ig, ib, 0.18),
        rim_soft=rgba(ir, ig, ib, 0.06),
        sheen=rgba(255, 255, 255, 0.95),
        inner_shadow=rgba(ir, ig, ib, 0.07),
        shadow=rgba(ir, ig, ib, 0.16),
        glow=rgba(ar, ag, ab, 0.10),
        focus=rgba(ar, ag, ab, 0.55),
        disabled=rgba(ir, ig, ib, 0.05),
        text="#%02X%02X%02X" % ink,
        text_muted=rgba(ir, ig, ib, 0.78),
        text_dim=rgba(ir, ig, ib, 0.55),
        on_accent="#FFFFFF",
        heading=heading,
        selection=rgba(ar, ag, ab, 0.16),
        accent_a=accent,
        accent_b=accent_deep,
        accent_stops=((0.0, _lighten(accent, 0.20)), (0.52, accent),
                      (1.0, accent_deep)),
        accent_soft=rgba(ar, ag, ab, 0.14),
        accent_line=rgba(ar, ag, ab, 0.45),
        icon_palette=tuple(icon_palette),
        success="#1F8A5B",
        warning="#C8801E",
        danger="#C8454E",
        info="#2C7CBF",
        chip_a=rgba(ar, ag, ab, 0.12),
        chip_b=rgba(ar, ag, ab, 0.05),
        popup_fill=popup_fill,
        popup_hover=popup_hover,
        hover_fill=rgba(255, 255, 255, 0.52),
    )


MINT = light_theme(
    "mint", "Mint / 淡绿",
    stops=((0.0, "#F4FDF9"), (0.32, "#E3F8EE"), (0.68, "#CFF2E3"),
           (1.0, "#B7E9DA")),
    glows=((52, 211, 153, 0.36), (125, 211, 252, 0.28), (167, 243, 208, 0.30)),
    accent="#0E9F6E", accent_deep="#0A7553",
    ink=(27, 51, 44), heading="#123329",
    icon_palette=("#0E9F6E", "#2C86C0", "#8A6FD1", "#D08A3E",
                  "#C46C88", "#4E9A62", "#A7862F"),
    popup_fill="#F7FEFB", popup_hover="#E0F6EB",
    fill_gradient_b=rgba(167, 243, 208, 0.32),
)

LILAC = light_theme(
    "lilac", "Lilac / 淡紫",
    stops=((0.0, "#FAF8FF"), (0.30, "#EFE9FE"), (0.62, "#E3D8FB"),
           (1.0, "#F4DEEE")),
    glows=((167, 139, 250, 0.34), (244, 168, 208, 0.30), (196, 181, 253, 0.30)),
    accent="#7C56D8", accent_deep="#5D35B4",
    ink=(42, 35, 64), heading="#251B3E",
    icon_palette=("#7B5AD6", "#3E82C8", "#0E9488", "#D98347",
                  "#C8618B", "#4E9A62", "#B08A34"),
    popup_fill="#FCFAFF", popup_hover="#EDE7FC",
    fill_gradient_b=rgba(221, 214, 254, 0.34),
)

SAKURA = light_theme(
    "sakura", "Sakura / 樱花奶油",
    stops=((0.0, "#FFFCF7"), (0.26, "#FFF2E6"), (0.52, "#FFE1E8"),
           (0.78, "#FAD9EC"), (1.0, "#E4EEFB")),
    glows=((255, 183, 197, 0.42), (255, 214, 165, 0.36), (173, 216, 250, 0.32)),
    accent="#CE628D", accent_deep="#AC4477",
    ink=(58, 38, 48), heading="#3B2230",
    icon_palette=("#C25F88", "#3E82C8", "#8A6FD1", "#D08A3E",
                  "#0E9488", "#4E9A62", "#B89236"),
    popup_fill="#FFFBFA", popup_hover="#FDEBF1",
    fill_gradient_b=rgba(255, 209, 220, 0.34),
)

# ---- Bright pastel flavours added from the 2025/2026 liquid-glass palettes --
# Saturated-but-soft bokeh lobes are on purpose: liquid glass needs colour
# behind the lens. Accents are deep enough to stay legible on frosted white.

OCEAN = light_theme(
    "ocean", "Ocean / 晴空蓝",
    # Apple Liquid Glass: sky #BFE3FF, system blue #0061D5, cyan #7AF0FF.
    stops=((0.0, "#F2FAFF"), (0.30, "#D9EEFF"), (0.66, "#BFE3FF"),
           (1.0, "#A9D4FA")),
    glows=((122, 240, 255, 0.44), (0, 120, 230, 0.32), (255, 126, 179, 0.26)),
    accent="#0061D5", accent_deep="#0049A8",
    ink=(16, 44, 74), heading="#0B2440",
    icon_palette=("#0061D5", "#7C56D8", "#0E9488", "#D98347",
                  "#CE628D", "#4E9A62", "#B08A34"),
    popup_fill="#F7FBFF", popup_hover="#DCEEFF",
    fill_gradient_b=rgba(191, 227, 255, 0.34),
)

CANDY = light_theme(
    "candy", "Candy / 棉花糖",
    # Cotton candy #FFD1DC -> #CDECF9, lilac dawn #E5D4FF -> #FFD1DC.
    stops=((0.0, "#FFF7FB"), (0.30, "#FFE4F0"), (0.66, "#F0DDFB"),
           (1.0, "#DCEBFB")),
    glows=((255, 126, 179, 0.40), (192, 150, 255, 0.34), (122, 240, 255, 0.32)),
    accent="#C0458A", accent_deep="#9A2F6C",
    ink=(60, 36, 56), heading="#3C2438",
    icon_palette=("#C0458A", "#7C56D8", "#2F7DD1", "#D98347",
                  "#0E9488", "#4E9A62", "#B89236"),
    popup_fill="#FFFAFD", popup_hover="#FBE4F2",
    fill_gradient_b=rgba(240, 221, 251, 0.32),
)


# ---- 2026 palette expansion ------------------------------------------------
# Sources: ColorFYI "2026 网页设计色彩趋势" (mesh gradients, layered dark
# surfaces, no pure black), ColorPalettePicker "Trending Palettes 2026"
# (Forest Mist, Sage Wisdom, Mocha Blend, Soft Clay, Midnight Jazz),
# Chroma Creator "2026 Trending Colors" (Digital Lavender, Warm Minimalism,
# Sage & Stone, Clay Terracotta), ColourPilot "UI Color Trends 2026"
# (warm beige light modes, #1C1B1F-style desaturated dark modes).
# These deliberately occupy colour families the first six flavours do not:
# warm grey-green, cool slate, aqua-teal, warm sand, and a warm neutral dark.

SAGE = light_theme(
    "sage", "Sage / 鼠尾草",
    # Sage & Stone #9CAF88 / #CDD5AE / #FEFEE3, Moss Garden neutral greens.
    stops=((0.0, "#FCFDF6"), (0.30, "#F2F6E4"), (0.66, "#DFE9C8"),
           (1.0, "#C8D8A8")),
    glows=((156, 175, 136, 0.40), (205, 213, 174, 0.34), (242, 232, 198, 0.30)),
    accent="#5B7A4C", accent_deep="#3F5A35",
    ink=(48, 58, 40), heading="#2C3A22",
    icon_palette=("#5B7A4C", "#3E82C8", "#8A6FD1", "#C07A3E",
                  "#C8618B", "#0E9488", "#B08A34"),
    popup_fill="#FDFEF9", popup_hover="#EAF1DC",
    fill_gradient_b=rgba(205, 213, 174, 0.32),
)

SLATE = light_theme(
    "slate", "Slate / 雾霭蓝",
    # Sage Wisdom #f8fafc -> #e2e8f0 -> #94a3b8; monochromatic blue light end.
    stops=((0.0, "#FAFCFF"), (0.30, "#EEF3F9"), (0.66, "#DEE8F3"),
           (1.0, "#C8D8EC")),
    glows=((148, 163, 184, 0.38), (153, 204, 250, 0.34), (102, 126, 168, 0.26)),
    accent="#3F6F9E", accent_deep="#2A517A",
    ink=(34, 47, 64), heading="#1B2C3F",
    icon_palette=("#3F6F9E", "#8A6FD1", "#0E9488", "#D98347",
                  "#C8618B", "#4E9A62", "#B08A34"),
    popup_fill="#FBFDFF", popup_hover="#E6EFF8",
    fill_gradient_b=rgba(200, 216, 236, 0.34),
)

LAGOON = light_theme(
    "lagoon", "Lagoon / 湖青薄荷",
    # Forest Mist #f0fdfa / #99f6e4 / #5eead4 with a Neo-Mint #00BBF9 lobe.
    stops=((0.0, "#F3FDFB"), (0.30, "#DFF8F3"), (0.66, "#C0EFE9"),
           (1.0, "#A6E4E6")),
    glows=((94, 234, 212, 0.42), (56, 189, 248, 0.34), (153, 246, 228, 0.30)),
    accent="#0E8C86", accent_deep="#0A6668",
    ink=(18, 56, 60), heading="#0D3A3C",
    icon_palette=("#0E8C86", "#2F7DD1", "#8A6FD1", "#D98347",
                  "#C8618B", "#4E9A62", "#B08A34"),
    popup_fill="#F7FEFD", popup_hover="#DCF5F1",
    fill_gradient_b=rgba(166, 228, 230, 0.32),
)

CLAY = light_theme(
    "clay", "Clay / 陶土暖砂",
    # Warm Minimalism #F7F1E8 / #E8B577 + Clay Terracotta #E07A5F / #A8DADC.
    stops=((0.0, "#FDFAF5"), (0.30, "#F8EFE2"), (0.66, "#EFDDC9"),
           (1.0, "#E4C7AE")),
    glows=((224, 122, 95, 0.36), (232, 181, 119, 0.34), (168, 218, 220, 0.28)),
    accent="#B0603F", accent_deep="#8A4429",
    ink=(66, 48, 38), heading="#422C21",
    icon_palette=("#B0603F", "#3D5A80", "#0E9488", "#8A6FD1",
                  "#C8618B", "#4E9A62", "#B08A34"),
    popup_fill="#FFFCF8", popup_hover="#F7E8DA",
    fill_gradient_b=rgba(228, 199, 174, 0.32),
)

MOCHA = GlassTheme(
    name="mocha",
    display_name="Mocha / 深焙摩卡",
    dark=True,
    # Material 3 dark #1C1B1F + Mocha Blend #1c1917 / #44403c: a warm neutral
    # dark surface instead of pure black (2026 dark-mode trend).
    bg_top="#171412",
    bg_mid="#1F1B18",
    bg_bottom="#2B2420",
    bg_glow_a=rgba(224, 168, 110, 0.18),
    bg_glow_b=rgba(180, 120, 80, 0.13),
    bg_glow_c=rgba(120, 80, 60, 0.11),
    wave_a=rgba(255, 220, 180, 0.12),
    wave_b=rgba(220, 170, 120, 0.08),
    wave_c=rgba(160, 110, 80, 0.06),
    leaf=rgba(240, 210, 180, 0.03),
    sparkle=rgba(255, 235, 210, 0.26),
    sheet_fill=rgba(255, 255, 255, 0.030),
    card_fill=rgba(255, 255, 255, 0.050),
    modal_fill=rgba(31, 26, 23, 0.95),
    fill_gradient_a=rgba(255, 255, 255, 0.070),
    fill_gradient_b=rgba(255, 255, 255, 0.018),
    rim=rgba(255, 255, 255, 0.11),
    rim_strong=rgba(255, 255, 255, 0.24),
    rim_soft=rgba(255, 255, 255, 0.065),
    sheen=rgba(255, 255, 255, 0.18),
    inner_shadow=rgba(0, 0, 0, 0.42),
    shadow=rgba(0, 0, 0, 0.55),
    glow=rgba(224, 168, 110, 0.20),
    focus=rgba(255, 205, 150, 0.90),
    disabled=rgba(255, 255, 255, 0.04),
    text="#F5EDE4",
    text_muted=rgba(240, 230, 218, 0.76),
    text_dim=rgba(214, 196, 178, 0.50),
    on_accent="#20140C",
    heading="#FBF4EC",
    selection=rgba(224, 168, 110, 0.26),
    accent_a="#E3A96F",
    accent_b="#B87A42",
    accent_soft=rgba(224, 168, 110, 0.20),
    accent_line=rgba(255, 215, 170, 0.70),
    icon_palette=("#E3A96F", "#8FC0FF", "#5FE0C0", "#FFC08A",
                  "#FF9DB3", "#9BDD9B", "#F0CE7A"),
    success="#4ADE9B",
    warning="#FFA35C",
    danger="#FF7B8A",
    info="#8FC0FF",
    chip_a=rgba(224, 168, 110, 0.20),
    chip_b=rgba(224, 168, 110, 0.09),
)


THEMES: Dict[str, GlassTheme] = {
    "paper": PAPER,
    "mint": MINT,
    "ocean": OCEAN,
    "lilac": LILAC,
    "candy": CANDY,
    "sakura": SAKURA,
    "sage": SAGE,
    "slate": SLATE,
    "lagoon": LAGOON,
    "clay": CLAY,
    "graphite": GRAPHITE,
    "violet": VIOLET,
    "aqua": AQUA,
    "mocha": MOCHA,
}
# Keep all light flavours first and all dark flavours last: the style menu
# inserts its light/dark separator by watching for the dark flag to change.
THEME_ORDER: List[str] = ["paper", "mint", "ocean", "lilac", "candy", "sakura",
                         "sage", "slate", "lagoon", "clay",
                         "graphite", "violet", "aqua", "mocha"]
DEFAULT_THEME = "paper"

# Process-local fallback for widgets that cannot resolve a scope (e.g. a
# QStyle option painted outside a widget tree). This is deliberately *not*
# stored on QApplication: an embedding host application must never be touched.
_ACTIVE_THEME_NAME = DEFAULT_THEME


class GlassThemeManager:
    """Holds the active theme and pushes QSS to **our own root widget only**.

    An Analog CAD window can be embedded into another PyQt application. Setting
    a stylesheet or dynamic property on ``QApplication`` would restyle every
    widget of that host, so this manager is scoped: QSS is applied to the root
    widget passed to :meth:`attach`, and Qt inherits it down that widget tree
    (including menus parented inside it). Nothing outside that tree changes.

    Widgets read the theme lazily through :func:`current_theme`, which makes a
    theme switch a single ``apply()`` + ``update()`` pass.
    """

    APP_PROPERTY = "analog_cad_glass_theme"
    MANAGER_PROPERTY = "analog_cad_theme_manager"
    DARK_PROPERTY = "analog_cad_theme_dark"
    BACKDROP_PROPERTY = "analog_cad_backdrop"

    def __init__(self, application=None, scope=None):
        # Only kept as a reference; never styled or given properties.
        self.application = application if application is not None else QApplication.instance()
        self.scope = scope
        self._current = DEFAULT_THEME
        self._listeners = []

    @property
    def current(self) -> str:
        return self._current

    @property
    def theme(self) -> GlassTheme:
        return THEMES[self._current]

    def theme_names(self):
        return list(THEME_ORDER)

    def get(self, name=None) -> GlassTheme:
        return THEMES.get(name or self._current, THEMES[DEFAULT_THEME])

    def add_listener(self, callback):
        self._listeners.append(callback)

    def attach(self, root):
        """Bind this manager to the root widget of one Analog CAD window."""
        self.scope = root
        self.apply(self._current, notify=False)

    def apply(self, name: str, notify=True) -> GlassTheme:
        global _ACTIVE_THEME_NAME
        if name not in THEMES:
            name = DEFAULT_THEME
        self._current = name
        _ACTIVE_THEME_NAME = name
        theme = self.theme
        scope = self.scope
        if scope is not None:
            scope.setProperty(self.APP_PROPERTY, name)
            scope.setProperty(self.MANAGER_PROPERTY, self)
            scope.setProperty(self.DARK_PROPERTY, theme.dark)
            # Qt stylesheet inheritance stops here: host widgets are untouched.
            scope.setStyleSheet(stylesheet(theme))
        if notify:
            for callback in list(self._listeners):
                callback(theme)
        return theme


def current_theme(widget=None) -> GlassTheme:
    """Theme for ``widget`` (or the active Analog CAD theme as a fallback).

    When a widget is supplied, its ancestor chain is walked for the scoped
    theme property, so a widget belonging to a host application never picks up
    our palette. Call sites without a widget use the process-local active name.
    """
    name = None
    node = widget
    while node is not None:
        try:
            value = node.property(GlassThemeManager.APP_PROPERTY)
        except (AttributeError, TypeError):
            value = None
        if value:
            name = value
            break
        parent_fn = getattr(node, "parent", None)
        node = parent_fn() if callable(parent_fn) else None
    if name is None:
        name = _ACTIVE_THEME_NAME
    return THEMES.get(name, THEMES[DEFAULT_THEME])


def preferred_font_family() -> str:
    """Resolve an actually installed font family (Qt cannot draw with a
    missing family, so never hand QSS a name the system does not have).

    Linux desktops ship Noto Sans CJK SC / WenQuanYi / DejaVu; the last two
    entries are harmless generic fallbacks for minimal installations.
    """
    available = set()
    if QApplication.instance() is not None:
        try:
            available = set(QFontDatabase().families())
        except Exception:
            available = set()
    for name in ("Noto Sans CJK SC", "Noto Sans CJK", "WenQuanYi Micro Hei",
                 "DejaVu Sans", "Liberation Sans", "Arial"):
        if name in available:
            return name
    return "sans-serif"


def font_css() -> str:
    return "'%s'" % preferred_font_family()


def stylesheet(t: GlassTheme) -> str:
    """Global QSS: fonts, transparent native chrome, menus and tooltips.

    The glass body itself is drawn by QPainter (``glass.painter.draw_glass``).
    QSS only makes native widget painting transparent so the painter owns the
    material, while native text/icon/focus painting stays intact. The menu bar
    and menu rules are what make nested submenus legible: a quiet bar, a solid
    popup, a 1px rim, and a visible check indicator for checkable actions.
    """
    return """
* {
    color: %(text)s;
    font-family: %(font)s;
    font-size: 13px;
    outline: none;
}
QWidget { background: transparent; border: none; }
QWidget::pane { border: none; }
QLabel { background: transparent; }
QFrame { background: transparent; border: none; }
QAbstractButton { background: transparent; border: none; }
QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox {
    background: transparent; border: none; color: %(text)s;
    selection-background-color: %(selection)s;
    selection-color: %(text)s;
}
QComboBox { background: transparent; border: none; color: %(text)s; }
QComboBox QAbstractItemView {
    background: %(popup)s; border: 1px solid %(rim)s; border-radius: %(r_sm)spx;
    color: %(text)s; selection-background-color: %(popup_hover)s; padding: 4px;
}
QSlider, QProgressBar, QCheckBox, QRadioButton, QTabBar, QScrollBar, QSplitter {
    background: transparent; border: none;
}

/* ---- native tab bars (PEX): theme-aware, no black tabs on light themes ----
   The PEX page uses a native QTabWidget. Without explicit ::tab rules Fusion
   paints tabs with the host palette -> charcoal tabs on a white window. These
   rules are scoped to our window stylesheet and follow the active theme. */
QTabWidget::pane { border: none; background: transparent; }
QTabBar::tab {
    background: %(tab_bg)s;
    color: %(muted)s;
    border: 1px solid %(rim)s;
    border-bottom: none;
    border-top-left-radius: %(r_sm)spx;
    border-top-right-radius: %(r_sm)spx;
    padding: 7px 16px;
    margin-right: 2px;
    min-width: 76px;
}
QTabBar::tab:selected {
    background: %(tab_sel)s;
    color: %(heading)s;
    border-color: %(accent)s;
    font-weight: 600;
}
QTabBar::tab:hover:!selected { background: %(tab_hover)s; }
QTabBar::tab:disabled { color: %(dim)s; }
QListWidget, QTableWidget, QTreeWidget, QListView, QTableView, QTreeView {
    background: transparent; border: none; color: %(text)s;
    selection-background-color: %(selection)s;
    alternate-background-color: transparent;
}
QHeaderView::section {
    background: transparent; color: %(dim)s; border: none;
    border-bottom: 1px solid %(rim_soft)s; padding: 6px 8px;
}
QTableCornerButton::section { background: transparent; }

/* ---- scrollbars: hairline track, quiet handle ---- */
QScrollBar:vertical {
    background: transparent; width: 8px; margin: 2px 0px;
}
QScrollBar::handle:vertical {
    background: %(rim)s; min-height: 28px; border-radius: 2px;
}
QScrollBar::handle:vertical:hover { background: %(dim)s; }
QScrollBar:horizontal {
    background: transparent; height: 8px; margin: 0px 2px;
}
QScrollBar::handle:horizontal {
    background: %(rim)s; min-width: 28px; border-radius: 2px;
}
QScrollBar::handle:horizontal:hover { background: %(dim)s; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; border: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---- application menu bar (top level) ---- */
QMenuBar {
    background: transparent; border: none; padding: 0px 8px;
    color: %(text)s;
}
QMenuBar::item {
    background: transparent; color: %(text)s;
    padding: 4px 11px; margin: 3px 1px; border-radius: %(r_sm)spx;
    font-weight: 600;
}
QMenuBar::item:selected { background: %(popup_hover)s; color: %(text)s; }
QMenuBar::item:pressed { background: %(popup_hover)s; color: %(text)s; }

/* ---- dropdown + nested submenus ---- */
QMenu {
    background: %(popup)s; border: 1px solid %(rim)s;
    border-radius: %(r_md)spx; padding: 5px; color: %(text)s;
}
QMenu::item {
    padding: 6px 28px 6px 26px; border-radius: %(r_sm)spx;
    color: %(text)s;
}
QMenu::item:selected { background: %(popup_hover)s; color: %(heading)s; }
QMenu::item:disabled { color: %(dim)s; }
QMenu::indicator {
    width: 8px; height: 8px; margin-left: 9px; border-radius: 2px;
    background: transparent;
}
QMenu::indicator:checked { background: %(accent)s; }
QMenu::separator { height: 1px; background: %(rim_soft)s; margin: 5px 8px; }

QToolTip {
    background: %(popup)s; color: %(text)s;
    border: 1px solid %(rim)s; border-radius: %(r_sm)spx; padding: 6px 9px;
}
QToolBar, QStatusBar, QDockWidget, QGroupBox { background: transparent; border: none; }
QSizeGrip { background: transparent; }
QMessageBox { background: transparent; }
QDialog { background: transparent; }
""" % {
        "text": t.text,
        "heading": t.heading,
        "muted": t.text_muted,
        "dim": t.text_dim,
        "font": font_css(),
        "popup": _popup_fill(t),
        "popup_hover": _popup_hover(t),
        "selection": t.selection,
        "accent": t.accent_a,
        "rim": t.rim,
        "rim_soft": t.rim_soft,
        "r_sm": t.radius_sm,
        "r_md": t.radius_md,
        # native QTabBar::tab: on light themes use near-white / tinted hover;
        # on dark themes a slightly lifted charcoal keeps selected tabs legible.
        "tab_bg": _tab_bg(t),
        "tab_sel": _tab_sel(t),
        "tab_hover": _popup_hover(t),
    }


def _parse_rgb(value: str):
    """``#RRGGBB`` / ``rgb(...)`` / ``rgba(...)`` -> ``(r, g, b)``."""
    text = str(value).strip()
    if text.startswith("#"):
        return _hex_rgb(text)
    import re
    match = re.match(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)", text, re.I)
    if match:
        return tuple(int(float(match.group(i))) for i in (1, 2, 3))
    return (255, 255, 255)


def _mix_rgb(a, b, ratio: float) -> str:
    ca, cb = _parse_rgb(a), _parse_rgb(b)
    return "rgb(%d, %d, %d)" % tuple(
        int(ca[i] * (1 - ratio) + cb[i] * ratio) for i in range(3))


def _popup_fill(t: GlassTheme) -> str:
    """An opaque fallback for native popups (QSS cannot blur).

    On a light flavour the popup must be *lighter* than the glass, not a
    darkened copy of the backdrop: the old ``bg_mid * 0.55`` rule produced a
    charcoal dropdown on the white Paper theme. Dark themes keep the deep
    charcoal popup so white ink stays legible.
    """
    if t.popup_fill:
        return t.popup_fill
    r, g, b = _parse_rgb(t.bg_mid)
    if t.dark:
        r, g, b = int(min(255, r * 0.75 + 6)), int(min(255, g * 0.78 + 8)), int(min(255, b * 0.82 + 10))
    else:
        r, g, b = int(r * 0.42 + 255 * 0.58), int(g * 0.42 + 255 * 0.58), int(b * 0.42 + 255 * 0.58)
    return "rgb(%d, %d, %d)" % (r, g, b)


def _popup_hover(t: GlassTheme) -> str:
    """Opaque highlight for a hovered menu / combo row."""
    if t.popup_hover:
        return t.popup_hover
    return _mix_rgb(_popup_fill(t), t.accent_a, 0.22 if t.dark else 0.10)


def _tab_bg(t: GlassTheme) -> str:
    """Resting tab colour: never dark on a light window."""
    if t.dark:
        return _mix_rgb(_popup_fill(t), "#FFFFFF", 0.05)
    return t.popup_fill or _popup_fill(t)


def _tab_sel(t: GlassTheme) -> str:
    """Selected tab colour: a faint tint that reads as 'raised' glass."""
    if t.dark:
        return _popup_hover(t)
    return t.popup_hover or _popup_hover(t)