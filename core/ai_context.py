#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Conversation + context model for the AI assistant page.

Patterns borrowed from mainstream AI chat UIs (ChatGPT / Claude / Open WebUI):

* persistent conversations with auto-generated titles and search
* a **visible** context budget: system prompt + pinned messages + recent N
  turns + a compressed summary of older messages (sliding window)
* selective memory: the user can pin, compact or clear what the model sees
* no backend coupling — the UI only reads snapshots and pushes messages
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class Message:
    role: str                     # "user" | "assistant" | "system"
    text: str
    created_at: float = field(default_factory=time.time)
    pinned: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def to_dict(self):
        return {"role": self.role, "text": self.text,
                "created_at": self.created_at, "pinned": self.pinned,
                "id": self.id}

    @classmethod
    def from_dict(cls, data):
        return cls(role=data.get("role", "user"), text=data.get("text", ""),
                   created_at=data.get("created_at", time.time()),
                   pinned=bool(data.get("pinned", False)),
                   id=data.get("id", uuid.uuid4().hex[:8]))


@dataclass
class Conversation:
    title: str = "新对话"
    messages: List[Message] = field(default_factory=list)
    system_prompt: str = "You are an analog circuit design assistant."
    context_turns: int = 12
    context_enabled: bool = True
    summary: str = ""
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def to_dict(self):
        return {"title": self.title,
                "messages": [m.to_dict() for m in self.messages],
                "system_prompt": self.system_prompt,
                "context_turns": self.context_turns,
                "context_enabled": self.context_enabled,
                "summary": self.summary,
                "created_at": self.created_at,
                "updated_at": self.updated_at, "id": self.id}

    @classmethod
    def from_dict(cls, data):
        return cls(title=data.get("title", "新对话"),
                   messages=[Message.from_dict(m) for m in data.get("messages", [])],
                   system_prompt=data.get("system_prompt",
                                          "You are an analog circuit design assistant."),
                   context_turns=int(data.get("context_turns", 12)),
                   context_enabled=bool(data.get("context_enabled", True)),
                   summary=data.get("summary", ""),
                   created_at=data.get("created_at", time.time()),
                   updated_at=data.get("updated_at", time.time()),
                   id=data.get("id", uuid.uuid4().hex[:8]))


def estimate_tokens(text: str) -> int:
    """Cheap, deterministic approximation (~4 characters per token)."""
    return max(0, (len(text or "") + 3) // 4)


class ConversationStore:
    """In-memory store with optional JSON persistence under ~/.analog_cad."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or Path.home() / ".analog_cad" / "conversations.json")
        self._conversations: Dict[str, Conversation] = {}
        self.active_id: str = ""
        self.load()

    # -- persistence --------------------------------------------------------
    def load(self):
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for item in data.get("conversations", []):
                    conv = Conversation.from_dict(item)
                    self._conversations[conv.id] = conv
                self.active_id = data.get("active_id", "")
        except Exception:
            self._conversations = {}
            self.active_id = ""

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"active_id": self.active_id,
                       "conversations": [c.to_dict()
                                         for c in self._conversations.values()]}
            self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
        except Exception:
            pass                      # persistence is best-effort only

    # -- conversation lifecycle --------------------------------------------
    def conversations(self) -> List[Conversation]:
        return sorted(self._conversations.values(),
                      key=lambda c: c.updated_at, reverse=True)

    def new_conversation(self, title="新对话") -> Conversation:
        conv = Conversation(title=title)
        self._conversations[conv.id] = conv
        self.active_id = conv.id
        self.save()
        return conv

    def delete(self, conv_id: str):
        self._conversations.pop(conv_id, None)
        if self.active_id == conv_id:
            self.active_id = next(iter(self._conversations), "")
        self.save()

    def rename(self, conv_id: str, title: str):
        conv = self._conversations.get(conv_id)
        if conv is not None and title.strip():
            conv.title = title.strip()
            conv.updated_at = time.time()
            self.save()

    def set_active(self, conv_id: str):
        if conv_id in self._conversations:
            self.active_id = conv_id
            self.save()

    @property
    def active(self) -> Conversation:
        conv = self._conversations.get(self.active_id)
        if conv is None:
            conv = self.new_conversation()
        return conv

    def search(self, query: str) -> List[Conversation]:
        needle = (query or "").strip().lower()
        if not needle:
            return self.conversations()
        return [c for c in self.conversations()
                if needle in c.title.lower()
                or any(needle in m.text.lower() for m in c.messages)]

    # -- messages -----------------------------------------------------------
    def add_message(self, role: str, text: str, conv_id: str = None) -> Message:
        conv = self._conversations.get(conv_id or self.active_id) or self.active
        message = Message(role=role, text=text)
        conv.messages.append(message)
        conv.updated_at = time.time()
        if conv.title == "新对话" and role == "user":
            # ChatGPT-style auto title from the first user message
            conv.title = (text.strip().splitlines()[0][:24] or "新对话")
        self.save()
        return message

    def toggle_pinned(self, message_id: str):
        for msg in self.active.messages:
            if msg.id == message_id:
                msg.pinned = not msg.pinned
                self.save()
                return msg.pinned
        return False

    # -- context window -----------------------------------------------------
    def context_messages(self, conv: Conversation = None) -> List[Dict[str, str]]:
        """What the model would see: system + summary + pinned + recent N."""
        conv = conv or self.active
        if not conv.context_enabled:
            return [{"role": "system", "content": conv.system_prompt}]
        out = [{"role": "system", "content": conv.system_prompt}]
        if conv.summary:
            out.append({"role": "system",
                        "content": "Compressed history: %s" % conv.summary})
        recent = conv.messages[-conv.context_turns:]
        recent_ids = {m.id for m in recent}
        pinned = [m for m in conv.messages if m.pinned and m.id not in recent_ids]
        for msg in pinned + recent:
            out.append({"role": msg.role, "content": msg.text})
        return out

    def context_stats(self, conv: Conversation = None) -> Dict[str, int]:
        conv = conv or self.active
        messages = self.context_messages(conv)
        tokens = sum(estimate_tokens(m.get("content", "")) for m in messages)
        return {"turns": min(len(conv.messages), conv.context_turns) if conv.context_enabled else 0,
                "limit": conv.context_turns,
                "tokens": tokens,
                "messages": len(messages),
                "pinned": sum(1 for m in conv.messages if m.pinned),
                "compressed": 1 if conv.summary else 0}

    def compact_history(self, conv: Conversation = None) -> str:
        """Summarise everything outside the recent window into one string."""
        conv = conv or self.active
        old = conv.messages[:-conv.context_turns] if conv.context_turns > 0 else conv.messages[:-1]
        if not old:
            return conv.summary
        lines = ["%s: %s" % (m.role, m.text.strip().replace("\n", " ")[:120])
                 for m in old if not m.pinned]
        summary = "; ".join(lines)[:800]
        conv.summary = (conv.summary + " | " + summary).strip(" |")[:1200] if conv.summary else summary
        self.save()
        return conv.summary

    def clear_context(self, conv: Conversation = None):
        conv = conv or self.active
        conv.summary = ""
        for msg in conv.messages:
            msg.pinned = False
        conv.messages.clear()
        conv.updated_at = time.time()
        self.save()
