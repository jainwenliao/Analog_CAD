#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Liquid-glass component library for PyQt5 (Linux only).

Public API::

    from glass import GRAPHITE, VIOLET, AQUA, GlassThemeManager, current_theme
    from glass import GlassButton, GlassPanel, GlassLineEdit, ...
    from glass import apply_native_style  # QSS for native Qt controls
"""

from .theme import (
    AQUA,
    CANDY,
    CLAY,
    DEFAULT_THEME,
    GRAPHITE,
    LAGOON,
    LILAC,
    MINT,
    MOCHA,
    OCEAN,
    PAPER,
    SAGE,
    SAKURA,
    SLATE,
    THEMES,
    THEME_ORDER,
    VIOLET,
    GlassTheme,
    GlassThemeManager,
    current_theme,
    rgba,
    stylesheet,
)
from .painter import (
    backdrop,
    draw_glass,
    draw_glass_cube,
    draw_wave,
    rounded_path,
    sample_backdrop,
    to_qcolor,
)
from .background import LiquidBackdrop
from .base import GlassMixin
from .native_style import apply_native_style, native_stylesheet
from . import widgets as _w

# Container widgets
GlassWidget = _w.GlassWidget
GlassFrame = _w.GlassFrame
GlassPanel = _w.GlassPanel
GlassCard = _w.GlassCard
GlassGroupBox = _w.GlassGroupBox
GlassStackedWidget = _w.GlassStackedWidget
GlassScrollArea = _w.GlassScrollArea
GlassSplitter = _w.GlassSplitter
GlassToolBar = _w.GlassToolBar
GlassStatusBar = _w.GlassStatusBar
GlassMainWindow = _w.GlassMainWindow

# Buttons
GlassButton = _w.GlassButton
GlassPillButton = _w.GlassPillButton
GlassToolButton = _w.GlassToolButton
GlassIconButton = _w.GlassIconButton
GlassNavButton = _w.GlassNavButton
GlassNavSectionHeader = _w.GlassNavSectionHeader
GlassMenuBar = _w.GlassMenuBar
GlassChip = _w.GlassChip
GlassCheckBox = _w.GlassCheckBox
GlassSwitch = _w.GlassSwitch
GlassRadioButton = _w.GlassRadioButton

# Inputs
GlassLineEdit = _w.GlassLineEdit
GlassSearchBox = _w.GlassSearchBox
GlassTextEdit = _w.GlassTextEdit
GlassPlainTextEdit = _w.GlassPlainTextEdit
GlassTextBrowser = _w.GlassTextBrowser
GlassComboBox = _w.GlassComboBox
GlassSpinBox = _w.GlassSpinBox
GlassDoubleSpinBox = _w.GlassDoubleSpinBox
GlassSlider = _w.GlassSlider

# Display / data
GlassLabel = _w.GlassLabel
GlassBadge = _w.GlassBadge
GlassProgressBar = _w.GlassProgressBar
GlassListWidget = _w.GlassListWidget
GlassTableWidget = _w.GlassTableWidget
GlassTreeWidget = _w.GlassTreeWidget
GlassTabBar = _w.GlassTabBar
GlassTabWidget = _w.GlassTabWidget
GlassSegmentedBar = _w.GlassSegmentedBar
GlassScrollBar = _w.GlassScrollBar

# Popups
GlassMenu = _w.GlassMenu
GlassDialog = _w.GlassDialog
GlassMessageBox = _w.GlassMessageBox
GlassCube = _w.GlassCube

__all__ = [name for name in globals() if name.startswith("Glass") or name in
           ("PAPER", "MINT", "OCEAN", "LILAC", "CANDY", "SAKURA",
            "SAGE", "SLATE", "LAGOON", "CLAY",
            "GRAPHITE", "VIOLET", "AQUA", "MOCHA",
            "THEMES", "THEME_ORDER", "DEFAULT_THEME",
            "LiquidBackdrop", "draw_glass", "draw_wave", "draw_glass_cube",
            "to_qcolor", "rounded_path", "sample_backdrop", "backdrop",
            "stylesheet", "rgba", "current_theme",
            "native_stylesheet", "apply_native_style")]
