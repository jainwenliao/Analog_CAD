#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Job matrix (upper) + log (lower) workspace, liquid-glass styled.

Layering
--------
``core/monitor_config.py``  global style configuration (opacity, radii, shadow,
                            status palette, matrix geometry, timers, fonts, paths)
``core/task_model.py``      DAG node model + business rules + push interface
``core/logtail.py``         incremental log reader
``pages/monitor.py``        UI construction only (this file) + two refresh loops

The upper area is a compact matrix: one row per cell name, one small shape per
job node. LVS / PEX are told apart by shape (diamond vs circle), while every
shape takes its colour from the global status palette. Clicking a shape shows
that job's information in the panel on the right. All visual tokens come from
``MonitorStyle`` resolved from the global config + the main window's global
theme; two independent QTimers drive task refresh and log tailing.
"""

from __future__ import annotations

import os
import re

from PyQt5.QtCore import QPointF, QRect, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPolygon,
    QTextCharFormat,
    QTextCursor,
)
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.logtail import LogTailReader
from core.monitor_config import CONFIG, STATE_LABELS, STATES, MonitorConfig, MonitorStyle
from core.task_model import TaskBoardModel, node_label
from glass.base import GlassMixin
from glass.painter import rounded_path, to_qcolor
from glass.widgets import (
    GlassButton,
    GlassCheckBox,
    GlassComboBox,
    GlassFrame,
    GlassLabel,
    GlassLineEdit,
    GlassSplitter,
    GlassTextEdit,
    GlassWidget,
)


def _mono_font(css: str) -> QFont:
    """Resolve the theme's mono stack to an installed font."""
    available = set(QFontDatabase().families())
    for family in (part.strip().strip("'\"") for part in (css or "").split(",")):
        if family and family in available:
            font = QFont(family)
            font.setPointSize(10)
            return font
    font = QFont("monospace")
    font.setPointSize(10)
    return font


# ---------------------------------------------------------------------------
# Upper area: KPI cards
# ---------------------------------------------------------------------------

class GlassStatCard(GlassFrame):
    """One liquid-glass KPI card; all tokens come from MonitorStyle."""

    def __init__(self, state: str, parent=None):
        super().__init__(parent)
        self.state = state
        self.value = 0
        self._style: MonitorStyle = None
        self.setMinimumHeight(72)
        self.setObjectName("monitorCard")
        self.setAttribute(Qt.WA_Hover, True)

    def set_style(self, style: MonitorStyle):
        self._style = style
        self.update()

    def set_value(self, value: int):
        self.value = int(value)
        self.update()

    def paintEvent(self, event):
        # GlassMixin draws the frosted body from the main window's global theme;
        # the card only adds the config-driven soft shade, status rule and text.
        super().paintEvent(event)
        s = self._style
        if s is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        path = rounded_path(rect, s.radius, 1.0)

        shade_h = max(8, min(rect.height() // 2, 6 + s.shadow_blur // 2))
        shade = QLinearGradient(rect.left(), rect.bottom() - shade_h,
                                rect.left(), rect.bottom())
        shade.setColorAt(0.0, QColor(0, 0, 0, 0))
        shade.setColorAt(1.0, to_qcolor(s.shadow, 0.55))
        p.setClipPath(path)
        p.fillPath(path, shade)
        p.setClipping(False)

        accent = to_qcolor(s.color(self.state))
        bar = QRect(rect.left() + s.radius, rect.top() + 1,
                    max(8, rect.width() - 2 * s.radius), 2)
        p.setPen(Qt.NoPen)
        p.setBrush(accent)
        p.drawRoundedRect(bar, 1, 1)

        label = STATE_LABELS.get(self.state, self.state.upper())
        font = QFont(self.font())
        font.setPixelSize(10)
        font.setBold(True)
        p.setFont(font)
        p.setPen(to_qcolor(s.text_dim))
        p.drawText(QRect(rect.left() + 14, rect.top() + 14, rect.width() - 28, 16),
                   Qt.AlignLeft | Qt.AlignVCenter, label)
        font.setPixelSize(24)
        font.setBold(True)
        p.setFont(font)
        p.setPen(accent)
        p.drawText(QRect(rect.left() + 14, rect.top() + 30, rect.width() - 28, 32),
                   Qt.AlignLeft | Qt.AlignVCenter, str(self.value))
        p.end()


# ---------------------------------------------------------------------------
# Upper area: cellname column + compact shape matrix
# ---------------------------------------------------------------------------

def _shape_of(node: str, style: MonitorStyle) -> str:
    if node == "script_prep":
        return style.shape_prep
    if node == "lvs":
        return style.shape_lvs
    return style.shape_pex


class JobCell(QWidget):
    """One compact matrix shape: independent status, colour, tooltip, click."""

    clicked = pyqtSignal(object, str)          # (task, node)

    def __init__(self, task, node, state, style: MonitorStyle, parent=None):
        super().__init__(parent)
        self.setObjectName("jobCell")
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self._task = task
        self.node = node
        self.caption = node_label(node)
        self.status = state.status.value
        self.progress = state.progress
        self._style = style
        self._selected = False
        self.setFixedSize(style.cell_size, style.cell_size)
        self.setToolTip(task.node_tooltip(node))

    def set_selected(self, value: bool):
        if value != self._selected:
            self._selected = bool(value)
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._task, self.node)
            event.accept()
            return
        super().mousePressEvent(event)

    def _shape_path(self, rect, shape):
        path = QPainterPath()
        if shape == "circle":
            path.addEllipse(rect.center(),
                            rect.width() / 2.0 - 1, rect.height() / 2.0 - 1)
        elif shape == "diamond":
            cx, cy = rect.center().x(), rect.center().y()
            hw, hh = rect.width() / 2.0 - 1, rect.height() / 2.0 - 1
            path.moveTo(cx, cy - hh)
            path.lineTo(cx + hw, cy)
            path.lineTo(cx, cy + hh)
            path.lineTo(cx - hw, cy)
            path.closeSubpath()
        else:
            r = rect.adjusted(1, 1, -1, -1)
            path.addRoundedRect(float(r.left()), float(r.top()),
                                float(r.width()), float(r.height()),
                                self._style.cell_radius, self._style.cell_radius)
        return path

    def paintEvent(self, event):
        s = self._style
        if s is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        shape = _shape_of(self.node, s)
        path = self._shape_path(rect, shape)
        colour = to_qcolor(s.color(self.status), s.cell_solid_alpha)
        mark = to_qcolor(s.cell_mark)

        # glass wash under the solid status colour
        p.fillPath(path, to_qcolor(s.fill(self.status)))
        p.fillPath(path, colour)
        p.setPen(QPen(to_qcolor(s.node_rim), 1.0))
        p.drawPath(path)
        if self._selected:
            p.setPen(QPen(to_qcolor(s.heading), 1.8))
            p.drawPath(path)

        # status glyph
        cx, cy = rect.center().x(), rect.center().y()
        r = max(2.2, rect.width() / 7.0)
        pen = QPen(mark, 1.8)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        if self.status == "success":
            p.drawLine(QPointF(cx - r, cy), QPointF(cx - r / 3, cy + r * 0.8))
            p.drawLine(QPointF(cx - r / 3, cy + r * 0.8), QPointF(cx + r, cy - r * 0.7))
        elif self.status == "failed":
            p.drawLine(QPointF(cx - r, cy - r), QPointF(cx + r, cy + r))
            p.drawLine(QPointF(cx + r, cy - r), QPointF(cx - r, cy + r))
        elif self.status == "skipped":
            p.drawLine(QPointF(cx - r, cy + r * 0.6), QPointF(cx + r, cy - r * 0.6))
        elif self.status == "running":
            p.setPen(Qt.NoPen)
            p.setBrush(mark)
            p.drawEllipse(QPointF(cx, cy), r * 0.7, r * 0.7)
        else:     # waiting
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(mark, 1.1))
            p.drawEllipse(QPointF(cx, cy), r * 0.65, r * 0.65)
        p.end()


class JobMatrixRow(QWidget):
    """One row: cell name on the left, ordered compact shapes on the right."""

    def __init__(self, task, style: MonitorStyle, alternate=False, parent=None):
        super().__init__(parent)
        self.setObjectName("jobMatrixRow")
        self._style = style
        self._alternate = alternate
        self.task = task
        self._cells = []
        self.setFixedHeight(style.matrix_row_height)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(style.spacing, 1, style.spacing, 1)
        layout.setSpacing(style.cell_gap)

        self._name = QLabel(task.cell)
        self._name.setObjectName("jobCellName")
        font = QFont(self.font())
        font.setPixelSize(11)
        self._name.setFont(font)
        self._name.setFixedWidth(style.cellname_width)
        self._name.setToolTip(task.tooltip())
        layout.addWidget(self._name)

        for node in task.nodes():
            cell = JobCell(task, node, task.stages[node], style)
            layout.addWidget(cell)
            self._cells.append(cell)
        layout.addStretch()

    def cells(self):
        return list(self._cells)

    def set_style(self, style: MonitorStyle):
        self._style = style
        self.setFixedHeight(style.matrix_row_height)
        self._name.setFixedWidth(style.cellname_width)
        self.layout().setContentsMargins(style.spacing, 1, style.spacing, 1)
        self.layout().setSpacing(style.cell_gap)
        for cell in self._cells:
            cell.setFixedSize(style.cell_size, style.cell_size)
        self.update()

    def paintEvent(self, event):
        s = self._style
        if s is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect().adjusted(1, 0, -1, 0)
        path = rounded_path(rect, s.cell_radius, 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(to_qcolor(s.row_bg_alt if self._alternate else s.row_bg))
        p.drawPath(path)
        p.end()


class JobMatrixView(QScrollArea):
    """Scrollable compact matrix; emits cellSelected(task, node) on click."""

    cellSelected = pyqtSignal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("jobMatrix")
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._container = QWidget()
        self._container.setObjectName("jobMatrixContainer")
        self._layout = QVBoxLayout(self._container)
        self._layout.setAlignment(Qt.AlignTop)
        self.setWidget(self._container)
        self._style: MonitorStyle = None
        self._tasks = []
        self._rows = []
        self._selected = None            # (task.key, node)

    def set_style(self, style: MonitorStyle):
        self._style = style
        self._layout.setContentsMargins(style.spacing, style.spacing,
                                        style.spacing, style.spacing)
        self._layout.setSpacing(style.matrix_row_gap)
        self.set_tasks(self._tasks)

    def set_tasks(self, tasks):
        """Rebuild rows from a model snapshot (refresh layer owns timing)."""
        self._tasks = list(tasks)
        for row in self._rows:
            self._layout.removeWidget(row)
            row.setParent(None)
            row.deleteLater()
        self._rows = []
        if self._style is None:
            return
        for index, task in enumerate(self._tasks):
            row = JobMatrixRow(task, self._style, alternate=bool(index % 2))
            for cell in row.cells():
                cell.clicked.connect(self._on_cell_clicked)
                if self._selected == (task.key, cell.node):
                    cell.set_selected(True)
            self._layout.addWidget(row)
            self._rows.append(row)
        for row in self._rows:
            row.show()
        self._layout.activate()
        self._container.updateGeometry()

    def _on_cell_clicked(self, task, node):
        self._selected = (task.key, node)
        for row in self._rows:
            for cell in row.cells():
                cell.set_selected(cell.node == node and cell._task.key == task.key)
        self.cellSelected.emit(task, node)

    def clear_selection(self):
        self._selected = None
        for row in self._rows:
            for cell in row.cells():
                cell.set_selected(False)


class JobDetailPanel(GlassFrame):
    """Right-hand information panel for the clicked job shape."""

    def __init__(self, style: MonitorStyle, parent=None):
        super().__init__(parent)
        self.setObjectName("jobDetail")
        self._style = style
        self.setMinimumWidth(180)
        self._current = None
        root = QVBoxLayout(self)
        root.setContentsMargins(style.spacing, style.spacing,
                                style.spacing, style.spacing)
        root.setSpacing(6)

        self._title = GlassLabel("JOB DETAIL", role="eyebrow")
        root.addWidget(self._title)
        # The empty-state hint row is gone; the heading only carries the
        # selected job name and starts completely blank.
        self._heading = GlassLabel("", role="heading")
        self._heading.hide()

        self._fields = {}
        for key, caption in (("cell", "CELL"), ("node", "NODE"),
                             ("status", "STATUS")):
            row = QHBoxLayout()
            row.setSpacing(6)
            label = GlassLabel(caption, role="dim")
            label.setFixedWidth(72)
            value = GlassLineEdit()
            value.setReadOnly(True)
            row.addWidget(label)
            row.addWidget(value, 1)
            root.addLayout(row)
            self._fields[key] = value

        self._detail = GlassTextEdit()
        self._detail.setObjectName("jobDetailLog")
        self._detail.setReadOnly(True)
        self._detail.setLineWrapMode(GlassTextEdit.NoWrap)
        root.addWidget(self._detail, 1)
        self._open_log = GlassButton("Open Job Log")
        self._open_log.setEnabled(False)
        self._open_log.clicked.connect(self.open_job_log)
        root.addWidget(self._open_log)

    def set_style(self, style: MonitorStyle):
        self._style = style
        self.update()

    def show_job(self, task, node):
        state = task.stages[node]
        self._current = (task, node)
        self._heading.setText("%s · %s" % (task.cell, node_label(node)))
        self._heading.show()
        values = {
            "cell": task.cell,
            "node": node.upper(),
            "status": state.status.value.upper(),
        }
        for key, value in values.items():
            self._fields[key].setText(value)
        lines = [task.node_tooltip(node).replace("<br>", "\n")
                 .replace("<b>", "").replace("</b>", "")
                 .replace("<i>", "").replace("</i>", "")]
        if task.detail:
            lines.append("\n%s" % task.detail)
        self._detail.setPlainText("\n".join(lines))
        self._open_log.setEnabled(False)

    def clear_job(self):
        self._current = None
        self._heading.clear()
        self._heading.hide()
        for field in self._fields.values():
            field.clear()
        self._detail.clear()
        self._open_log.setEnabled(False)

    def open_job_log(self):
        if self._current is None:
            return
        task, node = self._current
        path = task.stages[node].message
        if path and os.path.isfile(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))


# ---------------------------------------------------------------------------
# Lower area: log panel
# ---------------------------------------------------------------------------

class LogPanel(GlassFrame):
    """Read-only mono-spaced log view + auto-scroll + result/log open buttons."""

    def __init__(self, config: MonitorConfig, parent=None):
        super().__init__(parent)
        self.setObjectName("monitorCard")
        self._config = config
        self._style: MonitorStyle = None
        self._result_dirs = []
        self._log_path = None
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(8)
        # Log path sits on the far left, no caption / "FLOW LOG" label.
        self._notice = GlassLabel("", role="dim")
        self._notice.setObjectName("monitorHint")
        head.addWidget(self._notice, 1)
        self._auto = GlassCheckBox("自动滚动")
        self._auto.setChecked(True)
        self._auto.setFixedWidth(96)
        head.addWidget(self._auto)
        self._open_result = GlassButton("Open Result")
        self._open_result.setFixedHeight(30)
        self._open_result.clicked.connect(self.open_result)
        head.addWidget(self._open_result)
        self._open_log = GlassButton("Open Log")
        self._open_log.setFixedHeight(30)
        self._open_log.clicked.connect(self.open_log)
        head.addWidget(self._open_log)
        root.addLayout(head)

        self._view = GlassTextEdit()
        self._view.setObjectName("logView")
        self._view.setReadOnly(True)
        self._view.setLineWrapMode(GlassTextEdit.NoWrap)
        root.addWidget(self._view, 1)

    # -- style / notice -----------------------------------------------------
    def set_style(self, style: MonitorStyle):
        self._style = style
        self._view.setFont(_mono_font(style.mono_font))
        self.apply_highlight("")

    def set_notice(self, text: str):
        if text != self._notice.text():
            self._notice.setText(text)

    # -- external integration (PEX page) -----------------------------------
    def set_log_path(self, path):
        self._log_path = str(path) if path else None

    def set_result_dirs(self, dirs):
        self._result_dirs = [p for p in (dirs or []) if p and os.path.isdir(p)]

    def open_result(self):
        if not self._result_dirs:
            self.set_notice("结果目录尚未生成 / Result not ready")
            return
        path = self._result_dirs[0]
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.set_notice("无法打开结果目录：%s" % path)

    def open_log(self):
        path = self._log_path or str(self._config.resolved_log_path())
        if not os.path.isfile(path):
            self.set_notice("日志文件尚未生成：%s" % path)
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.set_notice("无法打开日志文件：%s" % path)

    # -- append / highlight (unchanged core) --------------------------------
    def append_lines(self, lines):
        if not lines:
            return
        bar = self._view.verticalScrollBar()
        previous = bar.value()
        cursor = QTextCursor(self._view.document())
        cursor.movePosition(QTextCursor.End)
        cursor.insertText("\n".join(lines) + "\n")

        max_lines = self._config.max_log_lines
        doc = self._view.document()
        extra = doc.blockCount() - max_lines
        if extra > 0:
            trim = QTextCursor(doc)
            trim.movePosition(QTextCursor.Start)
            trim.movePosition(QTextCursor.Down, QTextCursor.KeepAnchor, extra)
            trim.removeSelectedText()

        if self._auto.isChecked():
            self._view.moveCursor(QTextCursor.End)
            bar.setValue(bar.maximum())
        else:
            bar.setValue(min(previous, bar.maximum()))
        self.apply_highlight("")

    def apply_highlight(self, query):
        if self._style is None:
            return
        self._view.setExtraSelections([])
        needle = (query or "").strip()
        if not needle:
            return
        fmt = QTextCharFormat()
        fmt.setBackground(to_qcolor(self._style.highlight))
        fmt.setForeground(to_qcolor(self._style.highlight_text))
        doc = self._view.document()
        cursor = QTextCursor(doc)
        selections = []
        limit = self._config.max_highlights
        while len(selections) < limit:
            cursor = doc.find(needle, cursor)
            if cursor.isNull():
                break
            selection = GlassTextEdit.ExtraSelection()
            selection.cursor = cursor
            selection.format = fmt
            selections.append(selection)
        self._view.setExtraSelections(selections)


# ---------------------------------------------------------------------------
# Page: composes the two areas and owns the two independent timers
# ---------------------------------------------------------------------------

class TaskMonitorPage(GlassWidget):
    """Flow Monitor: upper job matrix + lower log panel."""

    # Kept for the window's existing signal wiring.
    retryCellRequested = pyqtSignal(str)
    retryLvsRequested = pyqtSignal(str)
    retryPexRequested = pyqtSignal(str, str)

    def __init__(self, config: MonitorConfig = None, parent=None):
        super().__init__(parent)
        self.setObjectName("monitorRoot")
        self.config = config or CONFIG
        self.style = self.config.resolve()
        self.model = TaskBoardModel()
        self.reader = LogTailReader(self.config.resolved_log_path(),
                                    self.config.max_read_bytes)
        self._filter_query = ""
        self._filter_state = ""
        self._build()

        # Two independent timers, intervals from the global config.
        self.task_timer = QTimer(self)
        self.task_timer.setInterval(self.config.task_interval_ms)
        self.task_timer.timeout.connect(self.refresh_tasks)
        self.log_timer = QTimer(self)
        self.log_timer.setInterval(self.config.log_interval_ms)
        self.log_timer.timeout.connect(self.refresh_log)
        self.task_timer.start()
        self.log_timer.start()

        # Start with an empty board. Jobs arrive only through the public push
        # interface (push_status / push_tasks), never from a built-in demo.
        self.refresh_tasks()
        self.refresh_log()

    # -- UI construction ----------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(self.style.spacing, self.style.spacing,
                                self.style.spacing, self.style.spacing)
        root.setSpacing(self.style.spacing)

        self.splitter = GlassSplitter(Qt.Vertical, self)
        upper = GlassFrame()
        upper.setObjectName("monitorCard")
        lower = LogPanel(self.config)
        self.splitter.addWidget(upper)
        self.splitter.addWidget(lower)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        root.addWidget(self.splitter, 1)
        self.log_panel = lower

        up = QVBoxLayout(upper)
        up.setContentsMargins(14, 12, 14, 14)
        up.setSpacing(10)

        # ---- upper: KPI cards ---------------------------------------------
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self._cards = {}
        for state in STATES:
            card = GlassStatCard(state)
            cards.addWidget(card, 1)
            self._cards[state] = card
        up.addLayout(cards)

        # ---- upper: search + filter ---------------------------------------
        tools = QHBoxLayout()
        tools.setSpacing(8)
        self._search = GlassLineEdit(placeholder="cell 名称 / 节点 / 节点状态",
                                     leading_icon="emoji-search")
        self._search.setFixedWidth(230)
        self._search.returnPressed.connect(self.apply_filter)
        tools.addWidget(self._search)
        self._state_combo = GlassComboBox()
        self._state_combo.setFixedWidth(150)
        self._state_combo.addItem("全部状态 / ALL", "")
        for state in STATES[1:]:
            self._state_combo.addItem(STATE_LABELS[state], state)
        tools.addWidget(self._state_combo)
        self._filter_button = GlassButton("筛选", arrow=True)
        self._filter_button.setFixedHeight(32)
        self._filter_button.setMinimumWidth(88)
        self._filter_button.clicked.connect(self.apply_filter)
        tools.addWidget(self._filter_button)
        clear = GlassButton("清除")
        clear.setFixedHeight(32)
        clear.setMinimumWidth(72)
        clear.clicked.connect(self.clear_filter)
        tools.addWidget(clear)
        tools.addStretch()
        self._result = GlassLabel("", role="dim")
        self._result.setObjectName("monitorHint")
        tools.addWidget(self._result)
        up.addLayout(tools)

        # ---- upper: matrix (left) + detail (right) ------------------------
        body = GlassSplitter(Qt.Horizontal)
        body.setObjectName("jobBodySplitter")
        self.matrix = JobMatrixView()
        self.detail = JobDetailPanel(self.style)
        body.addWidget(self.matrix)
        body.addWidget(self.detail)
        body.setStretchFactor(0, 2)
        body.setStretchFactor(1, 1)
        body.setSizes([600, 300])
        body.setCollapsible(1, False)
        up.addWidget(body, 1)
        self.body_splitter = body
        self.matrix.cellSelected.connect(self._on_cell_selected)
        self.apply_style()

    # -- configuration / theme ---------------------------------------------
    def paintEvent(self, event):
        s = self.style
        p = QPainter(self)
        grad = QLinearGradient(0, 0, self.width() * 0.35, self.height())
        grad.setColorAt(0.0, to_qcolor(s.canvas_top))
        grad.setColorAt(1.0, to_qcolor(s.canvas_bottom))
        p.fillRect(self.rect(), grad)
        p.end()

    def apply_style(self):
        """Re-resolve every token from the main window's global theme."""
        self.style = self.config.resolve(widget=self)
        s = self.style
        self.setStyleSheet(self.config.stylesheet(self.style))
        for widget in self.findChildren(QWidget):
            if isinstance(widget, GlassMixin):
                widget.glass_blur = False
            role = getattr(widget, "_role", None)
            ink = (s.text_dim if role in ("dim", "eyebrow", "muted") else
                   s.heading if role in ("title", "heading", "kpi") else s.text)
            palette = widget.palette()
            palette.setColor(QPalette.WindowText, to_qcolor(ink))
            palette.setColor(QPalette.ButtonText, to_qcolor(ink))
            palette.setColor(QPalette.Text, to_qcolor(ink))
            palette.setColor(QPalette.PlaceholderText, to_qcolor(s.text_muted))
            palette.setColor(QPalette.Highlight, to_qcolor(s.accent_a))
            palette.setColor(QPalette.HighlightedText, to_qcolor(s.heading))
            widget.setPalette(palette)
            if isinstance(widget, (GlassLabel, GlassLineEdit, GlassButton,
                                   GlassComboBox, GlassCheckBox)):
                clean = re.sub(r"\s*color\s*:\s*[^;]+;", "", widget.styleSheet() or "")
                widget.setStyleSheet(clean + " color: %s;" % ink)
                widget.setPalette(palette)
        for card in self._cards.values():
            card.set_style(self.style)
        self.matrix.set_style(self.style)
        self.detail.set_style(self.style)
        self.log_panel.set_style(self.style)
        self.log_panel.set_notice("日志：%s" % self.config.resolved_log_path())
        self.update()

    def refresh_icons(self):
        """Called by the window when the scoped app theme changes."""
        self.apply_style()
        self.refresh_tasks()

    def set_config(self, config: MonitorConfig):
        """One-line style swap; timers and log reader follow the new config."""
        self.config = config
        self.reader.set_path(config.resolved_log_path())
        self.reader.max_bytes = config.max_read_bytes
        self.task_timer.setInterval(config.task_interval_ms)
        self.log_timer.setInterval(config.log_interval_ms)
        self.apply_style()

    # -- external push interface -------------------------------------------
    def push_status(self, cell, corner, stage, status, message="", progress=None):
        """External status update; does not force an immediate repaint."""
        ok = self.model.push_status(cell, corner, stage, status, message, progress)
        if not ok:
            self._result.setText(self.model.last_error)
        return ok

    def push_tasks(self, tasks):
        return self.model.push_many(tasks)

    def set_log_path(self, path):
        self.reader.set_path(path)
        self.log_panel.set_log_path(path)
        self.log_panel.set_notice("日志：%s" % self.reader.path)

    def set_result_dirs(self, dirs):
        """PEX / external runner hands over its result directories."""
        self.log_panel.set_result_dirs(dirs)

    # -- refresh loop 1: tasks + cards --------------------------------------
    def apply_filter(self):
        self._filter_query = self._search.text()
        self._filter_state = self._state_combo.currentData() or ""
        self.refresh_tasks()

    def clear_filter(self):
        self._search.clear()
        self._state_combo.setCurrentIndex(0)
        self.apply_filter()

    def _on_cell_selected(self, task, node):
        self.detail.show_job(task, node)

    def refresh_tasks(self):
        stats = self.model.stats()
        for state, value in stats.items():
            card = self._cards.get(state)
            if card is not None:
                card.set_value(value)
        tasks = self.model.filter_tasks(self._filter_query, self._filter_state)
        self.matrix.set_tasks(tasks)
        keys = {task.key for task in tasks}
        if self.matrix._selected and self.matrix._selected[0] not in keys:
            self.matrix.clear_selection()
            self.detail.clear_job()
        if not tasks:
            self._result.setText("无匹配任务 / No matching cells")
        else:
            nodes = sum(len(task.nodes()) for task in tasks)
            self._result.setText("%d cells · %d nodes · %d total"
                                 % (len(tasks), nodes, stats["total"]))

    # -- refresh loop 2: incremental log ------------------------------------
    def refresh_log(self):
        lines, notice = self.reader.read_new()
        if lines:
            self.log_panel.append_lines(lines)
        if notice:
            self.log_panel.set_notice(notice)
        elif not self.log_panel._notice.text().startswith("日志："):
            self.log_panel.set_notice("日志：%s" % self.reader.path)

    # -- lifecycle ----------------------------------------------------------
    def closeEvent(self, event):
        self.task_timer.stop()
        self.log_timer.stop()
        super().closeEvent(event)
