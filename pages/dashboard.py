#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The merged main surface: a liquid-glass component gallery + real dashboard.

Layout keeps the two-column rhythm of the reference art (primary/secondary
actions, a row of icon buttons, search, a status card, a segmented filter, a
"recent" list and a CTA card) but the copy is real workspace copy instead of
the French placeholder set, and the three floating style chips are gone - the
only style control lives in the title bar.

Colour is intentionally quiet here: one accent (the primary action), neutral
glass cards, and semantic colours reserved for the status tiles.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.icons import GlassIconProvider
from glass.theme import current_theme
from glass.widgets import (
    GlassBadge,
    GlassButton,
    GlassCube,
    GlassFrame,
    GlassIconButton,
    GlassLabel,
    GlassProgressBar,
    GlassSearchBox,
    GlassSegmentedBar,
    GlassWidget,
)


class _ProjectRow(GlassWidget):
    """Clickable glass list row (keeps Qt event semantics, no monkey patching)."""
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


class GlassDashboard(QWidget):
    """Main page; the window title bar is embedded in the same glass surface."""

    openModuleRequested = pyqtSignal(str)
    themeRequested = pyqtSignal(str)
    searchRequested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glass_dashboard")
        self._icon_refs = []
        self._build()

    # ------------------------------------------------------------------
    def _build(self):
        t = current_theme()
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_xl, t.space_lg, t.space_xl, t.space_md)
        root.setSpacing(t.space_lg)

        root.addLayout(self._hero())
        columns = QHBoxLayout()
        columns.setSpacing(t.space_lg)
        columns.addLayout(self._left_column(), 44)
        columns.addLayout(self._right_column(), 56)
        root.addLayout(columns, 1)
        root.addLayout(self._footer())

    def _hero(self):
        row = QHBoxLayout()
        row.setSpacing(current_theme().space_md)
        left = QVBoxLayout()
        left.setSpacing(2)
        eyebrow = GlassLabel("WORKSPACE  ·  VERIFY / LAYOUT / SIMULATE", role="eyebrow")
        eyebrow.setObjectName("dashboardEyebrow")
        left.addWidget(eyebrow)
        title = GlassLabel("Design workspace", role="title")
        title.setObjectName("dashboardTitle")
        left.addWidget(title)
        sub = GlassLabel("One surface for extraction, checks and handoff.", role="muted")
        left.addWidget(sub)
        row.addLayout(left, 1)

        stamp = GlassLabel("Session  12 Dec 2026", role="dim")
        row.addWidget(stamp, 0, Qt.AlignBottom)
        return row

    # ------------------------------------------------------------------
    def _left_column(self):
        t = current_theme()
        column = QVBoxLayout()
        column.setSpacing(t.space_md)

        primary = GlassButton("Open PEX run", accent=True, arrow=True)
        primary.setFixedHeight(44)
        primary.clicked.connect(lambda: self.openModuleRequested.emit("pex"))
        column.addWidget(primary)

        secondary = GlassButton("Flow monitor", arrow=True)
        secondary.setFixedHeight(44)
        secondary.clicked.connect(lambda: self.openModuleRequested.emit("flow_monitor"))
        column.addWidget(secondary)

        icons = QHBoxLayout()
        icons.setSpacing(t.space_sm)
        for icon_name, tooltip, module in (
            ("wand-color", "New design", "schematic"),
            ("signoff-checks-color", "Signoff checks", "signoff"),
            ("simulation-color", "Simulation runs", "simulation"),
            ("send", "AI assistant", "ai_chat"),
        ):
            button = GlassIconButton(icon_name, size=40, tooltip=tooltip)
            button.clicked.connect(
                lambda _c=False, key=module: self.openModuleRequested.emit(key)
            )
            icons.addWidget(button)
        icons.addStretch()
        column.addLayout(icons)

        column.addWidget(self._status_card())
        column.addWidget(self._checks_card())

        segmented = GlassSegmentedBar(["All", "Running", "Done", "Archived"])
        segmented.itemSelected.connect(lambda i, label: self._on_segment(i, label))
        self.segmented = segmented
        column.addWidget(segmented)

        column.addLayout(self._queue_row())
        column.addWidget(self._actions_card())
        column.addStretch()
        return column

    def _actions_card(self):
        """Fills the space under the queue with the three things a designer
        would tick off next - the card grid stays balanced at 1440x900."""
        t = current_theme()
        card = GlassFrame()
        card.setObjectName("actionsCard")
        card.glass_tier = "card"
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_md, t.space_md, t.space_md, t.space_md)
        layout.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(GlassLabel("Next actions", role="heading"))
        head.addStretch()
        head.addWidget(GlassBadge("3"))
        layout.addLayout(head)
        for label, tag in (("Run EM / IR on adc_driver", "todo"),
                           ("Waive 2 DRC on opamp_2st", "review"),
                           ("Export GDSII for ldo_core", "queued")):
            row = QHBoxLayout()
            row.setSpacing(8)
            dot = GlassLabel("·", role="dim")
            dot.setFixedWidth(8)
            row.addWidget(dot)
            row.addWidget(GlassLabel(label, role="muted"), 1)
            row.addWidget(GlassLabel(tag, role="dim"))
            layout.addLayout(row)
        return card

    def _status_card(self):
        t = current_theme()
        card = GlassFrame()
        card.setObjectName("statusCard")
        card.glass_tier = "card"
        card.setMinimumHeight(104)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_md, t.space_md, t.space_md, t.space_md)
        layout.setSpacing(t.space_sm)
        head = QHBoxLayout()
        head.addWidget(GlassLabel("Workspace health", role="heading"))
        head.addStretch()
        head.addWidget(GlassBadge("CLEAN", accent=True))
        layout.addLayout(head)

        grid = QGridLayout()
        grid.setSpacing(t.space_sm)
        metrics = [
            ("12.4k", "Netlist"),
            ("0", "DRC errors"),
            ("6", "Queued"),
            ("99.2%", "Uptime"),
        ]
        for index, (value, caption) in enumerate(metrics):
            tile = QWidget()
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(0, 2, 0, 0)
            tile_layout.setSpacing(1)
            value_label = GlassLabel(value, role="kpi")
            value_label.setAlignment(Qt.AlignLeft)
            caption_label = GlassLabel(caption, role="dim")
            caption_label.setAlignment(Qt.AlignLeft)
            tile_layout.addWidget(value_label)
            tile_layout.addWidget(caption_label)
            grid.addWidget(tile, 0, index)
        layout.addLayout(grid)
        return card

    def _checks_card(self):
        t = current_theme()
        card = GlassFrame()
        card.setObjectName("checksCard")
        card.glass_tier = "card"
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_md, t.space_md, t.space_md, t.space_md)
        layout.setSpacing(8)

        head = QHBoxLayout()
        head.addWidget(GlassLabel("Signoff readiness", role="heading"))
        head.addStretch()
        head.addWidget(GlassBadge("2 / 3"))
        layout.addLayout(head)

        for label, value in (("DRC", 100), ("LVS", 100), ("EM / IR", 64)):
            row = QHBoxLayout()
            row.setSpacing(8)
            name = GlassLabel(label, role="dim")
            name.setFixedWidth(48)
            row.addWidget(name)
            bar = GlassProgressBar()
            bar.setRange(0, 100)
            bar.setValue(value)
            row.addWidget(bar, 1)
            pct = GlassLabel("%d%%" % value, role="dim")
            pct.setFixedWidth(34)
            pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(pct)
            layout.addLayout(row)
        return card

    def _queue_row(self):
        row = QVBoxLayout()
        row.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(GlassLabel("Job queue", role="muted"))
        head.addStretch()
        head.addWidget(GlassLabel("6 running  ·  46%", role="dim"))
        row.addLayout(head)
        bar = GlassProgressBar()
        bar.setRange(0, 100)
        bar.setValue(46)
        row.addWidget(bar)
        return row

    def _on_segment(self, index, label):
        self.searchRequested.emit("filter: %s" % label)

    # ------------------------------------------------------------------
    def _right_column(self):
        t = current_theme()
        column = QVBoxLayout()
        column.setSpacing(t.space_lg)
        column.addWidget(self._recent_card(), 58)
        column.addWidget(self._cta_card(), 42)
        return column

    def _recent_card(self):
        t = current_theme()
        card = GlassFrame()
        card.setObjectName("recentCard")
        card.glass_tier = "card"
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_lg, t.space_md, t.space_lg, t.space_md)
        layout.setSpacing(t.space_sm)

        header = QHBoxLayout()
        header.addWidget(GlassLabel("Recent runs", role="heading"))
        header.addStretch()
        more = GlassButton("View all", pill=True, arrow=True)
        more.setFixedHeight(26)
        more.setMinimumWidth(96)
        more.setStyleSheet("font-size: 10px; background: transparent;")
        more.clicked.connect(lambda: self.openModuleRequested.emit("flow_monitor"))
        header.addWidget(more)
        layout.addLayout(header)

        projects = [
            ("pex-color", "pex_top_metal", "PEX  ·  corner ss", "12 min", "flow_monitor"),
            ("circuit-color", "ldo_core", "LVS  ·  corner typ", "38 min", "flow_monitor"),
            ("simulation-color", "adc_driver", "PEX  ·  corner ff", "1 h 04", "flow_monitor"),
            ("verify-color", "pll_divider", "LVS  ·  corner ff", "2 h 11", "signoff"),
            ("signoff-color", "opamp_2st", "DRC  ·  clean", "3 h 26", "signoff"),
        ]
        for icon_name, title, subtitle, date, module in projects:
            layout.addWidget(self._project_row(icon_name, title, subtitle, date, module))
        layout.addStretch()
        return card

    def _project_row(self, icon_name, title, subtitle, date, module):
        row = _ProjectRow()
        row.setObjectName("projectRow")
        row.setCursor(Qt.PointingHandCursor)
        row.setFixedHeight(50)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(10)
        icon = QLabel()
        icon.setFixedSize(28, 28)
        icon.setPixmap(GlassIconProvider.pixmap(icon_name, current_theme().accent_a, 24))
        self._icon_refs.append((icon, icon_name, 24))
        layout.addWidget(icon)
        text = QVBoxLayout()
        text.setSpacing(0)
        text.addWidget(GlassLabel(title, role="muted"))
        text.addWidget(GlassLabel(subtitle, role="dim"))
        layout.addLayout(text, 1)
        layout.addWidget(GlassLabel(date, role="dim"))
        row.clicked.connect(lambda key=module: self.openModuleRequested.emit(key))
        return row

    def _cta_card(self):
        t = current_theme()
        card = GlassFrame()
        card.setObjectName("ctaCard")
        card.glass_tier = "card"
        layout = QVBoxLayout(card)
        layout.setContentsMargins(t.space_xl, t.space_lg, t.space_lg, t.space_lg)
        layout.setSpacing(t.space_sm)
        title = GlassLabel("Clean handoff,\nfewer surprises.", role="title")
        title.setObjectName("ctaTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(GlassLabel("Three blocks are ready to sign off.", role="muted"))

        for label, value in (("PEX  ·  pex_top_metal", "ready"),
                             ("LVS  ·  ldo_core", "ready"),
                             ("EM / IR  ·  adc_driver", "64%")):
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(GlassLabel(label, role="dim"), 1)
            row.addWidget(GlassLabel(value, role="dim"))
            layout.addLayout(row)

        layout.addSpacing(t.space_md)
        rule = QFrame()
        rule.setFixedHeight(1)
        rule.setStyleSheet("background: %s;" % t.rim_soft)
        layout.addWidget(rule)
        layout.addWidget(GlassLabel("Checks re-run on every PEX export.",
                                    role="dim"))

        bottom = QHBoxLayout()
        bottom.setSpacing(t.space_md)
        apply = GlassButton("Open signoff", accent=True, arrow=True)
        apply.setFixedHeight(34)
        apply.clicked.connect(lambda: self.openModuleRequested.emit("signoff"))
        bottom.addWidget(apply, 0, Qt.AlignBottom)
        bottom.addStretch()
        cube = GlassCube(size=88)
        bottom.addWidget(cube, 0, Qt.AlignBottom | Qt.AlignRight)
        layout.addLayout(bottom, 1)
        return card

    # ------------------------------------------------------------------
    def _footer(self):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(GlassLabel("Analog CAD  ·  Liquid Glass 0.3.0", role="dim"))
        row.addStretch()
        row.addWidget(GlassLabel("Linux / PyQt5  ·  3 styles", role="dim"))
        return row

    def refresh_icons(self):
        """Reload tinted monochrome icons after a theme switch."""
        colour = current_theme().text_muted
        for label, icon_name, size in self._icon_refs:
            label.setPixmap(GlassIconProvider.pixmap(icon_name, colour, size))
        if hasattr(self, "segmented"):
            self.segmented._sync_labels()
        self.update()