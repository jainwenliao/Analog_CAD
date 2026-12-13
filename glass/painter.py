#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The QPainter engine that makes every widget look like liquid glass.

Open-source glassmorphism implementations (CSS ``backdrop-filter`` specs,
QFluentWidgets' acrylic brush, PyQt frameless/round-shadow demos) all reduce to
the same layered draw:

    1. sample the blurred backdrop behind the widget (Linux has no native
       backdrop blur, so we keep a shared, pre-blurred backdrop pixmap)
    2. translucent, saturated tint with a top-to-bottom gradient
    3. inner refraction highlight (specular light near the upper-left corner)
    4. 1px rim, brighter at the top-left arc, plus an inset sheen line
    5. restrained cast shadow / coloured glow
    6. native content (text, icon, indicator) drawn by Qt on top

Everything here is pure Qt painting: no Windows DWM, no macOS NSVisualEffectView,
no compositor-specific API. Works on X11 and Wayland under Linux.
"""

from __future__ import annotations

import math
import re

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PyQt5.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from .theme import GlassTheme, current_theme

_RGBA = re.compile(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)")


def to_qcolor(value, alpha_scale: float = 1.0) -> QColor:
    """Parse ``#RRGGBB``, ``#AARRGGBB`` or ``rgba(r,g,b,a)`` into QColor."""
    if isinstance(value, QColor):
        out = QColor(value)
    else:
        text = str(value).strip()
        match = _RGBA.match(text)
        if match:
            r, g, b = (int(float(match.group(i))) for i in (1, 2, 3))
            a = float(match.group(4)) if match.group(4) is not None else 1.0
            out = QColor(r, g, b, int(max(0.0, min(1.0, a)) * 255))
        else:
            out = QColor(text)
            if not out.isValid():
                out = QColor(255, 255, 255, 40)
    if alpha_scale != 1.0:
        out.setAlphaF(max(0.0, min(1.0, out.alphaF() * alpha_scale)))
    return out


def with_alpha(value, alpha: float) -> QColor:
    out = to_qcolor(value)
    out.setAlphaF(max(0.0, min(1.0, alpha)))
    return out


def blend(a, b, ratio: float) -> QColor:
    ca, cb = to_qcolor(a), to_qcolor(b)
    return QColor(
        int(ca.red() * (1 - ratio) + cb.red() * ratio),
        int(ca.green() * (1 - ratio) + cb.green() * ratio),
        int(ca.blue() * (1 - ratio) + cb.blue() * ratio),
        int(ca.alpha() * (1 - ratio) + cb.alpha() * ratio),
    )


def rounded_path(rect: QRect, radius: float, inset: float = 0.0) -> QPainterPath:
    r = QRectF(rect).adjusted(inset, inset, -inset, -inset)
    path = QPainterPath()
    path.addRoundedRect(r, max(0.0, radius - inset * 0.35), max(0.0, radius - inset * 0.35))
    return path


def tier_fill(t: GlassTheme, tier: str) -> str:
    return {"sheet": t.sheet_fill, "card": t.card_fill,
            "modal": t.modal_fill, "droplet": t.droplet_fill}.get(tier, t.card_fill)


# ---------------------------------------------------------------------------
# Backdrop sampling
# ---------------------------------------------------------------------------

def backdrop(widget=None):
    """The LiquidBackdrop registered on ``widget``'s own window.

    Scoped to the window (not QApplication) so a host application's glass
    widgets never sample our world, and ours never sample the host's.
    """
    from .theme import GlassThemeManager
    window = widget.window() if widget is not None else None
    if window is None:
        return None
    return window.property(GlassThemeManager.BACKDROP_PROPERTY)


def sample_backdrop(painter: QPainter, widget, rect: QRect, path: QPainterPath, t: GlassTheme) -> bool:
    """Draw the blurred world behind this widget, clipped to its glass shape.

    This is the Qt equivalent of ``backdrop-filter: blur(18px) saturate(150%)``.
    The backdrop keeps a downscaled/upscaled (cheap box-blur) copy of the world;
    sampling a rectangle of it costs one drawPixmap call.
    """
    world = backdrop(widget)
    if world is None:
        return False
    pixmap = world.blurred_pixmap()
    if pixmap is None or pixmap.isNull():
        return False
    window = widget.window()
    if window is None:
        return False
    origin = widget.mapTo(window, QPoint(0, 0)) if widget is not window else QPoint(0, 0)
    src = QRectF(origin.x(), origin.y(), rect.width(), rect.height())
    if not src.intersects(QRectF(pixmap.rect())):
        return False

    painter.save()
    painter.setClipPath(path)
    painter.setOpacity(getattr(world, "blur_strength", 0.92))
    painter.drawPixmap(QRectF(rect), pixmap, src)
    # Apple Liquid Glass: blur(16px) saturate(185%) brightness(1.06).
    # Dark flavours add an accent veil to push saturation. On light flavours a
    # deep-ink veil would read as a grey smudge, so we lift brightness with a
    # faint screen-blended white wash instead - the blobs below are already
    # saturated, they just need to be let through the (now thinner) glass.
    if t.dark:
        painter.setOpacity(0.10 * max(0.0, t.saturation - 1.0) / 0.35)
        painter.fillPath(path, to_qcolor(t.accent_a))
    else:
        painter.setCompositionMode(QPainter.CompositionMode_Screen)
        painter.setOpacity(0.08)
        painter.fillPath(path, QColor(255, 255, 255, 255))
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
    painter.restore()
    return True


# ---------------------------------------------------------------------------
# Glass body
# ---------------------------------------------------------------------------

# state -> (tint multiplier, rim multiplier, glow multiplier)
_STATE = {
    "normal": (1.00, 1.00, 0.55),
    "hover": (1.32, 1.35, 0.95),
    "pressed": (0.78, 0.85, 0.35),
    "checked": (1.40, 1.45, 1.00),
    "selected": (1.35, 1.40, 0.95),
    "focus": (1.12, 1.45, 0.85),
    "disabled": (0.45, 0.40, 0.00),
}


def draw_glass(
    painter: QPainter,
    rect: QRect,
    t: GlassTheme = None,
    *,
    widget=None,
    tier: str = "card",
    radius: float = None,
    state: str = "normal",
    accent: bool = False,
    glow: bool = False,
    shadow: bool = False,
    rim: bool = True,
    blur: bool = True,
) -> None:
    """Composite the complete liquid-glass material inside ``rect``."""
    t = t or current_theme(widget)
    droplet = tier == "droplet"
    if radius is None:
        radius = {"sheet": t.radius_md, "card": t.radius_md,
                  "modal": t.radius_lg, "droplet": t.radius_droplet}[tier]
    radius = min(float(radius), rect.width() / 2.0, rect.height() / 2.0)
    tint_k, rim_k, glow_k = _STATE.get(state, _STATE["normal"])
    path = rounded_path(rect, radius, 1.0)

    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)

    # 5. cast shadow / outer glow (drawn first, under the body)
    if shadow or glow:
        _draw_glow(painter, rect, radius, t, glow_k, accent)

    # 1. backdrop -> blur
    if blur and widget is not None:
        sample_backdrop(painter, widget, rect, path, t)

    # 2. translucent tint, top-lit gradient
    if accent:
        grad = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        accent_stops = getattr(t, "accent_stops", ()) or ()
        if accent_stops:
            for pos, colour in accent_stops:
                grad.setColorAt(float(pos), to_qcolor(colour, 0.96 * tint_k))
        else:
            grad.setColorAt(0.0, to_qcolor(t.accent_a, 0.96 * tint_k))
            grad.setColorAt(0.55, blend(t.accent_a, t.accent_b, 0.55))
            grad.setColorAt(1.0, to_qcolor(t.accent_b, 0.96))
    else:
        grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
        grad.setColorAt(0.0, to_qcolor(t.fill_gradient_a, 0.72 * tint_k))
        grad.setColorAt(0.45, to_qcolor(tier_fill(t, tier), 0.95 * tint_k))
        grad.setColorAt(1.0, to_qcolor(t.fill_gradient_b, 1.15 * tint_k))
    painter.fillPath(path, grad)

    # Light flavours: hover / active states brighten the glass with a white wash
    # instead of only multiplying the tint (which can darken a coloured bottom
    # stop). Dark flavours keep the original tint-multiplier behaviour.
    if not t.dark and not accent and state in ("hover", "checked", "selected"):
        wash = t.hover_fill or t.accent_soft
        painter.fillPath(path, to_qcolor(wash, min(1.0, 0.55 * (tint_k - 0.6))))

    # 3. inner specular refraction: a fixed-height top highlight.
    # A radial scaled to max(w, h) was fine on a 400px card but washed out a
    # full-window sheet into light grey; a linear band stays consistent.
    if state != "disabled":
        sheen_h = max(8.0, min(rect.height() * 0.5, 92.0))
        spec = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.top() + sheen_h)
        spec.setColorAt(0.0, to_qcolor(t.sheen, (0.16 if accent else (0.30 if droplet else 0.12)) * tint_k))
        spec.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setClipPath(path)
        painter.fillPath(path, spec)

        # 135-degree diagonal sheen: the signature "liquid" streak. A soft
        # translucent band runs from upper-left to lower-right and blends like
        # screen light, so it reads as a specular reflection rather than a
        # painted stripe. Kept subtle on structural sheets, stronger on cards
        # and droplets (the interactive "water drops").
        if not accent and tier in ("card", "droplet", "modal") and rect.width() > 40 and rect.height() > 24:
            diag = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
            band = 0.42
            diag.setColorAt(0.0, QColor(255, 255, 255, 0))
            diag.setColorAt(max(0.001, band - 0.22), QColor(255, 255, 255, 0))
            diag.setColorAt(band, to_qcolor(t.sheen, (0.14 if droplet else 0.08) * rim_k))
            diag.setColorAt(min(0.999, band + 0.22), QColor(255, 255, 255, 0))
            diag.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setCompositionMode(QPainter.CompositionMode_Screen)
            painter.fillPath(path, diag)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        painter.setClipping(False)

        # subtle bottom inner shadow gives the glass thickness
        inset = QLinearGradient(rect.left(), rect.bottom() - min(14, rect.height() / 2),
                                rect.left(), rect.bottom())
        inset.setColorAt(0.0, QColor(0, 0, 0, 0))
        inset.setColorAt(1.0, to_qcolor(t.inner_shadow, 0.95 if droplet else 0.75))
        painter.setClipPath(path)
        painter.fillPath(path, inset)
        painter.setClipping(False)

    # 4. rim (bright top-left arc -> dim bottom-right) + inset sheen line
    if rim:
        edge = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        edge.setColorAt(0.0, to_qcolor(t.rim_strong, min(1.0, 0.95 * rim_k)))
        edge.setColorAt(0.42, to_qcolor(t.rim, min(1.0, 0.72 * rim_k)))
        edge.setColorAt(1.0, to_qcolor(t.rim_soft, min(1.0, 0.60 * rim_k)))
        painter.setPen(QPen(edge, 1.0))
        painter.drawPath(path)

        if rect.height() > 14:
            sheen = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.top())
            sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
            sheen.setColorAt(0.18, to_qcolor(t.sheen, 0.62 * rim_k))
            sheen.setColorAt(0.72, to_qcolor(t.sheen, 0.24 * rim_k))
            sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setPen(QPen(sheen, 1.0))
            inner = rounded_path(rect, radius, 2.5)
            painter.drawPath(inner)

        if droplet and rect.height() > 16:
            # one broad specular streak along the upper-left arc: the "droplet"
            # volume cue that separates this tier from a flat frosted card.
            streak = QLinearGradient(rect.left(), rect.top(),
                                     rect.left() + rect.width() * 0.55,
                                     rect.top() + rect.height() * 0.55)
            streak.setColorAt(0.0, to_qcolor(t.sheen, 0.62 * rim_k))
            streak.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setClipPath(path)
            painter.setPen(QPen(streak, 2.4))
            painter.drawPath(rounded_path(rect, radius, 3.4))
            painter.setClipping(False)

    if state == "focus":
        painter.setPen(QPen(to_qcolor(t.focus, 0.75), 1.4))
        painter.drawPath(rounded_path(rect, radius, 3.0))

    painter.restore()


def _draw_glow(painter: QPainter, rect: QRect, radius: float, t: GlassTheme,
               strength: float, accent: bool) -> None:
    """Layered strokes emulate a soft coloured halo without QGraphicsEffect."""
    if strength <= 0:
        return
    # A dark, saturated halo on white glass reads as a dirty shadow; light
    # flavours use a near-transparent accent wash instead.
    colour = to_qcolor(t.accent_a if accent else (t.accent_soft if not t.dark else t.glow))
    layers = 5
    for index in range(layers, 0, -1):
        spread = index * 2.2
        pad = int(round(spread))
        alpha = (0.055 + 0.02 * (layers - index)) * strength
        pen = QPen(to_qcolor(colour, alpha), 2.0 + index * 0.7)
        painter.setPen(pen)
        painter.drawPath(rounded_path(rect.adjusted(-pad, -pad, pad, pad),
                                     radius + spread))
    if t.dark:
        painter.setPen(QPen(to_qcolor(t.shadow, 0.16 * strength), 6.0))
        painter.drawPath(rounded_path(rect.adjusted(2, 5, 2, 5), radius))


def draw_accent_text(painter: QPainter, rect: QRect, text: str, t: GlassTheme,
                     *, align=Qt.AlignCenter, bold: bool = True, size: int = 13):
    painter.save()
    font = painter.font()
    font.setBold(bold)
    font.setPixelSize(size)
    painter.setFont(font)
    painter.setPen(to_qcolor(t.on_accent))
    painter.drawText(QRectF(rect), align, text)
    painter.restore()


# ---------------------------------------------------------------------------
# Decorative signature: the 3D glass cube from the reference images
# ---------------------------------------------------------------------------

def draw_glass_cube(painter: QPainter, rect: QRect, t: GlassTheme) -> None:
    """Draw a small refractive cube (isometric projection) with QPainter."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    x, y, w, h = rect.left(), rect.top(), rect.width(), rect.height()
    cx, cy = x + w / 2.0, y + h / 2.0
    s = min(w, h) * 0.42
    dx, dy = s * 0.86, s * 0.50

    top = [QPointF(cx, cy - s), QPointF(cx + dx, cy - s + dy),
           QPointF(cx, cy - s + 2 * dy), QPointF(cx - dx, cy - s + dy)]
    left = [top[3], top[2], QPointF(cx, cy + s + dy * 0.2), QPointF(cx - dx, cy + dy * 0.2)]
    right = [top[2], top[1], QPointF(cx + dx, cy + dy * 0.2), QPointF(cx, cy + s + dy * 0.2)]

    def face(points, c1, c2, alpha):
        grad = QLinearGradient(points[0], points[2])
        grad.setColorAt(0, to_qcolor(c1, alpha))
        grad.setColorAt(1, to_qcolor(c2, alpha))
        path = QPainterPath()
        path.moveTo(points[0])
        for point in points[1:]:
            path.lineTo(point)
        path.closeSubpath()
        painter.fillPath(path, grad)
        painter.setPen(QPen(to_qcolor(t.rim_strong, 0.75), 1.2))
        painter.drawPath(path)

    face(left, t.accent_a, t.accent_b, 0.42)
    face(right, t.bg_glow_a, t.accent_b, 0.34)
    face(top, t.rim_strong, t.accent_a, 0.56)

    # specular streak across the top face
    painter.setPen(QPen(to_qcolor(t.sheen, 0.85), 1.6))
    painter.drawLine(QPointF(cx - dx * 0.55, cy - s + dy * 0.75),
                     QPointF(cx + dx * 0.15, cy - s + dy * 1.15))
    # halo
    halo = QRadialGradient(QPointF(cx, cy), s * 1.9)
    halo.setColorAt(0, to_qcolor(t.glow, 0.42))
    halo.setColorAt(1, QColor(0, 0, 0, 0))
    painter.setPen(Qt.NoPen)
    painter.fillRect(QRectF(rect), halo)
    painter.restore()


def draw_wave(painter: QPainter, rect: QRect, colour, amplitude: float,
              frequency: float, phase: float, width: float, layers: int = 4):
    """Stacked sine strokes produce the silky light ribbons of the artwork."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    base = rect.bottom() - rect.height() * 0.12
    for layer in range(layers):
        path = QPainterPath()
        steps = 48
        for step in range(steps + 1):
            xx = rect.left() + rect.width() * step / steps
            norm = step / steps
            yy = (base - layer * 7
                  + math.sin(norm * math.pi * frequency + phase + layer * 0.34) * amplitude
                  + math.sin(norm * math.pi * frequency * 0.45 + phase * 0.6) * amplitude * 0.45)
            if step == 0:
                path.moveTo(xx, yy)
            else:
                path.lineTo(xx, yy)
        alpha = (0.34 - layer * 0.055)
        painter.setPen(QPen(to_qcolor(colour, max(0.03, alpha)), width - layer * 1.1))
        painter.drawPath(path)
    painter.restore()
