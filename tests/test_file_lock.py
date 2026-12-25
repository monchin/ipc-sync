from __future__ import annotations

import multiprocessing as mp
import time
from multiprocessing.synchronize import Event
from pathlib import Path
from types import SimpleNamespace

import pytest

from ipc_sync import FileLock


def _hold_lock(path: Path, shared: bool, ready: Event, done: Event) -> None:
    with FileLock(path, shared=shared):
        ready.set()
        done.wait(20)


@pytest.mark.parametrize("shared", [False, True])
def test_process_contention_and_recovery(tmp_path: Path, shared: bool) -> None:
    path = tmp_path / "进程 lock"
    ctx = mp.get_context("spawn")
    ready, done = ctx.Event(), ctx.Event()
    owner = ctx.Process(target=_hold_lock, args=(path, shared, ready, done))
    owner.start()
    try:
        assert ready.wait(10)
        reader = FileLock(path, shared=True, create=False)
        assert reader.acquire(blocking=False) is shared
        if shared:
            reader.release()
        writer = FileLock(path)
        assert not writer.acquire(blocking=False)
        assert not writer.acquire(timeout=0)
        start = time.monotonic()
        assert not writer.acquire(timeout=0.1)
        assert time.monotonic() - start >= 0.09

        if shared:
            done.set()
        else:
            # Kill the holder without running __exit__ or any Python cleanup.
            owner.kill()
        owner.join(10)
        assert not owner.is_alive()
        assert (owner.exitcode == 0) is shared
        assert writer.acquire(timeout=5)
        writer.release()
        assert path.exists()
    finally:
        if owner.is_alive():
            owner.kill()
            owner.join(10)


@pytest.mark.parametrize("wake_time", [None, 0.02, 0.03])
def test_timed_retry_after_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, wake_time: float | None
) -> None:
    path = tmp_path / "watcher.lock"
    owner, waiter = FileLock(path), FileLock(path)
    assert owner.acquire(timeout=0)
    now = 0.0
    timeout = 0.02

    def sleep(delay: float) -> None:
        nonlocal now
        # Release the actual lock just before the waiting caller wakes.
        now = delay if wake_time is None else wake_time
        owner.release()

    clock = SimpleNamespace(monotonic=lambda: now, sleep=sleep)
    monkeypatch.setattr("ipc_sync._file_lock.time", clock)
    if wake_time is None:
        assert waiter.acquire(timeout=timeout)
        assert 0 < now < timeout
    else:
        assert not waiter.acquire(timeout=timeout)
        assert waiter.acquire(timeout=0)
    waiter.release()


@pytest.mark.parametrize("shared", [False, True])
def test_missing_file_is_not_created(tmp_path: Path, shared: bool) -> None:
    path = tmp_path / "watcher.lock"
    lock = FileLock(path, shared=shared, create=False)
    with pytest.raises(FileNotFoundError):
        lock.acquire(blocking=False)
    assert not path.exists()


def test_existing_file_is_not_truncated(tmp_path: Path) -> None:
    path = tmp_path / "watcher.lock"
    reader = FileLock(path, shared=True, create=False)
    path.write_bytes(b"registration")
    with FileLock(path, create=False):
        assert not reader.acquire(blocking=False)
    with reader.guard():
        assert not FileLock(path).acquire(blocking=False)
    assert path.read_bytes() == b"registration"


def test_context_exception_and_reuse(tmp_path: Path) -> None:
    path = tmp_path / "watcher.lock"
    lock = FileLock(path)
    with pytest.raises(ValueError, match="test exception"), lock as held:
        assert held is lock
        with pytest.raises(RuntimeError):
            lock.acquire(blocking=False)
        raise ValueError("test exception")

    with pytest.raises(RuntimeError):
        lock.release()
    with lock:
        assert not FileLock(path, shared=True).acquire(blocking=False)
    with FileLock(path):
        assert not lock.acquire(blocking=False)


@pytest.mark.parametrize("timeout", [-1.0, float("nan"), float("inf")])
def test_invalid_arguments_do_not_create_files(tmp_path: Path, timeout: float) -> None:
    path = tmp_path / "watcher.lock"
    lock = FileLock(path)
    with pytest.raises(ValueError):
        lock.acquire(timeout=timeout)
    with pytest.raises(ValueError):
        lock.acquire(blocking=False, timeout=1)
    assert not path.exists()
