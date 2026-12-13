#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Welcome page — liquid-droplet glass edition.

Follows the original AnalogCAD welcome screen (hero + workflow + module grid)
but keeps the lower half airy: instead of nine framed cards filling the whole
page, six compact droplet chips form a small quick-access cluster and the rest
of the surface is left as breathing glass.
"""

from __future__ import annotations

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.icons import GlassIconProvider
from glass.theme import current_theme
from glass.widgets import GlassButton, GlassFrame, GlassLabel


class _DropletChip(GlassFrame):
    """One compact liquid-droplet quick-access tile."""

    clicked = pyqtSignal(str)

    glass_tier = "droplet"
    glass_shadow = True
    ICON_SIZE = 26
    ICON_BOX = 38          # colour icon + quiet breathing room around it

    def __init__(self, key, icon_name, title, tooltip="", parent=None):
        super().__init__(parent)
        self.key = key
        self._icon_name = icon_name
        self.setObjectName("welcomeChip")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setFixedHeight(78)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(tooltip or title)
        self._build(title)

    def _build(self, title):
        t = current_theme()
        row = QHBoxLayout(self)
        # Symmetric horizontal gutters keep the icon and text optically centred
        # inside the droplet instead of leaning towards one rim.
        row.setContentsMargins(t.space_lg, t.space_md, t.space_lg, t.space_md)
        row.setSpacing(t.space_md + 2)

        icon = QLabel()
        icon.setFixedSize(self.ICON_BOX, self.ICON_BOX)
        icon.setAlignment(Qt.AlignCenter)
        self._icon = icon
        row.addWidget(icon, 0, Qt.AlignVCenter)

        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addStretch()
        name = GlassLabel(title, role="tile")
        name.setObjectName("welcomeChipTitle")
        texts.addWidget(name)
        hint = GlassLabel("Open module  \u2192", role="dim")
        texts.addWidget(hint)
        texts.addStretch()
        row.addLayout(texts, 1)
        self.refresh_icon()

    def refresh_icon(self):
        t = current_theme()
        hue = GlassIconProvider.accent_for(self._icon_name, t)
        self._icon.setPixmap(
            GlassIconProvider.pixmap(self._icon_name, hue, self.ICON_SIZE)
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)


class GlassWelcome(QWidget):
    """Welcome / landing page; every chip opens a section's first page."""

    openModuleRequested = pyqtSignal(str)
    themeRequested = pyqtSignal(str)

    WORKFLOW_ICON = 26
    WORKFLOW_ICON_BOX = 36

    # (section key, icon, title) — a curated cluster, not every module
    MODULES = [
        ("verify_rc", "verify-color", "Verify & RC"),
        ("schematic", "schematic-color", "Schematic"),
        ("layout", "layout-color", "Layout"),
        ("simulation", "simulation-color", "Simulation"),
        ("signoff", "signoff-color", "Signoff"),
        ("ai", "ai-color", "AI Assistant"),
    ]
    WORKFLOW = [
        ("schematic", "schematic-color", "Schematic"),
        ("layout", "layout-color", "Layout"),
        ("simulation", "simulation-color", "Simulation"),
        ("signoff", "signoff-color", "Signoff"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glass_welcome")
        self._chips = []
        self._workflow_icons = []
        self._hero_buttons = []
        self._grid = None
        self._columns = 0
        self._build()

    # ------------------------------------------------------------------
    def _build(self):
        t = current_theme()
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_xl, t.space_xl, t.space_xl, t.space_lg)
        root.setSpacing(t.space_xl)
        root.addWidget(self._hero())
        root.addLayout(self._quick_access())
        root.addStretch(1)
        root.addLayout(self._footer())
        # Paint every icon once at construction time. The workflow tiles live
        # inside the hero and used to stay blank until a theme switch happened.
        self.refresh_icons()

    def _hero(self):
        t = current_theme()
        hero = GlassFrame()
        hero.setObjectName("welcomeHero")
        hero.glass_tier = "droplet"
        hero.glass_shadow = True
        # Height follows the workflow panel's own content budget (eyebrow +
        # 2x tile + paddings), so no tile is ever clipped by the hero frame.
        hero.setFixedHeight(280)
        layout = QHBoxLayout(hero)
        layout.setContentsMargins(t.space_2xl, t.space_xl, t.space_xl, t.space_xl)
        layout.setSpacing(t.space_xl)

        left = QVBoxLayout()
        left.setSpacing(t.space_sm)
        left.addWidget(GlassLabel("ANALOG DESIGN WORKSPACE", role="eyebrow"),
                       0, Qt.AlignLeft)

        title = GlassLabel(
            "Welcome to Analog CAD\nYour analog design assistant", role="title")
        title.setObjectName("welcomeHeroTitle")
        title.setWordWrap(True)
        left.addWidget(title)

        quote = GlassLabel(
            "\u201cEfficiency is doing things right; effectiveness is doing "
            "the right things.\u201d", role="muted")
        quote.setWordWrap(True)
        left.addWidget(quote)
        left.addStretch()

        actions = QHBoxLayout()
        actions.setSpacing(t.space_sm)
        primary = GlassButton("Open Schematic", accent=True, arrow=True,
                              icon_name="schematic-color")
        primary.setFixedHeight(40)
        primary.clicked.connect(lambda: self.openModuleRequested.emit("schematic"))
        actions.addWidget(primary)
        ghost = GlassButton("Chat with AI", arrow=True, icon_name="ai-color")
        ghost.setFixedHeight(40)
        ghost.setIconSize(QSize(18, 18))
        self._hero_buttons.append((ghost, "ai-color"))
        ghost.clicked.connect(lambda: self.openModuleRequested.emit("ai_chat"))
        actions.addWidget(ghost)
        actions.addStretch()
        left.addLayout(actions)

        layout.addLayout(left, 1)
        layout.addWidget(self._workflow_panel())
        return hero

    def _workflow_panel(self):
        t = current_theme()
        panel = GlassFrame()
        panel.setObjectName("welcomeWorkflow")
        panel.glass_tier = "droplet"
        panel.setFixedWidth(268)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(t.space_lg, t.space_md, t.space_lg, t.space_md)
        layout.setSpacing(t.space_md + 2)

        layout.addWidget(GlassLabel("YOUR WORKFLOW", role="eyebrow"))
        grid = QGridLayout()
        grid.setSpacing(t.space_sm)
        for index, (key, icon_name, title) in enumerate(self.WORKFLOW):
            row, column = divmod(index, 2)
            grid.addWidget(self._workflow_tile(icon_name, title), row, column)
            grid.setColumnStretch(column, 1)
        layout.addLayout(grid)
        return panel

    def _workflow_tile(self, icon_name, title):
        t = current_theme()
        tile = GlassFrame()
        tile.setObjectName("welcomeWorkflowTile")
        tile.glass_tier = "droplet"
        tile.setMinimumHeight(84)
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(t.space_md, t.space_md, t.space_md, t.space_md)
        layout.setSpacing(t.space_sm)
        layout.addStretch()
        icon = QLabel()
        icon.setFixedSize(self.WORKFLOW_ICON_BOX, self.WORKFLOW_ICON_BOX)
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(GlassIconProvider.pixmap(
            icon_name, GlassIconProvider.accent_for(icon_name, t),
            self.WORKFLOW_ICON))
        layout.addWidget(icon, 0, Qt.AlignCenter)
        self._workflow_icons.append((icon, icon_name))
        caption = GlassLabel(title, role="caption")
        caption.setAlignment(Qt.AlignCenter)
        layout.addWidget(caption)
        layout.addStretch()
        return tile

    def _quick_access(self):
        t = current_theme()
        column = QVBoxLayout()
        column.setSpacing(t.space_md)
        head = QHBoxLayout()
        head.addWidget(GlassLabel("QUICK ACCESS", role="eyebrow"))
        head.addStretch()
        head.addWidget(GlassLabel("%d modules" % len(self.MODULES), role="dim"))
        column.addLayout(head)

        grid = QGridLayout()
        grid.setSpacing(t.space_md)
        self._grid = grid
        from core.workspace import pages_for_section
        for section_key, icon_name, title in self.MODULES:
            pages = pages_for_section(section_key)
            target = pages[0].key if pages else section_key
            chip = _DropletChip(target, icon_name, title, "Open %s" % title, self)
            chip.clicked.connect(self.openModuleRequested.emit)
            self._chips.append(chip)
        self._reflow(self._column_count())
        column.addLayout(grid)
        return column

    def _column_count(self):
        t = current_theme()
        available = max(1, self.width() - 2 * t.space_xl)
        step = 250 + t.space_md
        return max(1, min(3, int((available + t.space_md) // step)))

    def _reflow(self, columns):
        if columns == self._columns or self._grid is None:
            return
        self._columns = columns
        for chip in self._chips:
            self._grid.removeWidget(chip)
        for index, chip in enumerate(self._chips):
            self._grid.addWidget(chip, index // columns, index % columns)
        for column in range(columns):
            self._grid.setColumnStretch(column, 1)
        self._grid.invalidate()
        self._grid.activate()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reflow(self._column_count())

    def _footer(self):
        t = current_theme()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(t.space_md)
        row.addWidget(GlassLabel("Analog CAD  \u00b7  Version 0.3.0", role="dim"))
        row.addStretch()
        row.addWidget(GlassLabel("Linux / PyQt5", role="dim"))
        return row

    def refresh_icons(self):
        t = current_theme()
        for chip in self._chips:
            chip.refresh_icon()
        for icon, name in self._workflow_icons:
            icon.setPixmap(GlassIconProvider.pixmap(
                name, GlassIconProvider.accent_for(name, t), self.WORKFLOW_ICON))
        for button, name in self._hero_buttons:
            button.setIcon(GlassIconProvider.load(
                name, GlassIconProvider.accent_for(name, t), 18))
        self.update()
