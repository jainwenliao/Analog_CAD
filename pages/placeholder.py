#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Glass 'coming soon' page (replaces JwComingSoonPage)."""

from __future__ import annotations

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from core.icons import GlassIconProvider
from glass.theme import current_theme
from glass.widgets import GlassBadge, GlassFrame, GlassLabel, GlassWidget


class GlassComingSoon(GlassWidget):
    def __init__(self, heading="", icon_name="", parent=None):
        super().__init__(parent)
        t = current_theme()
        self._icon_name = icon_name
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_xl, t.space_xl, t.space_xl, t.space_xl)
        root.addStretch()

        card = GlassFrame()
        card.setFixedWidth(520)
        card.glass_tier = "modal"
        card.glass_glow = True
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_xl, t.space_xl, t.space_xl, t.space_xl)
        layout.setSpacing(t.space_md)
        layout.setAlignment(Qt.AlignHCenter)

        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        icon.setFixedSize(72, 72)
        t = current_theme()
        name = icon_name or "emoji-rocket"
        icon.setPixmap(GlassIconProvider.pixmap(
            name, GlassIconProvider.accent_for(name, t), 56))
        self._icon_label = icon
        layout.addWidget(icon, 0, Qt.AlignHCenter)

        badge = GlassBadge("COMING SOON", accent=True)
        badge.setFixedSize(140, 26)
        layout.addWidget(badge, 0, Qt.AlignHCenter)

        title = GlassLabel("%s is on the way" % (heading or "This module"), role="heading")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title, 0, Qt.AlignHCenter)
        body = GlassLabel(
            "This module is under development.\n"
            "It will be available in an upcoming release.", role="muted")
        body.setAlignment(Qt.AlignCenter)
        body.setWordWrap(True)
        layout.addWidget(body, 0, Qt.AlignHCenter)

        root.addWidget(card, 0, Qt.AlignHCenter)
        root.addStretch()

    def refresh_icons(self):
        t = current_theme()
        name = self._icon_name or "emoji-rocket"
        self._icon_label.setPixmap(
            GlassIconProvider.pixmap(name, GlassIconProvider.accent_for(name, t), 56)
        )
