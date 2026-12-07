"""The runtime exits when the app that started it is gone (no orphaned sidecar on port 8765)."""
from __future__ import annotations

import subprocess
import sys
import threading

import pytest

from desktop_runtime.lifecycle import (
    PARENT_PID_ENV,
    start_parent_watchdog,
    watch_parent_if_requested,
)


@pytest.fixture()
def sleeper():
    """A real, long-lived process standing in for the desktop app."""
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    yield proc
    if proc.poll() is None:
        proc.kill()
    proc.wait()


@pytest.fixture()
def gone_pid():
    """The pid of a process that has already exited."""
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def test_a_parent_that_is_already_gone_triggers_immediately(gone_pid):
    fired = threading.Event()

    thread = start_parent_watchdog(gone_pid, on_parent_gone=fired.set)

    assert fired.is_set()
    assert thread is None


def test_a_living_parent_is_left_alone_until_it_exits(sleeper):
    fired = threading.Event()

    thread = start_parent_watchdog(sleeper.pid, interval=0.05, on_parent_gone=fired.set)

    assert thread is not None and thread.daemon
    assert not fired.wait(0.4)  # still running: no trigger

    sleeper.kill()
    sleeper.wait()

    assert fired.wait(5), "the watchdog never noticed the parent exit"


def test_the_callback_runs_only_once(sleeper):
    calls: list[int] = []
    done = threading.Event()

    def record():
        calls.append(1)
        done.set()

    start_parent_watchdog(sleeper.pid, interval=0.05, on_parent_gone=record)
    sleeper.kill()
    sleeper.wait()

    assert done.wait(5)
    threading.Event().wait(0.3)
    assert calls == [1]


def test_nothing_is_watched_without_the_environment_variable(monkeypatch):
    monkeypatch.delenv(PARENT_PID_ENV, raising=False)
    assert watch_parent_if_requested() is None


@pytest.mark.parametrize("value", ["", "abc", "-5", "0", "1.5"])
def test_an_invalid_pid_is_ignored(monkeypatch, value):
    monkeypatch.setenv(PARENT_PID_ENV, value)
    fired = threading.Event()

    assert watch_parent_if_requested(on_parent_gone=fired.set) is None
    assert not fired.is_set()


def test_the_environment_variable_starts_the_watch(monkeypatch, sleeper):
    monkeypatch.setenv(PARENT_PID_ENV, str(sleeper.pid))
    fired = threading.Event()

    thread = watch_parent_if_requested(interval=0.05, on_parent_gone=fired.set)
    assert thread is not None

    sleeper.kill()
    sleeper.wait()
    assert fired.wait(5)


def test_a_pid_that_does_not_exist_shuts_the_runtime_down_at_once(monkeypatch, gone_pid):
    monkeypatch.setenv(PARENT_PID_ENV, str(gone_pid))
    fired = threading.Event()

    watch_parent_if_requested(on_parent_gone=fired.set)

    assert fired.is_set()
