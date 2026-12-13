#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One liquid-glass counterpart for each Qt widget used by the application.

Naming rule: ``Glass<QtClassName>`` (plus a few composed variants such as
GlassIconButton, GlassSearchBox, GlassSegmentedBar). Every class keeps the
original Qt API and signals, so business code needs no special casing.

Material: glass/base.py GlassMixin + glass/painter.py draw_glass.
Widgets whose native style paints its own groove/handle/box (slider, progress,
checkbox, radio, tabbar, scrollbar, splitter, combobox, groupbox) are fully
custom-painted instead.
"""

from __future__ import annotations

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt5.QtWidgets import (
    QStyle,
    QStyleOption,
    QStyleOptionButton,
    QStyleOptionGroupBox,
    QStyleOptionSlider,
    QStyleOptionTab,
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QSplitterHandle,
    QStackedWidget,
    QStatusBar,
    QStyleOptionTitleBar,
    QTabBar,
    QTabWidget,
    QTableWidget,
    QTextBrowser,
    QTextEdit,
    QToolBar,
    QToolButton,
    QTreeWidget,
    QVBoxLayout,
    QWidget,
)

from .base import GlassMixin, paint_button_label, paint_toolbutton_label, painter_for
from .painter import (
    blend,
    draw_glass,
    draw_glass_cube,
    rounded_path,
    to_qcolor,
    with_alpha,
)
from .theme import GlassTheme, current_theme


def _icons():
    """Lazy import to avoid a cycle: core.icons -> glass.theme -> glass.__init__ -> here."""
    from core.icons import GlassIconProvider
    return GlassIconProvider


# ===========================================================================
# Containers
# ===========================================================================

class GlassWidget(GlassMixin, QWidget):
    """Glass counterpart of QWidget (plain translucent container)."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False


class GlassFrame(GlassMixin, QFrame):
    """Glass counterpart of QFrame."""
    glass_tier = "card"


class GlassPanel(GlassFrame):
    """A large glass sheet with a ready-made layout (reference-image card)."""
    glass_tier = "sheet"

    def __init__(self, parent=None, *, orientation=QHBoxLayout):
        super().__init__(parent)
        self._layout = QVBoxLayout(self) if orientation is QVBoxLayout else QHBoxLayout(self)
        t = current_theme(self)
        self._layout.setContentsMargins(t.space_lg, t.space_lg, t.space_lg, t.space_lg)
        self._layout.setSpacing(t.space_md)

    def layout(self):
        return self._layout

    def add(self, widget, stretch=0):
        self._layout.addWidget(widget, stretch)


class GlassCard(GlassFrame):
    """Card with an optional eyebrow/title and a content layout."""
    glass_tier = "card"

    def __init__(self, title: str = "", subtitle: str = "", parent=None):
        super().__init__(parent)
        t = current_theme(self)
        root = QVBoxLayout(self)
        root.setContentsMargins(t.space_lg, t.space_md, t.space_lg, t.space_md)
        root.setSpacing(t.space_sm)
        if title:
            label = GlassLabel(title, parent=self)
            label.setObjectName("glassCardTitle")
            label.setStyleSheet("font-weight: 600; font-size: 14px; background: transparent;")
            root.addWidget(label)
        if subtitle:
            sub = GlassLabel(subtitle, parent=self)
            sub.setGlassRole("dim")
            sub.setWordWrap(True)
            root.addWidget(sub)
        self.body = QWidget(self)
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(t.space_sm)
        root.addWidget(self.body, 1)


class GlassGroupBox(GlassMixin, QGroupBox):
    """Glass counterpart of QGroupBox (title drawn on the rim)."""
    glass_tier = "sheet"

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        font = QFont(self.font())
        font.setBold(True)
        p.setFont(font)
        p.setPen(to_qcolor(t.text_muted))
        rect = QRectF(self.rect()).adjusted(18, 6, -12, 0)
        p.drawText(rect, Qt.AlignTop | Qt.AlignLeft, self.title())
        p.end()


class GlassStackedWidget(GlassMixin, QStackedWidget):
    """Transparent page stack (the glass belongs to the window shell)."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False


class GlassScrollArea(GlassMixin, QScrollArea):
    """Glass counterpart of QScrollArea, with glass scrollbars."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBar(GlassScrollBar(self))
        self.setHorizontalScrollBar(GlassScrollBar(self))


class _GlassSplitterHandle(QSplitterHandle):
    """A visible, grabbable slider: hairline + a short centre grip.

    QSplitter already implements the drag behaviour on its handle; widening the
    handle and painting a grip makes it actually discoverable with a mouse.
    """

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self.setCursor(Qt.SplitHCursor if orientation == Qt.Horizontal
                       else Qt.SplitVCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect())
        hovered = self.underMouse()
        if self.orientation() == Qt.Horizontal:
            line = QRectF(r.center().x() - 0.5, r.top() + 2, 1.0, r.height() - 4)
            grip = QRectF(r.center().x() - 2, r.center().y() - 18, 4.0, 36.0)
        else:
            line = QRectF(r.left() + 2, r.center().y() - 0.5, r.width() - 4, 1.0)
            grip = QRectF(r.center().x() - 18, r.center().y() - 2, 36.0, 4.0)
        p.setPen(Qt.NoPen)
        p.setBrush(to_qcolor(t.rim_soft, 0.9))
        p.drawRect(line)
        p.setBrush(to_qcolor(t.accent_a if hovered else t.rim, 0.95 if hovered else 0.85))
        p.drawRoundedRect(grip, 2.0, 2.0)
        p.end()


class GlassSplitter(GlassMixin, QSplitter):
    """Glass counterpart of QSplitter; handles are draggable hairline sliders."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setHandleWidth(9)
        self.setChildrenCollapsible(False)

    def createHandle(self):
        return _GlassSplitterHandle(self.orientation(), self)

    def _paint_content(self, event):
        """A single hairline divider - the old gradient rod read as a dashed
        sliver once the surface behind it stopped glowing."""
        t = current_theme(self)
        p = painter_for(self)
        for index in range(1, self.count()):
            handle = self.handle(index)
            if handle is None:
                continue
            r = QRectF(handle.geometry())
            if self.orientation() == Qt.Horizontal:
                x = r.center().x()
                line = QRectF(x, r.top(), 1.0, r.height())
            else:
                y = r.center().y()
                line = QRectF(r.left(), y, r.width(), 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.rim_soft, 0.65))
            p.drawRect(line)
        p.end()


class GlassToolBar(GlassMixin, QToolBar):
    glass_tier = "sheet"


class GlassStatusBar(GlassMixin, QStatusBar):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False


class GlassMainWindow(GlassMixin, QMainWindow):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False


# ===========================================================================
# Buttons
# ===========================================================================

class GlassButton(GlassMixin, QPushButton):
    """Glass counterpart of QPushButton. ``accent=True`` gives the primary pill."""
    glass_tier = "card"

    def __init__(self, text: str = "", parent=None, *, accent=False,
                 pill=True, icon_name=None, arrow=False):
        super().__init__(text, parent)
        self.glass_accent = bool(accent)
        self.glass_glow = bool(accent)
        self.glass_shadow = True
        self._pill = pill
        self._icon_name = icon_name
        self._arrow = arrow
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(current_theme().control_h)
        self.setAttribute(Qt.WA_Hover, True)
        if icon_name:
            from core.icons import GlassIconProvider
            self.setIcon(_icons().load(icon_name, current_theme().text, 16))
            self.setIconSize(QSize(16, 16))

    def _effective_radius(self, theme):
        return self.height() / 2.0 if self._pill else theme.radius_md

    def sizeHint(self):
        hint = super().sizeHint()
        if self._arrow:
            hint.setWidth(hint.width() + 28)
        return hint

    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        if self._arrow:
            hint.setWidth(hint.width() + 28)
        return hint

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        if self.glass_accent:
            # QStyleSheetStyle paints the caption with the QSS ``color`` token,
            # which is light ink; on a bright accent fill that is unreadable.
            # Accent buttons therefore draw their own caption in on_accent.
            font = QFont(self.font())
            font.setPixelSize(12)
            font.setWeight(QFont.DemiBold)
            p.setFont(font)
            pad_right = 30 if self._arrow else 16
            rect = QRectF(self.rect()).adjusted(16, 0, -pad_right, 0)
            label = QFontMetricsF(font).elidedText(self.text(), Qt.ElideRight, rect.width())
            p.setPen(to_qcolor(t.on_accent))
            if self._icon_name:
                # keep icon + caption centred as one group on the accent pill
                size = 18.0
                total = size + 8 + QFontMetricsF(font).width(label)
                start = max(16.0, (self.width() - total) / 2.0)
                pixmap = _icons().pixmap(self._icon_name, t.on_accent, int(size))
                if not pixmap.isNull():
                    p.drawPixmap(QRectF(start, self.height() / 2.0 - size / 2.0,
                                        size, size), pixmap, QRectF(pixmap.rect()))
                p.drawText(QRectF(start + size + 8, rect.top(),
                                  max(10.0, rect.right() - start - size - 8),
                                  rect.height()),
                           Qt.AlignLeft | Qt.AlignVCenter, label)
            else:
                p.drawText(rect, Qt.AlignCenter, label)
        else:
            # reserve the trailing 26px for the arrow so the caption never sits
            # underneath it (the old build drew both in the same rect)
            paint_button_label(self, p, padding_right=26 if self._arrow else 0)
        if self._arrow:
            # chevron / arrow on the trailing edge
            r = QRectF(self.rect()).adjusted(0, 0, -14, 0)
            size = 6.5
            cx, cy = r.right() - size / 2, r.center().y()
            pen = QPen(to_qcolor(t.on_accent if self.glass_accent else t.text_muted), 1.6)
            p.setPen(pen)
            p.drawLine(QPointF(cx - size / 2, cy), QPointF(cx + size / 2, cy))
            p.drawLine(QPointF(cx + size / 2, cy), QPointF(cx, cy - size / 2))
            p.drawLine(QPointF(cx + size / 2, cy), QPointF(cx, cy + size / 2))
        p.end()


class GlassPillButton(GlassButton):
    def __init__(self, text="", parent=None, **kwargs):
        kwargs.setdefault("pill", True)
        super().__init__(text, parent, **kwargs)


class GlassToolButton(GlassMixin, QToolButton):
    glass_tier = "card"

    def __init__(self, parent=None, *, icon_name=None, text="", checkable=False):
        super().__init__(parent)
        self._icon_name = icon_name
        self.setText(text)
        self.setCheckable(checkable)
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(16, 16))
        self.setAttribute(Qt.WA_Hover, True)
        self.refresh_icon()

    def refresh_icon(self):
        if self._icon_name:
            from core.icons import GlassIconProvider
            self.setIcon(_icons().load(self._icon_name, current_theme().text, 16))

    def _paint_content(self, event):
        p = painter_for(self)
        paint_toolbutton_label(self, p)
        p.end()


class GlassIconButton(GlassToolButton):
    """Circular icon button (the four round buttons in the reference art)."""
    def __init__(self, icon_name="", parent=None, *, size=42, tooltip=""):
        super().__init__(parent, icon_name=icon_name)
        self.setFixedSize(size, size)
        icon_px = int(size * 0.42)
        self.setIconSize(QSize(icon_px, icon_px))
        self.setToolTip(tooltip)
        self.glass_glow = True
        self.refresh_icon()

    def refresh_icon(self):
        if self._icon_name:
            from core.icons import GlassIconProvider
            size = int(self.width() * 0.42)
            self.setIcon(_icons().load(self._icon_name, current_theme().text, size))

    def _effective_radius(self, theme):
        return self.width() / 2.0


class GlassNavDroplet(QPushButton):
    """A uniform-width liquid-droplet main item for the navigation rail.

    Every main item shares the same width and can fold one child row in and out
    (the chevron on the right indicates the state). Its body is the ``droplet``
    glass tier: a pill with a broad specular streak, a soft cast shadow and a
    brightly re-tinted module icon.
    """

    ICON_SIZE = 24
    HEIGHT = 44

    def __init__(self, key: str, text: str, icon_name="", parent=None,
                width=212, foldable=True):
        super().__init__(text, parent)
        self.key = key
        self.icon_name = icon_name
        self._expanded = False
        self._foldable = bool(foldable)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(int(width), self.HEIGHT)
        self.setAttribute(Qt.WA_Hover, True)

    def set_expanded(self, value):
        value = bool(value)
        if value != self._expanded:
            self._expanded = value
            self.update()

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 1, -1, -1)
        state = "checked" if self.isChecked() else ("hover" if self.underMouse() else "normal")
        draw_glass(p, rect, t, widget=self, tier="droplet",
                   radius=t.radius_droplet, state=state,
                   accent=False, glow=False, shadow=True, rim=True, blur=True)

        hue = _icons().accent_for(self.icon_name, t)
        pixmap = _icons().pixmap(self.icon_name, hue, self.ICON_SIZE)
        x = 16.0
        if not pixmap.isNull():
            p.drawPixmap(QRectF(x, rect.center().y() - self.ICON_SIZE / 2,
                                self.ICON_SIZE, self.ICON_SIZE),
                         pixmap, QRectF(pixmap.rect()))
        left = x + self.ICON_SIZE + 11
        text_width = max(10.0, rect.right() - left - (34 if self._foldable else 14))
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold if self.isChecked() else QFont.Medium)
        p.setFont(font)
        p.setPen(to_qcolor(t.heading if self.isChecked() else t.text))
        p.drawText(QRectF(left, rect.top(), text_width, rect.height()),
                   Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(font).elidedText(self.text(), Qt.ElideRight, text_width))

        # fold / unfold chevron (only for items that actually have a child)
        if self._foldable:
            cx, cy = rect.right() - 18, rect.center().y()
            p.setPen(QPen(to_qcolor(t.accent_a if self._expanded else t.text_muted), 1.6))
            if self._expanded:
                p.drawLine(QPointF(cx - 3.5, cy - 1.5), QPointF(cx, cy + 2))
                p.drawLine(QPointF(cx + 3.5, cy - 1.5), QPointF(cx, cy + 2))
            else:
                p.drawLine(QPointF(cx - 1.5, cy - 3.5), QPointF(cx + 2, cy))
                p.drawLine(QPointF(cx - 1.5, cy + 3.5), QPointF(cx + 2, cy))
        p.end()

    def refresh_icon(self):
        self.update()


class GlassNavChild(QPushButton):
    """One nested row under a main droplet (hidden until unfolded).

    Nested-sidebar research (Linear / Vitrine workspace sidebar, Winnipeg DS,
    CSS tree-nav guides) distilled into the glass rail: a ~26px indent with a
    thin guide thread and node dot, a frosted pill only for hover/active, a
    slim accent tick on the active pill, 13px Medium labels that match the
    main droplets (hierarchy comes from ink strength, not a smaller font), and
    the parent droplet staying checked so the trail reads "Verify & RC / PEX".
    """

    ICON_SIZE = 16
    HEIGHT = 36
    GUTTER = 26          # indent before the pill; the guide thread lives here

    def __init__(self, key: str, text: str, icon_name="", parent=None, width=212):
        super().__init__(text, parent)
        self.key = key
        self.icon_name = icon_name
        self._active = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(int(width), self.HEIGHT)
        self.setAttribute(Qt.WA_Hover, True)

    def set_active(self, value):
        value = bool(value)
        if value != self._active:
            self._active = value
            self.update()

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(2, 1, -2, -1)
        state = "checked" if self._active else ("hover" if self.underMouse() else "normal")
        hue = _icons().accent_for(self.icon_name, t)
        pill = QRectF(rect.left() + self.GUTTER, rect.top(),
                      rect.width() - self.GUTTER, rect.height())

        # 1. raised liquid-glass pill only when hovered / active (no row borders)
        if state != "normal":
            draw_glass(p, pill, t, widget=self, tier="card",
                       radius=min(t.radius_droplet, pill.height() / 2 - 1),
                       state=state, accent=False, glow=False,
                       shadow=False, rim=True, blur=True)

        # 2. guide thread + elbow + node dot inside the indent gutter
        guide_x = rect.left() + 14.0
        cy = rect.center().y()
        thread = (to_qcolor(t.accent_a, 0.65) if self._active
                  else to_qcolor(t.rim_strong))
        p.setPen(QPen(thread, 1.2))
        p.drawLine(QPointF(guide_x, rect.top() + 2), QPointF(guide_x, cy))
        p.drawLine(QPointF(guide_x, cy), QPointF(pill.left() - 5, cy))
        if self._active:
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.accent_a))
            p.drawEllipse(QPointF(guide_x, cy), 3.4, 3.4)
        else:
            p.setPen(QPen(to_qcolor(t.rim_strong), 1.1))
            p.setBrush(to_qcolor(t.popup_fill or t.sheet_fill, 0.85))
            p.drawEllipse(QPointF(guide_x, cy), 2.6, 2.6)

        # 3. slim accent tick on the active pill (crisper than a full border)
        if self._active:
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.accent_a))
            p.drawRoundedRect(QRectF(pill.left() + 3, cy - 8, 2.5, 16), 1.25, 1.25)

        # 4. small themed module icon, then the label
        pixmap = _icons().pixmap(
            self.icon_name,
            hue if self._active else to_qcolor(t.text, 0.90),
            self.ICON_SIZE,
        )
        ix = pill.left() + 12
        if not pixmap.isNull():
            p.drawPixmap(QRectF(ix, cy - self.ICON_SIZE / 2,
                                self.ICON_SIZE, self.ICON_SIZE),
                         pixmap, QRectF(pixmap.rect()))
        left = ix + self.ICON_SIZE + 9
        text_width = max(10.0, pill.right() - left - 12)
        # Resting rows used to be 12px Normal / muted, which looked small and
        # thin next to the 13px Medium main droplets. Match the parent's size
        # and weight, add a touch of letter spacing, and keep hierarchy through
        # ink strength + the active pill instead of shrinking the font.
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.DemiBold if self._active else QFont.Medium)
        font.setLetterSpacing(QFont.AbsoluteSpacing,
                              0.15 if self._active else 0.30)
        p.setFont(font)
        ink = t.heading if self._active else (
            t.heading if state == "hover" else t.text)
        p.setPen(to_qcolor(ink, 0.86 if state == "normal" else 1.0))
        p.drawText(QRectF(left, rect.top(), text_width, rect.height()),
                   Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(font).elidedText(self.text(), Qt.ElideRight, text_width))
        p.end()

    def refresh_icon(self):
        self.update()


class GlassNavButton(QPushButton):
    """One row of the navigation list: icon + left aligned label + active fill.

    Painted by hand instead of through QStyle so that the caption is left
    aligned, the row can be indented per nesting level, and the active state is
    one quiet accent-tinted row (the old build drew a glowing capsule with a
    centred caption, which read like a button rather than a menu entry).
    """

    def __init__(self, key: str, text: str, icon_name="", parent=None, indent=0):
        super().__init__(text, parent)
        self.key = key
        self.icon_name = icon_name
        self.indent = indent
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)
        self._icon_cache_key = None
        self._icon_cache = None

    def set_indent(self, value: int):
        self.indent = max(0, int(value))
        self.update()

    def _icon(self, colour: str, size: int = 15):
        key = (self.icon_name, colour, size)
        if self._icon_cache_key != key:
            from core.icons import GlassIconProvider
            self._icon_cache_key = key
            self._icon_cache = _icons().pixmap(self.icon_name, colour, size)
        return self._icon_cache

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        row = self.rect().adjusted(0, 1, 0, -1)
        checked = self.isChecked()
        if checked:
            path = rounded_path(row, t.radius_sm)
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.accent_soft))
            p.drawPath(path)
            p.setPen(QPen(to_qcolor(t.accent_line, 0.40), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        elif self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.selection, 0.7))
            p.drawRoundedRect(QRectF(row), t.radius_sm, t.radius_sm)

        x = 8 + self.indent
        hue = _icons().accent_for(self.icon_name, t)
        icon_size = 20
        pixmap = self._icon(hue, icon_size)
        if pixmap is not None and not pixmap.isNull():
            size = float(icon_size)
            p.drawPixmap(QRectF(x, row.center().y() - size / 2, size, size),
                         pixmap, QRectF(pixmap.rect()))

        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.DemiBold if checked else QFont.Medium)
        p.setFont(font)
        p.setPen(to_qcolor(hue if checked else t.text))
        left = x + icon_size + 10
        text_rect = QRectF(left, row.top(), max(10.0, row.right() - left - 8), row.height())
        label = QFontMetricsF(font).elidedText(self.text(), Qt.ElideRight, text_rect.width())
        p.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, label)

        if self.hasFocus():
            p.setPen(QPen(to_qcolor(t.focus, 0.55), 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawPath(rounded_path(row, t.radius_sm))
        p.end()

    def refresh_icon(self):
        self._icon_cache_key = None
        self.update()


class GlassNavSectionHeader(QAbstractButton):
    """Collapsible group header: icon, uppercase label, item count, chevron.

    It is a plain checkable button (``checked`` == expanded) so the navigation
    bar keeps the accordion logic in one place instead of inside the painting
    code.
    """

    def __init__(self, title: str, icon_name="", parent=None):
        super().__init__(parent)
        self.setText(title)
        self.icon_name = icon_name
        self._count = 0
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_Hover, True)

    def set_count(self, value: int):
        self._count = int(value)
        self.update()

    def paintEvent(self, event):
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        row = self.rect().adjusted(0, 2, 0, -2)
        expanded = self.isChecked()
        if self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.selection, 0.55))
            p.drawRoundedRect(QRectF(row), t.radius_sm, t.radius_sm)
        elif expanded:
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.selection, 0.30))
            p.drawRoundedRect(QRectF(row), t.radius_sm, t.radius_sm)

        x = 9
        if self.icon_name:
            hue = _icons().accent_for(self.icon_name, t)
            pixmap = _icons().pixmap(self.icon_name, hue, 20)
            if not pixmap.isNull():
                p.drawPixmap(QRectF(x, row.center().y() - 10, 20, 20),
                             pixmap, QRectF(pixmap.rect()))
            x += 20 + 9

        font = QFont(self.font())
        font.setPixelSize(10)
        font.setWeight(QFont.DemiBold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 0.9)
        p.setFont(font)
        p.setPen(to_qcolor(t.text if expanded else t.text_muted))
        text_rect = QRectF(x, row.top(), max(10.0, row.width() - x - 46), row.height())
        label = QFontMetricsF(font).elidedText(self.text().upper(), Qt.ElideRight,
                                               text_rect.width())
        p.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, label)

        # chevron: down when expanded, right when collapsed
        cx, cy = row.right() - 14, row.center().y()
        p.setPen(QPen(to_qcolor(t.accent_a if expanded else t.text_muted), 1.5))
        if expanded:
            p.drawLine(QPointF(cx - 3.5, cy - 1.5), QPointF(cx, cy + 2))
            p.drawLine(QPointF(cx + 3.5, cy - 1.5), QPointF(cx, cy + 2))
        else:
            p.drawLine(QPointF(cx - 1.5, cy - 3.5), QPointF(cx + 2, cy))
            p.drawLine(QPointF(cx - 1.5, cy + 3.5), QPointF(cx + 2, cy))

        if self._count:
            font.setPixelSize(9)
            font.setLetterSpacing(QFont.AbsoluteSpacing, 0)
            p.setFont(font)
            p.setPen(to_qcolor(t.text_muted))
            p.drawText(QRectF(cx - 26, row.top(), 18, row.height()),
                       Qt.AlignRight | Qt.AlignVCenter, str(self._count))
        p.end()

    def refresh_icon(self):
        self.update()


class GlassMenuBar(GlassMixin, QMenuBar):
    """Application menu bar painted on the shared glass sheet.

    Qt already implements everything a desktop menu bar needs - keyboard
    mnemonics, ``&File`` anchors, recursive submenus, ``QActionGroup`` radio
    groups - so this class only makes the bar transparent and lets the global
    QSS paint the items. See MENUBAR.md for the open-source patterns behind it.
    """

    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setNativeMenuBar(False)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, event):
        # Paint menu items directly. The global QSS turns QWidget backgrounds
        # transparent, which stops Fusion from rendering QMenuBar items at all
        # (the bar ends up blank). Drawing them here is deterministic across
        # styles and themes. Calling super() would hit GlassMixin.paintEvent,
        # which fills glass but never renders the item labels.
        t = current_theme(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        fm = QFontMetricsF(font)
        active = self.activeAction()
        for action in self.actions():
            if not action.isVisible():
                continue
            rect = QRectF(self.actionGeometry(action))
            hovered = rect.contains(QPointF(self.mapFromGlobal(QCursor.pos())))
            if action == active or hovered:
                p.setPen(Qt.NoPen)
                p.setBrush(to_qcolor(t.selection))
                p.drawRoundedRect(rect.adjusted(1, 3, -1, -3), t.radius_sm, t.radius_sm)
            label = action.text().replace("&&", "\x00").replace("&", "").replace("\x00", "&")
            p.setPen(QPen(to_qcolor(t.text)))
            p.drawText(rect, Qt.AlignCenter, label)
        # hairline under the bar keeps it separate from the page below
        p.setPen(QPen(to_qcolor(t.rim_soft, 0.9), 1.0))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


class GlassChip(GlassButton):
    """Small pill tag / filter chip."""
    def __init__(self, text="", parent=None, *, accent=False):
        super().__init__(text, parent, accent=accent, pill=True)
        self.setCheckable(True)
        self.setMinimumHeight(26)
        self.setStyleSheet("font-size: 11px; background: transparent;")

    def _glass_state(self):
        return "checked" if self.isChecked() else super()._glass_state()


class GlassCheckBox(GlassMixin, QCheckBox):
    """Glass counterpart of QCheckBox: custom box + native label."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        side = 16
        box = QRect(2, (self.height() - side) // 2, side, side)
        draw_glass(p, box, t, widget=None, tier="card",
                   radius=5, state="checked" if self.isChecked() else self._glass_state(),
                   accent=self.isChecked(), rim=True, blur=False, glow=self.isChecked())
        if self.isChecked():
            p.setPen(QPen(to_qcolor(t.on_accent), 2.0))
            p.drawLine(box.left() + 4, box.center().y(), box.left() + 7, box.bottom() - 4)
            p.drawLine(box.left() + 7, box.bottom() - 4, box.right() - 3, box.top() + 4)
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.rect = QRect(side + 8, 0, self.width() - side - 8, self.height())
        self.style().drawControl(QStyle.CE_CheckBoxLabel, opt, p, self)
        p.end()


class GlassSwitch(GlassCheckBox):
    """iOS-style toggle built on QCheckBox semantics."""
    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        w, h = 38, 20
        r = QRect(2, (self.height() - h) // 2, w, h)
        draw_glass(p, r, t, widget=None, tier="card", radius=h / 2,
                   state=self._glass_state(), accent=self.isChecked(),
                   rim=True, blur=False, glow=self.isChecked())
        knob_x = r.right() - h + 3 if self.isChecked() else r.left() + 3
        knob = QRectF(knob_x, r.top() + 3, h - 6, h - 6)
        p.setPen(QPen(to_qcolor(t.rim_strong, 0.9), 1.0))
        p.setBrush(to_qcolor(t.rim_strong, 0.92))
        p.drawEllipse(knob)
        p.end()


class GlassRadioButton(GlassMixin, QRadioButton):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        d = 16
        r = QRect(2, (self.height() - d) // 2, d, d)
        p.setPen(QPen(to_qcolor(t.rim, 0.9), 1.0))
        p.setBrush(to_qcolor(t.card_fill, 0.6))
        p.drawEllipse(QRectF(r))
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(to_qcolor(t.accent_a))
            p.drawEllipse(QRectF(r).adjusted(4, 4, -4, -4))
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.rect = QRect(d + 8, 0, self.width() - d - 8, self.height())
        self.style().drawControl(QStyle.CE_RadioButtonLabel, opt, p, self)
        p.end()


# ===========================================================================
# Inputs
# ===========================================================================

class GlassLineEdit(GlassMixin, QLineEdit):
    """Glass counterpart of QLineEdit, with an optional leading icon."""
    glass_tier = "card"

    def __init__(self, text="", parent=None, *, placeholder="", leading_icon=None,
                 trailing_icon=None):
        super().__init__(text, parent)
        self._leading_icon = leading_icon
        self._trailing_icon = trailing_icon
        self.setPlaceholderText(placeholder)
        self.setMinimumHeight(current_theme().control_h)
        t = current_theme(self)
        left = 34 if leading_icon else 12
        right = 30 if trailing_icon else 12
        self.setTextMargins(left, 0, right, 0)
        self.setAttribute(Qt.WA_Hover, True)

    def _paint_content(self, event):
        from core.icons import GlassIconProvider
        t = current_theme(self)
        p = painter_for(self)
        # Use the integer-position overload: drawPixmap(QRectF, QPixmap) is
        # unsafe with some Qt5 platform plugins (native crash on offscreen),
        # while the (x, y, pixmap) form correctly honours devicePixelRatio.
        y = int((self.height() - 16) / 2)
        if self._leading_icon:
            p.drawPixmap(10, y,
                         _icons().pixmap(self._leading_icon, t.text_muted, 16))
        if self._trailing_icon:
            p.drawPixmap(self.width() - 26, y,
                         _icons().pixmap(self._trailing_icon, t.text_muted, 16))
        p.end()
        QLineEdit.paintEvent(self, event)  # native text/cursor/selection


class GlassSearchBox(GlassLineEdit):
    """Search field with magnifier + filter glyph, as in the reference art."""
    def __init__(self, parent=None, placeholder="Rechercher..."):
        super().__init__(parent=parent, placeholder=placeholder,
                         leading_icon="emoji-search", trailing_icon="chevron-down")


class GlassTextEdit(GlassMixin, QTextEdit):
    glass_tier = "card"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)


class GlassPlainTextEdit(GlassMixin, QPlainTextEdit):
    glass_tier = "card"


class GlassTextBrowser(GlassMixin, QTextBrowser):
    glass_tier = "card"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)


class GlassComboBox(GlassMixin, QComboBox):
    """Glass counterpart of QComboBox (popup styled via QSS)."""
    glass_tier = "card"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(current_theme().control_h)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setMaxVisibleItems(8)
        view = self.view()
        if view is not None:
            view.setAutoFillBackground(False)
            view.viewport().setAttribute(Qt.WA_TranslucentBackground, True)

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        text = self.currentText()
        p.setPen(to_qcolor(t.text))
        p.drawText(QRectF(self.rect()).adjusted(14, 0, -30, 0),
                   Qt.AlignLeft | Qt.AlignVCenter, text)
        cx, cy = self.width() - 18, self.height() / 2
        p.setPen(QPen(to_qcolor(t.text_muted), 1.5))
        p.drawLine(QPointF(cx - 4, cy - 2), QPointF(cx, cy + 2))
        p.drawLine(QPointF(cx, cy + 2), QPointF(cx + 4, cy - 2))
        p.end()


class GlassSpinBox(GlassMixin, QSpinBox):
    glass_tier = "card"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(current_theme().control_h)
        self.setAttribute(Qt.WA_Hover, True)


class GlassDoubleSpinBox(GlassMixin, QDoubleSpinBox):
    glass_tier = "card"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(current_theme().control_h)


class GlassSlider(GlassMixin, QSlider):
    """Fully custom-painted glass slider (groove + refractive handle)."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(26)

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        horizontal = self.orientation() == Qt.Horizontal
        if horizontal:
            groove = QRect(6, self.height() // 2 - 3, self.width() - 12, 6)
        else:
            groove = QRect(self.width() // 2 - 3, 6, 6, self.height() - 12)
        draw_glass(p, groove, t, widget=None, tier="sheet", radius=3,
                   state="normal", rim=True, blur=False)

        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        handle = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self)
        span = max(1, self.maximum() - self.minimum())
        ratio = (self.value() - self.minimum()) / span
        if horizontal:
            span_len = self.width() - handle.width() - 12
            filled = QRect(6, groove.top(),
                           int(span_len * ratio + handle.width() / 2),
                           groove.height())
            grad = QLinearGradient(filled.left(), 0, filled.right(), 0)
            grad.setColorAt(0, to_qcolor(t.accent_a, 0.75))
            grad.setColorAt(1, to_qcolor(t.accent_b, 0.85))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(filled), 3, 3)
            cx = 6 + handle.width() / 2 + span_len * ratio
            cy = self.height() / 2
        else:
            cx, cy = self.width() / 2, 6 + handle.height() / 2 + (self.height() - handle.height() - 12) * (1 - ratio)
        d = 15
        knob = QRectF(cx - d / 2, cy - d / 2, d, d)
        p.setPen(QPen(to_qcolor(t.rim_strong, 0.9), 1.2))
        p.setBrush(to_qcolor(t.accent_a, 0.92))
        p.drawEllipse(knob)
        p.setPen(Qt.NoPen)
        p.setBrush(to_qcolor(t.sheen, 0.75))
        p.drawEllipse(knob.adjusted(3, 3, -d * 0.45, -d * 0.45))
        p.end()


# ===========================================================================
# Display / data widgets
# ===========================================================================

class GlassLabel(GlassMixin, QLabel):
    """Text label. Never paints glass - a filled rectangle behind a word was
    what made headings look like stray toolbars in the previous build."""
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, text="", parent=None, *, role="body"):
        super().__init__(text, parent)
        self._role = role
        self._apply_role()

    def setGlassRole(self, role: str):
        self._role = role
        self._apply_role()
        self.update()

    def _apply_role(self):
        styles = {
            "body": "",
            "muted": "font-size: 12px;",
            "dim": "font-size: 11px;",
            "eyebrow": "font-size: 10px; font-weight: 700; letter-spacing: 2px;",
            "title": "font-size: 22px; font-weight: 700;",
            "heading": "font-size: 16px; font-weight: 600;",
            # Compact caption sizes for glass tiles / chips: a 16px heading
            # overwhelms a 78px card, while 11px dim text is too faint.
            "tile": "font-size: 13px; font-weight: 600;",
            "caption": "font-size: 12px; font-weight: 500;",
            "kpi": "font-size: 19px; font-weight: 600; letter-spacing: 0.2px;",
            "mono": "font-family: 'JetBrains Mono','DejaVu Sans Mono',monospace; font-size: 11px;",
        }
        self.setStyleSheet(styles.get(self._role, "") + " background: transparent;")

    def paintEvent(self, event):
        QLabel.paintEvent(self, event)

    def _paint_content(self, event):
        QLabel.paintEvent(self, event)


class GlassBadge(GlassMixin, QLabel):
    """Status pill / KPI badge."""
    glass_tier = "card"

    def __init__(self, text="", parent=None, *, accent=False):
        super().__init__(text, parent)
        self.glass_accent = accent
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(22)
        self.setContentsMargins(10, 0, 10, 0)
        self.setStyleSheet("font-size: 10px; font-weight: 700; letter-spacing: 0.6px;"
                           " background: transparent;")

    def _effective_radius(self, theme):
        return self.height() / 2

    def _paint_content(self, event):
        if not self.glass_accent:
            QLabel.paintEvent(self, event)
            return
        t = current_theme(self)
        p = painter_for(self)
        font = QFont(self.font())
        font.setPixelSize(10)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(to_qcolor(t.on_accent))
        p.drawText(QRectF(self.rect()), Qt.AlignCenter, self.text())
        p.end()


class GlassProgressBar(GlassMixin, QProgressBar):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(14)
        self.setTextVisible(False)

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        r = QRectF(self.rect()).adjusted(1, self.height() / 2 - 3, -1, -(self.height() / 2 - 3))
        p.setPen(Qt.NoPen)
        p.setBrush(to_qcolor(t.card_fill, 0.85))
        p.drawRoundedRect(r, 3, 3)
        span = max(1, self.maximum() - self.minimum())
        ratio = (self.value() - self.minimum()) / span
        fill = QRectF(r)
        fill.setWidth(r.width() * ratio)
        grad = QLinearGradient(fill.left(), 0, fill.right(), 0)
        grad.setColorAt(0, to_qcolor(t.accent_a, 0.9))
        grad.setColorAt(1, to_qcolor(t.accent_b, 0.9))
        p.setBrush(grad)
        p.drawRoundedRect(fill, 3, 3)
        p.end()


class GlassListWidget(GlassMixin, QListWidget):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False


class GlassTableWidget(GlassMixin, QTableWidget):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, rows=0, columns=0, parent=None):
        super().__init__(rows, columns, parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setShowGrid(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.verticalHeader().setVisible(False)
        self.setVerticalScrollBar(GlassScrollBar(self))
        self.setHorizontalScrollBar(GlassScrollBar(self))


class GlassTreeWidget(GlassMixin, QTreeWidget):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBar(GlassScrollBar(self))


class GlassTabBar(GlassMixin, QTabBar):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDrawBase(False)

    def _paint_content(self, event):
        p = painter_for(self)
        t = current_theme(self)
        for index in range(self.count()):
            r = self.tabRect(index)
            if r.width() <= 0:
                continue
            active = index == self.currentIndex()
            draw_glass(p, r.adjusted(1, 1, -1, 1), t, widget=None, tier="card",
                       radius=t.radius_sm, state="checked" if active else "normal",
                       accent=active, rim=not active, blur=False, glow=active)
            opt = QStyleOptionTab()
            self.initStyleOption(opt, index)
            opt.rect = r
            self.style().drawControl(QStyle.CE_TabBarTabLabel, opt, p, self)
        p.end()


class GlassTabWidget(GlassMixin, QTabWidget):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabBar(GlassTabBar(self))
        self.setDocumentMode(True)


class GlassSegmentedBar(GlassMixin, QWidget):
    """The 'Tous / En cours / Terminés / Archives' segmented control."""
    glass_tier = "card"

    itemSelected = pyqtSignal(int, str)

    def __init__(self, items=None, parent=None):
        super().__init__(parent)
        self._items = list(items or [])
        self._index = 0
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        t = current_theme(self)
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        for index, label in enumerate(self._items):
            button = QPushButton("", self)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFlat(True)
            button.setStyleSheet("background: transparent; border: none;")
            button.setToolTip(label)
            button.clicked.connect(lambda _c=False, i=index: self.set_index(i))
            self._group.addButton(button, index)
            layout.addWidget(button)
        self._group.button(0).setChecked(True)

    def _sync_labels(self):
        """Kept for API compatibility: captions are painted by the widget."""
        self.update()

    def set_index(self, index):
        self._index = index
        button = self._group.button(index)
        if button:
            button.setChecked(True)
        self.update()
        self.itemSelected.emit(index, self._items[index] if index < len(self._items) else "")

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        count = max(1, len(self._items))
        avail = self.width() - 8
        cell = avail / count
        r = QRectF(4 + self._index * cell + 2, 4, cell - 4, self.height() - 8)
        draw_glass(p, QRect(int(r.left()), int(r.top()), int(r.width()), int(r.height())),
                   t, widget=None, tier="card", radius=t.radius_sm,
                   state="checked", accent=True, glow=False, blur=False)
        font = QFont(self.font())
        font.setPixelSize(11)
        for index, label in enumerate(self._items):
            active = index == self._index
            font.setWeight(QFont.DemiBold if active else QFont.Normal)
            p.setFont(font)
            p.setPen(to_qcolor(t.on_accent if active else t.text_muted))
            cell_rect = QRectF(4 + index * cell, 4, cell, self.height() - 8)
            p.drawText(cell_rect, Qt.AlignCenter, label)
        p.end()


class GlassScrollBar(GlassMixin, QScrollBar):
    glass_tier = "sheet"
    glass_rim = False
    glass_blur = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_Hover, True)

    def _paint_content(self, event):
        t = current_theme(self)
        p = painter_for(self)
        horizontal = self.orientation() == Qt.Horizontal
        span = max(1, self.maximum() - self.minimum() + self.pageStep())
        track = QRectF(self.rect())
        if horizontal:
            length, pos = track.width(), track.width() * self.sliderPosition() / span
            handle = QRectF(pos + 2, track.height() / 2 - 4,
                            max(18, track.width() * self.pageStep() / span - 4), 8)
        else:
            length, pos = track.height(), track.height() * self.sliderPosition() / span
            handle = QRectF(track.width() / 2 - 4, pos + 2,
                            8, max(18, track.height() * self.pageStep() / span - 4))
        p.setPen(Qt.NoPen)
        p.setBrush(to_qcolor(t.rim_soft, 0.35))
        p.drawRoundedRect(QRectF(handle), 4, 4)
        p.setBrush(to_qcolor(t.rim_strong, 0.72))
        p.drawRoundedRect(handle.adjusted(1, 1, -1, -1), 4, 4)
        p.end()


# ===========================================================================
# Popups / dialogs
# ===========================================================================

class GlassMenu(GlassMixin, QMenu):
    glass_tier = "modal"

    def __init__(self, title="", parent=None):
        super().__init__(title, parent)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def _paint_content(self, event):
        QMenu.paintEvent(self, event)


class GlassDialog(GlassMixin, QDialog):
    glass_tier = "modal"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def _paint_content(self, event):
        QDialog.paintEvent(self, event)


class GlassMessageBox(GlassDialog):
    """Glass question dialog with the same semantics as QMessageBox."""
    def __init__(self, title, text, parent=None, *, informative=""):
        super().__init__(parent)
        self.setMinimumWidth(420)
        t = current_theme(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(t.space_xl, t.space_xl, t.space_xl, t.space_lg)
        layout.setSpacing(t.space_md)
        heading = GlassLabel(title, self, role="heading")
        layout.addWidget(heading)
        body = GlassLabel(text, self)
        body.setWordWrap(True)
        layout.addWidget(body)
        if informative:
            info = GlassLabel(informative, self, role="muted")
            info.setWordWrap(True)
            layout.addWidget(info)
        row = QHBoxLayout()
        row.addStretch()
        self.cancel_button = GlassButton("Cancel", self)
        self.accept_button = GlassButton("Close and Kill", self, accent=True)
        self.cancel_button.clicked.connect(self.reject)
        self.accept_button.clicked.connect(self.accept)
        row.addWidget(self.cancel_button)
        row.addWidget(self.accept_button)
        layout.addLayout(row)
        self.setModal(True)

    @property
    def confirmed(self):
        return self.exec_() == QDialog.Accepted


class GlassCube(QWidget):
    """Decorative refractive glass cube (bottom-right CTA in the artwork)."""
    def __init__(self, parent=None, size=86):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event):
        p = painter_for(self)
        draw_glass_cube(p, self.rect(), current_theme())
        p.end()
