"""Shared and exclusive interprocess locks on a dedicated lock file."""

from __future__ import annotations

import math
import os
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from io import FileIO
from pathlib import Path
from types import TracebackType

if sys.platform == "win32":
    import msvcrt

    import pywintypes
    import win32con
    import win32file
    import winerror

    def _lock(fd: int, shared: bool, blocking: bool) -> bool:
        flags = 0 if shared else win32con.LOCKFILE_EXCLUSIVE_LOCK
        if not blocking:
            flags |= win32con.LOCKFILE_FAIL_IMMEDIATELY
        # Lock a single byte at offset zero, even for an empty file.
        try:
            win32file.LockFileEx(msvcrt.get_osfhandle(fd), flags, 1, 0, pywintypes.OVERLAPPED())
        except pywintypes.error as exc:
            if not blocking and exc.winerror == winerror.ERROR_LOCK_VIOLATION:
                return False
            raise
        return True

    def _unlock(fd: int) -> None:
        win32file.UnlockFileEx(msvcrt.get_osfhandle(fd), 1, 0, pywintypes.OVERLAPPED())

else:
    import errno
    import fcntl

    def _lock(fd: int, shared: bool, blocking: bool) -> bool:
        flags = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        if not blocking:
            flags |= fcntl.LOCK_NB
        try:
            fcntl.flock(fd, flags)
        except OSError as exc:
            if not blocking and exc.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                return False
            raise
        return True

    def _unlock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


class FileLock:
    """Lock a file across processes. Use one instance per concurrent caller.

    The parent directory must exist. The file is never truncated or unlinked.
    Set create=False to require an existing file. Instances are non-reentrant.
    """

    def __init__(
        self, path: str | os.PathLike[str], *, shared: bool = False, create: bool = True
    ) -> None:
        self._path = Path(path).absolute()
        self._shared = shared
        self._create = create
        self._file: FileIO | None = None

    def acquire(self, blocking: bool = True, timeout: float | None = None) -> bool:
        """Wait for the lock, returning False on contention or timeout (seconds)."""
        if self._file is not None:
            raise RuntimeError("This FileLock is already held")
        if timeout is not None:
            if not blocking:
                raise ValueError("A timeout requires blocking=True")
            if timeout < 0 or not math.isfinite(timeout):
                raise ValueError("The timeout must be finite and nonnegative")

        mode = "a+b" if self._create else ("rb" if self._shared else "r+b")
        file = FileIO(self._path, mode)
        try:
            if timeout is None:
                if not _lock(file.fileno(), self._shared, blocking):
                    return False
            else:
                deadline = time.monotonic() + timeout
                # Leave room for retries even when the timeout is shorter than 50 ms.
                interval = min(0.05, timeout / 10)
                while not _lock(file.fileno(), self._shared, False):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    time.sleep(min(remaining, interval))
                    if time.monotonic() >= deadline:
                        return False
            self._file = file
            return True
        finally:
            if self._file is not file:
                file.close()

    def release(self) -> None:
        """Unlock the file and close this instance's handle."""
        if self._file is None:
            raise RuntimeError("This FileLock is not held")
        file = self._file
        try:
            _unlock(file.fileno())
        finally:
            self._file = None
            file.close()

    def __enter__(self) -> FileLock:
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.release()

    @contextmanager
    def guard(self) -> Generator[None, None, None]:
        """Provide the same context manager interface as Mutex and Semaphore."""
        with self:
            yield
