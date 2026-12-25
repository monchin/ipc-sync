from __future__ import annotations

import ctypes
import errno
import multiprocessing as mp
import sys
from collections.abc import MutableSequence
from contextlib import closing
from multiprocessing.sharedctypes import RawArray
from typing import Literal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from ipc_sync import SYS, Mutex, Semaphore

if SYS == "nt":
    import pywintypes

    PlatFormError = pywintypes.error

elif SYS == "posix":
    PlatFormError = OSError


def _close_and_unlink(obj: Semaphore | Mutex) -> None:
    try:
        obj.close()
    finally:
        obj.unlink()


def test_open_non_existing():
    name = f"/ipc_{uuid4().hex[:16]}"
    for cls in (Semaphore, Mutex):
        with pytest.raises(PlatFormError) as exc:
            cls(name, False)
        if SYS == "posix":
            assert exc.value.errno == errno.ENOENT


@pytest.mark.skipif(SYS != "posix", reason="POSIX exclusive creation")
def test_exclusive_create_preserves_errno():
    name = f"/ipc_{uuid4().hex[:16]}"
    sem = Semaphore(name, True, mode=0o600)
    try:
        with pytest.raises(FileExistsError) as exc:
            Semaphore(name, True)
        assert exc.value.errno == errno.EEXIST
        other = Semaphore(name, False)
        other.close()
    finally:
        _close_and_unlink(sem)


@pytest.mark.skipif(SYS != "posix", reason="POSIX variadic arguments")
@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"mode": b"0600"}, TypeError),
        ({"init_val": 1.5}, TypeError),
        ({"init_val": 1 << 32}, OverflowError),
    ],
)
def test_invalid_create_argument(
    monkeypatch: pytest.MonkeyPatch, kwargs, error: type[Exception]
) -> None:
    def unexpected_open(*args: object) -> None:
        pytest.fail("Invalid arguments reached sem_open")

    monkeypatch.setattr("ipc_sync._posix.libc.sem_open", unexpected_open)
    with pytest.raises(error):
        Semaphore("/invalid", True, **kwargs)


@pytest.mark.skipif(sys.platform != "darwin", reason="Darwin permits descriptor zero")
def test_zero_handle(monkeypatch: pytest.MonkeyPatch) -> None:
    close = Mock(return_value=0)
    monkeypatch.setattr("ipc_sync._posix.libc.sem_open", lambda *_: None)
    monkeypatch.setattr("ipc_sync._posix.libc.sem_close", close)
    monkeypatch.setattr("ipc_sync._posix.libc.sem_post", lambda _: 0)
    sem = Semaphore("/zero", False)
    sem.close()
    sem.close()
    close.assert_called_once_with(0)
    with pytest.raises(ValueError):
        sem.post()


def kernel(int_buf: MutableSequence[int], mode: Literal["mutex", "semaphore"], obj_name: str):
    obj: Semaphore | Mutex
    if mode == "mutex":
        obj = Mutex(obj_name, False)
    elif mode == "semaphore":
        obj = Semaphore(obj_name, False)
    with closing(obj):
        for _ in range(10000):
            with obj.guard():
                int_buf[0] += 1


def body_for_test(mode: Literal["mutex", "semaphore"]):
    obj_name = f"/ipc_{uuid4().hex[:16]}"
    obj: Semaphore | Mutex
    if mode == "mutex":
        obj = Mutex(obj_name, True)
    elif mode == "semaphore":
        obj = Semaphore(obj_name, True, 1)
    try:
        buf = RawArray(ctypes.c_int, 1)
        for _ in range(5):
            buf[0] = 0
            workers = [mp.Process(target=kernel, args=(buf, mode, obj_name)) for _ in range(2)]
            try:
                for worker in workers:
                    worker.start()
                for worker in workers:
                    worker.join(timeout=30)
                    assert worker.exitcode == 0, f"{worker.name} failed or timed out"
                assert buf[0] == 20000
            finally:
                for worker in workers:
                    if worker.is_alive():
                        worker.kill()
                        worker.join(timeout=5)
    finally:
        _close_and_unlink(obj)


def test_semaphore_guard():
    body_for_test("semaphore")


def test_mutex_guard():
    body_for_test("mutex")
