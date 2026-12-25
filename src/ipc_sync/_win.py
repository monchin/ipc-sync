from __future__ import annotations

from typing import Final, cast

import win32api
import win32event

from ._base import BaseMutex, BaseSemaphore

__all__ = ["AccessRight", "Semaphore"]


class AccessRight:
    DELETE: Final = 0x00010000
    READ_CONTROL: Final = 0x00020000
    SYNCHRONIZE: Final = 0x00100000
    WRITE_DAC: Final = 0x00040000
    WRITE_OWNER: Final = 0x00080000
    EVENT_ALL_ACCESS: Final = 0x001F0003
    EVENT_MODIFY_STATE: Final = 0x0002
    MUTEX_ALL_ACCESS: Final = 0x001F0001
    MUTEX_MODIFY_STATE: Final = 0x0001
    SEMAPHORE_ALL_ACCESS: Final = 0x001F0003
    SEMAPHORE_MODIFY_STATE: Final = 0x0002
    TIMER_ALL_ACCESS: Final = 0x001F0003
    TIMER_MODIFY_STATE: Final = 0x0002
    TIMER_QUERY_STATE: Final = 0x0001


class Semaphore(BaseSemaphore):
    _sem: int

    def __init__(
        self,
        name: str,
        create: bool,
        init_val: int = 1,
        mode: int = AccessRight.SEMAPHORE_ALL_ACCESS,
    ):
        super().__init__(name, create, init_val)

        # pywin32 accepts None for default security attributes.
        if create:
            self._sem = win32event.CreateSemaphore(
                None,  # ty: ignore[invalid-argument-type]
                init_val,
                init_val,
                name,
            )
        else:
            self._sem = win32event.OpenSemaphore(mode, False, name)

    def wait(self):
        win32event.WaitForSingleObject(self._sem, win32event.INFINITE)

    def post(self):
        win32event.ReleaseSemaphore(self._sem, 1)

    def close(self):
        if self._sem is not None:
            win32api.CloseHandle(self._sem)


class Mutex(BaseMutex):
    _mutex: int

    def __init__(self, name: str, create: bool, mode: int = AccessRight.MUTEX_ALL_ACCESS):
        super().__init__(name)

        if create:
            # Keep the owned PyHANDLE alive. The stubs model handle consumers as taking int.
            handle = win32event.CreateMutex(None, False, name)  # ty: ignore[invalid-argument-type]
            self._mutex = cast(int, handle)
        else:
            self._mutex = win32event.OpenMutex(mode, False, name)

    def acquire(self):
        win32event.WaitForSingleObject(self._mutex, win32event.INFINITE)

    def release(self):
        win32event.ReleaseMutex(self._mutex)

    def close(self):
        if self._mutex is not None:
            win32api.CloseHandle(self._mutex)
