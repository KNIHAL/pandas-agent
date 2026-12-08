"""Keep the runtime from outliving the app that started it.

Packaged, the sidecar is a PyInstaller one-file executable: a small bootloader process that
starts the real runtime as its child. Killing the bootloader (what the desktop shell does
when the window closes) or the whole app (a crash, Task Manager) leaves the real runtime
running, still holding port 8765 and the old access token, so the next launch cannot start
its own runtime and the UI is refused with 401.

The shell therefore passes its own process id in CAUSLY_PARENT_PID, and the runtime exits as
soon as that process is gone. Without the variable (plain `python -m desktop_runtime.main`)
nothing is watched.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable

import psutil

logger = logging.getLogger("desktop_runtime")

PARENT_PID_ENV = "CAUSLY_PARENT_PID"


def _exit_now() -> None:
    logger.info("The app that started the runtime is gone; shutting down.")
    os._exit(0)  # not sys.exit: this runs on a helper thread, and uvicorn would wait for requests


def start_parent_watchdog(
    parent_pid: int,
    *,
    interval: float = 1.0,
    on_parent_gone: Callable[[], None] = _exit_now,
) -> threading.Thread | None:
    """Call `on_parent_gone` once the process `parent_pid` is no longer running.

    If it is already gone, that happens immediately and nothing is started. psutil's
    is_running() also compares the start time, so a reused pid does not keep us alive.
    """
    try:
        parent = psutil.Process(parent_pid)
        if not parent.is_running() or parent.status() == psutil.STATUS_ZOMBIE:
            raise psutil.NoSuchProcess(parent_pid)
    except psutil.Error:
        on_parent_gone()
        return None

    def watch() -> None:
        while True:
            time.sleep(interval)
            try:
                alive = parent.is_running() and parent.status() != psutil.STATUS_ZOMBIE
            except psutil.Error:
                alive = False
            if not alive:
                on_parent_gone()
                return

    thread = threading.Thread(target=watch, name="parent-watchdog", daemon=True)
    thread.start()
    return thread


def watch_parent_if_requested(
    *, interval: float = 1.0, on_parent_gone: Callable[[], None] = _exit_now
) -> threading.Thread | None:
    """Start the watchdog when CAUSLY_PARENT_PID names a process. A missing or invalid value means "don't"."""
    raw = os.environ.get(PARENT_PID_ENV, "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        return None
    return start_parent_watchdog(int(raw), interval=interval, on_parent_gone=on_parent_gone)
