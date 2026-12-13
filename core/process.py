#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Linux process / LSF job cleanup on application exit.

Migrated from func/processManager.py. Uses /proc, POSIX signals and bkill;
there is deliberately no Windows fallback.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ChildProcess:
    pid: int
    ppid: int
    name: str
    state: str


class GlassProcessManager:
    def __init__(self):
        self._bsub_job_ids = set()
        self._lock = threading.Lock()

    def running_children(self):
        """Non-zombie descendants of this process, shallow to deep."""
        return self._find_children(self._snapshot())

    def register_bsub_job(self, job_id):
        job_id = str(job_id).strip()
        if job_id:
            with self._lock:
                self._bsub_job_ids.add(job_id)

    def unregister_bsub_job(self, job_id):
        with self._lock:
            self._bsub_job_ids.discard(str(job_id).strip())

    def registered_bsub_jobs(self):
        with self._lock:
            return sorted(self._bsub_job_ids)

    def terminate_async(self, processes=None):
        snapshot = list(processes) if processes is not None else self.running_children()
        thread = threading.Thread(target=self.terminate, args=(snapshot,),
                                  name="analog-cad-process-cleanup", daemon=False)
        thread.start()
        return thread

    def terminate(self, processes=None):
        processes = list(processes) if processes is not None else self.running_children()
        self._kill_registered_bsub_jobs()
        if not processes:
            return
        for process in reversed(processes):
            self._send_signal(process.pid, signal.SIGTERM)
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            if not self._alive_pids(processes):
                break
            time.sleep(0.1)
        remaining = self._alive_pids(processes)
        remaining.update(p.pid for p in self.running_children())
        for pid in sorted(remaining, reverse=True):
            self._send_signal(pid, signal.SIGKILL)

    @staticmethod
    def _snapshot():
        snapshot = {}
        proc_root = "/proc"
        try:
            entries = os.listdir(proc_root)
        except OSError:
            return snapshot
        for entry in entries:
            if not entry.isdigit():
                continue
            pid = int(entry)
            try:
                with open(os.path.join(proc_root, entry, "stat"), "r", encoding="utf-8") as handle:
                    stat = handle.read()
                left, right = stat.index("("), stat.rindex(")")
                fields = stat[right + 2:].split()
                snapshot[pid] = ChildProcess(pid, int(fields[1]), stat[left + 1:right], fields[0])
            except (OSError, ValueError, IndexError):
                continue
        return snapshot

    @staticmethod
    def _find_children(snapshot):
        root_pid = os.getpid()
        result, visited, parents = [], {root_pid}, {root_pid}
        while parents:
            level = [p for p in snapshot.values()
                     if p.ppid in parents and p.pid not in visited and p.state != "Z"]
            if not level:
                break
            level.sort(key=lambda p: p.pid)
            result.extend(level)
            visited.update(p.pid for p in level)
            parents = {p.pid for p in level}
        return result

    @staticmethod
    def _alive_pids(processes):
        alive = set()
        for process in processes:
            try:
                os.kill(process.pid, 0)
                alive.add(process.pid)
            except ProcessLookupError:
                pass
            except PermissionError:
                alive.add(process.pid)
        return alive

    @staticmethod
    def _send_signal(pid, sig):
        if pid <= 0 or pid == os.getpid():
            return
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def _kill_registered_bsub_jobs(self):
        for job_id in self.registered_bsub_jobs():
            try:
                subprocess.run(["bkill", job_id], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10, check=False)
            except (OSError, subprocess.TimeoutExpired):
                pass
        with self._lock:
            self._bsub_job_ids.clear()
