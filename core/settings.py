#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""XDG-compliant settings store (Linux only).

Migrated from func/settingsStore.py; the Windows-friendly ``~/.Analog_CAD``
hidden file becomes ``$XDG_CONFIG_HOME/analog_cad/setting.json``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from glass.theme import DEFAULT_THEME, THEMES


class GlassSettingsStore:
    DEFAULT_DATA = {"theme": DEFAULT_THEME, "animated": True}

    def __init__(self, path=None):
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        self.path = Path(path) if path else base / "analog_cad" / "setting.json"
        self._data = self._load()

    def _load(self):
        data = {}
        if self.path.is_file():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
        if not isinstance(data, dict):
            data = {}
        merged = dict(self.DEFAULT_DATA)
        merged.update(data)
        if merged.get("theme") not in THEMES:
            merged["theme"] = DEFAULT_THEME
        merged["animated"] = bool(merged.get("animated", True))
        if not self.path.is_file():
            self.save(merged)
        return merged

    def get_theme(self) -> str:
        return self._data["theme"]

    def set_theme(self, name: str):
        if name and self._data.get("theme") != name:
            self._data["theme"] = name
            self.save()

    @property
    def animated(self) -> bool:
        return bool(self._data.get("animated", True))

    def set_animated(self, enabled: bool):
        self._data["animated"] = bool(enabled)
        self.save()

    def save(self, data=None):
        payload = data or self._data
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
        except OSError:
            pass
