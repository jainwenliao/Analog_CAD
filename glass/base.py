#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared mixin used by every glass widget.

The mixin owns the material layer; the wrapped Qt class still owns semantics,
text, icons, keyboard focus and accessibility. That separation is why a theme
switch needs no widget-tree walk: all widgets read tokens lazily at paint time.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter, QPalette
from PyQt5.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QStyle,
    QStyleOptionButton,
    QStyleOptionToolButton,
)

from .painter import draw_glass, to_qcolor
from .theme import GlassTheme, current_theme


class GlassMixin:
    """Add liquid-glass painting to any QWidget subclass.

    Subclasses may implement ``_paint_content(painter)`` to fully control the
    foreground; otherwise Qt's native paintEvent draws text/icons over the glass.
    """

    glass_tier = "card"
    glass_accent = False
    glass_glow = False
    glass_shadow = False
    glass_rim = True
    glass_blur = True
    glass_radius = None

    # -- configuration -----------------------------------------------------
    def set_glass_tier(self, tier: str):
        self.glass_tier = tier
        self.update()

    def set_glass_accent(self, enabled: bool):
        self.glass_accent = bool(enabled)
        self.update()

    def set_glass_glow(self, enabled: bool):
        self.glass_glow = bool(enabled)
        self.update()

    def set_glass_radius(self, radius):
        self.glass_radius = radius
        self.update()

    # -- state -------------------------------------------------------------
    def _glass_state(self) -> str:
        if not self.isEnabled():
            return "disabled"
        if getattr(self, "isDown", None) and self.isDown():
            return "pressed"
        if getattr(self, "isChecked", None) and self.isChecked():
            return "checked"
        if self.underMouse():
            return "hover"
        if self.hasFocus():
            return "focus"
        return "normal"

    def _effective_radius(self, theme: GlassTheme) -> float:
        if self.glass_radius is not None:
            return float(self.glass_radius)
        return float({"sheet": theme.radius_md,
                      "card": theme.radius_md,
                      "modal": theme.radius_lg,
                      "droplet": theme.radius_droplet}[self.glass_tier])

    # -- painting ----------------------------------------------------------
    def paintEvent(self, event):
        if isinstance(self, QAbstractScrollArea):
            # QAbstractScrollArea paints through its viewport; creating a
            # QPainter on the scroll area itself yields an inactive painter
            # ("QWidget::paintEngine: Should no longer be called"). Delegate to
            # the native implementation so the frame still draws cleanly.
            content = getattr(self, "_paint_content", None)
            if callable(content):
                super().paintEvent(event)
                content(event)
            else:
                super().paintEvent(event)
            return
        theme = current_theme(self)
        painter = QPainter(self)
        draw_glass(
            painter, self.rect(), theme,
            widget=self,
            tier=self.glass_tier,
            radius=self._effective_radius(theme),
            state=self._glass_state(),
            accent=self.glass_accent,
            glow=self.glass_glow or self.glass_accent,
            shadow=self.glass_shadow,
            rim=self.glass_rim,
            blur=self.glass_blur,
        )
        painter.end()

        content = getattr(self, "_paint_content", None)
        if callable(content):
            content(event)
        else:
            super().paintEvent(event)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)


def theme_of(widget=None) -> GlassTheme:
    return current_theme(widget)


def paint_button_label(widget, painter: QPainter, padding_right: int = 0,
                       align_left: bool = False):
    """Draw only the label/icon of a QAbstractButton (skip the native bevel).

    ``padding_right`` reserves room for a trailing arrow so the centred label
    never collides with it; ``align_left`` left-aligns the caption (used by the
    navigation list, where centred words read like buttons instead of items).
    """
    opt = QStyleOptionButton()
    try:
        widget.initStyleOption(opt)
    except AttributeError:
        opt.text = widget.text()
        opt.icon = widget.icon()
        opt.iconSize = widget.iconSize()
        opt.rect = widget.rect()
        opt.state = QStyle.State_Enabled | (QStyle.State_On if widget.isChecked() else QStyle.State_Off)
    if padding_right:
        opt.rect = opt.rect.adjusted(0, 0, -padding_right, 0)
    if align_left:
        opt.text = "  " + opt.text()
        opt.displayAlignment = Qt.AlignLeft | Qt.AlignVCenter
    t = current_theme(widget)
    opt.palette.setColor(QPalette.ButtonText, to_qcolor(t.on_accent if widget.glass_accent else t.text))
    opt.palette.setColor(QPalette.WindowText, to_qcolor(t.on_accent if widget.glass_accent else t.text))
    widget.style().drawControl(QStyle.CE_PushButtonLabel, opt, painter, widget)


def paint_toolbutton_label(widget, painter: QPainter):
    """QToolButton needs QStyleOptionToolButton, not QStyleOptionButton.

    Passing the wrong option struct to initStyleOption() is undefined
    behaviour on the C++ side (it casts and writes out of bounds), so this
    helper is intentionally separate from paint_button_label().
    """
    opt = QStyleOptionToolButton()
    widget.initStyleOption(opt)
    t = current_theme(widget)
    opt.palette.setColor(QPalette.ButtonText, to_qcolor(t.text))
    opt.palette.setColor(QPalette.WindowText, to_qcolor(t.text))
    widget.style().drawControl(QStyle.CE_ToolButtonLabel, opt, painter, widget)


def painter_for(widget) -> QPainter:
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing, True)
    return p
