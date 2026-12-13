#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Style settings page: choose one of the pastel / dark glass flavours."""

from __future__ import annotations

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QVBoxLayout

from glass.theme import THEME_ORDER, THEMES, current_theme
from glass.widgets import (
    GlassComboBox,
    GlassFrame,
    GlassLabel,
    GlassProgressBar,
    GlassSlider,
    GlassSwitch,
    GlassWidget,
)


class GlassSettingsPage(GlassWidget):
    themeSelected = pyqtSignal(str)
    animationToggled = pyqtSignal(bool)
    blurChanged = pyqtSignal(int)

    def __init__(self, current_name="", settings_path="", animated=True, parent=None):
        super().__init__(parent)
        t = current_theme()
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_xl, t.space_lg, t.space_xl, t.space_lg)
        root.setSpacing(t.space_md)
        root.addWidget(GlassLabel("APPLICATION", role="eyebrow"))
        root.addWidget(GlassLabel("Style Settings", role="title"))
        path = GlassLabel("Preferences: %s" % settings_path, role="dim")
        path.setWordWrap(True)
        root.addWidget(path)

        card = GlassFrame()
        card.glass_tier = "card"
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_xl, t.space_lg, t.space_xl, t.space_lg)
        layout.setSpacing(t.space_lg)
        layout.addWidget(GlassLabel("Appearance", role="heading"))

        row = QHBoxLayout()
        row.addWidget(GlassLabel("Glass flavour", role="muted"))
        row.addStretch()
        self.combo = GlassComboBox()
        self.combo.setFixedWidth(230)
        for name in THEME_ORDER:
            self.combo.addItem(THEMES[name].display_name, name)
        self.combo.currentIndexChanged.connect(self._on_combo)
        row.addWidget(self.combo)
        layout.addLayout(row)

        hint = GlassLabel(
            "Ten pastel flavours (cloud white, mint, ocean blue, lilac, candy, sakura, "
            "sage, slate, lagoon, clay) use multi-stop sky gradients and tinted glass; "
            "the four dark flavours share one contrast budget. Every flavour keeps the "
            "same readable ink, "
            "and all popups / hover states follow the light or dark palette. Applied "
            "immediately, saved under XDG config.", role="dim")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        anim = QHBoxLayout()
        anim.addWidget(GlassLabel("Animated light ribbons", role="muted"))
        anim.addStretch()
        self.animation = GlassSwitch()
        self.animation.setChecked(animated)
        self.animation.toggled.connect(self.animationToggled.emit)
        anim.addWidget(self.animation)
        layout.addLayout(anim)

        blur = QHBoxLayout()
        blur.addWidget(GlassLabel("Backdrop blur", role="muted"))
        blur.addStretch()
        self.blur_slider = GlassSlider()
        self.blur_slider.setRange(0, 100)
        self.blur_slider.setValue(60)
        self.blur_slider.valueChanged.connect(self.blurChanged.emit)
        blur.addWidget(self.blur_slider)
        layout.addLayout(blur)

        preview = GlassLabel("PREVIEW", role="eyebrow")
        layout.addWidget(preview)
        bar = GlassProgressBar()
        bar.setValue(72)
        layout.addWidget(bar)
        root.addWidget(card)
        root.addStretch()
        self.set_current_theme(current_name)

    def _on_combo(self, index):
        name = self.combo.itemData(index)
        if name:
            self.themeSelected.emit(name)

    def set_current_theme(self, name):
        index = self.combo.findData(name)
        if index < 0:
            return
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(index)
        self.combo.blockSignals(False)
