#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Theme-aware QSS for native Qt controls living inside a glass window.

The glass widgets paint themselves with QPainter, but embedded legacy tools
(PEX, future QTabWidget pages) are built from plain QLineEdit / QGroupBox /
QRadioButton / QPushButton. The global window QSS deliberately keeps those
controls transparent, which leaves them borderless and colourless on a light
backdrop. This module derives an opaque, accessible palette from the active
``GlassTheme`` so those native controls read as part of the same material:

    group card  -> raised tinted surface + 1px themed rim + rounded corners
    input       -> recessed field + rim + accent focus ring
    buttons     -> quiet fill; primary/danger use the theme accent gradient
    tab bar     -> light tab on light theme (never the Fusion charcoal tab)

Apply once on the page root with :func:`apply_native_style`, then re-apply on
theme change (the page's ``refresh_icons`` hook is a good place). Because the
stylesheet is set on the page widget, Qt scopes it to that subtree only and an
embedding host application is never touched.
"""

from __future__ import annotations

from .theme import (
    GlassTheme,
    _mix_rgb,
    _popup_fill,
    _popup_hover,
    _tab_bg,
    _tab_sel,
    current_theme,
    font_css,
)


def _accent_gradient(t: GlassTheme) -> str:
    """Qt gradient string from the theme's 3-stop accent ramp."""
    stops = tuple(t.accent_stops or ())
    if len(stops) < 3:
        stops = ((0.0, t.accent_a), (0.5, t.accent_a), (1.0, t.accent_b))
    return "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:%s %s, stop:%s %s, stop:%s %s)" % (
        stops[0][0], stops[0][1], stops[1][0], stops[1][1],
        stops[2][0], stops[2][1],
    )


def native_stylesheet(t: GlassTheme) -> str:
    """Return a complete native-control QSS built from ``t``.

    Selectors are generic on purpose: any page can set this string on its own
    root widget and every native descendant inherits the same look.
    """
    base = _popup_fill(t)
    if t.dark:
        surface = _mix_rgb(base, "#FFFFFF", 0.07)
        field = _mix_rgb(base, "#000000", 0.18)
        button = _mix_rgb(base, "#FFFFFF", 0.12)
        pressed = _mix_rgb(base, t.accent_a, 0.20)
        scroll_handle = _mix_rgb(base, "#FFFFFF", 0.26)
    else:
        surface = _mix_rgb(_mix_rgb(base, t.accent_a, 0.07), "#FFFFFF", 0.52)
        field = _mix_rgb(base, "#FFFFFF", 0.82)
        button = _mix_rgb(base, t.accent_a, 0.06)
        pressed = _popup_hover(t)
        scroll_handle = _mix_rgb(base, t.accent_a, 0.34)

    return """
/* ---- native forms: labels, group cards, fields ------------------------ */
QLabel[formLabel="true"] {
    color: %(muted)s; font-size: 12px; background: transparent; border: none;
}
QLabel#hintLabel {
    color: %(muted)s; font-size: 11px; background: transparent; border: none;
}
QGroupBox {
    background: %(surface)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(r_md)spx;
    margin-top: 18px;
    padding: 10px 10px 8px 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px; top: 0px;
    padding: 0px 4px;
    color: %(title_color)s;
    background: transparent;
    border: none;
    font-size: 12px;
    font-weight: 600;
}
QGroupBox:disabled { color: %(dim)s; }

QLineEdit, QTextEdit, QPlainTextEdit, QTextBrowser,
QSpinBox, QDoubleSpinBox, QComboBox {
    background: %(field)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(r_sm)spx;
    padding: 5px 8px;
    min-height: 20px;
    selection-background-color: %(selection)s;
    selection-color: %(text)s;
}
QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover,
QTextBrowser:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {
    border-color: %(border_strong)s;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QTextBrowser:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid %(accent)s;
}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
QTextBrowser:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
QComboBox:disabled { color: %(dim)s; border-color: %(border_soft)s; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox::down-arrow { width: 8px; height: 8px; }

/* ---- choices ---------------------------------------------------------- */
QRadioButton, QCheckBox {
    background: transparent;
    color: %(text)s;
    spacing: 7px;
    padding: 2px 0px;
}
QRadioButton:hover, QCheckBox:hover { color: %(heading)s; }
QRadioButton:disabled, QCheckBox:disabled { color: %(dim)s; }
QRadioButton::indicator {
    width: 14px; height: 14px;
    border: 1px solid %(border_strong)s;
    border-radius: 7px;
    background: %(field)s;
}
QRadioButton::indicator:hover, QCheckBox::indicator:hover {
    border-color: %(accent)s;
}
QRadioButton::indicator:checked {
    background: %(accent)s;
    border: 2px solid %(field)s;
    border-radius: 7px;
}
QRadioButton::indicator:disabled, QCheckBox::indicator:disabled {
    background: %(surface)s; border-color: %(border_soft)s;
}
QCheckBox::indicator {
    width: 14px; height: 14px;
    border: 1px solid %(border_strong)s;
    border-radius: 3px;
    background: %(field)s;
}
QCheckBox::indicator:checked { background: %(accent)s; border-color: %(accent)s; }

/* ---- buttons ---------------------------------------------------------- */
QPushButton, QToolButton {
    background: %(button)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(r_sm)spx;
    padding: 6px 14px;
    min-height: 22px;
}
QPushButton:hover, QToolButton:hover {
    background: %(hover)s;
    border-color: %(border_strong)s;
    color: %(heading)s;
}
QPushButton:pressed, QToolButton:pressed { background: %(pressed)s; }
QPushButton:disabled, QToolButton:disabled {
    color: %(dim)s; background: %(surface)s; border-color: %(border_soft)s;
}
QPushButton#primaryBtn {
    background: %(accent_gradient)s;
    color: %(on_accent)s;
    border: 1px solid %(accent_deep)s;
    font-weight: 600;
}
QPushButton#primaryBtn:hover { background: %(accent)s; color: %(on_accent)s; }
QPushButton#primaryBtn:pressed { background: %(accent_deep)s; }
QPushButton#primaryBtn:disabled { background: %(surface)s; color: %(dim)s; }
QPushButton#dangerBtn {
    background: %(danger)s;
    color: %(on_accent)s;
    border: 1px solid %(danger)s;
    font-weight: 600;
}
QPushButton#dangerBtn:hover, QPushButton#dangerBtn:pressed {
    background: %(accent_deep)s; color: %(on_accent)s;
}

/* ---- scroll areas / lists / native tabs ------------------------------- */
QScrollArea {
    background: %(surface)s;
    border: 1px solid %(border_soft)s;
    border-radius: %(r_md)spx;
}
QScrollArea > QWidget > QWidget { background: transparent; }
QListWidget, QTableWidget, QTreeWidget, QListView, QTableView, QTreeView {
    background: %(field)s;
    color: %(text)s;
    border: 1px solid %(border)s;
    border-radius: %(r_sm)spx;
    selection-background-color: %(selection)s;
    alternate-background-color: %(surface)s;
}
QHeaderView::section {
    background: %(surface)s; color: %(muted)s;
    border: none; border-bottom: 1px solid %(border)s;
    padding: 5px 7px;
}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: %(scroll_handle)s;
    border-radius: 3px;
}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background: %(accent)s;
}
QTabWidget, QTabBar { background: transparent; }
QTabWidget::pane {
    background: %(surface)s;
    border: 1px solid %(border)s;
    border-radius: 0px 0px %(r_md)spx %(r_md)spx;
    margin-top: -1px;
}
QTabBar::tab {
    background: %(tab_bg)s;
    color: %(muted)s;
    border: 1px solid %(border)s;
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
QTabBar::tab:hover:!selected { background: %(hover)s; }
QTabBar::tab:disabled { color: %(dim)s; }

/* ---- inherit the glass typography ------------------------------------ */
* { font-family: %(font)s; }
""" % {
        "text": t.text,
        "muted": t.text_muted,
        "dim": t.text_dim,
        "heading": t.heading,
        "font": font_css(),
        "surface": surface,
        "title_color": t.accent_a,
        "field": field,
        "button": button,
        "hover": _popup_hover(t),
        "pressed": pressed,
        "scroll_handle": scroll_handle,
        "border": t.rim_strong,
        "border_strong": t.rim_strong,
        "border_soft": t.rim_soft,
        "accent": t.accent_a,
        "accent_deep": t.accent_b,
        "accent_gradient": _accent_gradient(t),
        "on_accent": t.on_accent,
        "danger": t.danger,
        "selection": t.selection,
        "tab_bg": _tab_bg(t),
        "tab_sel": _tab_sel(t),
        "r_sm": t.radius_sm,
        "r_md": t.radius_md,
    }


def apply_native_style(widget) -> None:
    """Scope :func:`native_stylesheet` to ``widget`` and its native children.

    The theme is resolved from the widget's own ancestor chain, so an embedded
    page never picks up an unrelated host theme. Call again after a theme
    switch (from ``refresh_icons``, for example).
    """
    if widget is None:
        return
    widget.setStyleSheet(native_stylesheet(current_theme(widget)))
