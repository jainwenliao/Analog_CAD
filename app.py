#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Analog CAD — application entry point (PyQt5, Linux only).

Structure follows AnalogCAD/analogCAD.py: an application controller class
(:class:`AnalogCadApp`) plus :func:`runGUI` which either owns the QApplication
event loop or attaches to an existing one. The latter matters because Analog
CAD can be embedded inside another PyQt application — in that case we must not
start a second event loop nor touch the host application's global style,
font or stylesheet.

Usage::

    python app.py                     # start with the saved style
    python app.py --style paper       # Paper / 云白 (default)
    python app.py --style mint        # Mint / 淡绿 (gradient)
    python app.py --style ocean       # Ocean / 晴空蓝 (Apple Liquid Glass)
    python app.py --style lilac       # Lilac / 淡紫 (gradient)
    python app.py --style candy       # Candy / 棉花糖 (gradient)
    python app.py --style sakura      # Sakura / 樱花奶油 (gradient)
    python app.py --style sage        # Sage / 鼠尾草 (2026 palette)
    python app.py --style slate       # Slate / 雾霭蓝 (2026 palette)
    python app.py --style lagoon      # Lagoon / 湖青薄荷 (2026 palette)
    python app.py --style clay        # Clay / 陶土暖砂 (2026 palette)
    python app.py --style graphite    # Graphite / 石墨
    python app.py --style mocha       # Mocha / 深焙摩卡 (warm dark)
    python app.py --no-animation      # static light ribbons
    python app.py --selftest          # offscreen smoke test

Embedding (host already created a QApplication)::

    from app import LiquidGlassWindow
    from glass.theme import GlassThemeManager
    manager = GlassThemeManager()       # scoped, never touches the host app
    window = LiquidGlassWindow(theme_manager=manager)
    window.show()

Running ``runGUI()`` from this file has the same effect: it detects the host
QApplication and returns the controller without starting a second event loop.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Make sure the project root is importable when launched from anywhere.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, pyqtSignal  # noqa: E402
from PyQt5.QtGui import (  # noqa: E402
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (  # noqa: E402
    QActionGroup,
    QApplication,
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from core.icons import GlassIconProvider  # noqa: E402
from core.process import GlassProcessManager  # noqa: E402
from core.settings import GlassSettingsStore  # noqa: E402
from core.workspace import PAGES, SECTIONS, PAGE_BY_KEY, pages_for_section  # noqa: E402
from glass.background import LiquidBackdrop  # noqa: E402
from glass.base import GlassMixin  # noqa: E402
from glass.painter import rounded_path, to_qcolor  # noqa: E402
from glass.theme import (  # noqa: E402
    THEMES,
    THEME_ORDER,
    GlassThemeManager,
    current_theme,
    preferred_font_family,
)
from glass.widgets import (  # noqa: E402
    GlassButton,
    GlassFrame,
    GlassIconButton,
    GlassLabel,
    GlassMenu,
    GlassMessageBox,
    GlassNavChild,
    GlassNavDroplet,
    GlassNavSectionHeader,
    GlassScrollArea,
    GlassSplitter,
    GlassStackedWidget,
    GlassWidget,
)
from pages.chat import GlassChatPage  # noqa: E402
from pages.monitor import TaskMonitorPage  # noqa: E402
from vir.pv.pex import PexPage  # noqa: E402
from pages.placeholder import GlassComingSoon  # noqa: E402
from pages.settings import GlassSettingsPage  # noqa: E402
from pages.welcome import GlassWelcome  # noqa: E402



# ---------------------------------------------------------------------------
# Title bar: a row in the main glass sheet, not a separate page
# ---------------------------------------------------------------------------

def _brand_fonts():
    """Pick two really installed families for the wordmark (Qt draws nothing
    for a missing family). A serif italic for "Analog" and a geometric display
    face for "CAD" give the title an editorial, hand-set feel."""
    try:
        available = set(QFontDatabase().families())
    except Exception:
        available = set()
    serif = next((f for f in ("Bitstream Charter", "P052 [urw]", "URW Bookman [urw]",
                              "Noto Serif CJK SC", "DejaVu Serif", "Liberation Serif")
                  if f in available), "serif")
    display = next((f for f in ("Montserrat Alternates SemiBold", "Montserrat SemiBold",
                                "Montserrat Medium", "Montserrat", "DejaVu Sans")
                    if f in available), "sans-serif")
    return serif, display


def _brand_variant_fonts():
    """Families for the two alternative wordmark styles (also installed only)."""
    try:
        available = set(QFontDatabase().families())
    except Exception:
        available = set()
    script = next((f for f in ("Z003 [urw]", "Z003 [UKWN]", "P052 [urw]",
                               "Bitstream Charter", "DejaVu Serif")
                   if f in available), "serif")
    tracked = next((f for f in ("Montserrat Medium", "Montserrat", "DejaVu Sans")
                    if f in available), "sans-serif")
    tracked_strong = next((f for f in ("Montserrat SemiBold",
                                       "Montserrat Alternates SemiBold",
                                       "Montserrat", "DejaVu Sans")
                           if f in available), "sans-serif")
    return script, tracked, tracked_strong


class GlassBrandTitle(QWidget):
    """Art-lettered "Analog CAD" wordmark, painted in the theme accent.

    Three layout styles share one contract: only the ink is tinted (same
    accent as the mountain app icon), no plate / outline / border. ``VARIANT``
    selects the lettering:

    * ``mixed``   - serif italic "Analog" + tracked geometric "CAD"
    * ``tracked`` - all-caps geometric, wide tracking, weight contrast
    * ``script``  - flowing chancery calligraphy, mixed sizes (selected)
    """

    VARIANT = "script"
    HEIGHT = 26
    GAP = 6

    def __init__(self, parent=None, variant=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setFixedHeight(self.HEIGHT)
        self.variant = variant or self.VARIANT
        self._serif, self._display = _brand_fonts()
        self._script, self._tracked, self._tracked_strong = _brand_variant_fonts()

    def _fonts(self):
        serif = QFont(self._serif)
        serif.setPixelSize(19)
        serif.setItalic(True)
        serif.setWeight(QFont.DemiBold)
        display = QFont(self._display)
        display.setPixelSize(15)
        display.setWeight(QFont.DemiBold)
        display.setLetterSpacing(QFont.AbsoluteSpacing, 1.8)
        return serif, display

    def _runs(self):
        """[(text, font, gap_after), ...] - shared by sizing and painting."""
        if self.variant == "tracked":
            a = QFont(self._tracked)
            a.setPixelSize(15)
            a.setWeight(QFont.Medium)
            a.setLetterSpacing(QFont.AbsoluteSpacing, 3.0)
            c = QFont(self._tracked_strong)
            c.setPixelSize(15)
            c.setWeight(QFont.DemiBold)
            c.setLetterSpacing(QFont.AbsoluteSpacing, 3.0)
            return [("ANALOG", a, 10.0), ("CAD", c, 0.0)]
        if self.variant == "script":
            a = QFont(self._script)
            a.setPixelSize(21)
            c = QFont(self._script)
            c.setPixelSize(16)
            c.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
            return [("Analog", a, self.GAP), ("CAD", c, 0.0)]
        serif, display = self._fonts()
        return [("Analog", serif, self.GAP), ("CAD", display, 0.0)]

    def sizeHint(self):
        width = sum(QFontMetricsF(font).horizontalAdvance(text) + gap
                    for text, font, gap in self._runs())
        return QSize(int(width) + 2, self.HEIGHT)

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setPen(to_qcolor(t.accent_a))
        x = 0.0
        for text, font, gap in self._runs():
            fm = QFontMetricsF(font)
            p.setFont(font)
            baseline = (self.height() - fm.height()) / 2.0 + fm.ascent()
            p.drawText(int(x), int(baseline), text)
            x += fm.horizontalAdvance(text) + gap
        p.end()


class GlassTitleBar(GlassWidget):
    """Embedded title bar. Handles dragging / double-click / corner resize."""

    themeRequested = pyqtSignal(str)

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window_ref = window
        self.setObjectName("glass_title_bar")
        self.setFixedHeight(54)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_Hover, True)
        self._drag = False
        self._resizing = False
        self._drag_pos = QPoint()
        self._start_pos = QPoint()
        self._start_geometry = None
        self._build()

    def _build(self):
        t = current_theme(self)
        row = QHBoxLayout(self)
        row.setContentsMargins(18, 4, 12, 4)
        row.setSpacing(10)

        logo = QLabel()
        logo.setFixedSize(32, 32)
        logo.setPixmap(GlassIconProvider.app_icon(t).pixmap(32, 32))
        logo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._logo = logo
        row.addWidget(logo)

        texts = QVBoxLayout()
        texts.setSpacing(0)
        self._title = GlassBrandTitle()
        texts.addWidget(self._title)
        row.addLayout(texts)
        row.addStretch()

        # A single style-switcher control: it opens the flavour menu and never
        # navigates to the settings page.
        style = GlassButton(t.display_name, pill=True, icon_name="palette", arrow=True)
        style.setFixedHeight(28)
        style.setMinimumWidth(148)
        style.setStyleSheet("font-size: 11px; background: transparent;")
        style.setToolTip("Switch interface style  ·  %d pastel + dark glass flavours"
                         % len(THEME_ORDER))
        style.clicked.connect(self._show_theme_menu)
        self._style_button = style
        row.addWidget(style, 0, Qt.AlignVCenter)

        for icon_name, tooltip, handler in (
            ("window-min", "Minimize", self.window_ref.showMinimized),
            ("window-max", "Maximize", self.toggle_maximize),
            ("window-close", "Close", self.window_ref.close),
        ):
            button = GlassIconButton(icon_name, size=26, tooltip=tooltip)
            button.clicked.connect(handler)
            row.addWidget(button)
        self._control_icons = [
            (b._icon_name, b) for b in self.findChildren(GlassIconButton)
            if b._icon_name in ("window-min", "window-max", "window-close")
        ]

    def refresh_icons(self):
        t = current_theme(self)
        self._logo.setPixmap(GlassIconProvider.app_icon(t).pixmap(32, 32))
        self._title.update()          # wordmark ink follows the icon's accent
        self._style_button.setText(t.display_name)
        self._style_button.setIcon(GlassIconProvider.load("palette", t.accent_a, 16))
        self._style_button.setToolTip(
            "Switch interface style  ·  %d pastel + dark glass flavours"
            % len(THEME_ORDER))
        for icon_name, button in self._control_icons:
            button.setIcon(GlassIconProvider.load(icon_name, t.text, int(button.width() * 0.44)))
        self.update()

    def _show_theme_menu(self):
        """Style switcher: only changes this window's scoped theme."""
        menu = GlassMenu("Interface style", self)
        group = QActionGroup(menu)
        group.setExclusive(True)
        active = current_theme().name
        for index, name in enumerate(THEME_ORDER):
            if index and THEMES[name].dark != THEMES[THEME_ORDER[index - 1]].dark:
                menu.addSeparator()        # pastel flavours above, dark ones below
            action = menu.addAction(THEMES[name].display_name)
            action.setCheckable(True)
            action.setChecked(name == active)
            action.setData(name)
            group.addAction(action)
            action.triggered.connect(
                lambda _checked=False, n=name: self.themeRequested.emit(n))
        anchor = self._style_button
        menu.exec_(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def toggle_maximize(self):
        if self.window_ref.isMaximized():
            self.window_ref.showNormal()
        else:
            self.window_ref.showMaximized()
        self.refresh_icons()

    def paintEvent(self, event):
        # No glass of its own: title bar and main page share the shell material.
        # Only a hairline separates the two regions of the same surface.
        t = current_theme()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        line = QPen(to_qcolor(t.rim_soft, 0.9), 1.0)
        p.setPen(line)
        p.drawLine(18, self.height() - 1, self.width() - 18, self.height() - 1)
        p.end()

    # -- frameless window interaction --------------------------------------
    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        if QRect(0, 0, 14, 14).contains(event.pos()):
            self._resizing = True
            self._start_pos = event.globalPos()
            self._start_geometry = self.window_ref.geometry()
        else:
            self._drag = True
            self._drag_pos = event.globalPos() - self.window_ref.frameGeometry().topLeft()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._resizing and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._start_pos
            g = self._start_geometry
            self.window_ref.setGeometry(
                g.x() + delta.x(), g.y() + delta.y(),
                max(720, g.width() - delta.x()), max(560, g.height() - delta.y()))
            event.accept()
        elif self._drag and event.buttons() == Qt.LeftButton:
            self.window_ref.move(event.globalPos() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = False
        self._resizing = False
        event.accept()

    def mouseDoubleClickEvent(self, event):
        self.toggle_maximize()
        event.accept()


# ---------------------------------------------------------------------------
# Navigation rail (glass, embedded in the shell)
# ---------------------------------------------------------------------------

class GlassSection(QWidget):
    """Accordion group: header row + indented child rows."""

    expandChanged = pyqtSignal(bool)

    def __init__(self, key, title, icon_name="", parent=None):
        super().__init__(parent)
        self.key = key
        self._buttons = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)
        self.header = GlassNavSectionHeader(title, icon_name, self)
        self.header.clicked.connect(self._on_header)
        layout.addWidget(self.header)
        self.body = QWidget(self)
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(6, 1, 0, 4)
        self.body_layout.setSpacing(1)
        layout.addWidget(self.body)
        self.body.setVisible(False)

    def _on_header(self):
        self.set_expanded(not self.body.isVisible(), notify=True)

    def add(self, button):
        button.set_indent(14)
        self._buttons.append(button)
        self.body_layout.addWidget(button)
        self.header.set_count(len(self._buttons))

    def first_key(self):
        return self._buttons[0].key if self._buttons else None

    def set_expanded(self, value, notify=True):
        value = bool(value)
        if self.body.isVisible() == value:
            self.header.setChecked(value)
            return
        self._expanded = value
        self.body.setVisible(value)
        self.header.setChecked(value)
        if notify:
            self.expandChanged.emit(value)

    def contains(self, key):
        return any(b.key == key for b in self._buttons)

    def refresh_icons(self):
        self.header.refresh_icon()
        for button in self._buttons:
            button.refresh_icon()


class GlassNavBar(GlassWidget):
    """Left rail: uniform-width droplets, each with one foldable child row.

    Every main button has the same width and a chevron that folds a single
    child item in and out. All children start collapsed; expanding one folds
    the others back. The Setting item is pinned to the very bottom.
    """

    pageRequested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        t = current_theme()
        self.item_width = t.nav_width - 2 * t.space_md
        # resizable through the splitter handle (not fixed): the droplet rows
        # follow the rail width in resizeEvent so they always stay equal.
        self.setMinimumWidth(200)
        self.setMaximumWidth(460)
        self._sections = {}          # kept for the old accordion helpers
        self._buttons = {}           # main key -> GlassNavDroplet
        self._children = {}          # main key -> GlassNavChild
        self._members = {}           # main key -> page keys it represents
        self._expanded = None
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_md, t.space_sm, t.space_md, t.space_sm)
        root.setSpacing(t.space_sm)

        head = QHBoxLayout()
        head.setContentsMargins(6, 4, 0, 0)
        head.addWidget(GlassLabel("MODULES", role="eyebrow"))
        head.addStretch()
        root.addLayout(head)

        self.scroll = GlassScrollArea()
        body = GlassWidget()
        self.body_widget = body
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(6)
        self.body_layout.setAlignment(Qt.AlignTop)
        self.body_layout.addStretch(1)
        self.scroll.setWidget(body)
        root.addWidget(self.scroll, 1)

        # pinned outside the scroll area so Setting always sits at the bottom
        self.bottom = QWidget(self)
        self.bottom_layout = QVBoxLayout(self.bottom)
        self.bottom_layout.setContentsMargins(0, 0, 0, 0)
        self.bottom_layout.setSpacing(6)
        root.addWidget(self.bottom)

    def add_item(self, key, title, icon_name="", tooltip="", members=(),
                 child=None, pinned=False):
        """Add one main item. ``child`` is (key, title, icon) for its child row."""
        host = self.bottom if pinned else self.body_widget
        layout = self.bottom_layout if pinned else self.body_layout
        button = GlassNavDroplet(key, title, icon_name, host, self.item_width,
                                foldable=child is not None)
        button.setToolTip(tooltip or title)
        self._buttons[key] = button
        self._members[key] = tuple(members)
        self._group.addButton(button)
        button.clicked.connect(lambda _c=False, k=key: self._on_main_clicked(k))
        self._insert(layout, button, pinned)

        if child is not None:
            child_key, child_title, child_icon = child
            child_button = GlassNavChild(child_key, child_title, child_icon,
                                         host, self.item_width)
            child_button.setToolTip("Open %s" % child_title)
            child_button.setVisible(False)      # folded by default
            child_button.clicked.connect(
                lambda _c=False, k=child_key: self.pageRequested.emit(k))
            self._children[key] = child_button
            self._insert(layout, child_button, pinned)
        return button

    @staticmethod
    def _insert(layout, widget, pinned):
        if pinned:
            layout.addWidget(widget)
        else:
            # insert before the trailing stretch so items stay at the top
            layout.insertWidget(layout.count() - 1, widget)

    def _on_main_clicked(self, key):
        # Foldable main items only toggle their child row. Opening a page is
        # exclusively the child item's job (it emits pageRequested itself),
        # so the expand handler must not be wired to any page-open callback.
        if key not in self._children:
            self.pageRequested.emit(key)   # childless items open their own page
            return
        self._set_expanded(None if self._expanded == key else key)

    def _set_expanded(self, key):
        self._expanded = key
        for main_key, child in self._children.items():
            child.setVisible(main_key == key)
        for main_key, button in self._buttons.items():
            button.set_expanded(main_key == key)
        self.body_layout.invalidate()
        self.body_layout.activate()
        self.bottom_layout.invalidate()
        self.bottom_layout.activate()

    # -- compatibility shims for the removed accordion ---------------------
    def add_section(self, key, title, icon_name=""):
        return None

    def add_button(self, key, title, icon_name="", tooltip="", parent_widget=None):
        return self.add_item(key, title, icon_name, tooltip)

    def section(self, key):
        return self._sections.get(key)

    def collapse_all(self):
        self._set_expanded(None)

    def set_current(self, key):
        # a sub-page key resolves back to the main item that represents it
        main = key if key in self._buttons else None
        if main is None:
            for main_key, members in self._members.items():
                if key in members:
                    main = main_key
                    break
        self._group.setExclusive(False)
        for name, button in self._buttons.items():
            button.setChecked(name == main)
            button.refresh_icon()
        self._group.setExclusive(True)
        for child in self._children.values():
            child.set_active(child.key == key)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        t = current_theme()
        width = max(120, self.width() - 2 * t.space_md)
        if width != self.item_width:
            self.item_width = width
            for button in self._buttons.values():
                button.setFixedWidth(width)
            for child in self._children.values():
                child.setFixedWidth(width)

    def refresh_icons(self):
        for button in self._buttons.values():
            button.refresh_icon()
        for child in self._children.values():
            child.refresh_icon()
        self.update()


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------

class GlassResizeGrip(GlassLabel):
    """The bottom-right ↘ grip that really resizes the frameless main window.

    The window's own mousePressEvent also has a corner-resize region, but that
    event never reaches the window when a child widget sits on top of it, so
    the visible grip needs its own drag logic.
    """

    def __init__(self, window, parent=None):
        super().__init__("↘", parent, role="dim")
        self._window = window
        self._start_pos = QPoint()
        self._start_geometry = None
        self.setFixedSize(22, 22)
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.SizeFDiagCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setToolTip("Drag to resize the window")
        self.setStyleSheet("font-size: 14px; font-weight: 700; background: transparent;")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._start_pos = event.globalPos()
            self._start_geometry = self._window.geometry()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._start_geometry is not None and event.buttons() == Qt.LeftButton:
            delta = event.globalPos() - self._start_pos
            g = self._start_geometry
            self._window.resize(
                max(self._window.minimumWidth(), g.width() + delta.x()),
                max(self._window.minimumHeight(), g.height() + delta.y()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._start_geometry = None
        event.accept()


class LiquidGlassWindow(GlassMixin, QWidget):
    """Frameless, translucent, single-surface main window (Linux/X11|Wayland)."""

    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, ws=None, settings=None, theme_manager=None, theme=None):
        super().__init__()
        self.ws = ws
        self.settings = settings or GlassSettingsStore()
        self.processes = GlassProcessManager()
        self._cleanup_started = False
        self._pages = {}
        self._current_key = None
        self._resizing = False
        self._resize_start = QPoint()
        self._resize_geometry = None

        self.theme_manager = theme_manager or GlassThemeManager(QApplication.instance())
        # Scope the manager to THIS window: QSS / theme properties never leak
        # onto QApplication, so embedding in another PyQt app is side-effect free.
        self.theme_manager.attach(self)
        self.theme_manager.apply(theme or self.settings.get_theme(), notify=False)

        self.setWindowTitle("Analog CAD")
        # The OS / taskbar mark uses the same mountain glyph as the title bar.
        self.setWindowIcon(GlassIconProvider.app_icon(current_theme(self)))
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(1180, 900)
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.center().x() - 590, geo.center().y() - 450)
        self.setMinimumSize(900, 620)
        self.setMouseTracking(True)
        self._build()

    def _build(self):
        # GlassMixin draws nothing here (tier is transparent): the backdrop
        # paints the world and the shell paints the single glass surface.
        # No margin: the sheet is square and full-bleed.
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.backdrop = LiquidBackdrop(self, animated=self.settings.animated)
        self.backdrop.lower()  # painted world, stretched manually in resizeEvent

        self.shell = GlassShell(self)
        layout.addWidget(self.shell, 1)

        self.title_bar = GlassTitleBar(self, self.shell)
        self.shell.layout().insertWidget(0, self.title_bar)
        self.title_bar.themeRequested.connect(self.apply_theme)

        # The top-level menu bar (File / Edit / View / Tools / Help) was
        # removed: all navigation now lives in the droplet rail on the left.
        self.menu_bar = None

        self.splitter = GlassSplitter(Qt.Horizontal, self.shell)
        self.nav = GlassNavBar(self.splitter)
        self.stack = GlassStackedWidget(self.splitter)
        self.splitter.addWidget(self.nav)
        self.splitter.addWidget(self.stack)
        self.splitter.setSizes([current_theme().nav_width, 900])
        # the handle is a real draggable slider: only the page side stretches
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.shell.layout().addWidget(self.splitter, 1)

        self.status_row = GlassWidget(self.shell)
        self.status_row.setFixedHeight(28)
        status = QHBoxLayout(self.status_row)
        status.setContentsMargins(18, 0, 14, 0)
        self.status_label = GlassLabel("Ready", role="dim")
        status.addWidget(self.status_label)
        status.addStretch()
        self.style_hint = GlassLabel("Welcome  ·  choose a module", role="dim")
        status.addWidget(self.style_hint)
        self.grip = GlassResizeGrip(self)
        self.grip.setContentsMargins(10, 0, 0, 0)
        status.addWidget(self.grip)
        self.shell.layout().addWidget(self.status_row)

        self.nav.pageRequested.connect(self.show_page)
        self._register_pages()
        self.show_page("welcome")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        backdrop = getattr(self, "backdrop", None)
        shell = getattr(self, "shell", None)
        if backdrop is not None:
            backdrop.setGeometry(self.rect())
            backdrop.lower()
        if shell is not None:
            shell.raise_()

    def focus_search(self):
        # The module search field was removed from the navigation rail.
        # Keep the shortcut meaningful by returning to the welcome page.
        self.show_page("welcome")

    def expand_all(self):
        for section in self.nav._sections.values():
            section.set_expanded(True, notify=False)

    def nav_collapse_all(self):
        self.nav.collapse_all()

    def toggle_sidebar(self):
        visible = not self.nav.isVisible()
        self.nav.setVisible(visible)
        if hasattr(self, "_sidebar_action"):
            self._sidebar_action.setChecked(visible)

    def _toggle_animation(self, checked=None):
        enabled = self._animation_action.isChecked() if checked is None else bool(checked)
        self._set_animated(enabled)
        self._status("Animated backdrop %s" % ("on" if enabled else "off"))

    def _show_shortcuts(self):
        self._status("Shortcuts  ·  Ctrl+K find  ·  Ctrl+Q quit  ·  1/2/3 style")

    def _register_pages(self):
        # One main droplet per module (plus the pinned welcome / style items).
        # No child rows: the section's own pages are registered as members so
        # show_page() can still highlight the right droplet for a sub-page.
        def add(key, title, icon_name, tooltip, members=(), child=None, pinned=False):
            self.nav.add_item(key, title, icon_name, tooltip, members,
                              child=child, pinned=pinned)

        for page in PAGES:
            if page.pinned_top:
                # Welcome has no child row and no fold chevron.
                add(page.key, page.title, page.icon, page.tooltip)
        for section in SECTIONS:
            pages = pages_for_section(section.key)
            if pages:
                keys = [p.key for p in pages]
                # AI Assistant must expand to the real chat page; the second
                # AI entry (Copilot) is a "coming soon" placeholder and used
                # to be the only reachable child, which made the AI UI look
                # empty from the navigation rail.
                child_key = (keys[0] if section.key == "ai"
                             else keys[1] if len(keys) > 1 else keys[0])
                child_def = PAGE_BY_KEY.get(child_key)
                child = (child_key,
                         child_def.title if child_def else "Overview",
                         child_def.icon if child_def else "")
                add(keys[0], section.title, section.icon,
                    "Open %s" % section.title, keys, child=child)
        for page in PAGES:
            if page.pinned_bottom:
                # Setting is pinned at the bottom, childless and non-foldable.
                add(page.key, page.title, page.icon, page.tooltip, pinned=True)

    # -- page factories ----------------------------------------------------
    def _create_page(self, definition):
        kind = definition.kind
        if kind == "dashboard":
            page = GlassWelcome()
            page.openModuleRequested.connect(self.show_page)
            page.themeRequested.connect(self.apply_theme)
        elif kind == "flow":
            page = TaskMonitorPage()
            page.retryCellRequested.connect(lambda n: self._status("Retry submitted: %s" % n))
            page.retryLvsRequested.connect(lambda n: self._status("LVS retry: %s" % n))
            page.retryPexRequested.connect(
                lambda n, c: self._status("PEX retry: %s · %s" % (n, c)))
        elif kind == "pex":
            page = PexPage()
        elif kind == "chat":
            page = GlassChatPage()
            page.sendRequested.connect(self._on_ai_request)
        elif kind == "settings":
            page = GlassSettingsPage(current_theme().name, str(self.settings.path),
                                    self.settings.animated)
            page.themeSelected.connect(self.apply_theme)
            page.animationToggled.connect(self._set_animated)
            page.blurChanged.connect(self._set_blur)
        else:
            page = GlassComingSoon(definition.extra.get("heading", definition.title),
                                   definition.icon)
        return page

    def show_page(self, key):
        definition = PAGE_BY_KEY.get(key)
        if definition is None:
            return None
        page = self._pages.get(key)
        if page is None:
            page = self._create_page(definition)
            page.setObjectName("glass_page_%s" % key)
            page.setProperty("glassPageKey", key)
            self._pages[key] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)
        self._current_key = key
        self.nav.set_current(key)
        if self.menu_bar is not None:
            self.menu_bar.clearFocus()
        section = PAGE_BY_KEY[key].section
        crumb = definition.title
        if section:
            for item in SECTIONS:
                if item.key == section:
                    crumb = "%s  /  %s" % (item.title, definition.title)
        self._status("Ready   ·   %s" % crumb)
        return page

    def show_section(self, key):
        pages = pages_for_section(key)
        return self.show_page(pages[0].key) if pages else None

    def _status(self, text):
        self.status_label.setText(text)

    def _on_search(self, text):
        if text:
            self._status("Filter  ·  %s" % text)

    def _on_ai_request(self, text):
        page = self._pages.get("ai_chat")
        if page is not None:
            page.append_message(
                "assistant",
                "AI backend is not connected yet (received: %s)." % text[:60])

    def _set_animated(self, enabled):
        self.backdrop.set_animated(enabled)
        self.settings.set_animated(enabled)
        if hasattr(self, "_animation_action"):
            self._animation_action.setChecked(bool(enabled))

    def _set_blur(self, value):
        self.backdrop.set_blur_strength(0.35 + 0.65 * value / 100.0)

    def apply_theme(self, name):
        # The manager only restyles this window's widget tree; no global
        # QApplication stylesheet / property is touched (host-app safe).
        theme = self.theme_manager.apply(name)
        GlassIconProvider.clear_cache()
        self.setWindowIcon(GlassIconProvider.app_icon(theme))
        self.backdrop.set_theme(theme)
        self.title_bar.refresh_icons()
        self.nav.refresh_icons()
        for page in self._pages.values():
            refresh = getattr(page, "refresh_icons", None)
            if callable(refresh):
                refresh()
            page.update()
        settings_page = self._pages.get("preferences")
        if settings_page is not None:
            settings_page.set_current_theme(name)
        for key, action in getattr(self, "_theme_actions", {}).items():
            action.setChecked(key == name)
        self.settings.set_theme(name)
        self._status("Ready   ·   Style: %s" % theme.display_name)
        self.update()

    # -- frameless resizing ------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            r = self.rect()
            if QRect(r.right() - 14, r.bottom() - 14, 14, 14).contains(event.pos()):
                self._resizing = True
                self._resize_start = event.globalPos()
                self._resize_geometry = self.geometry()
                event.accept()

    def mouseMoveEvent(self, event):
        if self._resizing:
            delta = event.globalPos() - self._resize_start
            g = self._resize_geometry
            self.setGeometry(g.x(), g.y(), max(900, g.width() + delta.x()),
                             max(620, g.height() + delta.y()))
            event.accept()
        else:
            r = self.rect()
            corner = QRect(r.right() - 14, r.bottom() - 14, 14, 14)
            self.setCursor(Qt.SizeFDiagCursor if corner.contains(event.pos()) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, event):
        self._resizing = False

    def keyPressEvent(self, event):
        # 1-9 and 0 jump straight to the first ten flavours (the rest live in
        # the style menu); Ctrl+K search; Ctrl+Q quits.
        key = event.key()
        if Qt.Key_1 <= key <= Qt.Key_9:
            index = key - Qt.Key_1
        elif key == Qt.Key_0:
            index = 9
        else:
            index = -1
        if 0 <= index < len(THEME_ORDER):
            self.apply_theme(THEME_ORDER[index])
            event.accept()
            return
        if event.key() == Qt.Key_K and event.modifiers() == Qt.ControlModifier:
            self.focus_search()
            event.accept()
            return
        if event.key() == Qt.Key_Q and event.modifiers() == Qt.ControlModifier:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    # -- shutdown ----------------------------------------------------------
    def closeEvent(self, event):
        children = self.processes.running_children()
        jobs = self.processes.registered_bsub_jobs()
        if (children or jobs) and not self._cleanup_started:
            lines = ["%s  (PID %d)" % (p.name, p.pid) for p in children[:8]]
            if jobs:
                lines.append("LSF jobs: %s" % ", ".join(jobs))
            dialog = GlassMessageBox("Background work is still running",
                                     "Close Analog CAD and stop background work?",
                                     self, informative="\n".join(lines))
            if dialog.exec_() != GlassMessageBox.Accepted:
                event.ignore()
                return
        self.hide()
        event.accept()
        if (children or jobs) and not self._cleanup_started:
            self._cleanup_started = True
            self.processes.terminate_async(children)
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception as exc:  # pragma: no cover - external skillbridge
                print("Error closing skillbridge server: %s" % exc, file=sys.stderr)


class GlassShell(GlassFrame):
    """The one and only glass surface (title bar + menu bar + page + status)."""
    glass_tier = "modal"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.glass_shadow = False
        self.glass_glow = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

    def _effective_radius(self, theme):
        # square sheet: the workspace is an application surface, not a card
        return 0.0


def build_parser():
    parser = argparse.ArgumentParser(description="Analog CAD liquid glass workspace")
    parser.add_argument("--style", choices=THEME_ORDER, default=None,
                        help="glass flavour (overrides the saved preference)")
    parser.add_argument("--no-animation", action="store_true",
                        help="disable the animated light ribbons")
    parser.add_argument("--selftest", action="store_true",
                        help="construct every page offscreen and exit")
    return parser


def make_application(argv=None):
    """Return ``(application, owned)``.

    When an embedding host already owns a QApplication we return it untouched:
    no ``setStyle``, no ``setFont``, no ``setAttribute``, no stylesheet. All of
    our styling is scoped to our own window by :class:`GlassThemeManager`.
    """
    application = QApplication.instance()
    owned = application is None
    if owned:
        application = QApplication(argv if argv is not None else sys.argv)
        application.setStyle("Fusion")
        # Resolve a font that really exists on this Linux installation; Qt draws
        # nothing when given a missing family. QSS uses the same resolution.
        font = QFont(preferred_font_family(), 10)
        font.setStyleHint(QFont.SansSerif)
        application.setFont(font)
        application.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    return application, owned


class AnalogCadApp:
    """Application controller: QApplication + scoped theme manager + window.

    Keeping the controller separate from the QWidget makes the window itself
    embeddable: a host can construct ``LiquidGlassWindow`` directly and hand it
    its own ``GlassThemeManager`` without going through :func:`runGUI`.
    """

    def __init__(self, ws=None, settings=None, argv=None, style=None,
                 animated=None, selftest_mode=False):
        if selftest_mode:
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        self.application, self.owns_application = make_application(argv)
        self.settings = settings or GlassSettingsStore()
        if animated is not None:
            self.settings.set_animated(animated)
        self.theme_manager = GlassThemeManager(self.application)
        self._style = style
        self.window = LiquidGlassWindow(
            ws=ws, settings=self.settings,
            theme_manager=self.theme_manager, theme=style)

    def show(self):
        self.window.show()

    def exec_(self):
        """Run the event loop only when we created the QApplication."""
        if self.owns_application:
            return self.application.exec_()
        return None

    def selftest(self):
        return selftest(self.window)


def selftest(window):
    """Instantiate all registered pages once, catching broken widget code."""
    from core.workspace import PAGES
    for page in PAGES:
        widget = window.show_page(page.key)
        if widget is None:
            raise RuntimeError("page factory failed for %s" % page.key)
        widget.show()
        QApplication.processEvents()
    window.show_page("welcome")
    print("selftest OK: %d pages, %d styles"
          % (len(PAGES), len(THEME_ORDER)))
    return 0


def runGUI(ws=None, argv=None):
    """Launch standalone, or embed into an existing QApplication.

    Returns the :class:`AnalogCadApp` controller when embedding (no event loop
    is started), or the event loop exit code when standalone.
    """
    args = build_parser().parse_args(argv)
    controller = AnalogCadApp(
        ws=ws, argv=sys.argv, style=args.style,
        animated=False if args.no_animation else None,
        selftest_mode=args.selftest)
    controller.show()
    if args.selftest:
        return controller.selftest()
    if not controller.owns_application:
        print("Using existing QApplication instance, not starting a new event loop")
        return controller
    return controller.exec_()


def main(argv=None) -> int:
    result = runGUI(argv=argv)
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
