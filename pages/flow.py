#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compatibility shim.

The old in-page Flow Monitor was replaced by the layered monitor workspace:
``core/monitor_config`` + ``core/task_model`` + ``core/logtail`` + ``pages/monitor``.
Keep the historical class name so existing imports keep working.
"""

from pages.monitor import TaskMonitorPage as GlassFlowPage

__all__ = ["GlassFlowPage"]
