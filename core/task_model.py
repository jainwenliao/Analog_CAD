#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Data model for the DAG flow rows — no Qt, no file I/O, no UI.

One :class:`CellTask` is one row (one cell name). Its nodes are laid out left
to right as ``script_prep → lvs → pex1 → pex2 → …``; the number of PEX nodes
is per-row and may change at runtime through the push interface.

Business rules owned by the model:

* ``script_prep`` failed  -> ``lvs`` and every PEX node become ``skipped``
* ``lvs`` failed          -> every PEX node becomes ``skipped``

The model also aggregates statistics over **all nodes** (not over rows) and
answers filter queries on the cell name and on any node's status. The UI only
reads snapshots and pushes updates through :meth:`TaskBoardModel.push_status`,
so an external scheduler can drive the panel without touching files.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Optional, Tuple

from core.monitor_config import STATES


class TaskStatus(str, Enum):
    WAITING = "waiting"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


# The two fixed upstream nodes of every DAG row.
FIXED_STAGES: Tuple[str, ...] = ("script_prep", "lvs")
PEX_PREFIX = "pex"
MAX_PEX_NODES = 8                 # guard against unbounded node explosion

# Kept as a compatibility alias for callers that only need the fixed stages.
STAGES = FIXED_STAGES
STAGE_LABELS = {"script_prep": "脚本准备", "lvs": "LVS"}

_ALIASES = {
    "waiting": TaskStatus.WAITING,
    "wait": TaskStatus.WAITING,
    "pending": TaskStatus.WAITING,
    "queued": TaskStatus.WAITING,
    "queue": TaskStatus.WAITING,
    "idle": TaskStatus.WAITING,
    "running": TaskStatus.RUNNING,
    "run": TaskStatus.RUNNING,
    "active": TaskStatus.RUNNING,
    "in_progress": TaskStatus.RUNNING,
    "success": TaskStatus.SUCCESS,
    "succeeded": TaskStatus.SUCCESS,
    "pass": TaskStatus.SUCCESS,
    "passed": TaskStatus.SUCCESS,
    "done": TaskStatus.SUCCESS,
    "ok": TaskStatus.SUCCESS,
    "failed": TaskStatus.FAILED,
    "fail": TaskStatus.FAILED,
    "error": TaskStatus.FAILED,
    "skipped": TaskStatus.SKIPPED,
    "skip": TaskStatus.SKIPPED,
    "bypass": TaskStatus.SKIPPED,
}


def node_label(node: str) -> str:
    """Display caption of one DAG node."""
    if node in STAGE_LABELS:
        return STAGE_LABELS[node]
    if node.startswith(PEX_PREFIX):
        return "PEX%s" % node[len(PEX_PREFIX):]
    return str(node).upper()


def is_pex(node: str) -> bool:
    return node.startswith(PEX_PREFIX) and node[len(PEX_PREFIX):].isdigit()


def pex_index(node: str) -> int:
    return int(node[len(PEX_PREFIX):]) if is_pex(node) else 0


def normalize_status(value) -> Optional[TaskStatus]:
    """Parse any incoming status; ``None`` means illegal / unknown."""
    if isinstance(value, TaskStatus):
        return value
    if value is None:
        return None
    text = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    return _ALIASES.get(text)


def normalize_stage(value) -> Optional[str]:
    """Resolve a stage name to a node id, including numbered PEX nodes."""
    text = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    if not text:
        return None
    if text in ("script_prep", "script", "prepare", "prep", "scripts",
                "scriptprepare", "script_preparation"):
        return "script_prep"
    if text == "lvs":
        return "lvs"
    if text in ("pex", "pex_1", "pex1"):
        return "pex1"
    match = re.fullmatch(r"pex_?(\d+)", text)
    if match:
        index = int(match.group(1))
        if 1 <= index <= MAX_PEX_NODES:
            return "pex%d" % index
    return None


@dataclass
class StageState:
    status: TaskStatus = TaskStatus.WAITING
    message: str = ""
    progress: int = 0


@dataclass
class CellTask:
    """One DAG row. ``key`` is the cell-corner identity, e.g. ``bandgap_ref-typ``."""

    cell: str
    corner: str = "typ"
    stages: Dict[str, StageState] = field(default_factory=dict)
    detail: str = ""
    updated_at: float = field(default_factory=time.time)
    # Number of PEX nodes on this row; per-row and dynamically extendable.
    pex_count: int = 3

    def __post_init__(self):
        self.pex_count = max(0, min(MAX_PEX_NODES, int(self.pex_count)))
        self._sync_nodes()
        self.normalize()

    # -- node topology ------------------------------------------------------
    def pex_nodes(self) -> Tuple[str, ...]:
        return tuple("pex%d" % i for i in range(1, self.pex_count + 1))

    def nodes(self) -> Tuple[str, ...]:
        """Ordered DAG nodes: fixed upstream stages first, then PEX1..N."""
        return FIXED_STAGES + self.pex_nodes()

    def _sync_nodes(self) -> None:
        nodes = self.nodes()
        for node in nodes:
            self.stages.setdefault(node, StageState())
        self.stages = {node: self.stages[node] for node in nodes}

    def set_pex_count(self, count: int) -> None:
        """Grow / shrink the PEX chain; new nodes start in ``waiting``."""
        self.pex_count = max(0, min(MAX_PEX_NODES, int(count)))
        self._sync_nodes()
        self.normalize()

    def ensure_node(self, node: str) -> None:
        """Dynamically extend the row when an unseen PEX node is pushed."""
        if node not in self.stages and is_pex(node):
            self.set_pex_count(max(self.pex_count, pex_index(node)))
        elif node not in self.stages:
            self._sync_nodes()

    @property
    def key(self) -> str:
        return "%s-%s" % (self.cell, self.corner)

    # -- business rules -----------------------------------------------------
    def normalize(self) -> None:
        """Apply the DAG skip rules and clamp progress."""
        prep = self.stages["script_prep"]
        lvs = self.stages["lvs"]

        def skip(state: StageState, reason: str) -> None:
            if state.status is not TaskStatus.SKIPPED:
                state.status = TaskStatus.SKIPPED
                state.message = reason
                state.progress = 0

        if prep.status is TaskStatus.FAILED:
            skip(lvs, "Skipped: script preparation failed")
            for node in self.pex_nodes():
                skip(self.stages[node], "Skipped: script preparation failed")
        elif lvs.status is TaskStatus.FAILED:
            for node in self.pex_nodes():
                skip(self.stages[node], "Skipped: LVS failed")
        for state in self.stages.values():
            state.progress = max(0, min(100, int(state.progress)))

    def overall(self) -> TaskStatus:
        """Aggregate every node of the row into one status."""
        values = [s.status for s in self.stages.values()]
        if TaskStatus.FAILED in values:
            return TaskStatus.FAILED
        if TaskStatus.RUNNING in values:
            return TaskStatus.RUNNING
        if TaskStatus.SKIPPED in values and TaskStatus.SUCCESS in values:
            return TaskStatus.SKIPPED
        if all(v is TaskStatus.SUCCESS for v in values):
            return TaskStatus.SUCCESS
        if all(v is TaskStatus.SKIPPED for v in values):
            return TaskStatus.SKIPPED
        return TaskStatus.WAITING

    # -- tooltips -----------------------------------------------------------
    def node_tooltip(self, node: str) -> str:
        """Detail of *one* node, used by its own hover tooltip."""
        state = self.stages[node]
        lines = [
            "<b>%s</b> · %s" % (node_label(node), self.key),
            "node: <b>%s</b>" % node.upper(),
            "status: <b>%s</b>" % state.status.value.upper(),
            "progress: %d%%" % state.progress,
        ]
        if state.message:
            lines.append("message: %s" % state.message)
        if is_pex(node):
            lines.append("PEX node %d / %d on this row"
                         % (pex_index(node), self.pex_count))
        lines.append("<i>updated %s</i>"
                     % time.strftime("%H:%M:%S", time.localtime(self.updated_at)))
        return "<br>".join(lines)

    def tooltip(self) -> str:
        """Row-level detail (cell name column)."""
        lines = ["<b>%s</b>  ·  corner %s" % (self.cell, self.corner),
                 "overall: %s" % self.overall().value.upper(),
                 "PEX nodes: %d" % self.pex_count, ""]
        for node in self.nodes():
            state = self.stages[node]
            lines.append("%s : <b>%s</b>  %d%%  %s"
                         % (node_label(node), state.status.value.upper(),
                            state.progress, state.message))
        if self.detail:
            lines += ["", self.detail]
        lines.append("<i>updated %s</i>"
                     % time.strftime("%H:%M:%S", time.localtime(self.updated_at)))
        return "<br>".join(lines)


class TaskBoardModel:
    """Observable in-memory task board with an external push interface."""

    def __init__(self):
        self._tasks: Dict[str, CellTask] = {}
        self.version = 0
        self.last_error = ""

    # -- external push interface (no file coupling) ------------------------
    def push_status(self, cell: str, corner: str, stage: str, status,
                    message: str = "", progress: int = None) -> bool:
        """Update one DAG node of one row. Returns False for illegal input."""
        node = normalize_stage(stage)
        state = normalize_status(status)
        if not cell or node is None or state is None:
            self.last_error = "非法状态或节点: %s / %s / %s" % (cell, stage, status)
            return False
        key = "%s-%s" % (cell, corner)
        task = self._tasks.get(key)
        if task is None:
            task = CellTask(cell=cell, corner=corner)
            self._tasks[key] = task
        task.ensure_node(node)                 # dynamic PEX chain
        slot = task.stages[node]
        slot.status = state
        slot.message = message or slot.message
        if progress is not None:
            try:
                slot.progress = int(progress)
            except (TypeError, ValueError):
                self.last_error = "非法进度: %r" % (progress,)
        task.updated_at = time.time()
        task.normalize()                      # DAG skip rules
        self.version += 1
        self.last_error = ""
        return True

    def push_task(self, task: CellTask) -> bool:
        if not isinstance(task, CellTask) or not task.cell:
            self.last_error = "非法任务记录"
            return False
        task.normalize()
        self._tasks[task.key] = task
        self.version += 1
        return True

    def push_many(self, tasks: Iterable[CellTask]) -> int:
        return sum(1 for task in tasks if self.push_task(task))

    def remove(self, key: str) -> bool:
        if key not in self._tasks:
            return False
        del self._tasks[key]
        self.version += 1
        return True

    def clear(self) -> None:
        self._tasks.clear()
        self.version += 1

    # -- queries ------------------------------------------------------------
    def snapshot(self) -> List[CellTask]:
        """Detached, normalised copy for the UI / refresh layer."""
        out = []
        for task in self._tasks.values():
            clone = CellTask(cell=task.cell, corner=task.corner,
                             stages={k: StageState(v.status, v.message, v.progress)
                                     for k, v in task.stages.items()},
                             detail=task.detail, updated_at=task.updated_at,
                             pex_count=task.pex_count)
            out.append(clone)
        return out

    def stats(self) -> Dict[str, int]:
        """Count **every node** of every row, not one status per row."""
        result = {state: 0 for state in STATES}
        for task in self.snapshot():
            for node in task.nodes():
                result[task.stages[node].status.value] += 1
        result["total"] = sum(result[state] for state in STATES if state != "total")
        return result

    def node_total(self) -> int:
        return sum(len(task.nodes()) for task in self.snapshot())

    def filter_tasks(self, query: str = "", state: str = "") -> List[CellTask]:
        """Filter by cell name and/or the status of *any* node in the row."""
        needle = (query or "").strip().lower()
        wanted = (state or "").strip().lower()
        if wanted not in TaskStatus._value2member_map_:
            wanted = ""
        out = []
        for task in self.snapshot():
            if needle and not self._matches_query(task, needle):
                continue
            if wanted and not any(task.stages[n].status.value == wanted
                                  for n in task.nodes()):
                continue
            out.append(task)
        return out

    @staticmethod
    def _matches_query(task: CellTask, needle: str) -> bool:
        if (needle in task.cell.lower() or needle in task.key.lower()
                or needle in task.corner.lower() or needle in task.detail.lower()):
            return True
        for node in task.nodes():
            if (needle in node_label(node).lower()
                    or needle in node.lower()
                    or needle in task.stages[node].status.value):
                return True
        return False


def demo_tasks() -> List[CellTask]:
    """Demo source only — replace with a real scheduler via ``push_status``.

    Rows deliberately carry different PEX counts (3 / 2 / 1 / 0) to exercise
    the dynamic DAG layout, and two rows trigger the skip rules.
    """
    # cell, corner, pex_count, {node: status}
    specs = [
        ("bandgap_ref", "typ", 3,
         {"script_prep": "success", "lvs": "success",
          "pex1": "success", "pex2": "success", "pex3": "running"}),
        ("ldo_core", "typ", 3,
         {"script_prep": "success", "lvs": "running",
          "pex1": "waiting", "pex2": "waiting", "pex3": "waiting"}),
        ("adc_driver", "ss", 2,
         {"script_prep": "success", "lvs": "success",
          "pex1": "success", "pex2": "running"}),
        ("pll_div", "ff", 3,
         {"script_prep": "success", "lvs": "failed",
          "pex1": "waiting", "pex2": "waiting", "pex3": "waiting"}),
        ("opamp_2st", "ff", 1,
         {"script_prep": "failed", "lvs": "waiting", "pex1": "waiting"}),
        ("vref_buf", "tt", 2,
         {"script_prep": "success", "lvs": "success",
          "pex1": "success", "pex2": "failed"}),
        ("charge_pump", "ss", 3,
         {"script_prep": "running", "lvs": "waiting",
          "pex1": "waiting", "pex2": "waiting", "pex3": "waiting"}),
        ("comparator", "typ", 0,
         {"script_prep": "success", "lvs": "skipped"}),
    ]
    tasks = []
    for cell, corner, pex_count, states in specs:
        stages = {}
        for node, status in states.items():
            value = TaskStatus(status)
            stages[node] = StageState(
                value, "" if value is TaskStatus.WAITING else "node %s" % node,
                100 if value is TaskStatus.SUCCESS else
                (45 if value is TaskStatus.RUNNING else 0))
        tasks.append(CellTask(cell=cell, corner=corner, stages=stages,
                              pex_count=pex_count,
                              detail="Demo task · pushed through TaskBoardModel"))
    return tasks
