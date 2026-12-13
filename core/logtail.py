#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Incremental log reader (tail -f semantics) with rotation/truncation guards.

Pure Python, no Qt: the refresh layer calls :meth:`read_new` on its own timer
and appends only the returned new lines. There is no full-file re-read on each
tick, and no dependency on the task-status model.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Tuple


class LogTailReader:
    """Read only the bytes appended since the previous call."""

    def __init__(self, path=None, max_bytes: int = 256 * 1024):
        self.max_bytes = max(1024, int(max_bytes))
        self._path: Path = Path()
        self._offset = 0
        self._identity = None
        self._pending = ""
        self._started = False
        self._missing = False
        self.last_notice = ""
        if path is not None:
            self.set_path(path)

    @property
    def path(self) -> Path:
        return self._path

    def set_path(self, path) -> None:
        new_path = Path(path).expanduser()
        if new_path != self._path:
            self._path = new_path
            self.reset()

    def reset(self) -> None:
        self._offset = 0
        self._identity = None
        self._pending = ""
        self._started = False
        self._missing = False
        self.last_notice = ""

    def read_new(self) -> Tuple[List[str], str]:
        """Return ``(new_lines, notice)``; ``notice`` is a status hint only."""
        if not str(self._path):
            return [], "未配置日志文件"
        try:
            stat = os.stat(str(self._path))
        except (FileNotFoundError, NotADirectoryError, PermissionError, OSError):
            # File may not exist yet (or was moved away by rotation): keep the
            # timer alive and start from the beginning when it reappears.
            self._identity = None
            self._offset = 0
            self._started = False
            self._missing = True
            notice = "日志文件不存在，等待生成：%s" % self._path
            self.last_notice = notice
            return [], notice

        identity = (stat.st_dev, stat.st_ino)
        notice = ""
        if self._identity is not None and identity != self._identity:
            # logrotate renamed the old file and created a new inode
            self._offset = 0
            self._pending = ""
            self._started = False
            notice = "检测到日志轮转，从新文件起始读取"
        elif stat.st_size < self._offset:
            # in-place truncation
            self._offset = 0
            self._pending = ""
            notice = "检测到日志被截断，重新读取"
        self._identity = identity
        if self._missing:
            # The file disappeared and came back (rotation may reuse the same
            # inode): read the new file from its start instead of jumping to EOF.
            self._missing = False
            self._offset = 0
            self._pending = ""
            self._started = True
            notice = notice or "日志重新出现（可能已轮转），从起始读取"

        # First contact: start at EOF so historical content is never loaded.
        if not self._started:
            self._started = True
            self._offset = stat.st_size
            notice = notice or "已从文件末尾开始监听（仅读取新增内容）"
            self.last_notice = notice
            return [], notice

        available = stat.st_size - self._offset
        if available <= 0:
            self.last_notice = ""
            return [], ""

        to_read = min(available, self.max_bytes)
        try:
            with open(str(self._path), "rb") as handle:
                handle.seek(self._offset)
                data = handle.read(to_read)
        except (OSError, IOError):
            notice = "日志读取失败，下次重试"
            self.last_notice = notice
            return [], notice
        self._offset += len(data)
        text = self._pending + data.decode("utf-8", errors="replace")
        complete = text.endswith("\n") or text.endswith("\r")
        lines = text.splitlines()
        if lines and not complete:
            self._pending = lines.pop()
        else:
            self._pending = ""
        self.last_notice = notice
        return lines, notice
