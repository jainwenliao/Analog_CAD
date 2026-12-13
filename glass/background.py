#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The 'world' behind the glass: gradient sky, bokeh, leaves and light ribbons.

Glassmorphism is backdrop-dependent. On Linux Qt has no native
``backdrop-filter``, so this widget owns the world and exposes a pre-blurred
copy of it. Every glass widget samples that copy (see painter.sample_backdrop),
which is exactly the backdrop -> blur -> tint pipeline from the CSS specs while
staying compositor-independent (X11 and Wayland both work).
"""

from __future__ import annotations

import math
import random

from PyQt5.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PyQt5.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt5.QtWidgets import QWidget

from .painter import draw_wave, to_qcolor
from .theme import GlassTheme, GlassThemeManager, current_theme


class LiquidBackdrop(QWidget):
    """Full-window animated backdrop + shared blurred pixmap for glass widgets."""

    def __init__(self, parent=None, animated: bool = True):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setObjectName("liquid_backdrop")
        self._t = current_theme()
        self._world = QPixmap()
        self._blurred = QPixmap()
        self._phase = 0.0
        self._animated = animated
        self.blur_strength = 0.92
        self._pending = False

        self._timer = QTimer(self)
        self._timer.setInterval(90)
        self._timer.timeout.connect(self._tick)
        if animated:
            self._timer.start()

        # Register on our own top-level window, never on QApplication: this
        # window may be embedded in another PyQt app and must not reach outside
        # its own widget tree.
        window = self.window()
        if window is not None:
            window.setProperty(GlassThemeManager.BACKDROP_PROPERTY, self)
        manager = _manager(self)
        if manager is not None:
            manager.add_listener(self.set_theme)

    # -- public ------------------------------------------------------------
    def blurred_pixmap(self) -> QPixmap:
        if self._blurred.isNull():
            self._rebuild()
        return self._blurred

    def set_theme(self, theme: GlassTheme = None):
        self._t = theme or current_theme()
        self._rebuild()
        self.update()

    def set_blur_strength(self, value: float):
        self.blur_strength = max(0.0, min(1.0, float(value)))
        self.update()

    def set_animated(self, enabled: bool):
        self._animated = bool(enabled)
        if enabled:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    # -- internals ---------------------------------------------------------
    def _tick(self):
        self._phase += 0.035
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # coalesce resize storms into one rebuild
        self._pending = True
        QTimer.singleShot(120, self._rebuild_pending)

    def _rebuild_pending(self):
        if self._pending:
            self._pending = False
            self._rebuild()
            self.update()

    def _rebuild(self):
        w, h = max(1, self.width()), max(1, self.height())
        self._world = QPixmap(w, h)
        self._world.fill(Qt.transparent)
        p = QPainter(self._world)
        p.setRenderHint(QPainter.Antialiasing, True)
        self._paint_world(p, QRect(0, 0, w, h), self._t)
        p.end()
        self._blurred = self._soften(self._world, self._t)

    @staticmethod
    def _soften(pixmap: QPixmap, t: GlassTheme) -> QPixmap:
        """Cheap box blur via down/up sampling; one-off cost on resize/theme."""
        w, h = pixmap.width(), pixmap.height()
        small = pixmap.scaled(max(2, w // 12), max(2, h // 12),
                              Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        mid = small.scaled(max(2, w // 3), max(2, h // 3),
                           Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        out = mid.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        p = QPainter(out)
        p.fillRect(out.rect(), to_qcolor(t.accent_soft, 0.10))
        p.end()
        return out

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        if not self._world.isNull():
            p.drawPixmap(0, 0, self._world)
        rect = self.rect()
        t = self._t
        draw_wave(p, rect, t.wave_c, rect.height() * 0.055, 2.1,
                  self._phase + 0.6, 9.0, 4)
        draw_wave(p, rect, t.wave_b, rect.height() * 0.044, 2.6,
                  -self._phase * 0.8 + 1.4, 5.0, 3)
        draw_wave(p, rect, t.wave_a, rect.height() * 0.032, 3.1,
                  self._phase * 1.2 + 2.8, 2.2, 2)
        p.end()

    # -- world painting ----------------------------------------------------
    @staticmethod
    def _paint_world(p: QPainter, rect: QRect, t: GlassTheme):
        w, h = rect.width(), rect.height()

        # base sky gradient: multi-stop on pastel flavours, three-stop legacy
        # fallback for the dark flavours (bg_top / bg_mid / bg_bottom).
        stops = getattr(t, "bg_stops", ()) or (
            (0.0, t.bg_top), (0.46, t.bg_mid), (1.0, t.bg_bottom))
        end_x, end_y = getattr(t, "bg_gradient_end", (0.25, 1.0))
        sky = QLinearGradient(0, 0, w * end_x, h * end_y)
        for pos, colour in stops:
            sky.setColorAt(float(pos), to_qcolor(colour))
        p.fillRect(rect, sky)

        # large bokeh light blobs
        blobs = [
            (0.16, 0.10, 0.62, t.bg_glow_a),
            (0.84, 0.20, 0.48, t.bg_glow_b),
            (0.56, 0.66, 0.70, t.bg_glow_a),
            (0.10, 0.78, 0.42, t.bg_glow_c),
            (0.96, 0.74, 0.46, t.bg_glow_c),
        ]
        for fx, fy, scale, colour in blobs:
            cx, cy = w * fx, h * fy
            radius = max(w, h) * scale * 0.55
            grad = QRadialGradient(QPointF(cx, cy), radius)
            grad.setColorAt(0.0, to_qcolor(colour, 0.72))
            grad.setColorAt(0.42, to_qcolor(colour, 0.22))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(rect, grad)

        # upper-left / upper-right palm-like leaves (soft silhouettes)
        LiquidBackdrop._paint_leaves(p, rect, t)

        # bottom luminous haze
        haze = QLinearGradient(0, h * 0.62, 0, h)
        haze.setColorAt(0.0, QColor(0, 0, 0, 0))
        haze.setColorAt(1.0, to_qcolor(t.bg_glow_a, 0.55))
        p.fillRect(QRectF(0, h * 0.62, w, h * 0.38), haze)

        # fixed sparkles (seeded so the world is stable between rebuilds)
        rng = random.Random(20261212 + (1 if t.dark else 0))
        for _ in range(110):
            x, y = rng.uniform(0, w), rng.uniform(0, h * 0.92)
            size = rng.uniform(0.6, 2.4)
            alpha = rng.uniform(0.14, 0.72)
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.sparkle, alpha))
            p.drawEllipse(QPointF(x, y), size, size)
        p.setBrush(Qt.NoBrush)

        # a few crisp star flares
        for fx, fy, size in ((0.09, 0.16, 9), (0.90, 0.12, 7), (0.74, 0.40, 6),
                             (0.30, 0.70, 5), (0.62, 0.86, 8)):
            cx, cy = w * fx, h * fy
            grad = QRadialGradient(QPointF(cx, cy), size * 3)
            grad.setColorAt(0.0, to_qcolor(t.sparkle, 0.85))
            grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.fillRect(QRectF(cx - size * 3, cy - size * 3, size * 6, size * 6), grad)
            p.setPen(QPen(to_qcolor(t.sparkle, 0.65), 1.0))
            p.drawLine(QPointF(cx - size, cy), QPointF(cx + size, cy))
            p.drawLine(QPointF(cx, cy - size), QPointF(cx, cy + size))

    @staticmethod
    def _paint_leaves(p: QPainter, rect: QRect, t: GlassTheme):
        """Feathered fronds drawn with quadratic Beziers, like the artwork."""
        w, h = rect.width(), rect.height()
        for corner in (0, 1):
            p.save()
            if corner == 1:
                p.translate(w, 0)
                p.scale(-1, 1)
            base = QPointF(-w * 0.02, -h * 0.02)
            for frond in range(5):
                angle = -0.20 + frond * 0.34
                length = min(w, h) * (0.38 + 0.05 * frond)
                end = QPointF(base.x() + math.cos(angle) * length,
                              base.y() + math.sin(angle) * length * 1.35)
                ctrl = QPointF(base.x() + math.cos(angle - 0.20) * length * 0.58,
                               base.y() + math.sin(angle - 0.20) * length * 0.72)
                spine = QPainterPath()
                spine.moveTo(base)
                spine.quadTo(ctrl, end)
                p.setPen(QPen(to_qcolor(t.leaf, 0.9), 2.0))
                p.drawPath(spine)
                # leaflets
                steps = 11
                for step in range(1, steps):
                    q = step / steps
                    px = (1 - q) ** 2 * base.x() + 2 * (1 - q) * q * ctrl.x() + q * q * end.x()
                    py = (1 - q) ** 2 * base.y() + 2 * (1 - q) * q * ctrl.y() + q * q * end.y()
                    span = length * 0.10 * (1 - q) + 6
                    for side in (-1, 1):
                        taper = QPainterPath()
                        taper.moveTo(QPointF(px, py))
                        taper.quadTo(QPointF(px + span * 0.4, py + side * span * 0.55),
                                     QPointF(px + span * 0.15, py + side * span))
                        taper.quadTo(QPointF(px - span * 0.25, py + side * span * 0.4),
                                     QPointF(px, py))
                        p.fillPath(taper, to_qcolor(t.leaf, 0.9))
            p.restore()


def _manager(widget) -> GlassThemeManager:
    """Find the theme manager bound to this window (host app is off-limits)."""
    window = widget.window() if widget is not None else None
    if window is None:
        return None
    return window.property(GlassThemeManager.MANAGER_PROPERTY)
