#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI assistant page with conversations, history and visible context control.

Interaction patterns follow mainstream AI chat UIs (ChatGPT / Claude /
Open WebUI): a left sidebar with "New chat" + searchable history, a centre
conversation with message actions, and a legible context budget (system prompt
+ pinned messages + recent N turns + compressed summary). Every widget is a
glass component so the page follows the main window's liquid-glass theme.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QVBoxLayout,
)

from core.ai_context import Conversation, ConversationStore
from glass.theme import current_theme
from glass.widgets import (
    GlassButton,
    GlassCheckBox,
    GlassComboBox,
    GlassFrame,
    GlassLabel,
    GlassLineEdit,
    GlassScrollArea,
    GlassSplitter,
    GlassSpinBox,
    GlassTextEdit,
    GlassWidget,
)

WELCOME = (
    "AI 助手已就绪。左侧可以新建对话、搜索历史对话；"
    "顶部显示当前上下文占用，支持固定消息、压缩历史与清空上下文。\n"
    "连接后端到 sendRequested 信号后即可收到真实回复。"
)

MODELS = ("Hunyuan / 均衡", "GPT-4o", "Claude Sonnet", "Local / Ollama")


class ChatInput(GlassTextEdit):
    """Multi-line composer: Enter sends, Shift+Enter inserts a newline."""

    submitted = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("chatInput")
        self.setFixedHeight(64)
        self.setPlaceholderText("Ask about your analog design…  (Enter 发送 / Shift+Enter 换行)")

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if not (event.modifiers() & Qt.ShiftModifier):
                self.submitted.emit()
                event.accept()
                return
        super().keyPressEvent(event)

    def take_text(self) -> str:
        text = self.toPlainText().strip()
        self.clear()
        return text


class HistoryItem(GlassWidget):
    """One row in the conversation list: title + delete button."""

    selected = pyqtSignal(str)
    deleted = pyqtSignal(str)

    def __init__(self, conv: Conversation, active=False, parent=None):
        super().__init__(parent)
        self.setObjectName("chatHistoryItem")
        self.conv_id = conv.id
        self._active = active
        self.setFixedHeight(38)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 2, 4, 2)
        row.setSpacing(4)
        self._title = GlassButton(conv.title)
        self._title.setObjectName("chatHistoryTitle")
        self._title.setFixedHeight(30)
        self._title.clicked.connect(lambda: self.selected.emit(self.conv_id))
        row.addWidget(self._title, 1)
        self._delete = GlassButton("×")
        self._delete.setObjectName("chatHistoryDelete")
        self._delete.setFixedSize(26, 26)
        self._delete.setToolTip("删除对话")
        self._delete.clicked.connect(lambda: self.deleted.emit(self.conv_id))
        row.addWidget(self._delete)

    def paintEvent(self, event):
        p = super().paintEvent(event)      # keep glass painting
        if self._active:
            from PyQt5.QtGui import QPainter, QColor
            from glass.painter import to_qcolor, rounded_path
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, True)
            t = current_theme(self)
            path = rounded_path(self.rect().adjusted(1, 1, -1, -1), t.radius_sm, 1.0)
            painter.setPen(Qt.NoPen)
            painter.setBrush(to_qcolor(t.accent_soft))
            painter.drawPath(path)
            painter.end()
        return p


class GlassChatPage(GlassWidget):
    """Context-managed AI chat with new/history conversations."""

    sendRequested = pyqtSignal(str)
    regenerateRequested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("aiChatRoot")
        # A bad persisted file must never leave the page empty: fall back to
        # an in-memory store instead of letting the constructor raise.
        try:
            self.store = ConversationStore()
            if not self.store.conversations():
                self.store.new_conversation()
        except Exception:
            self.store = ConversationStore.__new__(ConversationStore)
            self.store.path = None
            self.store._conversations = {}
            self.store.active_id = ""
            self.store.new_conversation()
        if not self.store.conversations():
            self.store.new_conversation()
        if not self.store.active.messages:
            self.store.add_message("assistant", WELCOME)
        self._build()
        self._refresh_history()
        self._render_messages()
        self._refresh_context()

    # -- construction -------------------------------------------------------
    def _build(self):
        t = current_theme(self)
        root = QHBoxLayout(self)
        root.setContentsMargins(t.space_lg, t.space_lg, t.space_lg, t.space_lg)
        root.setSpacing(t.space_md)

        root.addWidget(self._build_sidebar(), 0)
        root.addWidget(self._build_main(), 1)

    def _build_sidebar(self):
        t = current_theme(self)
        side = GlassFrame()
        side.setObjectName("chatSidebar")
        side.setFixedWidth(232)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(t.space_md, t.space_md, t.space_md, t.space_md)
        layout.setSpacing(t.space_sm)

        layout.addWidget(GlassLabel("CONVERSATIONS", role="eyebrow"))
        self._new = GlassButton("+  新对话", accent=True)
        self._new.setFixedHeight(34)
        self._new.clicked.connect(self._on_new)
        layout.addWidget(self._new)

        self._search = GlassLineEdit(placeholder="搜索历史对话",
                                     leading_icon="emoji-search")
        self._search.textChanged.connect(self._refresh_history)
        layout.addWidget(self._search)

        self._history_scroll = GlassScrollArea()
        self._history_scroll.setObjectName("chatHistoryScroll")
        self._history_scroll.setWidgetResizable(True)
        self._history_host = GlassWidget()
        self._history_host.setObjectName("chatHistoryHost")
        self._history_layout = QVBoxLayout(self._history_host)
        self._history_layout.setContentsMargins(0, 0, 0, 0)
        self._history_layout.setSpacing(4)
        self._history_layout.addStretch()
        self._history_scroll.setWidget(self._history_host)
        layout.addWidget(self._history_scroll, 1)

        self._history_count = GlassLabel("", role="dim")
        layout.addWidget(self._history_count)
        return side

    def _build_main(self):
        t = current_theme(self)
        main = GlassWidget()
        layout = QVBoxLayout(main)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(t.space_sm)

        # ---- header: title / model / context controls --------------------
        head = QHBoxLayout()
        head.setSpacing(t.space_sm)
        self._title = GlassLineEdit()
        self._title.setObjectName("chatTitle")
        self._title.setFixedWidth(190)
        self._title.setToolTip("重命名当前对话")
        self._title.editingFinished.connect(self._on_rename)
        head.addWidget(self._title)
        self._model = GlassComboBox()
        self._model.setFixedWidth(150)
        for name in MODELS:
            self._model.addItem(name, name)
        head.addWidget(self._model)
        head.addStretch()
        self._compact = GlassButton("压缩历史")
        self._compact.setFixedHeight(30)
        self._compact.setMinimumWidth(88)
        self._compact.clicked.connect(self._on_compact)
        head.addWidget(self._compact)
        self._clear = GlassButton("清空上下文")
        self._clear.setFixedHeight(30)
        self._clear.setMinimumWidth(100)
        self._clear.clicked.connect(self._on_clear)
        head.addWidget(self._clear)
        layout.addLayout(head)

        # ---- messages / composer splitter -------------------------------
        self._content_split = GlassSplitter(Qt.Vertical)
        self._content_split.setObjectName("chatContentSplitter")

        self._scroll = GlassScrollArea()
        self._scroll.setObjectName("chatScroll")
        self._scroll.setWidgetResizable(True)
        self._messages = GlassWidget()
        self._messages.setObjectName("chatMessages")
        self._message_layout = QVBoxLayout(self._messages)
        self._message_layout.setContentsMargins(t.space_md, t.space_md,
                                                t.space_md, t.space_md)
        self._message_layout.setSpacing(t.space_md)
        self._message_layout.addStretch()
        self._scroll.setWidget(self._messages)
        self._scroll.setMinimumHeight(160)
        self._content_split.addWidget(self._scroll)

        bottom = GlassWidget()
        bottom.setObjectName("chatComposerPane")
        dock = QVBoxLayout(bottom)
        dock.setContentsMargins(0, 0, 0, 0)
        dock.setSpacing(t.space_sm)

        # ---- context bar --------------------------------------------------
        ctx = QHBoxLayout()
        ctx.setSpacing(t.space_sm)
        self._context_toggle = GlassCheckBox("启用上下文")
        self._context_toggle.setChecked(True)
        self._context_toggle.toggled.connect(self._on_context_toggle)
        ctx.addWidget(self._context_toggle)
        ctx.addWidget(GlassLabel("最近轮数", role="dim"))
        self._turns = GlassSpinBox()
        self._turns.setRange(1, 50)
        self._turns.setValue(12)
        self._turns.setFixedWidth(64)
        self._turns.valueChanged.connect(self._on_turns)
        ctx.addWidget(self._turns)
        ctx.addStretch()
        self._context_label = GlassLabel("")
        self._context_label.setObjectName("chatContextLabel")
        ctx.addWidget(self._context_label)
        dock.addLayout(ctx)

        # ---- composer -----------------------------------------------------
        row = QHBoxLayout()
        row.setSpacing(t.space_sm)
        self._input = ChatInput()
        self._input.submitted.connect(self._send_current_text)
        row.addWidget(self._input, 1)
        self._send = GlassButton("Send", accent=True)
        self._send.setFixedSize(64, 52)
        self._send.clicked.connect(self._send_current_text)
        row.addWidget(self._send)
        dock.addLayout(row)

        bottom.setMinimumHeight(110)
        self._content_split.addWidget(bottom)
        self._content_split.setStretchFactor(0, 4)
        self._content_split.setStretchFactor(1, 1)
        self._content_split.setSizes([620, 150])
        layout.addWidget(self._content_split, 1)
        return main

    # -- history ------------------------------------------------------------
    def _refresh_history(self, _text=None):
        while self._history_layout.count() > 1:
            item = self._history_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        convs = self.store.search(self._search.text())
        for conv in convs:
            row = HistoryItem(conv, active=conv.id == self.store.active_id)
            row.selected.connect(self._on_select)
            row.deleted.connect(self._on_delete)
            self._history_layout.insertWidget(self._history_layout.count() - 1, row)
        self._history_count.setText("%d 个对话" % len(convs))

    def _on_new(self):
        self.store.new_conversation()
        self.store.add_message("assistant", WELCOME)
        self._refresh_history()
        self._render_messages()
        self._refresh_context()

    def _on_select(self, conv_id):
        self.store.set_active(conv_id)
        self._refresh_history()
        self._render_messages()
        self._refresh_context()

    def _on_delete(self, conv_id):
        self.store.delete(conv_id)
        if not self.store.conversations():
            self.store.new_conversation()
            self.store.add_message("assistant", WELCOME)
        self._refresh_history()
        self._render_messages()
        self._refresh_context()

    def _on_rename(self):
        self.store.rename(self.store.active_id, self._title.text())
        self._refresh_history()

    # -- messages -----------------------------------------------------------
    def _clear_message_widgets(self):
        while self._message_layout.count() > 1:
            item = self._message_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _render_messages(self):
        self._clear_message_widgets()
        conv = self.store.active
        if not conv.messages:
            empty = GlassLabel(
                "暂无消息 · 在下方输入内容开始新对话", role="dim")
            empty.setWordWrap(True)
            self._message_layout.insertWidget(self._message_layout.count() - 1,
                                              empty)
        for message in conv.messages:
            self._message_layout.insertWidget(self._message_layout.count() - 1,
                                              self._bubble(message))
        self._title.setText(conv.title)
        self._context_toggle.setChecked(conv.context_enabled)
        self._turns.setValue(conv.context_turns)
        QTimer.singleShot(0, self._scroll_bottom)

    def _bubble(self, message):
        t = current_theme(self)
        row = GlassWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(t.space_sm)

        bubble = GlassFrame()
        bubble.setObjectName("chatBubble")
        bubble.glass_tier = "card"
        bubble.glass_accent = message.role == "user"
        bubble.glass_glow = message.role == "user"
        inner = QVBoxLayout(bubble)
        inner.setContentsMargins(t.space_md, t.space_sm, t.space_md, t.space_sm)
        inner.setSpacing(t.space_sm)
        label = GlassLabel(message.text, role="muted")
        label.setWordWrap(True)
        label.setMinimumWidth(320)
        label.setMaximumWidth(560)
        inner.addWidget(label)

        actions = QHBoxLayout()
        actions.setSpacing(4)
        pin = GlassButton("已固定" if message.pinned else "固定")
        pin.setObjectName("chatAction")
        pin.setFixedHeight(22)
        pin.setMinimumWidth(52)
        pin.clicked.connect(lambda _c=False, mid=message.id: self._on_pin(mid))
        actions.addWidget(pin)
        copy = GlassButton("复制")
        copy.setObjectName("chatAction")
        copy.setFixedHeight(22)
        copy.setMinimumWidth(52)
        copy.clicked.connect(lambda _c=False, text=message.text:
                            QApplication.clipboard().setText(text))
        actions.addWidget(copy)
        actions.addStretch()
        inner.addLayout(actions)

        if message.role == "user":
            layout.addStretch()
            layout.addWidget(bubble)
        else:
            layout.addWidget(bubble)
            layout.addStretch()
        return row

    def _on_pin(self, message_id):
        self.store.toggle_pinned(message_id)
        self._render_messages()
        self._refresh_context()

    def _scroll_bottom(self):
        bar = self._scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def append_message(self, role, text):
        """Public API: append and render one message (also used by backends)."""
        message = self.store.add_message(role, text)
        self._message_layout.insertWidget(self._message_layout.count() - 1,
                                          self._bubble(message))
        self._refresh_history()
        self._refresh_context()
        QTimer.singleShot(0, self._scroll_bottom)
        return message

    def reply(self, text):
        """Backend push: show an assistant reply."""
        return self.append_message("assistant", text)

    def _send_current_text(self):
        text = self._input.take_text()
        if not text:
            return
        self.append_message("user", text)
        self.sendRequested.emit(text)

    # -- context ------------------------------------------------------------
    def _refresh_context(self):
        conv = self.store.active
        stats = self.store.context_stats(conv)
        if conv.context_enabled:
            self._context_label.setText(
                "上下文 %d/%d 轮 · ~%d tokens · 固定 %d · 摘要 %d"
                % (stats["turns"], stats["limit"], stats["tokens"],
                   stats["pinned"], stats["compressed"]))
        else:
            self._context_label.setText("上下文已关闭 · 仅发送系统提示")
        self._title.setText(conv.title)

    def _on_compact(self):
        self.store.compact_history()
        self._refresh_context()

    def _on_clear(self):
        self.store.clear_context()
        self.store.add_message("assistant", "上下文已清空，开始新的上下文窗口。")
        self._render_messages()
        self._refresh_context()

    def _on_context_toggle(self, checked):
        conv = self.store.active
        conv.context_enabled = bool(checked)
        self.store.save()
        self._refresh_context()

    def _on_turns(self, value):
        conv = self.store.active
        conv.context_turns = int(value)
        self.store.save()
        self._refresh_context()

    def refresh_icons(self):
        self._render_messages()
        self._refresh_context()
        self.update()
